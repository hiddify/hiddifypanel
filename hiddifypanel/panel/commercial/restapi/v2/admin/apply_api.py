"""Apply page API (admin v2, super admins): apply configs, reinstall, update, restart and check status,
with the run's live progress read from its log.

The scripts write ``####percent####title####text####`` lines into ``data/log/<name>.log`` and end with
``----Finished!----``; ``GET apply/log/`` hands the page what is new since its last read, plus the parsed progress.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from apiflask import abort
from flask import request
from flask.views import MethodView
from loguru import logger

from hiddifypanel import g, hutils
from hiddifypanel.auth import login_required
from hiddifypanel.models import ConfigEnum, Role, hconfig
from hiddifypanel.panel.run_commander import Command, commander

from .backup_api import telegram_state

ROLES = {Role.super_admin}
LOG_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
PROGRESS_RE = re.compile(r"####(\d+)####(.*?)####(.*?)####")
FINISHED_MARK = "Finished!"
MAX_CHUNK = 256 * 1024
TAIL_DEFAULT = 64 * 1024

#: action key → (command, log file, systemd unit that runs it, what the run is)
ACTIONS: dict[str, dict[str, Any]] = {  # "lock": the installer lock the run holds
    "apply": {"command": Command.apply, "log": "0-install.log", "unit": "hiddify-apply", "lock": "0-install"},
    "install": {"command": Command.install, "log": "0-install.log", "unit": "hiddify-install", "lock": "0-install"},
    "update": {"command": Command.update, "log": "update.log", "unit": "hiddify-update", "lock": None},
    "restart": {"command": Command.restart_services, "log": "restart.log", "unit": None, "lock": None},
    "status": {"command": Command.status, "log": "status.log", "unit": None, "lock": None},
}


def log_dir() -> Path:
    return Path(os.environ.get("HIDDIFY_CONFIG_PATH", "/opt/hiddify-manager/")) / "data" / "log"


def _lock_held(name: str) -> bool:
    """Is the installer's flock (``scripts/common/utils.sh`` set_lock) held right now?"""
    path = Path(os.environ.get("HIDDIFY_LOCKS") or "/run/hiddify/locks") / f"{name}.lock"
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


def _unit_active(unit: str | None) -> bool:
    if not unit:
        return False
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", f"{unit}.service"], check=False, timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _still_running(log_name: str) -> bool:
    """Whether an action that writes ``log_name`` is still running: its unit is active, or its installer lock is held.
    The update prints "Finished!" before its last steps (it applies the configs and restarts the panel after it), and
    the installer it runs prints its own "Finished!" midway, so the mark alone said "done" while the update went on."""
    for spec in ACTIONS.values():
        if spec["log"] == log_name and (_unit_active(spec["unit"]) or (spec["lock"] and _lock_held(spec["lock"]))):
            return True
    return False


def running_actions() -> list[str]:
    """Actions running now: their systemd unit is active, or (started from the console) the installer lock is held."""
    out = [key for key, spec in ACTIONS.items() if _unit_active(spec["unit"])]
    if not {"apply", "install"} & set(out) and _lock_held("0-install"):
        out.append("install")
    return out


def _log_path(name: str) -> Path:
    if not name or not LOG_NAME_RE.match(name):
        abort(400, "Invalid log file")
    root = log_dir().resolve()
    path = (root / os.path.basename(name)).resolve()
    if path.parent != root or not path.is_file():
        abort(404, "Log file not found")
    return path


def _log_files(with_issues: bool = True) -> list[dict[str, Any]]:
    root = log_dir()
    if not root.is_dir():
        return []
    found = [(p, p.stat()) for p in root.iterdir() if p.is_file() and LOG_NAME_RE.match(p.name)]
    issues = _log_issues(found) if with_issues else {}
    rows = [{"name": p.name, "size": st.st_size, "mtime": st.st_mtime, **({"issues": issues[p.name]} if p.name in issues else {})} for p, st in found]
    return sorted(rows, key=lambda r: -r["mtime"])


# Real errors in a log, so the list shows red only for them: a service's ".err.log" is just its stderr, where most
# programs also write warnings and ordinary messages (it is there, and growing, on a healthy server).
_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_ERROR_RE = re.compile(
    r"\b(?:ERROR|CRITICAL|FATAL)\b|\[ALERT\]|\[Error\]|Traceback \(most recent call last\)|\bpanic:|\bfatal error:"
    r"|\blevel=(?:error|fatal)\b|\"level\":\s*\"(?:error|fatal)\"|^E: |^Error: "
)
# Routine network trouble of one connection (a user going away, a slow peer): logged at ERROR by the proxies on every
# busy server, not a fault of the server
_NOISE_RE = re.compile(
    r"process connection|connection (?:from|to) |connection reset|broken pipe|use of closed network connection|i/o timeout"
    r"|context canceled|context deadline exceeded|\bEOF\b|TLS handshake|handshake (?:error|failed)|no such host|network is unreachable",
    re.IGNORECASE,
)
# syslog's priority (haproxy): severity = priority % 8, error and worse are 0..3
_PRI_RE = re.compile(r"^<(\d{1,3})>")
# A timestamp at the start of a line, with an optional offset before or after it: "2026-12-06 12:00:00" (loguru,
# scripts), "2026/12/06 12:00:00 +0330" (Go), "[2026-12-06 12:00:00 +0000]" (gunicorn), "+0330 2026-12-06 12:00:00"
_STAMP_RE = re.compile(
    r"^\s*\[?(?:(?P<pre>[+-]\d{2}:?\d{2})\s+)?(?P<y>\d{4})[-/](?P<mo>\d{2})[-/](?P<d>\d{2})[ T](?P<h>\d{2}):(?P<mi>\d{2}):(?P<s>\d{2})"
    r"(?:[.,]\d+)?(?:\s*(?P<post>Z|[+-]\d{2}:?\d{2}))?"
)
# A traceback chained under the one before it is the same error
_CHAIN_RE = re.compile(r"^(?:During handling of the above exception|The above exception was the direct cause)")
ISSUE_SCAN_BYTES = 256 * 1024
RECENT_ISSUE_S = 24 * 3600
# Kept in redis (the panel's user may not write the log folder, which belongs to root)
_ISSUES_STATE_KEY = "hiddify:apply:log-issues"
_SNAPSHOT_EVERY_S = 3600
_KEEP_SNAPSHOTS_S = 2 * RECENT_ISSUE_S


def _stamp_time(m: re.Match) -> float | None:
    """The line's time: with its offset when it gives one (else the panel's local time); None for one in the future."""
    import calendar

    parts = tuple(int(m.group(k)) for k in ("y", "mo", "d", "h", "mi", "s"))
    off = m.group("pre") or m.group("post")
    try:
        if off:
            secs = 0 if off == "Z" else (1 if off[0] == "+" else -1) * (int(off[1:3]) * 3600 + int(off[-2:]) * 60)
            when = calendar.timegm(parts + (0, 0, 0)) - secs
        else:
            when = time.mktime(parts + (0, 0, -1))
    except (OverflowError, ValueError):
        return None
    return None if when > time.time() + 300 else when


def _is_error(line: str) -> bool:
    pri = _PRI_RE.match(line)
    if pri:
        return int(pri.group(1)) % 8 <= 3
    return bool(_ERROR_RE.search(line)) and not _NOISE_RE.search(line)


def _scan_issues(path: Path, size: int, recent_from: int) -> dict[str, Any]:
    """The error lines in the last part of a log. Recent: its own time (or, for its traceback, its line's) is within the
    last 24 hours; a line with no time is recent when it lies in the bytes written in the last 24 hours (`recent_from`,
    from the file's sizes seen over time), so an old error in a busy untimed log never looks new."""
    start = max(0, size - ISSUE_SCAN_BYTES)
    with path.open("rb") as fh:
        fh.seek(start)
        raw = fh.read(size - start)
    now = time.time()
    errors = recent = 0
    pos = start
    block = False  # inside an error's traceback (it and its chained ones count once)
    block_time: float | None = None
    for raw_line in raw.split(b"\n"):
        line_at, pos = pos, pos + len(raw_line) + 1
        line = _ANSI_RE.sub("", raw_line.decode("utf-8", errors="replace")).rstrip("\r")
        if not line.strip():
            continue
        m = _STAMP_RE.match(line)
        own = _stamp_time(m) if m else None
        continuation = line[:1] in (" ", "\t")
        if block and (continuation or _CHAIN_RE.match(line) or line.startswith("Traceback")):
            continue
        if not _is_error(line):
            # "During handling of the above exception..." chains the next traceback to this error; any other line ends it
            block = bool(_CHAIN_RE.match(line))
            continue
        block = True
        when = own if own is not None else (block_time if block_time is not None and continuation else None)
        block_time = when
        errors += 1
        if (when is not None and now - when < RECENT_ISSUE_S) or (when is None and line_at >= recent_from):
            recent += 1
    return {"errors": errors, "recent": recent}


def _issues_state() -> dict[str, Any]:
    from hiddifypanel.cache import redis_client

    try:
        raw = redis_client.get(_ISSUES_STATE_KEY)
        return json.loads(raw) if raw else {}
    except Exception as e:  # no redis, or a broken value: start again (only the "recent" of untimed lines needs it)
        logger.debug(f"log issues state not read: {e}")
        return {}


def _save_issues_state(state: dict[str, Any]) -> None:
    from hiddifypanel.cache import redis_client

    try:
        redis_client.set(_ISSUES_STATE_KEY, json.dumps(state), ex=3 * RECENT_ISSUE_S)
    except Exception as e:
        logger.debug(f"log issues state not saved: {e}")


def _log_issues(paths: list[tuple[Path, os.stat_result]]) -> dict[str, dict[str, Any]]:
    """Each log's real errors (see _scan_issues), remembered per file: a file whose size and time did not change is not
    read again, and its sizes over time (hourly) tell which bytes are from the last 24 hours."""
    state = _issues_state()
    now = time.time()
    out: dict[str, dict[str, Any]] = {}
    changed = False
    for path, st in paths:
        entry = state.get(path.name) or {}
        snaps = entry.get("snaps") or []
        # truncated, rotated or replaced: everything in it was written since
        if entry.get("ino") != st.st_ino or (snaps and st.st_size < snaps[-1][1]):
            snaps = [[now, 0]] if entry else [[now, st.st_size]]
        if not snaps or now - snaps[-1][0] >= _SNAPSHOT_EVERY_S:
            snaps.append([now, st.st_size])
        snaps = [s for s in snaps if now - s[0] < _KEEP_SNAPSHOTS_S] or [[now, st.st_size]]
        # the size 24 hours ago (or when first seen, if later): the bytes after it are recent
        older = [s for s in snaps if now - s[0] >= RECENT_ISSUE_S]
        recent_from = older[-1][1] if older else snaps[0][1]
        cache = entry.get("cache") or {}
        if cache.get("size") == st.st_size and cache.get("mtime") == st.st_mtime and cache.get("from") == recent_from and now - cache.get("at", 0) < 600:
            issues = cache["issues"]
        else:
            try:
                issues = _scan_issues(path, st.st_size, recent_from)
            except OSError:
                issues = {"errors": 0, "recent": 0}
            cache = {"size": st.st_size, "mtime": st.st_mtime, "from": recent_from, "at": now, "issues": issues}
        new_entry = {"ino": st.st_ino, "snaps": snaps, "cache": cache}
        if new_entry != entry:
            state[path.name] = new_entry
            changed = True
        out[path.name] = issues
    names = {p.name for p, _ in paths}
    for gone in [n for n in state if n not in names]:
        del state[gone]
        changed = True
    if changed:
        _save_issues_state(state)
    return out


def _last_runs() -> dict[str, dict[str, Any]]:
    """When each action last ran and whether it finished (from the end of its log)."""
    out = {}
    for key, spec in ACTIONS.items():
        path = log_dir() / spec["log"]
        if not path.is_file():
            continue
        st = path.stat()
        tail = _read_tail(path, 4096)
        out[key] = {"mtime": st.st_mtime, "finished": FINISHED_MARK in tail}
    return out


def _read_tail(path: Path, size: int) -> str:
    with path.open("rb") as fh:
        fh.seek(0, os.SEEK_END)
        end = fh.tell()
        fh.seek(max(0, end - size))
        return fh.read().decode("utf-8", errors="replace")


def _strip_progress(text: str) -> str:
    """The log without the machine-readable progress lines."""
    return "\n".join(line for line in text.split("\n") if not PROGRESS_RE.fullmatch(line.strip()))


def _api_bases() -> list[str]:
    """Where the page can poll the log: the current admin path, and the new one if it just changed.

    While apply/install runs after a proxy_path change, the new path only routes once HAProxy is regenerated
    and the old one stops once the panel restarts, so the page tries both (as the classic result page does).
    """
    current = f"/{g.proxy_path}/api/v2/admin/"
    new = f"/{hconfig(ConfigEnum.proxy_path_admin)}/api/v2/admin/"
    return list(dict.fromkeys([new, current]))


def _domains() -> list[str]:
    """Every domain of the panel: after a domain change, only some of them answer (and which ones changes mid-run)."""
    from hiddifypanel.models import Domain

    out = []
    for d in Domain.get_domains(always_add_all_domains=True, always_add_ip=False):
        name = str(d.domain or "").replace("*", hutils.random.get_random_string(3, 6))
        if name and name not in out:
            out.append(name)
    return out


def log_sources() -> dict[str, Any]:
    """What the page needs to keep reading the log through path and domain changes."""
    return {"api_bases": _api_bases(), "domains": _domains(), "api_key": g.account.uuid, "admin_links": _admin_links()}


def _admin_links() -> list[dict[str, Any]]:
    """Admin panel URLs after a run: ``secure`` when the domain has a real (non-self-signed) certificate.

    HTTPS only for secure domains (browsers accept them). Domains still on a self-signed stand-in, and the
    bare server IP, use HTTP and ``secure: false`` so Close does not send the admin into a cert warning.
    """
    from hiddifypanel.models import Domain
    from hiddifypanel.panel import hiddify

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for d in Domain.get_domains(always_add_all_domains=True, always_add_ip=True):
        name = str(d.domain or "").replace("*", hutils.random.get_random_string(3, 6))
        if not name or name in seen:
            continue
        seen.add(name)
        secure = d.tls_status == "valid"
        try:
            url = hiddify.get_account_panel_link(g.account, name, is_https=secure)
        except Exception:
            continue
        out.append({"url": url, "host": name, "secure": secure})
    return out[:8]


def _state() -> dict[str, Any]:
    return {
        "running": running_actions(),
        "last": _last_runs(),
        "files": _log_files(),
        "node": bool(hutils.node.is_child()),
        # {"bot", "connected"}: whether a log can be sent to my Telegram
        "telegram": telegram_state(),
        "now": time.time(),
        **log_sources(),
    }


def _cors(payload: dict, preflight: bool = False):
    """JSON with the CORS headers the classic log API sends (the API key header carries the login)."""
    from flask import jsonify

    resp = jsonify(payload)
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["Access-Control-Allow-Origin"] = "*"
    if preflight:
        resp.headers["Allow"] = "GET, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Hiddify-API-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, OPTIONS"
    return resp


class ApplyApi(MethodView):
    decorators = [login_required(ROLES)]

    def get(self):
        """Apply page: what is running, when each action last ran, and the log files"""
        return _state()


def check_can_start(action: str) -> None:
    """Aborts (409 / 400) when ``action`` can not be started now."""
    if action not in ACTIONS:
        abort(404, "Unknown action")
    if action in ("apply", "install", "update") and running_actions():
        abort(409, "Another action is still running")
    if action in ("apply", "install") and int(hconfig(ConfigEnum.db_version)) < 9:
        abort(400, "Please update your panel before this action.")


def start_action(action: str) -> dict[str, Any]:
    """Start an action (the Apply page, and the restore that reinstalls afterwards); the page then follows its log."""
    check_can_start(action)
    spec = ACTIONS[action]
    if action in ("apply", "install") and hutils.node.is_child():
        hutils.node.run_node_op_in_bg(hutils.node.child.sync_with_parent)
    started = time.time()
    try:
        commander(spec["command"])
    except Exception as e:
        logger.exception(e)
        abort(500, "Could not start the action")
    from hiddifypanel.live import changes

    changes.publish(["apply"])
    return {"action": action, "log": spec["log"], "started": started, **_state()}


class ApplyActionApi(MethodView):
    decorators = [login_required(ROLES)]

    def post(self, action: str):
        """Start an action (apply configs, reinstall, update, restart, status)"""
        return start_action(action)


class ApplyLogApi(MethodView):
    # No class-level login: OPTIONS is the CORS preflight and browsers do not send Hiddify-API-Key on it
    # (same pattern as AdminLogApi). GET still requires a super admin.

    @login_required(ROLES)
    def get(self):
        """New log text since ``offset`` (``tail=1``: the end of the file), with the parsed progress"""
        path = _log_path(request.args.get("file", ""))
        offset = request.args.get("offset", default=0, type=int)
        since = request.args.get("since", default=0.0, type=float)
        st = path.stat()
        size = st.st_size
        # A log older than this run is the previous run's (it still ends in "Finished!").
        if since and st.st_mtime < since - 1:
            return _cors({"text": "", "offset": 0, "size": size, "mtime": st.st_mtime, "started": False, "progress": None, "finished": False, "reset": True})

        reset = False
        if request.args.get("tail"):
            offset = max(0, size - TAIL_DEFAULT)
        elif offset > size or offset < 0:  # truncated: a new run began
            offset = 0
            reset = True
        with path.open("rb") as fh:
            fh.seek(offset)
            raw = fh.read(MAX_CHUNK)
        end = offset + len(raw)
        text = raw.decode("utf-8", errors="replace")
        tail = _read_tail(path, 64 * 1024)
        matches = PROGRESS_RE.findall(tail)
        progress = None
        if matches:
            percent, title, sub = matches[-1]
            progress = {"percent": int(percent), "title": title.strip(), "text": sub.strip()}
        # done only once the run is over too, not as soon as a "Finished!" shows (see _still_running)
        finished = FINISHED_MARK in tail[-4096:] and not _still_running(path.name)
        return _cors(
            {
                "text": _strip_progress(text),
                "offset": end,
                "size": size,
                "mtime": st.st_mtime,
                "started": True,
                "progress": progress,
                "finished": finished,
                "reset": reset,
            }
        )

    def options(self):
        """CORS preflight: the page may read the log through another of the panel's domains.

        Always answer with CORS headers (no login, no proxy-path check): during apply/install the admin path
        and domains change mid-run, and a 401/403 here without ACAO makes the browser report a CORS failure
        instead of letting LogReader try the next URL.
        """
        return _cors({}, preflight=True)


def _clear(path: Path) -> bool:
    """Empty a log in place (the writers keep their file). Root-owned logs (the services' and the installer's) are
    emptied through the commander (sudo). False when it could not be emptied."""
    try:
        with path.open("r+b") as fh:
            fh.truncate(0)
        return True
    except PermissionError:
        pass
    except OSError as e:
        logger.warning(f"Could not clear {path.name}: {e}")
        return False
    try:
        commander(Command.clear_log, run_in_background=False, name=path.name)
        return True
    except Exception as e:
        logger.warning(f"Could not clear {path.name} through the commander: {e}")
        return False


def _logs_in_use() -> set[str]:
    return {ACTIONS[key]["log"] for key in running_actions()}


class ApplyLogClearApi(MethodView):
    decorators = [login_required(ROLES)]

    def delete(self, name: str):
        """Empty one log file"""
        path = _log_path(name)
        if path.name in _logs_in_use():
            abort(409, "This log is being written by a running action")
        if not _clear(path):
            abort(500, "Could not clear the log")
        return {"cleared": 1, "files": _log_files()}


class ApplyLogsClearApi(MethodView):
    decorators = [login_required(ROLES)]

    def post(self):
        """Empty every log file (the log of a running action is left alone)"""
        busy = _logs_in_use()
        cleared, failed, skipped = 0, [], []
        for f in _log_files(with_issues=False):
            if f["name"] in busy:
                skipped.append(f["name"])
            elif f["size"] == 0 or _clear(_log_path(f["name"])):
                cleared += f["size"] > 0
            else:
                failed.append(f["name"])
        return {"cleared": cleared, "failed": failed, "skipped": skipped, "files": _log_files()}


def _log_text(path: Path) -> str:
    """A log as the download gives it: no terminal colors, no progress-bar redraws."""
    return _strip_progress(re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", path.read_text(encoding="utf-8", errors="replace")))


class ApplyLogTelegramApi(MethodView):
    decorators = [login_required(ROLES)]

    def post(self, name: str):
        """Send a whole log file to my Telegram, through the panel's bot"""
        import io

        from telebot.apihelper import ApiTelegramException

        from hiddifypanel.panel.commercial.telegrambot import bot

        path = _log_path(name)
        telegram = telegram_state()
        if not telegram["bot"]:
            abort(400, "This panel has no Telegram bot")
        if not telegram["connected"]:
            abort(400, "Connect your Telegram first (My account)")
        data = _log_text(path).encode()
        if len(data) > 50 * 1024 * 1024:
            abort(400, "The log is larger than 50 MB, the most a Telegram bot can send: download it instead")
        document = io.BytesIO(data)
        document.name = path.name
        try:
            bot.send_document(g.account.telegram_id, document, visible_file_name=path.name, caption=path.name)
        except ApiTelegramException as e:
            logger.warning(f"apply: sending {path.name} to Telegram failed: {e}")
            abort(400, f"Telegram did not take the log: {e.description}")
        return {"sent": path.name}


class ApplyLogDownloadApi(MethodView):
    decorators = [login_required(ROLES)]

    def get(self, name: str):
        """Download a whole log file"""
        from flask import Response

        path = _log_path(name)
        resp = Response(_log_text(path), mimetype="text/plain")
        resp.headers["Content-Disposition"] = f'attachment; filename="{path.name}"'
        resp.headers["Cache-Control"] = "no-store"
        return resp
