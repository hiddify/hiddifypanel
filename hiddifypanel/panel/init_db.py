import hashlib
import json
import os
import random
import socket
import sys
import uuid
from datetime import datetime

from loguru import logger
from sqlalchemy import update as sa_update

from hiddifypanel import Events, g, hutils
from hiddifypanel.cache import cache
from hiddifypanel.database import db, db_execute, db_execute_ddl
from hiddifypanel.hutils.network.server_ip_sync import sync_server_ips
from hiddifypanel.models import *
from hiddifypanel.models import ConfigEnum
from hiddifypanel.models.config_enum import DomainLabelMode
from hiddifypanel.proxy_v3.builtin_proxy_sync.orchestrator import seed_proxy_catalog
from hiddifypanel.proxy_v3.template_catalog.custom_proxy_presets import (
    sync_builtin_presets,
)
from hiddifypanel.proxy_v3.tls_store_sync import import_legacy_certificates, migrate_certs_to_data_cert

MAX_DB_VERSION = 218


def _v220(child_id):
    """Hysteria2 WebRTC (hiddify-core 6.4): nothing to change here, but an upgraded panel only gets new built-in proxies
    from the preset sync, which runs after a migration (_migrate_all)."""


def _v219(child_id):
    """SSTP, IKEv2 and MASQUE (hiddify-core 6.2's VPN server endpoints): off. The preset sync adds their proxies."""
    for key in (ConfigEnum.sstp_enable, ConfigEnum.ikev2_enable, ConfigEnum.masque_enable):
        add_config_if_not_exist(key, False, child_id)


def _v218(child_id):
    """WARP per node: a node follows the parent's WARP until its admin sets WARP on the node (ConfigEnum.warp_node_own).
    Every node starts as following (as before: a sync of changed outbounds set its WARP from the parent's); the row also
    brings the new key into the settings table's key list."""
    add_config_if_not_exist(ConfigEnum.warp_node_own, False, child_id)


def _v217(child_id):
    """The super admin has no limits: what it gives counts against nobody's quota. An agent's quotas it raised are its
    gift (AdminUser.gift_users, gift_active_users, gift_traffic); what it gives a user, and what an admin's reset of the
    user's owner freed, is marked on the user (User.quota_free_traffic, quota_free_user, quota_free_active). From 0 here."""
    if child_id != 0:
        return
    from hiddifypanel.models.admin import AdminUser
    from hiddifypanel.models.user import User

    for column in (AdminUser.gift_users, AdminUser.gift_active_users, AdminUser.gift_traffic, AdminUser.gift_unlimited_traffic, AdminUser.unlimited_share_traffic, User.quota_free_traffic, User.quota_free_user, User.quota_free_active):
        add_column(column)
    db.session.query(AdminUser).update({AdminUser.gift_users: 0, AdminUser.gift_active_users: 0, AdminUser.gift_traffic: 0, AdminUser.gift_unlimited_traffic: False, AdminUser.unlimited_share_traffic: 0})
    db.session.query(User).update({User.quota_free_traffic: 0, User.quota_free_user: False, User.quota_free_active: False})


def _v216(child_id):
    """Quota notices (quota_notice): an agent sees in the bell when an admin above it raised or lowered its quotas."""
    if child_id != 0:
        return
    from hiddifypanel.models.quota_notice import QuotaNotice

    QuotaNotice.__table__.create(db.engine, checkfirst=True)


def _v215(child_id):
    """Admins' traffic limit (max_total_usage_GB) is the traffic they give out: their users' limits, plus what users used
    before an admin reset, renewed or deleted them (AdminUser.spent_traffic, from 0 here)."""
    if child_id != 0:
        return
    from hiddifypanel.models.admin import AdminUser

    add_column(AdminUser.spent_traffic)
    db.session.query(AdminUser).update({AdminUser.spent_traffic: 0})


def _v212(child_id):
    """Settings people make in the Telegram bot (bot_pref): usage alerts on or off."""
    if child_id != 0:
        return
    from hiddifypanel.models.bot_pref import BotPref

    BotPref.__table__.create(db.engine, checkfirst=True)


# (no MAX_DB_VERSION bump needed: latest_db_version scans above it)
def _v214(child_id):
    """Two roles only: kept as a version mark. The conversion (``one_super_admin``) runs once after every versioned step
    (init_db): here, a later step that writes capabilities from the mode would undo it."""
    return


def one_super_admin() -> None:
    """Two roles only: the owner (account 1) is the one Super Admin, everyone else is an Agent whose permissions are its
    capabilities. Admins keep the capabilities they had; other super admins get every capability and room for their
    users (agents have limits). Runs after every upgrade too (nothing to do once done): a panel whose db_version passed
    214 through another migration first still gets it."""
    # A node's admins are its parent's: the parent's changed rows come over the sync, and the parent's own owner (not
    # this node's account 1) stays a super admin here.
    if hutils.node.is_child():
        return
    from hiddifypanel import admin_capabilities as caps
    from hiddifypanel.models.admin import AdminMode, AdminUser

    owner_id = 1
    for admin in AdminUser.query_with_deleted().filter(AdminUser.id != owner_id, AdminUser.mode != AdminMode.agent).all():
        was_super = admin.mode == AdminMode.super_admin
        admin.capabilities = caps.full() if was_super else caps.own(admin)
        admin.can_add_admin = caps.sync_can_add_admin(admin.capabilities)
        if was_super:
            users = admin.recursive_users_query().count()
            admin.max_users = max(admin.max_users or 0, users + 100)
            admin.max_active_users = max(admin.max_active_users or 0, users + 100)
        admin.mode = AdminMode.agent


def _v211(child_id):
    """Each user's traffic per day (user_daily_usage), for the usage chart in the Telegram bot."""
    if child_id != 0:
        return
    from hiddifypanel.models.usage import UserDailyUsage

    UserDailyUsage.__table__.create(db.engine, checkfirst=True)


def _v210(child_id):
    """The Telegram bot's animated button icons: off (they need the bot owner's Premium), from the built-in sets."""
    add_config_if_not_exist(ConfigEnum.telegram_bot_animated_icons, False, child_id)
    add_config_if_not_exist(ConfigEnum.telegram_bot_icon_sets, "", child_id)


def _v209(child_id):
    """Shadowsocks 2022 keeps the port it had in v12. The upgrade had given the proxy a generated port and left the
    old one reserved, so a domain could not use it and the proxy port could not be put back."""
    from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode
    from hiddifypanel.proxy_v3.template_catalog.custom_proxy_builtin import is_field_overridden
    from hiddifypanel.proxy_v3.template_catalog.custom_proxy_presets import (
        _stable_public_port,
        ip_mode_public_port,
        shadowsocks_ports_from_v12,
    )

    for row in CustomProxy.query.filter(CustomProxy.child_id == child_id, CustomProxy.mode == CustomProxyMode.ip).all():
        proto = row.proto.value if hasattr(row.proto, "value") else str(row.proto or "")
        if proto not in ("shadowsocks", "ss"):
            continue
        overridden = is_field_overridden(row, "server_inbound_tcp_ports") or is_field_overridden(row, "server_inbound_udp_ports")
        legacy = ip_mode_public_port(proto, "shadowsocks", wireguard_endpoint=False, slug=row.slug or "", child_id=child_id)
        ports = shadowsocks_ports_from_v12(
            list(row.server_inbound_tcp_ports or []),
            list(row.server_inbound_udp_ports or []),
            generated=_stable_public_port(row.slug or ""),
            legacy=legacy,
            overridden=overridden,
        )
        if ports is None:
            continue
        tcp, udp = ports
        row.server_inbound_tcp_ports = tcp
        row.server_inbound_udp_ports = udp
        builtin = dict(row.builtin or {})
        builtin["server_inbound_tcp_ports"] = tcp
        builtin["server_inbound_udp_ports"] = udp
        row.builtin = builtin


def _v208(child_id):
    """Passwords are kept as salted scrypt hashes (hiddifypanel.passwords): the column grows to fit one, each password
    still kept as typed is replaced by its hash, and admins note whether theirs is strong (an alias needs a strong one).

    Users' passwords get a lighter scrypt here, so a panel with many of them upgrades quickly (they are mostly long
    generated ones); each is hashed at full strength at its next sign-in (passwords.needs_rehash)."""
    from werkzeug.security import generate_password_hash

    from hiddifypanel import passwords
    from hiddifypanel.models.admin import AdminUser
    from hiddifypanel.models.user import User

    alter_column(User.password)
    alter_column(AdminUser.password)
    add_column(AdminUser.password_strong)
    for admin in AdminUser.query_with_deleted().filter(AdminUser.password != "", AdminUser.password.isnot(None)).all():
        if not passwords.is_hashed(admin.password):
            admin.password = admin.password  # the model stores the hash and notes its strength
    db.session.commit()
    while True:
        batch = User.query_with_deleted().filter(User.password != "", User.password.isnot(None), ~User.password.like("scrypt:%"), ~User.password.like("pbkdf2:%")).limit(500).all()
        if not batch:
            break
        for user in batch:
            user.password = generate_password_hash(user.password, method="scrypt:4096:8:1")
        db.session.commit()


def _v207(child_id):
    """Admins can sign in with a passkey: their passkeys' public keys (admin_passkey)."""
    if child_id != 0:
        return
    from hiddifypanel.models.passkey import AdminPasskey

    AdminPasskey.__table__.create(db.engine, checkfirst=True)


def _v204(child_id):
    """The free test package of the Telegram bot (hiddifypanel.free_test): each admin's package, the capability to
    define one (admins get it, agents use their parent's until it is granted), and the conversations with the people
    who write to the bot."""
    if child_id != 0:
        return
    from hiddifypanel import admin_capabilities as caps
    from hiddifypanel.models.admin import AdminMode, AdminUser
    from hiddifypanel.models.message import Conversation, Message

    add_column(AdminUser.free_package)
    for model in (Conversation, Message):
        model.__table__.create(db.engine, checkfirst=True)
    for admin in AdminUser.query_with_deleted().all():
        if admin.mode == AdminMode.admin and admin.capabilities:
            admin.capabilities = {**admin.capabilities, caps.MODIFY_FREE_PACKAGE: True}


def _v206(child_id):
    """Several free test packages per admin: each conversation keeps the id of the package it asked for or got."""
    if child_id != 0:
        return
    from hiddifypanel.models.message import Conversation

    add_column(Conversation.free_package_id)


def _v205(child_id):
    """New panel languages (Lang): the account ``lang`` enum columns grow, which only happens when a migration runs."""


def _v203(child_id):
    """Usage reports from nodes are applied once: a node keeps its report in flight in usage_batch_items until the parent
    answers, and the parent records the last report applied from each node in applied_usage_batches (in the same
    transaction as the usage). The usage waiting in unsynced_usages goes into the first report."""
    if child_id != 0:
        return
    for model in (UsageBatchItem, AppliedUsageBatch):
        model.__table__.create(db.engine, checkfirst=True)


def _v202(child_id):
    """Cloudflare WARP stays off until an admin accepts Cloudflare's terms. An upgrade does not accept them."""
    add_config_if_not_exist(ConfigEnum.warp_tos_accepted, False, child_id)


def _v201(child_id):
    """The automatic config health checks are off: each one connects through every config to the server, which some
    hosting providers take for a flood (hiddify/Hiddify-Manager#5672). An admin can turn them on."""
    if child_id != 0:
        return
    add_config_if_not_exist(ConfigEnum.config_health_enable, False)


def _v200(child_id):
    """Built-in proxy names spelled as the panel writes protocols and transports ("xhttp vless TLS H1" →
    "XHTTP VLess TLS H1"): the users' apps show them. Slugs and server tags stay; a name an admin typed is kept."""
    sync_builtin_presets(child_id)

    """Settings longer than 3072 characters failed to save on MySQL/MariaDB ("Data too long for column 'value'"): the
    spare REALITY SNIs after a scan, a long Full support text. str_config.value becomes TEXT, as the model now says
    (SQLite never enforced the length)."""
    if child_id != 0:
        return
    alter_column(StrConfig.value)


def _v198(child_id):
    """OpenVPN (hiddify-core's openvpn-server endpoint): off, and its self-signed server certificate. The preset sync adds
    the OpenVPN proxy."""
    if child_id != 0:
        return
    add_config_if_not_exist(ConfigEnum.openvpn_enable, False)
    hutils.crypto.ensure_openvpn_certificate(commit=False)  # the migration loop commits


def _v197(child_id):
    """Admins count their own traffic (their users' and their sub-admins' users'), with a reset period like users:
    it starts from what those users show now, so a traffic limit already set stays where it was."""
    if child_id != 0:
        return
    from sqlalchemy import func

    from hiddifypanel.models.admin import AdminUser
    from hiddifypanel.models.reset_mode import UserMode
    from hiddifypanel.models.user import User

    # The columns are there already (migrate() adds every model column first).
    by_admin = dict(db.session.query(User.added_by, func.sum(User.current_usage)).filter(User.deleted.is_(False)).group_by(User.added_by).all())
    totals = AdminUser.usage_with_ancestors({admin_id: int(used or 0) for admin_id, used in by_admin.items()})
    today = datetime.now().date()
    for admin in AdminUser.query_with_deleted().all():
        admin.current_usage = totals.get(admin.id, 0)
        admin.usage_mode = admin.usage_mode or UserMode.no_reset
        admin.last_reset_time = admin.last_reset_time or today

    add_config_if_not_exist(ConfigEnum.branding_freetext_full, "", child_id=child_id)


def _v194(child_id):
    """The support box of the user page: its title and "View More" button can be renamed or hidden (in the HTML
    editor of the support text). Shown with the default texts, as before."""
    add_config_if_not_exist(ConfigEnum.branding_support_title, "", child_id=child_id)
    add_config_if_not_exist(ConfigEnum.branding_support_title_show, True, child_id=child_id)
    add_config_if_not_exist(ConfigEnum.branding_support_more, "", child_id=child_id)
    add_config_if_not_exist(ConfigEnum.branding_support_more_show, True, child_id=child_id)


def _v195(child_id):
    """Config names no longer show a domain without an alias: the kind and a code (``☁️ CDN K7Q``). An admin who wants
    the old names picks "Full domain name" (Settings > General)."""
    add_config_if_not_exist(ConfigEnum.domain_label_mode, DomainLabelMode.private, child_id=child_id)


def _v193(child_id):
    """Config tester's Restore list (custom proxies it turned off): a new config key, so the str_config enum grows
    (only done when a migration runs). (_v190 is taken by an open pull request.)"""
    add_config_if_not_exist(ConfigEnum.config_tester_disabled, "[]", child_id=child_id)


def _v192(child_id):
    """Block BitTorrent (Settings > General, advanced) for real: the row was never created, so the switch was not
    shown, while Xray always blocked BitTorrent and Hiddify Core never did. On for a server updated from an older
    panel, as its Xray did; a new install already has it off from _v1, and a server that has the row keeps it.
    (_v190 is taken by an open pull request.) Read from the database, not the shared settings cache: a "missing" cached
    by another process before _v1's rows were saved must not turn a new install's "off" on."""
    if hconfig.__wrapped__(ConfigEnum.torrent_block, child_id) is None:
        set_hconfig(ConfigEnum.torrent_block, True, child_id=child_id)


def _v191(child_id):
    """A server whose public IPv4 was not found at its first setup got the domains "none" and "none.sslip.io"
    (str(None)): no CA issues a certificate for them and no client reaches them, so they go. Only when they are the
    server's only domains do its own names (_default_domains) take their place first, as a domain always stays."""
    broken_names = ["none", "none.sslip.io"]
    broken = Domain.query.filter(Domain.child_id == child_id, Domain.domain.in_(broken_names)).all()
    if not broken:
        return
    if not Domain.query.filter(Domain.child_id == child_id, Domain.domain.notin_(broken_names)).count():
        names = _default_domains()
        if not names:
            return  # nothing better known yet
        for name in names:
            db.session.add(Domain(domain=name, mode=DomainType.direct, child_id=child_id))
        db.session.flush()
    for d in broken:
        for other in Domain.query.filter(Domain.child_id == child_id, Domain.server_domain_id == d.id).all():
            other.server_domain = None
        d.showed_by_domains = []
        logger.info(f"domain {d.domain} removed: it is not a real name of this server")
        db.session.delete(d)
    db.session.flush()


def _v189(child_id):
    """no_inbound builtins (node-configs, additional-config) used tls_layer=http and were gated by
    http_proxy_enable; parent/child subscriptions then omitted node configs. Align with user-configs."""
    sync_builtin_presets(child_id)
    from hiddifypanel.models.custom_proxy import CustomProxy, TlsLayer
    from hiddifypanel.proxy_v3.template_catalog.custom_proxy_builtin import set_field_override

    for slug in ("node-configs", "additional-config", "user-configs"):
        for row in CustomProxy.query.filter(CustomProxy.child_id == child_id, CustomProxy.slug == slug).all():
            if row.tls_layer != TlsLayer.tls:
                row.tls_layer = TlsLayer.tls
            if (row.builtin_overrides or {}).get("tls_layer"):
                set_field_override(row, "tls_layer", False)


def _v188(child_id):
    """#5622: builtin user-configs used tls_layer=http, so http_proxy_enable=false silently dropped
    Additional configs from every client format; hiddify-core user_configs.j2 also set the list outside
    the blocks Jinja actually renders. Preset is now tls; sync refreshes the client template."""
    sync_builtin_presets(child_id)
    from hiddifypanel.models.custom_proxy import CustomProxy, TlsLayer
    from hiddifypanel.proxy_v3.template_catalog.custom_proxy_builtin import set_field_override

    for row in CustomProxy.query.filter(CustomProxy.child_id == child_id, CustomProxy.slug == "user-configs").all():
        # Catalog sync already flips tls_layer; clear a leftover override so future syncs stay clean.
        if row.tls_layer != TlsLayer.tls:
            row.tls_layer = TlsLayer.tls
        if (row.builtin_overrides or {}).get("tls_layer"):
            set_field_override(row, "tls_layer", False)


def _v187(child_id):
    """Per-admin capabilities JSON (grantable by parents; see hiddifypanel.admin_capabilities). Fills from
    mode + can_add_admin so existing panels keep their behaviour, except agents lose preferred-outbound
    write (Hiddify-Manager#5645)."""
    if child_id != 0:
        return
    from hiddifypanel import admin_capabilities as caps
    from hiddifypanel.models.admin import AdminMode, AdminUser

    add_column(AdminUser.capabilities)
    for admin in AdminUser.query_with_deleted().all():
        admin.capabilities = caps.defaults_for_mode(admin.mode, can_add_admin=bool(admin.can_add_admin))
        if admin.mode == AdminMode.super_admin:
            admin.can_add_admin = True
        else:
            admin.can_add_admin = caps.sync_can_add_admin(admin.capabilities)


def _v186(child_id):
    """VLESS has no encryption key. _v133 generated one, which an imported panel never had: Xray then
    stays activating, and clients from the previous panel cannot connect. ``none`` is what Xray accepts."""
    set_hconfig(ConfigEnum.vless_encryption, "", child_id, commit=False)
    set_hconfig(ConfigEnum.vless_decryption, "none", child_id, commit=False)


def _v185(child_id):
    """Superseded by _v182 (the old ShadowTLS / SS FakeTLS fake domains are converted, not removed)."""


def _v184(child_id):
    """A custom user page: the URL of a static site the panel serves as the user page (empty: the built-in one)."""
    if child_id != 0:
        return
    add_config_if_not_exist(ConfigEnum.user_page_url, "", child_id)


def _v183(child_id):
    """Telegram MTProxy, ShadowTLS and SS FakeTLS are SNI proxies on the domains assigned to them: no separate fake
    domains. Each row that mirrored an old *_fakedomain setting (any node) becomes an ordinary domain, fake TLS, assigned
    to the proxy of its kind, so its links keep working; the settings are emptied."""
    if child_id != 0:
        return
    from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyMode

    category = {FakeMode.telegram: "telegram_faketls", FakeMode.shadowtls: "shadowtls", FakeMode.ssfaketls: "faketls"}
    for row in Domain.query.filter(Domain.fake_mode.in_(list(category))).all():
        proxies = [p for p in CustomProxy.query.filter(CustomProxy.child_id == row.child_id).all() if category[row.fake_mode] in (p.categories or [])]
        for proxy in proxies:
            if proxy.slug == "telegram-faketls":
                proxy.mode = CustomProxyMode.domains_sni_gateway  # was client-only (no_inbound)
            if proxy not in row.custom_proxies:
                row.custom_proxies.append(proxy)
        row.fake_mode = FakeMode.fake
    for key in (ConfigEnum.telegram_fakedomain, ConfigEnum.shadowtls_fakedomain, ConfigEnum.ssfaketls_fakedomain):
        set_hconfig(key, "", child_id, commit=False)


def _v180(child_id):
    """REALITY SNI watch: spare SNIs and the automatic switch (off: the admin switches on the Clean IP page)."""
    if child_id != 0:
        return
    add_config_if_not_exist(ConfigEnum.reality_sni_spares, "", child_id)
    add_config_if_not_exist(ConfigEnum.reality_sni_auto, False, child_id)


def _v178(child_id):
    """Automatic backups were never removed and could fill the disk: keep 30 days by default."""
    if child_id != 0:
        return
    add_config_if_not_exist(ConfigEnum.backup_keep_days, 30, child_id)


def _v177(child_id):
    """Only data/cert is supported: import data/ssl into tls_store, move leftovers into data/cert, re-export from DB."""
    if child_id != 0:
        return
    try:
        stats = migrate_certs_to_data_cert(child_id=child_id, export=True)
        logger.info("certificates: migrate to data/cert {}", stats)
    except Exception as exc:
        logger.warning("certificates: migrate to data/cert skipped: {}", exc)


def _v176(child_id):
    """Upgrades left Reality off even when Reality domains already existed; turn it on so inbounds/profiles return."""
    if Domain.query.filter(Domain.child_id == child_id, Domain.fake_mode == FakeMode.reality).first():
        set_hconfig(ConfigEnum.reality_enable, True, child_id, commit=False)


def _v175(child_id):
    """The online count is global (the shared user table): only the panel's own row (child 0) keeps it. The nodes' rows
    had it too, so the dashboard's sums counted every online user once per node."""
    db.session.execute(sa_update(DailyUsage).where(DailyUsage.child_id != 0).values(online=0))
    db.session.commit()


def _v174(child_id):
    """Deleted accounts free their username (a new account may take it). A bulk update: no per-row events, so the rows'
    last_modified_time stays (nodes do not resync them)."""
    for model in (User, AdminUser):
        db.session.execute(sa_update(model).where(model.deleted.is_(True)).values(username=None))
    db.session.commit()


def _v173(child_id):
    """Certificates are issued by the panel (hiddifypanel/acme; acme.sh and nginx are deprecated): its ACME settings, and
    the certificates acme.sh left in data/ssl imported into tls_store (the panel writes data/cert from it)."""
    add_config_if_not_exist(ConfigEnum.acme_email, hutils.random.get_random_string(10, 20) + "@gmail.com")
    add_config_if_not_exist(ConfigEnum.acme_accounts, "{}")
    try:
        import_legacy_certificates(child_id)
    except Exception as exc:
        logger.warning("TLS store import from data/ssl skipped: {}", exc)


def _v172(child_id):
    """Custom JSON outbounds (hiddify-core outbound / endpoint, xray outbound): the `outbound.config` column and the new
    outbound modes are added by the generic column / enum sync that runs before every upgrade."""


def _v170(child_id):
    """telemt is the only Telegram proxy (erlang, python, tgo and orig are deprecated). Extra params are stored as plain
    JSON (User / Domain normalize them on save): rewrite the old JSON5 ones. A query-level update: it fires no per-row
    events, so users' last_modified_time stays (nodes do not resync every user)."""
    from hiddifypanel.proxy_v3 import fast_json5

    set_hconfig(ConfigEnum.telegram_lib, "telemt")
    for model in (User, Domain):
        for row_id, extra in db.session.query(model.id, model.extra_params).all():
            normalized = fast_json5.normalize(extra)
            if normalized != extra:
                db.session.query(model).filter(model.id == row_id).update({model.extra_params: normalized}, synchronize_session=False)
    db.session.commit()


def _v169(child_id):
    """Secret path of the Telegram web proxy (telemt web transport behind HAProxy on every HTTPS domain)."""
    add_config_if_not_exist(ConfigEnum.telegram_webproxy_enable, True)
    add_config_if_not_exist(ConfigEnum.telegram_base_path, hutils.random.get_random_string(7, 15))


def _v168(child_id):
    """Admins are soft-deleted now: rows from before have NULL in admin_user.deleted (users got theirs in _v140)."""
    execute("UPDATE admin_user SET deleted=0 WHERE deleted IS NULL")


def _v167(child_id):
    """Nodes read users and admins from the parent in the order they changed (hutils/node/sync_feed.py)."""
    execute("CREATE INDEX ix_user_lmt_id ON user (last_modified_time, id)")
    execute("CREATE INDEX ix_admin_user_lmt_id ON admin_user (last_modified_time, id)")
    add_config_if_not_exist(ConfigEnum.parent_sync_cursor, "", child_id)


def _v163(child_id):
    """Telegram / ShadowTLS / SS FakeTLS fake domains also live as domain rows (fake_mode telegram / shadowtls / ssfaketls)."""
    from hiddifypanel.panel.fake_proxy_domains import sync_all_configs_to_domains

    sync_all_configs_to_domains(child_id)


def _v162(child_id):
    """Outbounds are shared by all nodes and named by a slug (the ids are local): give old rows a slug, make it unique."""
    from hiddifypanel.proxy_v3.outbounds import sync_builtin_outbounds

    sync_builtin_outbounds(0)
    execute("CREATE UNIQUE INDEX ix_outbound_slug ON outbound (slug)")


def _v156(child_id):
    """User extra params can hold additional configs: no longer limited to 2000 characters."""

    alter_column(User.extra_params)


def _v155(child_id):
    """Outbounds get an order (the last enabled one is the default); WARP is on only when the WARP setting uses it."""
    from hiddifypanel.proxy_v3.outbounds import align_warp_with_setting

    align_warp_with_setting(child_id)


def _v154(child_id):
    """Outbound manager: seed WARP / Direct / Block and carry warp_mode, warp_sites and block_iran_sites over."""
    from hiddifypanel.proxy_v3.outbounds import migrate_legacy_settings

    migrate_legacy_settings(child_id)


def _v153(child_id):

    pass


def _v150(child_id):
    """One domain row per (node, domain name): normalize names and merge duplicates.

    Overlapping node syncs could insert the same domain twice. The oldest row is kept and takes
    over the duplicates' links; empty names (fake-mode domains) may legitimately repeat.
    Runs once for all nodes (remote nodes are not in the per-virtual-child migration loop).
    """
    if child_id != 0:
        return
    from hiddifypanel.models.domain import Domain, normalize_domain_name

    groups: dict[tuple[int, str], list[Domain]] = {}
    for d in Domain.query.order_by(Domain.id).all():
        groups.setdefault((d.child_id, normalize_domain_name(d.domain)), []).append(d)

    merged = 0
    for (_cid, name), rows in groups.items():
        if not name:
            continue
        keep, duplicates = rows[0], rows[1:]
        for dup in duplicates:
            for proxy in list(dup.custom_proxies):
                if proxy not in keep.custom_proxies:
                    keep.custom_proxies.append(proxy)
            for shown in list(dup.show_domains):
                if shown is not keep and shown not in duplicates and shown not in keep.show_domains:
                    keep.show_domains.append(shown)
            Domain.query.filter(Domain.server_domain_id == dup.id).update({"server_domain_id": keep.id}, synchronize_session=False)
            Domain.query.filter(Domain.download_domain_id == dup.id).update({"download_domain_id": keep.id}, synchronize_session=False)
            db.session.delete(dup)
            merged += 1
        db.session.flush()
        if keep.domain != name:
            keep.domain = name
    db.session.commit()
    if merged:
        logger.info(f"Merged {merged} duplicate domain rows")


def _v148(child_id):
    """xhttp proxies without a download layer stored ["direct-valid"] as download modes;
    they follow upload, so mirror the upload modes (else they need xhttp_different_up_down_enable)."""
    from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyTransport

    for proxy in CustomProxy.query.filter(
        CustomProxy.child_id == child_id,
        CustomProxy.transport == CustomProxyTransport.xhttp,
        CustomProxy.download_tls_layer.is_(None),
    ).all():
        proxy.download_domain_modes = list(proxy.domain_modes or [])


def _v146(child_id):
    add_config_if_not_exist(ConfigEnum.xhttp_different_up_down_enable, False, child_id)


def _v144(child_id):
    """AdminUser inherits last_online / last_modified_time from BaseAccount (parent usage sync)."""

    AdminUser.query.update({"last_modified_time": datetime.now(), "last_online": datetime.now()})


def _v142(child_id):
    """Cap how many IPv4/IPv6 addresses are emitted per proxy domain."""
    add_config_if_not_exist(ConfigEnum.max_proxy_ips_per_version, 3, child_id)

    for d in Domain.query.filter(Domain.mode == DomainType.direct, Domain.fake_mode == FakeMode.reality).all():
        d.set_custom_proxies_by_slugs([])

    if core_type := hconfig(ConfigEnum.core_type, child_id):
        if core_type == "singbox":
            add_config_if_not_exist(ConfigEnum.common_proxy_core, "hiddify_core", child_id)
        elif core_type == "xray":
            add_config_if_not_exist(ConfigEnum.common_proxy_core, "xray", child_id)

    add_config_if_not_exist(ConfigEnum.common_proxy_core, "both", child_id)


def _v140(child_id):
    set_hconfig(ConfigEnum.ssfaketls_enable, False)
    set_hconfig(ConfigEnum.dnstt_enable, False)
    add_config_if_not_exist(ConfigEnum.last_users_sync, "0001-01-01 00:00:00", child_id)
    add_config_if_not_exist(ConfigEnum.node_name, f"{socket.gethostname()}-{hashlib.sha256(hconfig(ConfigEnum.unique_id).encode()).hexdigest()[:4]}", child_id)

    execute("UPDATE user SET deleted=0 WHERE deleted IS NULL")

    """Add user.last_modified_time and bump it from add_usage_json."""
    execute("UPDATE user SET last_modified_time=COALESCE(last_online, NOW()) WHERE last_modified_time IS NULL OR last_modified_time < '1971-01-01'")

    add_usage_proc = """
DROP PROCEDURE IF EXISTS add_usage_json;

CREATE PROCEDURE add_usage_json(IN usage_data JSON, IN cur_time DATETIME)
BEGIN
  DECLARE u_id INT DEFAULT NULL;
  DECLARE u_uuid CHAR(36) DEFAULT NULL;
  DECLARE u_usage BIGINT;
  DECLARE done BOOL DEFAULT FALSE;
  DECLARE cur_date DATE;


  DECLARE cur CURSOR FOR
    SELECT  jt.uuid, jt.usage FROM JSON_TABLE(
      usage_data, '$[*]' COLUMNS (
        uuid CHAR(36) PATH '$.uuid', `usage` BIGINT PATH '$.usage')) AS jt;

  DECLARE CONTINUE HANDLER FOR NOT FOUND SET done = TRUE;
  SET cur_date = DATE(cur_time);
  OPEN cur;

  read_loop: LOOP
    FETCH cur INTO  u_uuid, u_usage;
    IF done THEN
      LEAVE read_loop;
    END IF;


    UPDATE `user`
    SET current_usage = current_usage + u_usage,
        last_online = cur_time,
        last_modified_time = cur_time,
        start_date = CASE WHEN start_date IS NULL THEN cur_date ELSE start_date END
    WHERE uuid = u_uuid;


    COMMIT;
  END LOOP;

  CLOSE cur;
END
    """
    db_execute(add_usage_proc, commit=True)
    import secrets

    add_config_if_not_exist(ConfigEnum.master_dns_encrypt_key, secrets.token_hex(32))


def _v133(child_id):
    set_hconfig(ConfigEnum.vless_flow, value="xtls-rprx-vision")
    # Leave encryption unset. A generated key is not in a backup from an older panel, so Xray
    # stays activating and those clients cannot connect. _v186 clears keys already written.
    set_hconfig(ConfigEnum.vless_encryption, "")
    set_hconfig(ConfigEnum.vless_decryption, "none")


def _v130(child_id):
    """Fresh proxy catalog, TLS store, and server IPs (WIP — no incremental migrations)."""
    import secrets

    add_config_if_not_exist(ConfigEnum.anytls_enable, True)
    add_config_if_not_exist(ConfigEnum.dnstt_enable, True)
    add_config_if_not_exist(ConfigEnum.master_dns_encrypt_key, secrets.token_hex(32))
    add_config_if_not_exist(ConfigEnum.path_vless, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_vmess, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_trojan, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_ss, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_grpc, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_tcp, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_http, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_ws, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_httpupgrade, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_xhttp, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.path_naive, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.vless_flow, "")
    add_config_if_not_exist(ConfigEnum.vless_encryption, "")
    add_config_if_not_exist(ConfigEnum.vless_decryption, "")
    add_config_if_not_exist(ConfigEnum.health_secret_path, hutils.random.get_random_string())
    add_config_if_not_exist(ConfigEnum.shared_secret, str(uuid.uuid4()))
    add_config_if_not_exist(ConfigEnum.shadowsocks2022_enable, True)
    add_config_if_not_exist(ConfigEnum.shadowsocks2022_method, "2022-blake3-aes-256-gcm")
    add_config_if_not_exist(ConfigEnum.shadowtls_enable, True)
    add_config_if_not_exist(ConfigEnum.tuic_enable, True)
    add_config_if_not_exist(ConfigEnum.hysteria_enable, True)
    add_config_if_not_exist(ConfigEnum.hysteria_up_mbps, "150")
    add_config_if_not_exist(ConfigEnum.hysteria_down_mbps, "300")
    add_config_if_not_exist(ConfigEnum.ssh_server_enable, True)
    add_config_if_not_exist(ConfigEnum.ssh_use_tls_port, False)
    add_config_if_not_exist(ConfigEnum.wireguard_use_quic_port, False)
    add_config_if_not_exist(ConfigEnum.mieru_enable, True)
    add_config_if_not_exist(ConfigEnum.snell_enable, True)
    add_config_if_not_exist(ConfigEnum.socks_enable, True)
    add_config_if_not_exist(ConfigEnum.common_proxy_core, "both")
    if not hconfig(ConfigEnum.mieru_tcp_ports):
        _p = hutils.random.get_random_unused_port() or 30000
        add_config_if_not_exist(ConfigEnum.mieru_tcp_ports, ",".join(str(_p + i) for i in range(4)))
    if not hconfig(ConfigEnum.mieru_udp_ports):
        _p = hutils.random.get_random_unused_port() or 31000
        add_config_if_not_exist(ConfigEnum.mieru_udp_ports, ",".join(str(_p + i) for i in range(4)))
    add_config_if_not_exist(ConfigEnum.mux_enable, True)
    add_config_if_not_exist(ConfigEnum.mux_padding_enable, False)
    add_config_if_not_exist(ConfigEnum.mux_brutal_enable, False)
    add_config_if_not_exist(ConfigEnum.mux_brutal_up_mbps, "100")
    add_config_if_not_exist(ConfigEnum.mux_brutal_down_mbps, "100")
    if not hconfig(ConfigEnum.ssh_host_rsa_pk):
        keys = hutils.crypto.generate_ssh_host_keys()
        add_config_if_not_exist(ConfigEnum.ssh_host_rsa_pk, keys["rsa"]["pk"])
        add_config_if_not_exist(ConfigEnum.ssh_host_rsa_pub, keys["rsa"]["pub"])
        add_config_if_not_exist(ConfigEnum.ssh_host_ed25519_pk, keys["ed25519"]["pk"])
        add_config_if_not_exist(ConfigEnum.ssh_host_ed25519_pub, keys["ed25519"]["pub"])
        add_config_if_not_exist(ConfigEnum.ssh_host_ecdsa_pk, keys["ecdsa"]["pk"])
        add_config_if_not_exist(ConfigEnum.ssh_host_ecdsa_pub, keys["ecdsa"]["pub"])

    seed_proxy_catalog(child_id, refresh_builtin_base_configs=True)
    sync_builtin_presets(child_id)
    try:
        import_legacy_certificates(child_id)
    except Exception as exc:
        logger.warning("TLS store sync skipped during _v130: {}", exc)
    try:
        sync_server_ips(child_id)
    except Exception as exc:
        logger.warning("Server IP sync skipped during _v130: {}", exc)
    logger.info("WIP proxy stack v130: fresh tables, catalog, TLS and server IPs")


def _v119(child_id):
    set_hconfig(ConfigEnum.dnstt_resolvers, "8.8.8.8:53,8.8.4.4:53,auto")


def _v118(child_id):
    alter_column(Domain.extra_params)
    key_pair = hutils.crypto.generate_x25519_keys(False)
    add_config_if_not_exist(ConfigEnum.dnstt_private_key, key_pair["private_key"])
    add_config_if_not_exist(ConfigEnum.dnstt_public_key, key_pair["public_key"])


def _v116(child_id):
    set_hconfig(ConfigEnum.dnstt_enable, True)
    set_hconfig(ConfigEnum.dnstt_resolvers, "8.8.8.8:53,8.8.4.4:53")
    db.session.bulk_save_objects(
        [
            Proxy(
                l3=ProxyL3.custom,
                transport=ProxyTransport.custom,
                cdn="direct",
                proto=ProxyProto.dnstt,
                enable=True,
                name="DNSTT",
            ),
        ]
    )


def _v115(child_id):
    set_hconfig(ConfigEnum.additional_configs_urls, "")
    set_hconfig(ConfigEnum.additional_configs_singbox, "")
    set_hconfig(ConfigEnum.additional_configs_xrayjson, "")


def _v114(child_id):
    db.session.bulk_save_objects(
        [
            Proxy(
                l3=ProxyL3.tls_h2_h1,
                transport=ProxyTransport.custom,
                cdn=ProxyCDN.relay,
                proto=ProxyProto.naive,
                enable=True,
                name="NaiveTLS",
            ),
            Proxy(
                l3=ProxyL3.h3_quic,
                transport=ProxyTransport.custom,
                cdn=ProxyCDN.relay,
                proto=ProxyProto.naive,
                enable=True,
                name="NaiveQuic",
            ),
            Proxy(
                l3=ProxyL3.custom,
                transport=ProxyTransport.tcp,
                cdn=ProxyCDN.relay,
                proto=ProxyProto.mieru,
                enable=True,
                name="MieruTCP",
            ),
            Proxy(
                l3=ProxyL3.custom,
                transport=ProxyTransport.udp,
                cdn=ProxyCDN.relay,
                proto=ProxyProto.mieru,
                enable=True,
                name="MieruUDP",
            ),
        ]
    )


def _v113(child_id):
    set_hconfig(ConfigEnum.telegram_lib, "telemt")


def _v111(child_id):
    set_hconfig(ConfigEnum.path_naive, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.naive_port, hutils.random.get_random_unused_port())

    set_hconfig(ConfigEnum.h2_enable, True)

    add_config_if_not_exist(ConfigEnum.naive_enable, True)
    add_config_if_not_exist(ConfigEnum.mieru_enable, True)

    if p := hutils.random.get_random_unused_port():
        set_hconfig(ConfigEnum.mieru_tcp_ports, ",".join([f"{p + i}" for i in range(4)]))
    if p := hutils.random.get_random_unused_port():
        set_hconfig(ConfigEnum.mieru_udp_ports, ",".join([f"{p + i}" for i in range(4)]))

    db.session.bulk_save_objects(
        [
            Proxy(
                l3=ProxyL3.tls_h2_h1,
                transport=ProxyTransport.custom,
                cdn="direct",
                proto=ProxyProto.naive,
                enable=True,
                name="NaiveTLS",
            ),
            Proxy(
                l3=ProxyL3.h3_quic,
                transport=ProxyTransport.custom,
                cdn="direct",
                proto=ProxyProto.naive,
                enable=True,
                name="NaiveQuic",
            ),
            Proxy(
                l3=ProxyL3.custom,
                transport=ProxyTransport.tcp,
                cdn="direct",
                proto=ProxyProto.mieru,
                enable=True,
                name="MieruTCP",
            ),
            Proxy(
                l3=ProxyL3.custom,
                transport=ProxyTransport.udp,
                cdn="direct",
                proto=ProxyProto.mieru,
                enable=True,
                name="MieruUDP",
            ),
        ]
    )
    add_config_if_not_exist(ConfigEnum.tls_fragment_packets, "tlshello")
    add_config_if_not_exist(ConfigEnum.mieru_handshake, MieruHandshake.HANDSHAKE_NO_WAIT)
    add_config_if_not_exist(ConfigEnum.mieru_multiplexing, MieruMultiplexing.MULTIPLEXING_HIGH)
    add_config_if_not_exist(ConfigEnum.tls_ech_enable, False)


def _v108(child_id):
    Domain.query.filter(Domain.mode == "auto_cdn_ip").update({"mode": "cdn", "resolve_ip": True})


def _v107(child_id):
    # set_hconfig(ConfigEnum.core_type,'xray') # disable singbox core temporary
    execute("UPDATE proxy SET params = '{}' WHERE params is NULL;")


def _v106(child_id):
    set_hconfig(ConfigEnum.use_ip_in_config, True)

    if rport := hconfig(ConfigEnum.reality_port):
        set_hconfig(ConfigEnum.special_port, rport)
    StrConfig.query.filter(StrConfig.key == ConfigEnum.reality_port).delete()
    set_hconfig(ConfigEnum.default_useragent_string, hutils.network.get_random_user_agent())
    set_hconfig(ConfigEnum.h2_enable, False)
    # db.session.bulk_save_objects(get_proxy_rows_v1())


def _v101(child_id):
    add_config_if_not_exist(ConfigEnum.path_xhttp, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.xhttp_enable, False)


def _v97(child_id):
    keys = hutils.crypto.generate_ssh_host_keys()
    # set_hconfig(ConfigEnum.ssh_host_dsa_pk, keys['dsa']['pk'])
    # set_hconfig(ConfigEnum.ssh_host_dsa_pub, keys['dsa']['pub'])
    set_hconfig(ConfigEnum.ssh_host_rsa_pk, keys["rsa"]["pk"])
    set_hconfig(ConfigEnum.ssh_host_rsa_pub, keys["rsa"]["pub"])
    set_hconfig(ConfigEnum.ssh_host_ed25519_pk, keys["ed25519"]["pk"])
    set_hconfig(ConfigEnum.ssh_host_ed25519_pub, keys["ed25519"]["pub"])
    set_hconfig(ConfigEnum.ssh_host_ecdsa_pk, keys["ecdsa"]["pk"])
    set_hconfig(ConfigEnum.ssh_host_ecdsa_pub, keys["ecdsa"]["pub"])

    for a in AdminUser.query.all():
        a.password = ""
    for a in User.query.all():
        a.password = ""


def _v96(child_id):
    from sqlalchemy import func

    result = (
        db.session.query(DailyUsage.child_id, DailyUsage.admin_id, DailyUsage.date, func.max(DailyUsage.online).label("online"), func.sum(DailyUsage.usage).label("usage"), func.count(DailyUsage.usage).label("count"))
        .group_by(DailyUsage.child_id, DailyUsage.admin_id, DailyUsage.date)
        .all()
    )

    for r in result:
        if r.count > 1:
            # Delete existing records for this group
            db.session.query(DailyUsage).filter(
                DailyUsage.child_id == r.child_id,
                DailyUsage.admin_id == r.admin_id,
                DailyUsage.date == r.date,
            ).delete()

            # Add the aggregated record
            new_record = DailyUsage(
                child_id=r.child_id,
                admin_id=r.admin_id,
                date=r.date,
                online=r.online,
                usage=r.usage,
            )
            db.session.add(new_record)

    # Commit the changes to the database
    db.session.commit()


def _v94(child_id):
    set_hconfig(ConfigEnum.wireguard_noise_trick, "0-0")


def _v93(child_id):
    set_hconfig(ConfigEnum.quic_enable, True)
    set_hconfig(ConfigEnum.xhttp_enable, True)


# def _v92(child_id):
#     db.session.bulk_save_objects(get_proxy_rows_v1())


def _v89(child_id):
    set_hconfig(ConfigEnum.path_xhttp, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.xhttp_enable, False)
    pass


def _v86(child_id):
    set_hconfig(ConfigEnum.hiddifycli_enable, True)


def _v85(child_id):
    set_hconfig(ConfigEnum.sub_full_singbox_enable, True)
    set_hconfig(ConfigEnum.sub_singbox_ssh_enable, True)
    set_hconfig(ConfigEnum.sub_full_xray_json_enable, True)
    set_hconfig(ConfigEnum.sub_full_links_enable, True)
    set_hconfig(ConfigEnum.sub_full_links_b64_enable, True)
    set_hconfig(ConfigEnum.sub_full_clash_enable, True)
    set_hconfig(ConfigEnum.sub_full_clash_meta_enable, True)


def _v84(child_id):
    # the 2022-blake3-chacha20-poly1305 encryption method doesn't support multiuser config
    if hconfig(ConfigEnum.shadowsocks2022_method) == "2022-blake3-chacha20-poly1305":
        set_hconfig(ConfigEnum.shadowsocks2022_method, "2022-blake3-aes-256-gcm")


def _v83(child_id):
    set_hconfig(ConfigEnum.log_level, LogLevel.CRITICAL)


def _v82(child_id):
    set_hconfig(ConfigEnum.vless_enable, True)
    set_hconfig(ConfigEnum.trojan_enable, False)
    set_hconfig(ConfigEnum.reality_enable, False)
    set_hconfig(ConfigEnum.tcp_enable, True)
    set_hconfig(ConfigEnum.quic_enable, False)
    set_hconfig(ConfigEnum.xtls_enable, False)
    set_hconfig(ConfigEnum.h2_enable, True)


# def _v80(child_id):
#     set_hconfig(ConfigEnum.parent_domain, "")
#     set_hconfig(ConfigEnum.parent_admin_proxy_path, "")


def _v79(child_id):
    set_hconfig(ConfigEnum.panel_mode, PanelMode.standalone)


def _v78(child_id):
    # equalize panel unique id and root child unique id
    root_child_unique_id = Child.query.filter(Child.name == "Root").first().unique_id
    set_hconfig(ConfigEnum.unique_id, root_child_unique_id)


def _v77(child_id):
    pass


def _v75(child_id):
    for u in User.query.all():
        hutils.model.gen_wg_keys(u)


def _v74(child_id):
    set_hconfig(ConfigEnum.ws_enable, False)
    set_hconfig(ConfigEnum.grpc_enable, True)
    set_hconfig(ConfigEnum.httpupgrade_enable, True)
    set_hconfig(ConfigEnum.shadowsocks2022_port, hutils.random.get_random_unused_port())
    set_hconfig(ConfigEnum.shadowsocks2022_method, "2022-blake3-aes-256-gcm")
    set_hconfig(ConfigEnum.shadowsocks2022_enable, False)
    set_hconfig(ConfigEnum.path_httpupgrade, hutils.random.get_random_string(7, 15))
    # db.session.bulk_save_objects(get_proxy_rows_v1())


def _v71(child_id):
    add_config_if_not_exist(ConfigEnum.tuic_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.hysteria_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.ssh_server_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.wireguard_port, hutils.random.get_random_unused_port())


def _v70(child_id):
    Domain.query.filter(Domain.child_id != 0).delete()
    StrConfig.query.filter(StrConfig.child_id != 0).delete()
    BoolConfig.query.filter(BoolConfig.child_id != 0).delete()
    Proxy.query.filter(Proxy.child_id != 0).delete()
    Child.query.filter(Child.id != 0).delete()

    child = Child.by_id(0)
    child.unique_id = str(uuid.uuid4())
    child.type = ChildMode.virtual


# using child_id in lower version is not needed as it is introduced in v70


def _v69():
    # db.session.bulk_save_objects(get_proxy_rows_v1())
    add_config_if_not_exist(ConfigEnum.wireguard_enable, True)
    add_config_if_not_exist(ConfigEnum.wireguard_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.wireguard_ipv4, "10.90.0.1")
    add_config_if_not_exist(ConfigEnum.wireguard_ipv6, "fd42:42:90::1")
    wg_pk, wg_pub, _ = hutils.crypto.get_wg_private_public_psk_pair()
    add_config_if_not_exist(ConfigEnum.wireguard_private_key, wg_pk)
    add_config_if_not_exist(ConfigEnum.wireguard_public_key, wg_pub)
    for u in User.query.all():
        u.wg_pk, u.wg_pub, u.wg_psk = hutils.crypto.get_wg_private_public_psk_pair()


def _v65():
    add_config_if_not_exist(ConfigEnum.mux_enable, False)
    add_config_if_not_exist(ConfigEnum.mux_protocol, "smux")
    add_config_if_not_exist(ConfigEnum.mux_max_connections, "4")
    add_config_if_not_exist(ConfigEnum.mux_min_streams, "4")
    add_config_if_not_exist(ConfigEnum.mux_max_streams, "0")
    add_config_if_not_exist(ConfigEnum.mux_padding_enable, False)
    add_config_if_not_exist(ConfigEnum.mux_brutal_enable, False)
    add_config_if_not_exist(ConfigEnum.mux_brutal_up_mbps, "100")
    add_config_if_not_exist(ConfigEnum.mux_brutal_down_mbps, "100")


def _v63():
    add_config_if_not_exist(ConfigEnum.hysteria_enable, True)
    add_config_if_not_exist(ConfigEnum.hysteria_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.hysteria_obfs_enable, True)
    add_config_if_not_exist(ConfigEnum.hysteria_up_mbps, "150")
    add_config_if_not_exist(ConfigEnum.hysteria_down_mbps, "300")


def _v62():
    add_config_if_not_exist(ConfigEnum.tls_fragment_enable, False)
    add_config_if_not_exist(ConfigEnum.tls_fragment_size, "10-100")
    add_config_if_not_exist(ConfigEnum.tls_fragment_sleep, "50-200")
    add_config_if_not_exist(ConfigEnum.tls_mixed_case, False)
    add_config_if_not_exist(ConfigEnum.tls_padding_enable, False)
    add_config_if_not_exist(ConfigEnum.tls_padding_length, "50-200")


def _v61():
    execute("ALTER TABLE user MODIFY COLUMN username VARCHAR(100);")
    execute("ALTER TABLE user MODIFY COLUMN password VARCHAR(100);")


def _v60():
    add_config_if_not_exist(ConfigEnum.proxy_path_admin, hutils.random.get_random_string())
    add_config_if_not_exist(ConfigEnum.proxy_path_client, hutils.random.get_random_string())


def _v59():
    # set user model username and password
    for u in User.query.all():
        hutils.model.gen_username(u)
        # hutils.model.gen_password(u)

    # set admin model username and password
    for a in AdminUser.query.all():
        hutils.model.gen_username(a)
        # hutils.model.gen_password(a)


def _v57():
    add_config_if_not_exist(ConfigEnum.warp_sites, "")


def _v56():
    set_hconfig(ConfigEnum.special_port, hutils.random.get_random_unused_port())


def _v55():
    tuic_port = hutils.random.get_random_unused_port()
    hystria_port = hutils.random.get_random_unused_port()
    set_hconfig(ConfigEnum.tuic_port, tuic_port)
    set_hconfig(ConfigEnum.hysteria_port, hystria_port)
    set_hconfig(ConfigEnum.tuic_enable, True)
    set_hconfig(ConfigEnum.hysteria_enable, True)
    Proxy.query.filter(Proxy.proto.in_(["tuic", "hysteria2", "hysteria"])).delete()
    db.session.add(Proxy(l3="tls", transport="custom", cdn="direct", proto="tuic", enable=True, name="TUIC"))
    db.session.add(Proxy(l3="tls", transport="custom", cdn="direct", proto="hysteria2", enable=True, name="Hysteria2"))


# def _v52():
#     db.session.bulk_save_objects(get_proxy_rows_v1())


def _v51():
    Proxy.query.filter(Proxy.l3.in_([ProxyL3.h3_quic])).delete()


def _v50():
    set_hconfig(ConfigEnum.show_usage_in_sublink, True)


def _v49():

    for u in User.query.all():
        priv, publ = hutils.crypto.get_ed25519_private_public_pair()
        u.ed25519_private_key = priv
        u.ed25519_public_key = publ


def _v48():
    add_config_if_not_exist(ConfigEnum.ssh_server_enable, True)
    set_hconfig(ConfigEnum.ssh_server_enable, True)


def _v47():
    StrConfig.query.filter(StrConfig.key == ConfigEnum.ssh_server_enable).delete()


def _v45():

    if not Proxy.query.filter(Proxy.name == "SSH").first():
        db.session.add(
            Proxy(
                l3="ssh",
                transport="ssh",
                cdn="direct",
                proto="ssh",
                enable=True,
                name="SSH",
            )
        )

    add_config_if_not_exist(ConfigEnum.ssh_server_port, hutils.random.get_random_unused_port())
    add_config_if_not_exist(ConfigEnum.ssh_server_enable, False)


# def _v43():
#     if not (Domain.query.filter(Domain.domain==hconfig(ConfigEnum.domain_fronting_domain)).first()):
#         db.session.add(Domain(domain=hconfig(ConfigEnum.domain_fronting_domain),servernames=hconfig(ConfigEnum.domain_fronting_domain),mode=DomainType.cdn))

# v7.0.0


def _v42():

    keys: list[ConfigEnum] = []  # no fake-domain settings any more: Telegram / ShadowTLS / SS FakeTLS are SNI proxies
    decoy = hconfig(ConfigEnum.decoy_domain)
    domains = [d for d in dict.fromkeys(hutils.network.get_random_domains(len(keys) + 1)) if d != decoy]
    domains += hutils.network.random_fake_sites(len(keys), exclude={decoy, *domains})  # OONI returned too few
    for k, domain in zip(keys, domains):
        if not hconfig(k):
            add_config_if_not_exist(k, domain)


def _v41():
    add_config_if_not_exist(ConfigEnum.core_type, "xray")
    if not (Domain.query.filter(Domain.domain == hconfig(ConfigEnum.reality_fallback_domain)).first()):
        db.session.add(
            Domain(
                domain=hconfig(ConfigEnum.reality_fallback_domain),
                servernames=hconfig(ConfigEnum.reality_server_names),
                mode=DomainType.direct,
                fake_mode=FakeMode.reality,
            )
        )


def _v38():
    add_config_if_not_exist(ConfigEnum.dns_server, "1.1.1.1")
    add_config_if_not_exist(ConfigEnum.warp_mode, "all" if hconfig(ConfigEnum.warp_enable) else "disable")
    add_config_if_not_exist(ConfigEnum.warp_plus_code, "")


# def _v34():
#     add_config_if_not_exist(ConfigEnum.show_usage_in_sublink, True)


def _v33():
    Proxy.query.filter(Proxy.l3 == ProxyL3.reality).delete()
    _v31()


def _v31():
    add_config_if_not_exist(ConfigEnum.reality_short_ids, uuid.uuid4().hex[0 : random.randint(1, 8) * 2])
    key_pair = hutils.crypto.generate_x25519_keys()
    add_config_if_not_exist(ConfigEnum.reality_private_key, key_pair["private_key"])
    add_config_if_not_exist(ConfigEnum.reality_public_key, key_pair["public_key"])
    # db.session.bulk_save_objects(get_proxy_rows_v1())
    if not (AdminUser.query.filter(AdminUser.id == 1).first()):
        db.session.add(
            AdminUser(
                id=1,
                uuid=hconfig(ConfigEnum.admin_secret),
                name="Owner",
                mode=AdminMode.super_admin,
                comment="",
            )
        )
        execute("update admin_user set id=1 where name='owner'")
    reality_domain = hutils.network.pick_reality_friendly_domain("yahoo.com")
    add_config_if_not_exist(ConfigEnum.reality_fallback_domain, reality_domain)
    add_config_if_not_exist(ConfigEnum.reality_server_names, reality_domain)

    # add_config_if_not_exist(ConfigEnum.cloudflare, "")


def _v27():
    # add_config_if_not_exist(ConfigEnum.cloudflare, "")
    set_hconfig(ConfigEnum.netdata, False)


def _v26():
    add_config_if_not_exist(ConfigEnum.cloudflare, "")
    add_config_if_not_exist(ConfigEnum.country, "ir")
    add_config_if_not_exist(ConfigEnum.parent_panel, "")
    add_config_if_not_exist(ConfigEnum.is_parent, False)
    # add_config_if_not_exist(ConfigEnum.license, "")


# def _v21():
#     db.session.bulk_save_objects(get_proxy_rows_v1())


def _v20():
    if hconfig(ConfigEnum.domain_fronting_domain):
        fake_domains = [hconfig(ConfigEnum.domain_fronting_domain)]

        direct_domain = Domain.query.filter(Domain.mode in [DomainType.direct, DomainType.relay]).first()
        if direct_domain:
            direct_host = direct_domain.domain
        else:
            direct_host = hutils.network.get_ip_str(4)

        for fd in fake_domains:
            if not Domain.query.filter(Domain.domain == fd).first():
                db.session.add(
                    Domain(
                        domain=fd,
                        mode="fake",
                        alias="moved from domain fronting",
                        cdn_ip=direct_host,
                    )
                )


def _v19():
    set_hconfig(ConfigEnum.path_trojan, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_vless, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_vmess, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_ss, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_grpc, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_tcp, hutils.random.get_random_string(7, 15))
    set_hconfig(ConfigEnum.path_ws, hutils.random.get_random_string(7, 15))
    add_config_if_not_exist(ConfigEnum.tuic_enable, False)
    add_config_if_not_exist(ConfigEnum.shadowtls_enable, False)
    add_config_if_not_exist(ConfigEnum.utls, "chrome")
    add_config_if_not_exist(ConfigEnum.telegram_bot_token, "")
    add_config_if_not_exist(ConfigEnum.package_mode, "release")


# def _v17():
#     for u in User.query.all():
#         if u.expiry_time:
#             if not u.package_days:
#                 if not u.last_reset_time:
#                     u.package_days = (u.expiry_time - datetime.date.today()).days
#                     u.start_date = datetime.date.today()
#                 else:
#                     u.package_days = (u.expiry_time - u.last_reset_time).days
#                     u.start_date = u.last_reset_time
#             u.expiry_time = None


def _default_domains() -> list[str]:
    """This server's own names for a first setup: its IPv4 and <IPv4>.sslip.io, or <IPv6>.sslip.io when it has no IPv4
    (an IPv6-only server). None when no public IP is found: str(None) made the domains "none" and "none.sslip.io",
    which can never get a certificate."""
    if ip4 := hutils.network.get_ip_str(4):
        return [ip4, f"{ip4}.sslip.io"]
    if ip6 := hutils.network.get_ip(6):
        return [f"{ip6.exploded.replace(':', '-')}.sslip.io"]
    return []


def _v1():
    # rnd_domains = hutils.network.get_random_domains(5)

    data = [
        StrConfig(key=ConfigEnum.db_version, value=1),
        User(name="default", usage_limit_GB=3000, package_days=3650, mode=UserMode.weekly),
        *[Domain(domain=name, mode=DomainType.direct) for name in _default_domains()],
        StrConfig(key=ConfigEnum.admin_secret, value=uuid.uuid4()),
        StrConfig(key=ConfigEnum.http_ports, value="80"),
        StrConfig(key=ConfigEnum.tls_ports, value="443"),
        BoolConfig(key=ConfigEnum.first_setup, value=True),
        StrConfig(key=ConfigEnum.decoy_domain, value=hutils.network.get_random_decoy_domain()),
        StrConfig(key=ConfigEnum.proxy_path, value=hutils.random.get_random_string()),
        BoolConfig(key=ConfigEnum.firewall, value=False),
        BoolConfig(key=ConfigEnum.netdata, value=True),
        StrConfig(key=ConfigEnum.lang, value="en"),
        BoolConfig(key=ConfigEnum.block_iran_sites, value=True),
        BoolConfig(key=ConfigEnum.allow_invalid_sni, value=True),
        BoolConfig(key=ConfigEnum.kcp_enable, value=False),
        StrConfig(key=ConfigEnum.kcp_ports, value="88"),
        BoolConfig(key=ConfigEnum.auto_update, value=os.environ.get("HIDDIFY_DISABLE_UPDATE", "").lower() not in {"1", "true"}),
        BoolConfig(key=ConfigEnum.speed_test, value=True),
        BoolConfig(key=ConfigEnum.only_ipv4, value=False),
        BoolConfig(key=ConfigEnum.vmess_enable, value=True),
        BoolConfig(key=ConfigEnum.http_proxy_enable, value=True),
        StrConfig(key=ConfigEnum.shared_secret, value=str(uuid.uuid4())),
        BoolConfig(
            key=ConfigEnum.telegram_enable, value=False
        ),  # StrConfig(key=ConfigEnum.telegram_secret,value=uuid.uuid4().hex), StrConfig(key=ConfigEnum.telegram_adtag, value=""), StrConfig(key=ConfigEnum.telegram_fakedomain, value=rnd_domains[1]), BoolConfig(key=ConfigEnum.ssfaketls_enable, value=False), # StrConfig(key=ConfigEnum.ssfaketls_secret,value=str(uuid.uuid4())), StrConfig(key=ConfigEnum.ssfaketls_fakedomain, value=rnd_domains[2]), BoolConfig(key=ConfigEnum.shadowtls_enable, value=False), # StrConfig(key=ConfigEnum.shadowtls_secret,value=str(uuid.uuid4())), StrConfig(key=ConfigEnum.shadowtls_fakedomain, value=rnd_domains[3]),
        BoolConfig(key=ConfigEnum.ssr_enable, value=False),  # StrConfig(key=ConfigEnum.ssr_secret,value=str(uuid.uuid4())), StrConfig(key=ConfigEnum.ssr_fakedomain, value=rnd_domains[4]),
        # BoolConfig(key=ConfigEnum.tuic_enable, value=False), # StrConfig(key=ConfigEnum.tuic_port, value=3048),
        BoolConfig(key=ConfigEnum.domain_fronting_tls_enable, value=False),
        BoolConfig(key=ConfigEnum.domain_fronting_http_enable, value=False),
        StrConfig(key=ConfigEnum.domain_fronting_domain, value=""),
        # Block BitTorrent: off on a new install (the admin turns it on when the datacenter forbids torrent); _v192 gives
        # it on only to a server updated from a panel older than the setting, whose Xray always blocked BitTorrent
        BoolConfig(key=ConfigEnum.torrent_block, value=False),
        # *get_proxy_rows_v1(),
    ]
    # fake_domains=['speedtest.net']
    # for fd in fake_domains:
    #     if not Domain.query.filter(Domain.domain==fd).first():
    #         db.session.add(Domain(domain=fd,mode='fake',alias='fake domain',cdn_ip=external_ip))
    db.session.bulk_save_objects(data)


def _v7():
    try:
        Proxy.query.filter(Proxy.name == "tls XTLS direct trojan").delete()
        Proxy.query.filter(Proxy.name == "tls XTLSVision direct trojan").delete()
    except BaseException:
        pass
    add_config_if_not_exist(ConfigEnum.telegram_lib, "erlang")
    add_config_if_not_exist(ConfigEnum.admin_lang, hconfig(ConfigEnum.lang))
    add_config_if_not_exist(ConfigEnum.branding_title, "")
    add_config_if_not_exist(ConfigEnum.branding_site, "")
    add_config_if_not_exist(ConfigEnum.branding_freetext, "")
    add_config_if_not_exist(ConfigEnum.v2ray_enable, False)
    add_config_if_not_exist(ConfigEnum.is_parent, False)
    add_config_if_not_exist(ConfigEnum.parent_panel, "")
    add_config_if_not_exist(ConfigEnum.unique_id, str(uuid.uuid4()))


def _v9():
    # add_column(User.mode)
    # add_column(User.comment)
    try:
        for u in User.query.all():
            u.mode = UserMode.monthly if u.monthly else UserMode.no_reset
    except BaseException:
        pass


def _v10():
    all_configs = get_hconfigs()
    execute("ALTER TABLE `str_config` RENAME TO `str_config_old`")
    execute("ALTER TABLE `bool_config` RENAME TO `bool_config_old`")
    # db.create_all()
    rows = []
    for c, v in all_configs.items():
        if c.type == bool:
            rows.append(BoolConfig(key=c, value=v, child_id=0))
        else:
            rows.append(StrConfig(key=c, value=v, child_id=0))

    db.session.bulk_save_objects(rows)


def get_proxy_rows_v1():
    rows = list(
        make_proxy_rows(
            [
                "h2 direct vless",
                # "XTLS direct vless",
                "WS direct vless",
                "WS direct trojan",
                "WS direct vmess",
                "httpupgrade direct vless",
                # "httpupgrade direct trojan",
                "httpupgrade direct vmess",
                "xhttp direct vless",
                # "xhttp direct trojan",
                "xhttp direct vmess",
                "tcp direct vless",
                "tcp direct trojan",
                "tcp direct vmess",
                "grpc direct vless",
                "grpc direct trojan",
                "grpc direct vmess",
                "faketls direct ss",
                "WS direct v2ray",
                "h2 relay vless",
                # "XTLS relay vless",
                "WS relay vless",
                "WS relay trojan",
                "WS relay vmess",
                "httpupgrade relay vless",
                # "httpupgrade relay trojan",
                "httpupgrade relay vmess",
                "xhttp relay vless",
                # "xhttp relay trojan",
                "xhttp relay vmess",
                "tcp relay vless",
                "tcp relay trojan",
                "tcp relay vmess",
                "grpc relay vless",
                "grpc relay trojan",
                "grpc relay vmess",
                "faketls relay ss",
                "WS relay v2ray",
                # "restls1_2 direct ss",
                # "restls1_3 direct ss",
                # "tcp direct ssr",
                "WS CDN v2ray",
                "WS CDN vless",
                "WS CDN trojan",
                "WS CDN vmess",
                "httpupgrade CDN vless",
                # "httpupgrade CDN trojan",
                "httpupgrade CDN vmess",
                "xhttp CDN vless",
                # "xhttp CDN trojan",
                "xhttp CDN vmess",
                "grpc CDN vless",
                "grpc CDN trojan",
                "grpc CDN vmess",
            ]
        )
    )
    rows.append(Proxy(l3=ProxyL3.custom, transport=ProxyTransport.shadowsocks, cdn="direct", proto="shadowsocks", enable=True, name="ShadowSocks2022"))
    rows.append(Proxy(l3=ProxyL3.custom, transport=ProxyTransport.shadowsocks, cdn="relay", proto="shadowsocks", enable=True, name="ShadowSocks2022 Relay"))

    rows.append(Proxy(l3=ProxyL3.tls, transport=ProxyTransport.shadowtls, cdn="direct", proto="shadowsocks", enable=True, name="ShadowTLS"))
    rows.append(Proxy(l3=ProxyL3.tls, transport=ProxyTransport.shadowtls, cdn="relay", proto="shadowsocks", enable=True, name="ShadowTLS Relay"))
    rows.append(Proxy(l3="ssh", transport="ssh", cdn="direct", proto="ssh", enable=True, name="SSH"))
    rows.append(Proxy(l3="ssh", transport=ProxyTransport.ssh, cdn=ProxyCDN.relay, proto=ProxyProto.ssh, enable=True, name="SSH Relay"))

    rows.append(Proxy(l3="tls", transport="custom", cdn="direct", proto="tuic", enable=True, name="TUIC"))
    rows.append(Proxy(l3="tls", transport="custom", cdn="relay", proto="tuic", enable=True, name="TUIC Relay"))
    rows.append(Proxy(l3="tls", transport="custom", cdn="direct", proto="hysteria2", enable=True, name="Hysteria2"))
    rows.append(Proxy(l3="tls", transport="custom", cdn="relay", proto="hysteria2", enable=True, name="Hysteria2 Relay"))
    rows.append(Proxy(l3=ProxyL3.udp, transport=ProxyTransport.custom, cdn=ProxyCDN.direct, proto=ProxyProto.wireguard, enable=True, name="WireGuard"))
    rows.append(Proxy(l3=ProxyL3.udp, transport=ProxyTransport.custom, cdn=ProxyCDN.relay, proto=ProxyProto.wireguard, enable=True, name="WireGuard Relay"))
    for p in rows:
        is_exist = (
            Proxy.query.filter(Proxy.name == p.name).first()
            or Proxy.query.filter(
                Proxy.l3 == p.l3,
                Proxy.transport == p.transport,
                Proxy.cdn == p.cdn,
                Proxy.proto == p.proto,
            ).first()
        )
        if not is_exist:
            yield p


def make_proxy_rows(cfgs):
    from hiddifypanel.proxy_v3.template_catalog.proxy_matrix import iter_proxy_combinations

    for combo in iter_proxy_combinations(cfgs):
        yield Proxy(l3=combo.l3, transport=combo.transport, cdn=combo.cdn, proto=combo.proto, enable=combo.enable, name=combo.name, params=combo.params)


def add_config_if_not_exist(key: "ConfigEnum", val: str | int, child_id: int | None = None):
    if child_id is None:
        child_id = Child.current().id

    old_val = hconfig(key, child_id)
    if old_val is None:
        set_hconfig(key, val, child_id)


def add_column(column):
    try:
        column_type = column.type.compile(db.engine.dialect)

        db_execute(f"ALTER TABLE {column.table.name} ADD COLUMN {column.name} {column_type}", commit=True)
    except BaseException:
        pass


def alter_column(column):
    try:
        column_type = column.type.compile(db.engine.dialect)

        db_execute(f"ALTER TABLE {column.table.name} MODIFY COLUMN {column.name} {column_type}", commit=True)
    except BaseException:
        pass


def execute(query: str):
    try:
        return db_execute(query)
    except BaseException as e:
        logger.debug(f"migrating_db: {e}")
        pass


_SKIP_CONFIG_ENUM_KEYS = frozenset({"dbvalues"})


def _config_enum_key_names(*, bool_only: bool | None = None) -> list[str]:
    from hiddifypanel.models.config_enum import config_enum_members

    names: list[str] = []
    for cfg in config_enum_members():
        is_bool = cfg.type is bool
        if bool_only is True and not is_bool:
            continue
        if bool_only is False and is_bool:
            continue
        names.append(cfg.name)
    return names


def _enum_column_values(col) -> list[str]:
    enum_class = col.type.enum_class
    # table_name = col.table.name if hasattr(col.table, "name") else str(col.table)
    # if table_name == "bool_config" and col.name == "key":
    #     return _config_enum_key_names(bool_only=True)
    # if table_name == "str_config" and col.name == "key":
    #     return _config_enum_key_names(bool_only=False)
    # SQLAlchemy Enum(PEP435) persists member *names* (e.g. hiddify_core), not values
    # (hiddify-core). Prefer the dialect enums list so MySQL stays in sync.
    if getattr(col.type, "enums", None):
        return list(col.type.enums)
    return [e.name for e in enum_class]


from hiddifypanel.models.custom_proxy import CustomProxy, CustomProxyClientCore
from hiddifypanel.models.outbound import Outbound

enum_columns = [
    Proxy.l3,
    Proxy.proto,
    Proxy.cdn,
    Proxy.transport,
    User.mode,
    Domain.mode,
    Domain.fake_mode,
    BoolConfig.key,
    StrConfig.key,
    ProxyTemplate.category,
    ProxyTemplate.core,
    CustomProxy.mode,
    CustomProxy.proto,
    CustomProxy.transport,
    CustomProxy.tls_layer,
    CustomProxy.download_tls_layer,
    CustomProxy.server_core,
    CustomProxyClientCore.core,
    Outbound.mode,  # new modes (core_outbound, ...) must be added to the MySQL ENUM too
    User.lang,  # a new panel language (Lang) must be in the accounts' ENUM too, or saving it fails
    AdminUser.lang,
]

# Tables where DELETE of legacy enum rows is unsafe (FK / data loss). Remap instead.
_ENUM_REMAP_ONLY_TABLES = frozenset({"domain", "user", "proxy", "custom_proxy", "custom_proxy_client_core"})

# Known legacy Domain.mode values → current DomainType (side effects applied in _remap_legacy_domain_modes).
_LEGACY_DOMAIN_MODE_REMAP = {
    "old_xtls_direct": "direct",
    "auto_cdn_ip": "cdn",
    "special": "direct",
    "dnstt": "direct",
    "fake": "direct",
    "reality": "direct",
    "special_reality_tcp": "direct",
    "special_reality_grpc": "direct",
    "special_reality_xhttp": "direct",
    "special_reality": "direct",
}

# Simple old→new maps for other columns (applied before shrinking ENUM).
_LEGACY_ENUM_REMAPS: dict[tuple[str, str], dict[str, str]] = {
    ("domain", "mode"): dict(_LEGACY_DOMAIN_MODE_REMAP),
    ("proxy", "proto"): {"ss": "shadowsocks"},
    ("user", "mode"): {"disable": "no_reset"},
}


def _db_enum_values(table_name: str, column_name: str) -> list[str]:
    from sqlalchemy import text

    result = db.session.execute(text(f"SHOW COLUMNS FROM `{table_name}` LIKE '{column_name}'")).fetchall()
    db_values: list[str] = []
    for row in result:
        if "enum" in str(row[1]).lower():
            db_values = row[1].split("(", 1)[1].rsplit(")", 1)[0].split(",")
            break
    return [value.strip().strip("'") for value in db_values if value.strip()]


def _remap_legacy_domain_modes() -> None:
    """Convert removed Domain.mode values in-place (never DELETE domain rows)."""
    # Side-effect remaps first (must run while MySQL ENUM still accepts legacy labels).
    execute("UPDATE domain SET mode='cdn', resolve_ip=1 WHERE mode='auto_cdn_ip'")
    execute("UPDATE domain SET mode='direct', fake_mode='reality' WHERE mode='special'")
    execute("UPDATE domain SET mode='direct', fake_mode='dns' WHERE mode='dnstt'")
    execute("UPDATE domain SET mode='direct' WHERE mode='old_xtls_direct'")
    execute("UPDATE domain SET fake_mode='fake', mode='direct' WHERE mode='fake'")
    execute(
        """UPDATE domain SET fake_mode='reality', mode='direct' WHERE mode IN (
        'reality','special_reality_tcp','special_reality_grpc','special_reality_xhttp','special_reality'
        )"""
    )
    execute("UPDATE domain SET fake_mode='valid' WHERE mode IN ('cdn','worker','sub_link_only') AND (fake_mode IS NULL OR fake_mode='')")


def _default_enum_fallback(table_name: str, column_name: str, current_values: list[str]) -> str:
    defaults = {
        ("domain", "mode"): "direct",
        ("domain", "fake_mode"): "valid",
        ("user", "mode"): "no_reset",
        ("proxy", "proto"): "vless",
        ("proxy", "cdn"): "direct",
        ("proxy", "transport"): "tcp",
        ("proxy", "l3"): "tls",
    }
    preferred = defaults.get((table_name, column_name))
    if preferred and preferred in current_values:
        return preferred
    return current_values[0]


def remove_old_enum_values():

    from sqlalchemy import text

    for col in enum_columns:
        column_name = col.name
        table_name = col.table.name if hasattr(col.table, "name") else str(col.table)
        current_values = _enum_column_values(col)

        result = db.session.execute(text(f"SHOW COLUMNS FROM {table_name} LIKE '{column_name}';")).fetchall()
        db_values: list[str] = []

        for row in result:
            if "enum" in str(row[1]).lower():
                db_values = row[1].split("(", 1)[1].rsplit(")", 1)[0].split(",")
                break
        db_values = [value.strip().strip("'") for value in db_values if value.strip()]

        if should_removed := set(db_values) - set(current_values):
            logger.info(f"Removing enum {table_name}.{column_name}: {should_removed}")
            db_execute_ddl(f"DELETE FROM `{table_name}` WHERE `{column_name}` IN ({','.join([f"'{a}'" for a in should_removed])})")


def add_new_enum_values():

    from sqlalchemy import text

    for col in enum_columns:
        column_name = col.name
        table_name = col.table.name if hasattr(col.table, "name") else str(col.table)
        current_values = _enum_column_values(col)

        result = db.session.execute(text(f"SHOW COLUMNS FROM {table_name} LIKE '{column_name}';")).fetchall()
        db_values: list[str] = []

        for row in result:
            if "enum" in str(row[1]).lower():
                db_values = row[1].split("(", 1)[1].rsplit(")", 1)[0].split(",")
                break
        db_values = [value.strip().strip("'") for value in db_values if value.strip()]

        new_values = set(current_values) - set(db_values)
        if not new_values:
            continue

        merged = sorted(set(db_values) | set(current_values))
        enumstr = ",".join([f"'{a}'" for a in merged])
        logger.info("Expanding enum {}.{} (+{})", table_name, column_name, ",".join(sorted(new_values)))
        db_execute_ddl(f"ALTER TABLE {table_name} MODIFY COLUMN `{column_name}` ENUM({enumstr});")


def current_db_version() -> int:
    """The root panel's db version; 0 when there is none yet (a fresh database). An error on a database that has the
    table is raised: read as 0, it would run every old migration again on live data."""
    from sqlalchemy import inspect
    from sqlalchemy.exc import OperationalError, ProgrammingError

    try:
        rows = db.session.execute(db.text("select child_id, value from str_config where `key`='db_version'")).fetchall()
    except (OperationalError, ProgrammingError):
        db.session.rollback()
        insp = inspect(db.engine)
        if not insp.has_table("str_config"):
            logger.warning("db version not found (a fresh database)")
            return 0
        if "child_id" in {c["name"] for c in insp.get_columns("str_config")}:
            raise  # the table and the column are there: a real error (connection, lock...), not "no version yet"
        # a very old database: str_config has no child_id yet
        rows = [(0, v) for (v,) in db.session.execute(db.text("select value from str_config where `key`='db_version'")).fetchall()]
    root = [v for child_id, v in rows if child_id == 0]
    if root:
        return int(root[0])
    if rows:
        # the version kept only under another child (an old database): the panel is at that version, not at zero
        logger.warning("db version found only for another child; using the highest")
        return max(int(v) for _, v in rows)
    logger.warning("db version not found")
    return 0


def is_db_latest() -> bool:
    return current_db_version() == latest_db_version()


def latest_db_version():
    # Scan above MAX_DB_VERSION too, so a new _vN without a bump still counts.
    for ver in range(MAX_DB_VERSION + 50, 1, -1):
        db_action = sys.modules[__name__].__dict__.get(f"_v{ver}", None)
        if db_action:
            return ver
    return 0


def upgrade_database():
    panel_root = "/opt/hiddify-manager/services/panel/"
    backup_root = f"{panel_root}backup/"
    sqlite_db = f"{panel_root}hiddifypanel.db"
    if not os.path.isdir(backup_root) or len(os.listdir(backup_root)) == 0:
        if os.path.isfile(sqlite_db):
            os.rename(sqlite_db, sqlite_db + ".old")
        logger.info("no backup found...")
        return
    if os.path.isfile(sqlite_db):
        logger.info("Finding Old Version Database... importing configs from latest backup")
        newest_file = max([(f, os.path.getmtime(os.path.join(backup_root, f))) for f in os.listdir(backup_root) if os.path.isfile(os.path.join(backup_root, f))], key=lambda x: x[1])[0]
        with open(f"{backup_root}{newest_file}") as f:
            logger.info(f"importing configs from {newest_file}")
            json_data = json.load(f)
            from hiddifypanel.panel import hiddify

            hiddify.set_db_from_json(
                json_data,
                set_users=True,
                set_domains=True,
                remove_domains=True,
                remove_users=True,
                set_settings=True,
                override_unique_id=True,
                set_admins=True,
                override_root_admin=True,
                override_child_unique_id=True,
                replace_owner_admin=True,
            )
            db_version = int([d["value"] for d in json_data["hconfigs"] if d["key"] == "db_version"][0])
            os.rename(sqlite_db, sqlite_db + ".old")
            set_hconfig(ConfigEnum.db_version, db_version, commit=True)

        logger.info("Upgrading to the new dataset succuess.")


def ensure_root_child() -> Child:
    """This panel's own row in `child` (id 0), created when missing (a fresh database). Settings are stored per child, so
    anything that reads or writes one (hconfig, Child.current()) needs it first."""
    child = Child.by_id(0)
    if child is None:
        tmp_uuid = str(uuid.uuid4())
        db.session.add(Child(id=0, unique_id=tmp_uuid, name="Root", node_base_url=""))
        db.session.commit()
        db_execute(f"update child set id=0 where unique_id='{tmp_uuid}'", commit=True)
        child = Child.by_id(0)
    return child


class _InitLock:
    """One process migrates at a time (the panel service, `init-db` and the installer's other commands all start the
    app while installing): a MySQL named lock, per database (panels sharing an external server do not wait for each
    other); nothing on other databases (tests). A long upgrade is waited for (30 minutes), not failed after a few."""

    WAIT_S = 1800

    def __enter__(self):
        self.conn = None
        if db.engine.dialect.name not in ("mysql", "mariadb"):
            return self
        self.name = f"hiddify_init_db:{db.engine.url.database}"[:64]
        # its own connection: a named lock belongs to the connection that took it, and the session's connection can
        # change at every commit (released elsewhere, the lock would stay taken)
        conn = db.engine.connect()
        try:
            got = conn.execute(db.text("SELECT GET_LOCK(:n, 0)"), {"n": self.name}).scalar()
            if got != 1:
                logger.info("another process is migrating the database: waiting for it")
                got = conn.execute(db.text("SELECT GET_LOCK(:n, :t)"), {"n": self.name, "t": self.WAIT_S}).scalar()
            if got != 1:
                raise RuntimeError(f"another process kept the database migration lock for {self.WAIT_S // 60} minutes")
        except BaseException:
            conn.invalidate()  # drop it (with any lock it may hold), never back to the pool
            raise
        self.conn = conn
        return self

    def __exit__(self, *exc):
        if self.conn is None:
            return False
        try:
            self.conn.execute(db.text("SELECT RELEASE_LOCK(:n)"), {"n": self.name})
            self.conn.close()
        except BaseException as e:
            logger.warning(f"releasing the migration lock: {e}")
            self.conn.invalidate()  # closing the connection frees the lock; never back to the pool holding it
        return False


def init_db():

    # WIP proxy reset: use `flask reset-wip-proxy-db` then restart — not on every boot.
    # _drop_wip_proxy_tables()
    # set_hconfig(ConfigEnum.db_version, 172, commit=True)
    if current_db_version() >= latest_db_version():
        return _up_to_date()
    # end the read's transaction before waiting: an open one holds a metadata lock on str_config, which the process
    # migrating (holding the lock) must alter
    db.session.rollback()
    with _InitLock():
        # read again under the lock: another process may have just finished the migration
        db_version = current_db_version()
        if db_version >= latest_db_version():
            return _up_to_date()
        return _migrate_all(db_version)


def _up_to_date():
    # Nothing to migrate, but the two roles still hold: db_version may have passed 214 through another migration first
    # (a cheap query once done).
    one_super_admin()
    db.session.commit()


def _migrate_all(db_version: int):
    from sqlalchemy import inspect

    # a fresh database (no table at all): create_all builds today's schema, so migrate()'s fixes for old schemas are
    # skipped; a database with any table (even one that lost str_config) gets them all
    fresh = not inspect(db.engine).get_table_names()
    db.create_all()

    cache.invalidate_all_cached_functions()
    migrate(db_version, fresh=fresh)

    child = Child.by_id(0)  # created by migrate()
    child.mode = ChildMode.virtual
    # if db_version < 69:
    #     _v70(0)

    db.session.commit()

    for child in Child.query.filter(Child.mode == ChildMode.virtual).all():
        g.child = child
        db_version = int(hconfig(ConfigEnum.db_version, child.id) or 0)
        start_version = db_version

        for ver in range(1, latest_db_version() + 1):
            if ver <= db_version:
                continue

            db_action = sys.modules[__name__].__dict__.get(f"_v{ver}", None)
            if not db_action or (start_version == 0 and ver == 10):
                continue

            logger.info(f"Updating db from version {db_version} for node {child.id}")

            if ver < 70:
                if child.id != 0:
                    continue
                db_action()
            else:
                db_action(child.id)

            Events.db_init_event.notify(db_version=db_version)
            logger.info(f"Updated successfuly db from version {db_version} to {ver}")

            db_version = ver
            # the version in the same commit as its step: a crash in the next step does not run this one again
            set_hconfig(ConfigEnum.db_version, db_version, child_id=child.id, commit=False)
            db.session.commit()

        db.session.commit()
    g.child = Child.by_id(0)

    # The two roles (one Super Admin), once every versioned step ran: earlier, the old steps (_v187, _v204) would reset
    # the capabilities of admins already turned into agents.
    one_super_admin()
    db.session.commit()

    from hiddifypanel.proxy_v3.builtin_proxy_sync.orchestrator import sync_all

    sync_all(0)
    return BoolConfig.query.all()


def migrate(db_version, fresh: bool = False):

    for table_name, table_obj in db.metadata.tables.items():
        for column in table_obj.columns:
            add_column(column)

    add_new_enum_values()
    # This panel's own child row, before anything below reads or writes a setting (it needs the columns added above)
    ensure_root_child()
    if fresh:
        # today's schema was just created: the version-guarded fixes below are for old databases only
        db_version = latest_db_version()
    if db_version < 161:
        # The outbound table lost its child_id (a NOT NULL foreign key the model no longer fills).
        execute("ALTER TABLE outbound DROP FOREIGN KEY outbound_ibfk_1")
        execute("ALTER TABLE outbound DROP COLUMN child_id")
    execute("UPDATE proxy SET proto='shadowsocks' WHERE proto='ss'")
    Events.db_prehook.notify()
    # execute("UPDATE custom_proxy SET proto='shadowsocks' WHERE proto='ss'")
    # execute("UPDATE proxy SET proto='shadowsocks' WHERE proto='ss'")
    if db_version < 142:
        _remap_legacy_domain_modes()
        db.session.commit()
        execute("ALTER TABLE domain DROP COLUMN sub_link_only;")

    if db_version < 100:
        execute('update str_config set `key`="xhttp_enable" where `key`="splithttp_enable";')
        execute('update str_config set `key`="path_xhttp" where `key`="path_splithttp";')
        execute("UPDATE proxy SET transport = 'xhttp' WHERE transport = 'splithttp';")
    if db_version < 97:
        execute("ALTER TABLE str_config MODIFY value VARCHAR(3072);")
    if db_version < 82:
        execute("ALTER TABLE child DROP INDEX `name`;")
    if db_version < 77:
        execute("ALTER TABLE user_detail DROP COLUMN connected_ips;")
        execute('update user_detail set connected_devices="" where connected_devices IS NULL')

    if db_version < 70:
        execute("CREATE INDEX date ON daily_usage (date);")
        execute("CREATE INDEX username ON user (username);")
        execute("CREATE INDEX username ON admin_user (username);")
        execute("CREATE INDEX telegram_id ON user (telegram_id);")
        execute("CREATE INDEX telegram_id ON admin_user (telegram_id);")

        execute("ALTER TABLE proxy DROP INDEX `name`;")

        execute("ALTER TABLE user MODIFY COLUMN telegram_id BIGINT;")
        execute("ALTER TABLE admin_user MODIFY COLUMN telegram_id BIGINT;")

        # aaa
        # # add_column(UserDetail.connected_devices)
        # add_column(Child.mode)
        # add_column(Child.name)
        # add_column(User.lang)
        # add_column(AdminUser.lang)
        # add_column(User.username)
        # add_column(User.password)
        # add_column(AdminUser.username)
        # add_column(AdminUser.password)
        # add_column(User.wg_pk)
        # add_column(User.wg_pub)
        # add_column(User.wg_psk)

        # add_column(Domain.extra_params)

    if db_version < 52:
        execute('update domain set mode="sub_link_only", sub_link_only=false where sub_link_only = true or mode=1  or mode="1"')
        execute('update domain set mode="direct", sub_link_only=false where mode=0  or mode="0"')
        execute('update proxy set transport="WS" where transport = "ws"')
        execute('update admin_user set mode="agent" where mode = "slave"')
        execute('update admin_user set mode="super_admin" where id=1')
        execute('DELETE from proxy where transport = "h1"')
        # add_column(Domain.grpc)
        # add_column(ParentDomain.alias)
        # add_column(User.ed25519_private_key)
        # add_column(User.ed25519_public_key)
        # add_column(User.start_date)
        # add_column(User.package_days)
        # add_column(User.telegram_id)
        # add_column(Child.unique_id)
        # add_column(Domain.alias)
        # add_column(Domain.sub_link_only)
        # add_column(Domain.child_id)
        # add_column(Proxy.child_id)
        # add_column(User.added_by)
        # add_column(User.max_ips)
        # add_column(AdminUser.parent_admin_id)
        # add_column(AdminUser.can_add_admin)
        # add_column(AdminUser.max_active_users)
        # add_column(AdminUser.max_users)
        # add_column(BoolConfig.child_id)
        # add_column(StrConfig.child_id)
        # add_column(DailyUsage.admin_id)
        # add_column(DailyUsage.child_id)
        # add_column(User.monthly)
        # add_column(User.enable)
        # add_column(Domain.cdn_ip)
        # add_column(Domain.servernames)
        # add_column(User.lang)

        if len(Domain.query.all()) != 0 and BoolConfig.query.count() == 0:
            execute("DROP TABLE bool_config")
            execute("ALTER TABLE bool_config_old RENAME TO bool_config")
        if len(Domain.query.all()) != 0 and StrConfig.query.count() == 0:
            execute("DROP TABLE str_config")
            execute("ALTER TABLE str_config_old RENAME TO str_config")

        execute("ALTER TABLE user RENAME COLUMN monthly_usage_limit_GB TO usage_limit_GB")
        execute("update admin_user set parent_admin_id=1 where parent_admin_id is NULL and 1!=id")
        execute("update admin_user set max_users=100,max_active_users=100 where max_users is NULL")
        execute("update dailyusage set child_id=0 where child_id is NULL")
        execute("update dailyusage set admin_id=1 where admin_id is NULL")
        execute("update dailyusage set admin_id=1 where admin_id = 0")
        execute("update user set added_by=1 where added_by = 1")
        execute('update user set enable=True, mode="no_reset" where enable is NULL')
        execute('update user set enable=False, mode="no_reset" where mode = "disable"')
        execute("update user set added_by=1 where added_by is NULL")
        execute("update user set max_ips=10000 where max_ips is NULL")
        execute("update str_config set child_id=0 where child_id is NULL")
        execute("update bool_config set child_id=0 where child_id is NULL")
        execute("update domain set child_id=0 where child_id is NULL")
        execute("update domain set sub_link_only=False where sub_link_only is NULL")
        execute("update proxy set child_id=0 where child_id is NULL")
    if db_version < 130:
        execute("UPDATE domain SET fake_mode='fake', mode='direct' WHERE mode='fake'")
        execute("UPDATE child SET node_base_url=''")
        execute(
            """UPDATE domain SET fake_mode='reality', mode='direct' WHERE mode IN (
            'reality','special_reality_tcp','special_reality_grpc','special_reality_xhttp','special_reality'
            )"""
        )
        execute("UPDATE domain SET fake_mode='valid' WHERE fake_mode IS NULL OR fake_mode=''")

        execute("UPDATE domain SET fake_mode='valid' WHERE mode IN ('cdn','auto_cdn_ip','worker','sub_link_only')")
    db.session.commit()

    remove_old_enum_values()

    AdminUser.get_super_admin()  # to create super admin if not exist

    upgrade_database()
    db.session.commit()
