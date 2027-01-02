import ipaddress
import json
import os
import re
import subprocess
import threading
from datetime import date, datetime, timedelta

from loguru import logger

from hiddifypanel import g, hutils
from hiddifypanel.cache import cache
from hiddifypanel.database import db
from hiddifypanel.hutils.utils import *
from hiddifypanel.models import *
from hiddifypanel.panel.run_commander import Command, commander



# def add_temporary_access():
#     random_port = random.randint(30000, 50000)
#     # exec_command(
#     #     f'sudo /opt/hiddify-manager/services/panel/temporary_access.sh {random_port} &')

#     # run temporary_access.sh
#     commander(Command.temporary_access, port=random_port)
#     temp_admin_link = f"http://{hutils.network.get_ip_str(4)}:{random_port}{get_admin_path()}"
#     g.temp_admin_link = temp_admin_link


def add_short_link(link: str, period_min: int = 10) -> tuple[str, int]:
    """A temporary short link (https://<host>/<slug>) to ``link``, served by HAProxy: (slug, seconds left)."""
    from hiddifypanel.hutils import short_link

    return short_link.add(link, period_min)


def exec_command(cmd, cwd=None):
    try:
        subprocess.Popen(cmd.split(" "))  # run in background
    except Exception as e:
        print(e)


# Importing socket library

# Function to display hostname and
# IP address


def get_html_user_link(model: BaseAccount, domain: Domain):
    is_cdn = domain.mode == DomainType.cdn if isinstance(domain, Domain) else False
    res = ""
    d = domain.domain
    if "*" in d:
        d = d.replace("*", hutils.random.get_random_string(5, 15))

    # for showing child/node link (we send child_id to get_account_panel_link to get domain proxy path correctly)
    d_child_id = domain.child_id
    link = f"{get_account_panel_link(model, d, child_id=d_child_id)}#{hutils.encode.unicode_slug(model.name)}"

    text = domain.alias or domain.domain
    color_cls = "info"

    if isinstance(domain, Domain) and not domain.is_sub_link_only() and domain.mode == DomainType.cdn:
        auto_cdn = bool(domain.resolve_ip) or (domain.cdn_ip and "MTN" in domain.cdn_ip)
        color_cls = "success" if auto_cdn else "warning"
        text = f'<span class="badge badge-secondary" >{"Auto" if auto_cdn else "CDN"}</span> ' + text

    res += f"<a target='_blank' data-copy='{link}' href='{link}' class='btn btn-xs btn-{color_cls} ltr share-link' ><i class='fa-solid fa-arrow-up-right-from-square d-none'></i> {text}</a>"

    return res


def get_child(unique_id):
    child_id = Child.current().id
    if unique_id is None or unique_id in ["self", "default", str(hconfig(ConfigEnum.unique_id))]:
        child_id = 0
    else:
        child = Child.query.filter(Child.unique_id == str(unique_id)).first()
        # TODO: this doesn't work because name and mode fields are nullable
        if not child:
            child = Child(unique_id=str(unique_id))
            db.session.add(child)
            db.session.commit()
            child = Child.query.filter(Child.unique_id == str(unique_id)).first()
        child_id = child.id
    return child_id


def child_id_from_row(row: dict, force_child_unique_id: str | None = None) -> int:
    """Resolve child_id for bulk restore.

    Prefer an explicit ``force_child_unique_id`` (parent→node sync). Otherwise use the
    row's ``child_unique_id`` so multi-node backups do not collapse onto child 0.
    """
    if force_child_unique_id is not None:
        return get_child(unique_id=force_child_unique_id)
    uid = (row or {}).get("child_unique_id")
    if uid in (None, ""):
        return get_child(unique_id=None)
    return get_child(unique_id=uid)


def _restorable_server_ips(rows: list[dict]) -> list[dict]:
    """The backup's server IPs without this server's auto-detected ones. Those are the addresses of the machine the
    backup was made on: restored on another server, they were offered as this server's IPs (e.g. for a new domain's
    DNS record) next to its real ones. This server finds its own again (sync_server_ips). IPs added by hand, the
    other nodes' IPs and the ones deleted on the Domains page (turned off) are kept."""
    current = Child.current().id
    return [row for row in rows if not (isinstance(row, dict) and row.get("is_auto") and row.get("enabled", True) and child_id_from_row(row) == current)]


def _custom_proxies_for_backup(CustomProxy) -> list[dict]:
    """Your own proxies in full; built-ins only with what you changed (nothing for an untouched one)."""
    defaults: dict[tuple[int, str], bool] = {}
    try:
        from hiddifypanel.proxy_v3.template_catalog.custom_proxy_presets import iter_custom_proxy_presets

        for child_id in {row.child_id for row in db.session.query(CustomProxy.child_id).distinct()}:
            defaults.update({(child_id, preset.slug): bool(preset.enable) for preset in iter_custom_proxy_presets(child_id)})
    except Exception:
        # Without the catalog the enable state of a built-in is always kept
        defaults = {}
    # each panel's unique id once (a built-in's entry says its panel)
    child_uids = {child.id: child.unique_id for child in db.session.query(Child).all()}
    entries = []
    for proxy in db.session.query(CustomProxy).order_by(CustomProxy.id).all():
        entry = proxy.to_backup_dict(defaults.get((proxy.child_id, proxy.slug)), child_uids)
        if entry is not None:
            entries.append(entry)
    return entries


#: Account columns the node sync (AdminModel / UserModel) leaves out on purpose, so ``to_dict`` has none of them. A backup
#: carries them next to the synced fields (older restores ignore the extra keys); without them a restore lost every sign-in
#: password and alias, the admins' customization, free package and spent traffic, and the users' extra configs.
#: ``password`` holds the hash, which assigning keeps as it is; ``password_strong`` comes after it.
_ADMIN_LOCAL_FIELDS = (
    "username",
    "password",
    "password_strong",
    "alias",
    "enable",
    "additional_configs",
    "override_settings",
    "free_package",
    "spent_traffic",
    "users_layout",
)
_USER_LOCAL_FIELDS = ("username", "password", "max_ips", "extra_params")
_UNIQUE_LOCAL_FIELDS = ("username", "alias")


def _account_for_backup(account, fields: tuple[str, ...]) -> dict:
    return {**account.to_dict(), **{f: getattr(account, f) for f in fields}}


def _restore_local_fields(model, rows: list, fields: tuple[str, ...], keep_preferred_outbound: bool = False) -> None:
    """Put back the columns of ``fields`` (see _ADMIN_LOCAL_FIELDS) on the accounts just restored. A sign-in name another
    account of this panel already uses is left out. ``keep_preferred_outbound``: the user's extra params come from the
    backup, but its preferred outbound stays the one upsert set (the backup's slug as this panel's id; the backup's
    extra params hold the other panel's id)."""
    rows = [r for r in rows or [] if isinstance(r, dict) and any(f in r for f in fields)]
    uuids = [str(r.get("uuid") or "").strip().lower() for r in rows]
    accounts: dict = {}
    for i in range(0, len(uuids), 500):  # one query per 500 accounts, not one each
        chunk = [u for u in uuids[i : i + 500] if u]
        accounts.update({a.uuid: a for a in model.query_with_deleted().filter(model.uuid.in_(chunk)).all()})
    for uuid, row in zip(uuids, rows):
        account = accounts.get(uuid)
        if account is None:
            continue
        preferred = _preferred_outbound_id(account) if keep_preferred_outbound else None
        for f in fields:
            if f not in row:
                continue
            value = row[f]
            if f in _UNIQUE_LOCAL_FIELDS and value and model.query.filter(getattr(model, f) == value, model.id != account.id).first():
                logger.warning(f"restore: {model.__name__} {f} already used by another account, left out")
                continue
            setattr(account, f, value)
        if keep_preferred_outbound and "extra_params" in row:
            from hiddifypanel.models.user import _set_preferred_outbound

            _set_preferred_outbound(account, None)  # the backup's id is not this panel's
            if preferred:
                _set_preferred_outbound(account, preferred)


def _preferred_outbound_id(user) -> int | None:
    from hiddifypanel.models.user import _preferred_outbound

    return _preferred_outbound(user)


def _same_server(server_ip_rows: list) -> bool:
    """Whether the backup was made on this server: one of the IPs its panel found itself on is this server's (or the
    backup does not say, an old one)."""
    old = _old_server_ips(server_ip_rows)
    return not old or bool(old & set(hutils.network.get_ips()))


def _order_restored_outbounds(rows: list) -> None:
    """The backup's routing order (its last enabled outbound is the default). An outbound only this panel has stays,
    before the backup's ones: it never becomes the default by sharing a position with one of them."""
    from hiddifypanel.proxy_v3 import outbounds as ob

    order = [str(r.get("slug")) for r in sorted((r for r in rows if isinstance(r, dict)), key=lambda r: r.get("position") or 0)]
    current = ob.ordered_rows(0)
    by_slug = {r.slug: r for r in current}
    ordered = [r for r in current if r.slug not in order] + [by_slug[s] for s in order if s in by_slug]
    ob.renumber(ordered)
    try:
        ob.finalize(0, ordered, sync_setting=False)  # the WARP setting is the backup's, restored with the settings
    except ob.OutboundOrderError as e:
        logger.warning(f"restore: the backup's routing order is not usable here ({e}); kept as it is")


def _is_config_tester_disabled(row) -> bool:
    key = row.get("key") if isinstance(row, dict) else None
    return str(getattr(key, "name", key)) == "config_tester_disabled"


def _config_tester_disabled_for_backup(hconfigs: list[dict]) -> None:
    """``config_tester_disabled`` holds this panel's proxy ids, which differ on another server: the backup names the
    proxies by slug instead (an older panel ignores such entries)."""
    from hiddifypanel.models.custom_proxy import CustomProxy

    slugs = {p.id: p.slug for p in db.session.query(CustomProxy.id, CustomProxy.slug).all()}
    for row in hconfigs:
        if not _is_config_tester_disabled(row):
            continue
        try:
            record = json.loads(row.get("value") or "[]")
            row["value"] = json.dumps([[slugs[i], at] for i, at in record if i in slugs], separators=(",", ":"))
        except (TypeError, ValueError):
            row["value"] = "[]"


def _restore_config_tester_disabled(rows: list[dict]) -> None:
    """The proxies ``config_tester_disabled`` names by slug, as ids of this panel. Old backups held the other panel's ids,
    which would point at other proxies here: they are not restored."""
    from hiddifypanel.models.custom_proxy import CustomProxy

    for row in rows:
        try:
            record = json.loads(row.get("value") or "[]")
        except (TypeError, ValueError):
            continue
        if not isinstance(record, list) or not all(isinstance(item, list) and len(item) == 2 and isinstance(item[0], str) for item in record):
            continue
        child_id = child_id_from_row(row)
        ids = {p.slug: p.id for p in CustomProxy.query.filter(CustomProxy.child_id == child_id).all()}
        value = [[ids[slug], int(at)] for slug, at in record if slug in ids]
        set_hconfig(ConfigEnum.config_tester_disabled, json.dumps(value, separators=(",", ":")), child_id, commit=False)


def dump_db_to_dict():
    from hiddifypanel.models.custom_proxy import CustomProxy, ProxyTemplate
    from hiddifypanel.models.server_ip import ServerIp
    from hiddifypanel.models.tag import export_links, export_tags
    from hiddifypanel.models.tls_store import TlsStore

    hconfigs = [*[u.to_dict() for u in db.session.query(BoolConfig).all()], *[u.to_dict() for u in db.session.query(StrConfig).all()]]
    _config_tester_disabled_for_backup(hconfigs)
    return {
        # by id: the main panel (id 0) first, as a restore takes the first as the backup's own panel
        "childs": [u.to_dict() for u in db.session.query(Child).order_by(Child.id).all()],
        "users": [_account_for_backup(u, _USER_LOCAL_FIELDS) for u in db.session.query(User).all()],
        "domains": [u.to_dict() for u in db.session.query(Domain).all()],
        "proxies": [u.to_dict() for u in db.session.query(Proxy).all()],
        "proxy_templates": [t.to_dict() for t in db.session.query(ProxyTemplate).all()],
        "custom_proxies": _custom_proxies_for_backup(CustomProxy),
        "tags": export_tags(),
        "tag_links": export_links(),
        "outbounds": [o.to_dict() for o in db.session.query(Outbound).order_by(Outbound.position, Outbound.id).all()],
        "server_ips": [ip.to_dict() for ip in db.session.query(ServerIp).all()],
        "tls_store": [t.to_dict(include_private_key=True) for t in db.session.query(TlsStore).all()],
        # "parent_domains": [] if not hconfig(ConfigEnum.license) else [u.to_dict() for u in ParentDomain.query.all()],
        "admin_users": [_account_for_backup(d, _ADMIN_LOCAL_FIELDS) for d in db.session.query(AdminUser).all()],
        "hconfigs": hconfigs,
    }


def get_ids_without_parent(input_dict):
    """The keys of the admins whose parent is missing: none, themselves, or not in ``input_dict``."""
    uuids = {v["uuid"] for v in input_dict.values()}
    return [
        key
        for key, item in input_dict.items()
        if item.get("parent_admin_uuid") is None or item.get("parent_admin_uuid") == item.get("uuid") or item["parent_admin_uuid"] not in uuids
    ]


def backup_owner_uuid(admin_rows: list) -> str:
    """The owner of the backup's panel: its super admin without an admin above it ("" when the backup has no admins, or
    the owner's UUID is not one: a damaged file must not give this panel's owner an account it can not open)."""
    rows = {str(r["uuid"]): r for r in admin_rows or [] if isinstance(r, dict) and r.get("uuid")}
    top = get_ids_without_parent(rows)
    owner = next((u for u in top if str(getattr(rows[u].get("mode"), "value", rows[u].get("mode"))) == "super_admin"), top[0] if top else "").strip().lower()
    return owner if hutils.auth.is_uuid_valid(owner) else ""


def _parents_first(admins: list[dict]) -> list[dict]:
    """The admins with every parent before its sub-admins. A restore looks the parent up by uuid as it writes each admin:
    one listed after its sub-admin (moved under a newer admin) was not there yet, and the sub-admin went under the owner."""
    by_uuid = {a.get("uuid"): a for a in admins}
    ordered: list[dict] = []
    seen: set[int] = set()

    def add(admin: dict, path: set[int]) -> None:
        if id(admin) in seen or id(admin) in path:  # a loop: the restore hangs it under the owner
            return
        parent = by_uuid.get(admin.get("parent_admin_uuid"))
        if parent is not None and parent is not admin:
            add(parent, path | {id(admin)})
        if id(admin) not in seen:
            seen.add(id(admin))
            ordered.append(admin)

    for admin in admins:
        add(admin, set())
    return ordered


def _ip_in_domain_name(name: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    """The IP a domain name is made of: ``192.0.2.4``, ``192.0.2.4.sslip.io`` or ``2001-db8--1.sslip.io``; else None."""
    host = (name or "").strip().lower().rstrip(".")
    for suffix in (".sslip.io", ".nip.io"):
        if host.endswith(suffix):
            host = host[: -len(suffix)]
            break
    for candidate in (host, host.replace("-", ":")):
        try:
            return ipaddress.ip_address(candidate.strip("[]"))
        except ValueError:
            continue
    return None


def _old_server_ips(server_ip_rows: list) -> set:
    """The IPs the backup's own panel found itself on (its automatic server IPs): the old server's."""
    current = Child.current().id
    old_ips = set()
    for row in server_ip_rows or []:
        if isinstance(row, dict) and row.get("is_auto") and child_id_from_row(row) == current:
            try:
                old_ips.add(ipaddress.ip_address(str(row.get("address") or "")))
            except ValueError:
                pass
    return old_ips


def _restorable_domains(rows: list, old_ips: set, own: set) -> list:
    """The backup's domains without the names the other server got at its install: its IP and <IP>.sslip.io, direct
    domains of the main panel. Restored here they gave every user configs to the old server and certificates that can
    never be issued; this server has its own. Kept when this server's IPs are unknown, or one is that IP (same server)."""
    if not own:
        return rows
    current = Child.current().id
    kept = []
    for row in rows:
        if isinstance(row, dict) and str(getattr(row.get("mode"), "value", row.get("mode"))) == "direct" and child_id_from_row(row) == current:
            ip = _ip_in_domain_name(str(row.get("domain") or ""))
            if ip is not None and ip not in own and (not old_ips or ip in old_ips):
                logger.info(f"restore: skipped the other server's own domain {row.get('domain')}")
                continue
        kept.append(row)
    return kept


_IP_TOKEN = re.compile(r"[0-9a-fA-F:.]+")


def _move_cdn_ips(rows: list, old_ips: set, own_ip: str | None) -> None:
    """A FakeTLS domain's ``cdn_ip`` is the server's IP by default (domain_rules): the old server's, in a backup from
    there. Users' configs kept connecting to it. The old server's IPs in it become this server's."""
    if not old_ips or not own_ip:
        return
    current = Child.current().id
    old = {str(ip) for ip in old_ips}

    def swap(match: re.Match) -> str:
        return own_ip if match.group(0) in old else match.group(0)

    for row in rows:
        if isinstance(row, dict) and row.get("cdn_ip") and child_id_from_row(row) == current:
            moved = _IP_TOKEN.sub(swap, str(row["cdn_ip"]))
            if moved != row["cdn_ip"]:
                logger.info(f"restore: {row.get('domain')}: the old server's IP in its CDN IP is this server's now")
                row["cdn_ip"] = moved


def _take_backup_panel_id(backup_id: str) -> None:
    """This panel (child 0 and its unique_id setting) takes the id of the backup's panel. Not when another row has it
    already (a node of this panel), or the backup has no real id (``self`` / ``default`` of old backups)."""
    current = Child.current()
    if not backup_id or backup_id in ("self", "default") or backup_id == current.unique_id:
        return
    known = Child.query.filter(Child.unique_id == backup_id, Child.id != current.id).first()
    if known is not None and known.mode == ChildMode.parent and not hutils.node.is_child():
        # This panel was once a node of the backup's panel and no longer is: only its row was left here.
        hutils.node.parent.delete_child_rows(known)
        db.session.flush()
        known = None
    if known is not None:
        logger.warning("restore: the backup's panel id is a node's here: this panel keeps its own")
        return
    current.unique_id = backup_id
    set_hconfig(ConfigEnum.unique_id, backup_id, current.id, commit=False)
    db.session.flush()


def _remove_install_default_user(rows: list) -> None:
    """A new install has a user "default" (3000 GB for 10 years). Restoring the users of another panel left it working
    next to them: it goes, unless the backup has it or it was used."""
    keep = {str(r.get("uuid") or "").lower() for r in rows if isinstance(r, dict)}
    for user in User.query.filter(User.name == "default").all():
        if user.uuid not in keep and not user.current_usage and (user.last_online or datetime.min) <= datetime.min:
            user.soft_delete(commit=False)


def _backup_db_version(json_data: dict) -> int:
    """The db_version of the backup's main panel (0 when it has none: a very old backup)."""
    versions = []
    for row in json_data.get("hconfigs") or []:
        if isinstance(row, dict) and row.get("key") == "db_version":
            try:
                versions.append(int(row.get("value")))
            except (TypeError, ValueError):
                pass
    return min(versions) if versions else 0


def _backup_last_usage_check(json_data: dict) -> date | None:
    """The day the backup's main panel last looked for ended traffic periods (None: the backup does not say)."""
    own = {get_backup_child_unique_id(json_data), Child.current().unique_id, "self", "default", "", None}
    for row in json_data.get("hconfigs") or []:
        if isinstance(row, dict) and str(getattr(row.get("key"), "name", row.get("key"))) == ConfigEnum.last_priodic_usage_check.name and row.get("child_unique_id") in own:
            try:
                at = int(row.get("value") or 0)
            except (TypeError, ValueError):
                return None
            return datetime.fromtimestamp(at).date() if at > 0 else None
    return None


def set_db_from_json(
    json_data,
    override_child_unique_id=True,
    set_users=True,
    set_domains=True,
    set_proxies=True,
    set_settings=True,
    remove_domains=False,
    remove_users=False,
    override_unique_id=True,
    set_admins=True,
    override_root_admin=False,
    replace_owner_admin=False,
    fix_admin_hierarchy=True,
    set_child=True,
    keep_panel_id=False,
):
    """Restore a backup (``dump_db_to_dict``) in one transaction: nothing is committed before the end, so a failure
    (the caller rolls back) leaves the panel as it was. ``json_data`` is changed in place.

    ``keep_panel_id``: this panel takes the backup's panel id (its nodes know their parent by it), for a panel moved to
    another server with its nodes. Without it this panel keeps its own, and the backup's nodes must be added again.

    Each part comes back only with its own option (RESTORE_PARTS), and changes nothing of the others."""
    backup_version = _backup_db_version(json_data)
    deferred_builtins: list[dict] = []

    if keep_panel_id:
        _take_backup_panel_id(get_backup_child_unique_id(json_data))

    # override root child unique id
    if override_child_unique_id:
        backup_child_unique_id = get_backup_child_unique_id(json_data)
        replace_backup_child_unique_id(json_data, backup_child_unique_id, Child.current().unique_id)

    # restore childs
    if set_child and json_data.get("childs"):
        # This panel's own row (name, ...) is a setting; a node's row comes with its settings or domains (alone, e.g.
        # with only the users, it would be an empty node that made this panel a parent).
        root, *nodes = json_data["childs"]
        json_data["childs"] = ([root] if set_settings else []) + (nodes if (set_settings or set_domains) else [])
    if set_child and json_data.get("childs"):
        here = {uid for (uid,) in db.session.query(Child.unique_id).all()}
        Child.bulk_register(json_data["childs"], commit=False)
        db.session.flush()
        # The backup's nodes have not called this panel: their times are the old panel's, and a node gone with the old
        # servers showed as online (and its alerts were late). They are "waiting" until they call.
        restored = {str(c.get("unique_id")) for c in json_data["childs"] if isinstance(c, dict)} - here
        for child in Child.query.filter(Child.id != 0, Child.unique_id.in_(restored)).all():
            child.last_node_to_parent_time = datetime.min  # "never" (nodes_api._status)
            child.last_parent_to_node_time = datetime.min

    if set_domains and "domains" in json_data:
        own = set(hutils.network.get_ips())
        old_ips = _old_server_ips(json_data.get("server_ips") or [])
        if not remove_domains:
            json_data["domains"] = _restorable_domains(json_data["domains"], old_ips, own)
        if not (old_ips & own):
            _move_cdn_ips(json_data["domains"], old_ips, hutils.network.get_ip_str(4) or hutils.network.get_ip_str(6))

    admin_rows = json_data.get("admin_users") or []
    uuids_without_parent = get_ids_without_parent({u["uuid"]: u for u in admin_rows})
    if replace_owner_admin and (new_owner_uuid := backup_owner_uuid(admin_rows)):
        old_owner = AdminUser.query.filter(AdminUser.id == 1).first()
        old_uuid_admin = AdminUser.query_with_deleted().filter(AdminUser.uuid == new_owner_uuid).first()  # a deleted admin keeps its uuid
        if old_owner and old_uuid_admin and old_uuid_admin.id != old_owner.id:
            old_owner.absorb(old_uuid_admin)  # an agent since an earlier restore (or deleted): the same person
        elif old_owner:
            old_owner.uuid = new_owner_uuid
            db.session.flush()

    all_admins = {u.uuid: u for u in AdminUser.query.all()}
    uuids_without_parent = [uuid for uuid in uuids_without_parent if uuid not in all_admins]

    if admin_rows:
        owner_uuid = AdminUser.current_admin_or_owner().uuid
        for u in admin_rows:
            if override_root_admin and u["uuid"] in uuids_without_parent:
                u["uuid"] = owner_uuid
            # The backup's top admins hang under this panel's owner; the ones under them stay there, with their users
            if u.get("parent_admin_uuid") in uuids_without_parent and (override_root_admin or u["uuid"] in uuids_without_parent):
                u["parent_admin_uuid"] = owner_uuid
        # fix_admin_hierarchy: an admin whose parent is not found is hung under the owner, by AdminUser.upsert and below.
        # (It used to move the backup's second admin under the owner too, whoever its parent was.)
        json_data["admin_users"] = admin_rows = _parents_first(admin_rows)

    if "users" in json_data and override_root_admin:
        for u in json_data["users"]:
            if u.get("added_by_uuid") in uuids_without_parent:
                u["added_by_uuid"] = AdminUser.current_admin_or_owner().uuid

    if set_settings and "hconfigs" in json_data:
        # Before the outbounds: a changed WARP / domestic sites setting rewrites the outbounds (proxy_v3.outbounds
        # _config_changed), which then must be the backup's, not these rewritten ones.
        tester_rows = [r for r in json_data["hconfigs"] if _is_config_tester_disabled(r)]
        bulk_register_configs([r for r in json_data["hconfigs"] if not any(r is t for t in tester_rows)], commit=False, override_unique_id=override_unique_id)
        db.session.flush()

    if set_settings and json_data.get("outbounds"):
        # The routing is a setting (with WARP's own settings). Before the admins and users: their default / preferred
        # outbounds point at these slugs.
        Outbound.bulk_register(json_data["outbounds"], commit=False)
        db.session.flush()
        _order_restored_outbounds(json_data["outbounds"])

    if set_admins and admin_rows:
        AdminUser.bulk_register(admin_rows, commit=False)
        db.session.flush()
        _restore_local_fields(AdminUser, admin_rows, _ADMIN_LOCAL_FIELDS)
    if set_users and "users" in json_data:
        User.bulk_register(json_data["users"], commit=False, remove=remove_users)
        db.session.flush()
        _restore_local_fields(User, json_data["users"], _USER_LOCAL_FIELDS, keep_preferred_outbound=True)
        if json_data["users"] and not remove_users:
            _remove_install_default_user(json_data["users"])
    if set_domains and "domains" in json_data:
        Domain.bulk_register(json_data["domains"], commit=False, remove=remove_domains)

    if set_settings and "hconfigs" in json_data and "proxies" in json_data:
        Proxy.bulk_register(json_data["proxies"], commit=False)

    # Newer backup sections (optional; ignored by older restore paths).
    from hiddifypanel.models.custom_proxy import CustomProxy, ProxyTemplate
    from hiddifypanel.models.server_ip import ServerIp
    from hiddifypanel.models.tls_store import TlsStore

    if set_settings:
        # The proxies and their templates are settings: restoring only the domains links a domain to the proxies this
        # panel has (custom_proxy_slugs), it does not change them.
        if "proxy_templates" in json_data:
            ProxyTemplate.bulk_register(json_data["proxy_templates"], commit=False)
        if "custom_proxies" in json_data:
            # The built-ins of a node without its catalog yet: after the commit (making the catalog commits).
            deferred_builtins = CustomProxy.bulk_register(json_data["custom_proxies"], commit=False, seed=False)
        if "server_ips" in json_data and _same_server(json_data.get("server_ips") or []):
            # The IPs added by hand are this server's network settings: from another server they are that one's.
            ServerIp.bulk_register(_restorable_server_ips(json_data["server_ips"]), commit=False)
        if "hconfigs" in json_data:
            db.session.flush()
            _restore_config_tester_disabled([r for r in json_data["hconfigs"] if _is_config_tester_disabled(r)])
    if set_domains and "domains" in json_data:
        # Second pass: show_domains / download / server_domain / custom_proxy_slugs
        Domain.bulk_apply_links(json_data["domains"], commit=False)
    if set_domains and "tls_store" in json_data:
        TlsStore.bulk_register(json_data["tls_store"], commit=False)

    from hiddifypanel.models.tag import restore_tags

    # The tags are the users' (their names, colours and order with them).
    if set_users and (json_data.get("tags") or json_data.get("tag_links")):
        db.session.flush()
        restore_tags(
            json_data.get("tags") or [],
            json_data.get("tag_links") or [],
            kinds={"user"},
        )

    db.session.flush()
    if set_admins and admin_rows:
        # The owner is the one super admin. The reinstall that follows would do it too, but until then (or when it fails)
        # the owner of the backup's panel had this one with its old link.
        from hiddifypanel.panel.init_db import one_super_admin

        one_super_admin()

    owner = AdminUser.get_super_admin()
    ids_without_parent = [i for i in get_ids_without_parent({u.id: u.to_dict() for u in AdminUser.query.all()}) if i != owner.id]
    for u in AdminUser.query.all():
        if u.id in ids_without_parent:
            u.parent_admin_id = owner.id

    if set_users and (last_check := _backup_last_usage_check(json_data)):
        from hiddifypanel.panel.usage import reset_periods_ended_since

        db.session.flush()
        count = reset_periods_ended_since(last_check, [str(u.get("uuid") or "").strip().lower() for u in json_data.get("users") or [] if isinstance(u, dict) and not u.get("deleted")])
        logger.info(f"restore: {count} traffic periods ended since the backup's last check: reset")

    db.session.commit()

    if deferred_builtins:
        from hiddifypanel.models.custom_proxy import CustomProxy

        try:
            CustomProxy.bulk_register(deferred_builtins, commit=True)
            if set_domains and "domains" in json_data:
                # The nodes' domains were linked before these built-ins existed: link them again.
                Domain.bulk_apply_links(json_data["domains"], commit=True)
        except Exception as e:
            db.session.rollback()
            logger.warning(f"restore: the nodes' built-in proxy changes were not restored: {e}")

    if set_settings and "hconfigs" in json_data and not json_data.get("outbounds"):
        # A backup from before the Outbound manager (13): its routing is in the old settings (warp_mode, warp_sites,
        # block_iran_sites). Carry them over as the upgrade did (_v154); else the settings said e.g. "all through
        # WARP" while every connection still went Direct. (It commits: after the restore's own commit.)
        from hiddifypanel.proxy_v3.outbounds import migrate_legacy_settings

        migrate_legacy_settings(Child.current().id)

    # A backup keeps the db_version of its panel, and the data migrations since then never ran on its data.
    _reapply_restore_data_fixes(backup_version, {p for p, on in (("settings", set_settings), ("domains", set_domains)) if on})


#: Which option brings back which section of a backup (dump_db_to_dict); a section comes back only with its own.
#: The nodes' rows ("childs", but this panel's own one, a setting) come with the settings or the domains.
RESTORE_PARTS: dict[str, tuple[str, ...]] = {
    "settings": ("hconfigs", "outbounds", "proxies", "proxy_templates", "custom_proxies", "server_ips"),
    "users": ("users", "admin_users", "tags", "tag_links"),
    "domains": ("domains", "tls_store"),
}

#: Data migrations (panel/init_db.py ``_v<N>``) that fix what an older panel stored, with the parts they change. A
#: restore re-runs those newer than the backup's db_version, only when all their parts were restored (else they would
#: change this panel's own settings / domains, not the backup's).
#: 148 xhttp download modes (proxies), 163 + 183 the old Telegram / ShadowTLS / SS fake domains as domains assigned to
#: their proxy, 170 telemt as the Telegram proxy, 176 Reality on with Reality domains, 186 no VLESS encryption key.
_RESTORE_DATA_FIXES: dict[int, frozenset[str]] = {
    148: frozenset({"settings"}),
    163: frozenset({"settings", "domains"}),
    170: frozenset({"settings"}),
    176: frozenset({"settings", "domains"}),
    183: frozenset({"domains"}),
    186: frozenset({"settings"}),
}


def _reapply_restore_data_fixes(backup_version: int, parts: set[str]) -> None:
    from hiddifypanel.panel import init_db as init_db_mod

    for child in Child.query.filter(Child.mode == ChildMode.virtual).all():
        for ver, needs in _RESTORE_DATA_FIXES.items():
            if ver <= backup_version or not needs <= parts:
                continue
            action = getattr(init_db_mod, f"_v{ver}", None)
            if not action:
                continue
            try:
                action(child.id)
                db.session.commit()  # each on its own (some commit themselves): a failed one does not undo the others
            except Exception as e:
                db.session.rollback()
                logger.warning(f"restore data fix _v{ver} child={child.id}: {e}")


def get_domain_btn_link(domain):
    text = domain.alias or domain.domain
    color_cls = "info"
    if domain.mode == DomainType.cdn:
        auto_cdn = bool(domain.resolve_ip) or (domain.cdn_ip and "MTN" in domain.cdn_ip)
        color_cls = "success" if auto_cdn else "warning"
        text = f'<span class="badge badge-secondary" >{"Auto" if auto_cdn else "CDN"}</span> ' + text
    res = f"<a target='_blank' href='#' class='btn btn-xs btn-{color_cls} ltr' ><i class='fa-solid fa-arrow-up-right-from-square d-none'></i> {text}</a>"
    return res


def is_fake_domain(model: Domain):
    return model.fake_mode in {FakeMode.fake, FakeMode.reality}


def url_host(host: str) -> str:
    """A host as it goes in a URL: an IPv6 address in brackets (https://[2001:db8::1]/), anything else as it is."""
    bare = host.strip("[]")
    try:
        return f"[{bare}]" if ipaddress.ip_address(bare).version == 6 else host
    except ValueError:
        return host


def get_account_panel_link(account: BaseAccount, host: str, is_https: bool = True, prefere_path_only: bool = False, child_id=None):
    if child_id is None:
        child_id = Child.current().id
    is_admin = isinstance(account, AdminUser)
    basic_auth = False  # is_admin #because safri does not support it.

    link = ""
    if basic_auth or not prefere_path_only:
        link = "https://" if is_https else "http://"
        if basic_auth:
            link += f"{account.uuid}@"
        link += url_host(str(host))
    proxy_path = hconfig(ConfigEnum.proxy_path_admin if is_admin else ConfigEnum.proxy_path_client, child_id)
    link += f"/{proxy_path}/"

    # if child_id != 0:
    #     child = Child.by_id(child_id)
    #     link += f"{child.id}/"

    if basic_auth:
        link += "l"
    else:
        link += f"{account.uuid}/"
    return link


def is_telegram_proxy_enable(domains=None) -> bool:
    """The user page's Telegram tab: the web proxy (any domain) or MTProxy FakeTLS (needs a direct / relay domain)."""
    if hconfig(ConfigEnum.telegram_webproxy_enable):
        return True
    if not hconfig(ConfigEnum.telegram_enable):
        return False

    valid_domain_types = [DomainType.direct, DomainType.relay]
    res = False
    if domains:
        res = any(d.mode in valid_domain_types for d in domains)
    else:
        res = True if Domain.query.filter(Domain.mode.in_(valid_domain_types)).first() else False

    return res


def clone_model(model):
    """Clone an arbitrary sqlalchemy model object without its primary key values."""
    # Ensure the model’s data is loaded before copying.
    # model.id
    new_model = model.__class__()
    table = model.__table__
    for k in table.columns.keys():
        if k == "id":
            continue
        setattr(new_model, f"{k}", getattr(model, k))

    return new_model


def replace_backup_child_unique_id(backupdata: dict, old_child_unique_id: str, new_child_unique_id: str):
    for k, v in backupdata.copy().items():
        if k == "admin_users" or k == "users":
            continue
        if k == "childs":
            if len(v) < 1:
                continue

            if v[0]["unique_id"] == old_child_unique_id or v[0]["unique_id"] == "self" or v[0]["unique_id"] == "default":
                v[0]["unique_id"] = new_child_unique_id
        elif isinstance(v, list):
            # Sections without a node (outbounds, tags, ...) have no child_unique_id.
            for item in v:
                if isinstance(item, dict) and item.get("child_unique_id") in (old_child_unique_id, "self", "default"):
                    item["child_unique_id"] = new_child_unique_id


def get_backup_child_unique_id(backupdata: dict) -> str:
    if len(backupdata.get("childs", [])) == 0:
        return "self"
    return backupdata["childs"][0]["unique_id"]


def backup_root_first(backupdata: dict) -> None:
    """The backup's own panel (the child with id 0) first in `childs`, where a restore looks for it
    (get_backup_child_unique_id); backups made before `childs` was listed by id may have a node first."""
    childs = backupdata.get("childs")
    if isinstance(childs, list):
        root = next((i for i, c in enumerate(childs) if isinstance(c, dict) and c.get("id") == 0), 0)
        if root:
            childs.insert(0, childs.pop(root))


def backup_nodes(backupdata: dict) -> list[dict]:
    """The backup's nodes: its `childs` but its own panel (id 0, else the first) and the row a node keeps for its own
    parent (mode parent: not a node of this panel)."""
    childs = [c for c in backupdata.get("childs") or [] if isinstance(c, dict)]
    if not childs:
        return []
    root = next((c for c in childs if c.get("id") == 0), childs[0])
    return [c for c in childs if c is not root and str(c.get("mode") or "") != "parent"]


def backup_node_ids(backupdata: dict) -> set[str]:
    """The unique ids of the backup's nodes: a row of a section (domains, settings, proxies...) whose child_unique_id
    is one of them is that node's; any other row is the backup's own panel's (also an older backup's rows)."""
    return {str(c.get("unique_id")) for c in backup_nodes(backupdata) if c.get("unique_id")}


def all_configs_for_cli():
    # The configs are being applied: a node whose WARP is its own has its WARP row from its setting
    from hiddifypanel.proxy_v3 import outbounds as ob

    try:
        if ob.align_nodes_own_warp():  # also to let the mark's lock go before the configs are read
            db.session.commit()
    except Exception as e:  # the configs are still read and applied
        db.session.rollback()
        logger.exception(f"aligning the node's WARP row with its setting failed: {e}")
    host_child_ids = [c.id for c in Child.query.filter(Child.mode == ChildMode.virtual).all()]
    domains = Domain.query.filter(Domain.child_id.in_(host_child_ids), ~Domain.domain.contains("*")).all()
    configs = {
        "domains": [u.to_dict(dump_ports=True, dump_child_id=True) for u in domains],
        # "hconfigs": get_hconfigs(json=True),
        "chconfigs": get_hconfigs_childs_json(host_child_ids),
        # What the firewall opens: the gateway, the services and the custom proxies' own ports.
        "public_ports": hutils.network.all_public_ports(),
    }

    def_user = User.query.filter(User.name == "default").first() if User.query.count() == 1 else None

    configs["chconfigs"][0]["first_setup"] = def_user is not None and Domain.query.filter(Domain.domain.contains("sslip.io")).limit(1).count() > 0
    server_ip = hutils.network.get_server_ip_str()
    owner = AdminUser.get_super_admin()
    configs["api_key"] = owner.uuid
    configs["api_path"] = hconfig(ConfigEnum.proxy_path_admin)
    configs["admin_path"] = get_account_panel_link(owner, server_ip or "", is_https=False, prefere_path_only=True)
    configs["panel_links"] = []
    if server_ip:
        configs["panel_links"].append(get_account_panel_link(owner, server_ip, is_https=False))
        configs["panel_links"].append(get_account_panel_link(owner, server_ip))

    domains = Domain.get_domains()
    for d in domains:
        configs["panel_links"].append(get_account_panel_link(owner, d.domain))

    return configs
