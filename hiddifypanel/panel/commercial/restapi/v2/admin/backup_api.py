"""Backup page API (admin v2, super admins): download a backup, the server's automatic backups, and restore.

Restoring is two steps: ``POST backup/restore/`` checks the backup and keeps it (with the chosen parts)
under a one-time token; ``POST backup/restore/run/`` then takes the token, restores and runs the reinstall.
"""

from __future__ import annotations

import datetime
import gzip
import io
import json
import os
import re
import secrets
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from apiflask import abort
from flask import Response, request
from flask.views import MethodView
from loguru import logger

from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, Child, ChildMode, ConfigEnum, CustomProxy, Domain, Role, User, hconfig
from hiddifypanel.panel import hiddify

#: Automatic backups: ``YYYY_MM_DD__HH_MM_SS.json`` (panel/cli.py backup_task).
FILE_RE = re.compile(r"^\d{4}_\d{2}_\d{2}__\d{2}_\d{2}_\d{2}\.json$")
RESTORE_TTL = 15 * 60
#: Uploads come gzipped (the admin path accepts 10 MB); this caps what they may unpack to.
MAX_BACKUP_BYTES = 512 * 1024 * 1024
#: Sections a valid backup has (older ones may miss the newer optional ones).
REQUIRED_KEYS = ("admin_users",)


def backup_dir() -> Path:
    return Path(os.environ.get("HIDDIFY_CONFIG_PATH", "/opt/hiddify-manager/")) / "data" / "backup"


def summarize(data: dict) -> dict[str, Any]:
    """What a backup holds (counts per part) and what restoring it would change."""
    # The main panel's rows (the first child in the backup; nodes have their own): the same numbers as the panel shows,
    # and what is restored with the Nodes option off.
    nodes = hiddify.backup_node_ids(data)

    def main(key: str) -> list[dict]:
        return [r for r in data.get(key) or [] if isinstance(r, dict) and r.get("child_unique_id") not in nodes]

    configs = {c.get("key"): c.get("value") for c in main("hconfigs")}
    admin_path = configs.get("proxy_path_admin")
    # Deleted users are in the file (their UUIDs stay taken) but are not counted.
    users = [u for u in data.get("users") or [] if isinstance(u, dict) and not u.get("deleted")]
    other_server = _from_other_server(main("server_ips"))
    domains = main("domains")
    if other_server:
        # The other server's own names (its IP, <IP>.sslip.io) are not restored here (hiddify._restorable_domains).
        old = _auto_ips(main("server_ips"))
        domains = [d for d in domains if not (str(d.get("mode") or "") == "direct" and hiddify._ip_in_domain_name(str(d.get("domain") or "")) in old)]
    names = list(dict.fromkeys(d.get("domain") for d in domains if d.get("domain")))
    return {
        "users": len(users),
        "admins": len(data.get("admin_users") or []),
        "domains": len(domains),
        "custom_proxies": len(main("custom_proxies")),
        "tags": len(data.get("tags") or []),
        "settings": len(configs),
        "nodes": len(nodes),
        # The same domains as the count (the main panel's), each once, all of them up to a bound for a huge panel (the
        # Restore card scrolls through them; a "…" follows only when some were left out by the bound)
        "domain_names": names[:200],
        "domain_names_more": len(names) > 200,
        # The admin link changes when settings are restored from another panel.
        "admin_path_changes": bool(admin_path) and admin_path != hconfig(ConfigEnum.proxy_path_admin),
        "other_server": other_server,
        # Its nodes know their panel by another id than this panel's: they refuse this one unless it takes that id.
        "panel_id_differs": bool(nodes) and _panel_id_differs(data),
        # Its owner is another account than this panel's: the page asks whether they are the same person.
        "owner_differs": _owner_differs(data),
    }


def _backup_panel_id(data: dict) -> str:
    """The id of the panel the backup was made on ("" when it has no real one: a very old backup)."""
    hiddify.backup_root_first(data)
    panel_id = str(hiddify.get_backup_child_unique_id(data) or "")
    return "" if panel_id in ("self", "default") else panel_id


def _keeps_panel_id(data: dict, options: dict[str, bool]) -> bool:
    """Keep the backup's panel id? Only with the nodes: the id is what they know this panel by (without them it would only
    clash with the old panel), and with the settings or the domains: the nodes come back only with them."""
    return bool(options.get("keep_panel_id") and options.get("nodes", True) and hiddify.backup_nodes(data) and (options.get("settings") or options.get("domains")))


def _keep_panel_id_problem(data: dict) -> str:
    """Why this panel should not take the backup's panel id ("" when it can): said before anything is restored."""
    if hutils.node.is_child():
        return "This panel is a node: its main panel would no longer recognise it. Disconnect it from its main panel first."
    others = Child.query.filter(Child.id != 0, Child.mode == ChildMode.remote).all()
    panel_id = _backup_panel_id(data)
    if any(c.unique_id == panel_id for c in others):
        return "The backup's panel is a node of this panel. Remove that node first."
    known = hiddify.backup_node_ids(data)
    if own := [c.name for c in others if c.unique_id not in known]:
        return f"These nodes of this panel are not in the backup and would no longer accept it: {', '.join(own)}. Remove them first and add them again after the restore, or choose that the old panel is still running."
    return ""


def _owner_differs(data: dict) -> bool:
    """Whether the backup's owner has another account than this panel's (account 1), which may take it over
    (replace_owner_admin). Also when that account is an agent here since an earlier restore: the two become one."""
    owner = hiddify.backup_owner_uuid(data.get("admin_users") or [])
    mine = AdminUser.query.filter(AdminUser.id == 1).first()
    return bool(owner) and mine is not None and str(mine.uuid) != owner


def _panel_id_differs(data: dict) -> bool:
    panel_id = _backup_panel_id(data)
    return bool(panel_id) and panel_id != str(hconfig(ConfigEnum.unique_id))


def _auto_ips(server_ips: list[dict]) -> set:
    """The IPs the backup's panel found itself on."""
    import ipaddress

    old = set()
    for row in server_ips:
        if row.get("is_auto"):
            try:
                old.add(ipaddress.ip_address(str(row.get("address") or "")))
            except ValueError:
                pass
    return old


def _from_other_server(server_ips: list[dict]) -> bool:
    """Whether the backup was made on another server: none of the IPs its panel found itself on is this server's.
    False when the backup does not say (an old one) or this server's IPs are unknown."""
    old = _auto_ips(server_ips)
    own = set(hutils.network.get_ips())
    return bool(old) and bool(own) and not (old & own)


def current_summary() -> dict[str, Any]:
    return {
        # The same parts the backup file counts (summarize): users not deleted, this panel's own domains and custom
        # proxies (yours, and built-ins you changed; the nodes' are counted with the nodes), and the nodes (not the row
        # a node keeps for its parent).
        "users": User.query.filter(User.deleted.is_(False)).count(),
        "admins": AdminUser.query.count(),
        "domains": Domain.query.filter(Domain.child_id == 0).count(),
        "custom_proxies": len([p for p in hiddify._custom_proxies_for_backup(CustomProxy) if p.get("child_unique_id") in (None, "", Child.current().unique_id)]),
        "nodes": Child.query.filter(Child.id != 0, Child.mode != ChildMode.parent).count(),
    }


def _file_row(path: Path) -> dict[str, Any]:
    stat = path.stat()
    # When it was written, with its timezone (the name is in the server's local time).
    created = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc).isoformat()
    return {"name": path.name, "size": stat.st_size, "created": created}


def list_files() -> list[dict[str, Any]]:
    root = backup_dir()
    if not root.is_dir():
        return []
    rows = [_file_row(p) for p in root.iterdir() if p.is_file() and FILE_RE.match(p.name)]
    return sorted(rows, key=lambda r: r["created"], reverse=True)


def _file(name: str) -> Path:
    if not FILE_RE.match(name or ""):
        abort(400, "Invalid backup name")
    path = backup_dir() / name
    if not path.is_file():
        abort(404, "Backup not found")
    return path


def _read_backup(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        abort(400, "This backup file can not be read")
    return data


def check_backup(data: Any) -> dict:
    if not isinstance(data, dict) or any(k not in data for k in REQUIRED_KEYS):
        abort(400, "This is not a Hiddify backup file")
    return data


def read_body() -> dict:
    """The request's JSON; a gzipped body (``Content-Type: application/gzip``) is unpacked first."""
    if request.mimetype == "application/gzip":
        out = io.BytesIO()
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(request.get_data())) as fh:
                while chunk := fh.read(1 << 20):
                    out.write(chunk)
                    if out.tell() > MAX_BACKUP_BYTES:
                        abort(413, "This backup is too large")
            body = json.loads(out.getvalue())
        except (OSError, EOFError, ValueError):
            abort(400, "This backup file can not be read")
        return body if isinstance(body, dict) else {}
    return request.get_json(silent=True) or {}


def _download_name() -> str:
    host = urlparse(request.base_url).hostname or "panel"
    return f"hiddify-{host}-{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M')}.json"


def _json_attachment(text: str, filename: str) -> Response:
    resp = Response(text, mimetype="application/json")
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


def write_backup_file() -> Path:
    """Same file the automatic (cron) backups write; readable by the panel user only."""
    root = backup_dir()
    root.mkdir(mode=0o750, parents=True, exist_ok=True)
    dst = root / f"{datetime.datetime.now().strftime('%Y_%m_%d__%H_%M_%S')}.json"
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    with os.fdopen(fd, "w", encoding="utf-8") as fp:
        json.dump(hiddify.dump_db_to_dict(), fp, indent=2, sort_keys=True, default=str)
    return dst


def send_backup_to_telegram(chat_id: int) -> str:
    """A backup of the panel as it is now, sent to ``chat_id`` by the panel's bot and kept nowhere else
    (built in memory, no file on the server). The caption is the one of the automatic backups. Returns the file name."""
    from telebot.apihelper import ApiTelegramException

    from hiddifypanel.panel.commercial.telegrambot import bot

    data = json.dumps(hiddify.dump_db_to_dict(), indent=2, sort_keys=True, default=str).encode()
    # Same name as the server's backups (a restore recognises it), under Telegram's 50 MB bot upload limit
    name = f"{datetime.datetime.now().strftime('%Y_%m_%d__%H_%M_%S')}.json"
    if len(data) > 50 * 1024 * 1024:
        abort(400, "The backup is larger than 50 MB, the most a Telegram bot can send: download it instead")
    document = io.BytesIO(data)
    document.name = name
    from hiddifypanel.panel.commercial.telegrambot import backup_msg

    try:
        backup_msg.send(chat_id, document, name, g.account, size=len(data))
    except ApiTelegramException as e:
        logger.warning(f"backup: sending to Telegram failed: {e}")
        abort(400, f"Telegram did not take the backup: {e.description}")
    return name


def telegram_state() -> dict[str, Any]:
    """Whether the panel has a bot, and whether my account is connected to it (to send me files)."""
    bot = getattr(g, "bot", None)
    return {"bot": bool(bot and getattr(bot, "username", None)), "connected": bool(g.account.telegram_id)}


def _state() -> dict[str, Any]:
    return {"current": current_summary(), "files": list_files(), "telegram": telegram_state(), "directory": str(backup_dir())}


# ---------------------------------------------------------------------------------------------- restore token


def _restore_key(token: str) -> str:
    return f"backup-restore:{token}"


def _put_restore(token: str, payload: dict) -> None:
    from hiddifypanel.cache import redis_client

    redis_client.set(_restore_key(token), gzip.compress(json.dumps(payload, default=str).encode()), ex=RESTORE_TTL)


def _put_restore_raw(token: str, raw: bytes) -> None:
    from hiddifypanel.cache import redis_client

    redis_client.set(_restore_key(token), raw, ex=RESTORE_TTL)


def stash_restore(data: dict, options: dict[str, bool]) -> str:
    token = secrets.token_urlsafe(24)
    _put_restore(token, {"admin": g.account.uuid, "options": options, "data": data})
    return token


def take_restore(token: str, raw: bool = False) -> Any:
    """The stashed restore, once (deleted when read), and only for the admin who prepared it. `raw`: also the stashed
    bytes, as (payload, raw), to put back untouched if the restore fails."""
    from hiddifypanel.cache import redis_client

    if not re.fullmatch(r"[\w-]{20,64}", token or ""):
        return None
    key = _restore_key(token)
    blob = redis_client.get(key)
    redis_client.delete(key)
    if not blob:
        return None
    payload = json.loads(gzip.decompress(blob))
    if payload.get("admin") != g.account.uuid:
        return None
    return (payload, blob) if raw else payload


# ---------------------------------------------------------------------------------------------- views


class BackupApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """Backup page: what the panel has now, the server's automatic backups, Telegram delivery"""
        return _state()


class BackupDownloadApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """Download a backup of the panel as it is now (JSON)"""
        return _json_attachment(json.dumps(hiddify.dump_db_to_dict(), indent=2, default=str), _download_name())


class BackupFilesApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def post(self):
        """Make a backup on the server now (kept with the automatic ones)"""
        path = write_backup_file()
        return {"created": path.name, **_state()}


class BackupTelegramApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def post(self):
        """Make a backup now and send it to my Telegram (not kept on the server)"""
        telegram = telegram_state()
        if not telegram["bot"]:
            abort(400, "This panel has no Telegram bot")
        if not telegram["connected"]:
            abort(400, "Connect your Telegram first (My account)")
        return {"sent": send_backup_to_telegram(g.account.telegram_id)}


class BackupFileApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self, name: str):
        """Download one of the server's backups (``?summary=1``: only what it holds)"""
        path = _file(name)
        if request.args.get("summary"):
            return summarize(check_backup(_read_backup(path)))
        return _json_attachment(path.read_text(encoding="utf-8"), f"hiddify-{name}")

    def delete(self, name: str):
        """Delete one of the server's backups"""
        _file(name).unlink()
        return _state()


class BackupRestoreApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def post(self):
        """Prepare a restore (an uploaded backup or a server one) and return the page that runs it"""
        body = read_body()
        if body.get("file"):
            data = check_backup(_read_backup(_file(str(body["file"]))))
        else:
            data = check_backup(body.get("data"))
        summary = summarize(data)
        if body.get("dry_run"):
            return {"summary": summary}
        options = {k: bool(body.get(k)) for k in ("settings", "users", "domains", "replace_owner_admin", "keep_panel_id")}
        # The nodes: brought back unless asked not to (older clients do not send it, and they always restored them).
        # Not a part on its own: a node comes with its share of the parts above (alone it would come back empty).
        options["nodes"] = body.get("nodes") is None or bool(body.get("nodes"))
        if not (options["settings"] or options["users"] or options["domains"]):
            abort(400, "Choose at least one part to restore")
        if _keeps_panel_id(data, options) and summary["panel_id_differs"] and (problem := _keep_panel_id_problem(data)):
            abort(400, problem)
        try:
            token = stash_restore(data, options)
        except Exception as e:
            logger.exception(e)
            abort(500, "Could not prepare the restore")
        return {"summary": summary, "token": token}


class BackupRestoreRunApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def post(self):
        """Restore what the prepared restore holds, then reinstall like the Apply page's reinstall; the page follows the run's log"""
        from hiddifypanel.panel.commercial.restapi.v2.admin import apply_api

        token = str((request.get_json(silent=True) or {}).get("token") or "")
        # Before anything is changed: is a reinstall allowed now?
        apply_api.check_can_start("install")
        taken = take_restore(token, raw=True)
        if not taken:
            abort(410, "This restore has expired. Start it again from the Backup page.")
        payload, raw = taken
        try:
            run_restore(payload)
        except Exception as e:
            db.session.rollback()
            logger.exception(e)
            # Give the token back as it was stashed (the restore changed the payload in place): a repeated request (a
            # proxy or the browser retrying) must see this error again, not "expired".
            _put_restore_raw(token, raw)
            abort(500, f"The restore failed: {e!r}")
        # The settings (and the admin path) may have changed: the state below is read after the restore.
        return apply_api.start_action("install")


def without_nodes(data: dict) -> dict:
    """The backup without its nodes: only the main panel (the first of `childs`, as set_db_from_json takes it), and in
    every section whose rows belong to a panel (`child_unique_id`: domains, settings, proxies, server IPs...) only the
    main panel's rows (not a node's: hiddify.backup_node_ids). Leaving the nodes' rows in would bring the nodes back anyway, half
    made: restoring a row of an unknown node creates a bare node for it (get_child)."""
    nodes = hiddify.backup_node_ids(data)
    out = dict(data)
    if "childs" in data:
        # its own panel and a node's row for its parent stay: only the nodes go
        out["childs"] = [c for c in data.get("childs") or [] if not (isinstance(c, dict) and str(c.get("unique_id")) in nodes)]
    for key, rows in data.items():
        if key == "childs" or not isinstance(rows, list):
            continue
        if any(isinstance(r, dict) and "child_unique_id" in r for r in rows):
            out[key] = [r for r in rows if not (isinstance(r, dict) and r.get("child_unique_id") in nodes)]
    return out


def run_restore(payload: dict) -> None:
    """Restore exactly like the classic Backup page."""
    from hiddifypanel.models import set_hconfig

    options = payload["options"]
    # (the restore rewrites rows in place; a failed one is stashed again from the untouched compressed copy, see post)
    data = payload["data"]
    hiddify.backup_root_first(data)
    if not options.get("nodes", True) and hiddify.backup_nodes(data):
        data = without_nodes(data)
    hiddify.set_db_from_json(
        data,
        set_users=options.get("users", False),
        # The admins come with the users (their owners): restoring only settings or domains added the other panel's
        # admins, its owner as a second Super Admin among them.
        set_admins=options.get("users", False),
        set_domains=options.get("domains", False),
        set_settings=options.get("settings", False),
        override_unique_id=False,
        override_child_unique_id=True,
        replace_owner_admin=options.get("replace_owner_admin", False),
        keep_panel_id=_keeps_panel_id(data, options),
    )
    # After the restore: a restored setting would bring back the backup's (the setup wizard on a restored panel).
    set_hconfig(ConfigEnum.first_setup, False)
    db.session.commit()
