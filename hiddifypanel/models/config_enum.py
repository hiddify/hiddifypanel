import os
from enum import auto

from fast_enum import FastEnum
from strenum import StrEnum


class HEnum(StrEnum):
    @classmethod
    def from_str(cls, key: str) -> "HEnum":
        return cls[key]


class Lang(HEnum):
    en = auto()
    fa = auto()
    ru = auto()
    pt = auto()
    zh = auto()
    my = auto()
    ko = auto()
    tk = auto()
    be = auto()
    es = auto()
    am = auto()
    ar = auto()
    ur = auto()
    ps = auto()
    bn = auto()
    tr = auto()
    uz = auto()
    az = auto()
    kk = auto()
    ky = auto()
    tg = auto()
    hy = auto()
    uk = auto()
    hi = auto()
    de = auto()
    fr = auto()
    nl = auto()
    it = auto()


#: Languages written right to left
RTL_LANGS = frozenset({"fa", "ar", "ur", "ps"})


class PanelMode(HEnum):
    standalone = auto()
    parent = auto()
    child = auto()


class MieruMultiplexing(HEnum):
    MULTIPLEXING_DEFAULT = auto()
    MULTIPLEXING_LOW = auto()
    MULTIPLEXING_MIDDLE = auto()
    MULTIPLEXING_HIGH = auto()


class MieruHandshake(HEnum):
    HANDSHAKE_DEFAULT = auto()
    HANDSHAKE_NO_WAIT = auto()
    HANDSHAKE_STANDARD = auto()


class DomainLabelMode(HEnum):
    """How a domain without an alias is named in the users' configs (hutils/domain_label.py)."""

    private = auto()
    masked = auto()
    full = auto()


class LogLevel(HEnum):
    TRACE = auto()
    DEBUG = auto()
    INFO = auto()
    SUCCESS = auto()
    WARNING = auto()
    ERROR = auto()
    CRITICAL = auto()


class CommonProxyCore(HEnum):
    xray = auto()
    hiddify_core = auto()
    both = auto()


class ConfigCategory(StrEnum):
    admin = auto()
    branding = auto()
    general = auto()
    proxies = auto()
    domain_fronting = auto()
    telegram = auto()
    http = auto()
    tls = auto()
    mux = auto()
    tls_trick = auto()
    ssh = auto()
    ssfaketls = auto()
    mieru = auto()
    shadowtls = auto()
    restls = auto()
    tuic = auto()
    hysteria = auto()
    ssr = auto()
    kcp = auto()
    hidden = auto()
    advanced = auto()
    too_advanced = auto()
    warp = auto()
    reality = auto()
    wireguard = auto()
    shadowsocks = auto()
    # additional_configs = auto()
    dnstt = auto()


class ApplyMode(StrEnum):
    apply_config = auto()
    reinstall = auto()
    nothing = auto()


def _BoolConfigDscr(category: ConfigCategory, apply_mode: ApplyMode = ApplyMode.nothing, show_in_parent: bool = True, hide_in_virtual_child=False, admin_overridable: bool = False) -> "ConfigEnum":
    return category, apply_mode, bool, show_in_parent, admin_overridable


def _StrConfigDscr(category: ConfigCategory, apply_mode: ApplyMode = ApplyMode.nothing, show_in_parent: bool = True, hide_in_virtual_child=False, admin_overridable: bool = False) -> "ConfigEnum":
    return category, apply_mode, str, show_in_parent, admin_overridable


def _IntConfigDscr(category: ConfigCategory, apply_mode: ApplyMode = ApplyMode.nothing, show_in_parent: bool = True, hide_in_virtual_child=False, admin_overridable: bool = False) -> "ConfigEnum":
    return category, apply_mode, int, show_in_parent, admin_overridable


def _TypedConfigDscr(ctype: type, category: ConfigCategory, apply_mode: ApplyMode = ApplyMode.nothing, show_in_parent: bool = True, hide_in_virtual_child=False, admin_overridable: bool = False) -> "ConfigEnum":
    return category, apply_mode, ctype, show_in_parent, admin_overridable


class ConfigEnum(metaclass=FastEnum):
    # category: ConfigCategory
    __slots__ = ("name", "value", "category", "apply_mode", "type", "show_in_parent", "admin_overridable", "hide_in_virtual_child")

    def __init__(self, category: ConfigCategory, apply_mode: ApplyMode = ApplyMode.apply_config, ctype=type, show_in_parent: bool = True, admin_overridable: bool = False, hide_in_virtual_child=False, name=auto):
        self.value = name
        self.name = name
        self.category = category
        self.apply_mode = apply_mode
        self.type = ctype
        self.show_in_parent = show_in_parent
        #: An admin may set it for its own users (AdminUser.override_settings, see hiddifypanel.admin_overrides).
        self.admin_overridable = admin_overridable
        self.hide_in_virtual_child = hide_in_virtual_child

    @classmethod
    def dbvalues(cls):
        return {c.name: c for c in config_enum_members()}

    create_easysetup_link = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.nothing, hide_in_virtual_child=True)
    wireguard_enable = _BoolConfigDscr(ConfigCategory.wireguard, ApplyMode.reinstall, hide_in_virtual_child=True)
    wireguard_port = _StrConfigDscr(ConfigCategory.wireguard, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_use_quic_port = _BoolConfigDscr(ConfigCategory.wireguard, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_ipv6 = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_ipv4 = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_private_key = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_public_key = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    wireguard_noise_trick = _StrConfigDscr(ConfigCategory.wireguard, ApplyMode.apply_config)

    ssh_server_redis_url = _StrConfigDscr(ConfigCategory.hidden, hide_in_virtual_child=True)
    ssh_server_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    ssh_use_tls_port = _BoolConfigDscr(ConfigCategory.ssh, ApplyMode.apply_config, hide_in_virtual_child=True)
    ssh_server_enable = _BoolConfigDscr(ConfigCategory.ssh, ApplyMode.reinstall)
    first_setup = _BoolConfigDscr(ConfigCategory.hidden)
    core_type = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall, hide_in_virtual_child=True)
    common_proxy_core = _TypedConfigDscr(CommonProxyCore, ConfigCategory.advanced, ApplyMode.apply_config, hide_in_virtual_child=True)
    warp_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall, hide_in_virtual_child=True)
    warp_mode = _StrConfigDscr(ConfigCategory.warp, ApplyMode.apply_config, hide_in_virtual_child=True)
    warp_plus_code = _StrConfigDscr(ConfigCategory.warp, ApplyMode.apply_config, hide_in_virtual_child=True)
    warp_sites = _StrConfigDscr(ConfigCategory.warp, ApplyMode.apply_config, hide_in_virtual_child=True)
    # Recorded from the terms dialog. Hidden so it is not a switch that skips the question.
    warp_tos_accepted = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    #: A node only: its admin saved its WARP setting on the node, so WARP is the node's own and the parent's outbounds
    #: no longer change it. No row (every node until then) is off: the node follows the parent's WARP.
    warp_node_own = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.nothing)
    dns_server = _StrConfigDscr(ConfigCategory.general, ApplyMode.apply_config, hide_in_virtual_child=True)
    reality_fallback_domain = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)  # removed
    reality_server_names = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)  # removed
    reality_short_ids = _StrConfigDscr(ConfigCategory.reality, ApplyMode.apply_config, hide_in_virtual_child=True)
    reality_private_key = _StrConfigDscr(ConfigCategory.reality, ApplyMode.apply_config, hide_in_virtual_child=True)
    # REALITY SNIs to switch to when one gets filtered (one per line; the Clean IP page tests them from Iran)
    reality_sni_spares = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.nothing, hide_in_virtual_child=True)
    # switch a filtered REALITY SNI to a spare one by itself (else the admin does it on the Clean IP page)
    reality_sni_auto = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.nothing, hide_in_virtual_child=True)
    reality_public_key = _StrConfigDscr(ConfigCategory.reality, ApplyMode.apply_config, hide_in_virtual_child=True)
    reality_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    special_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)

    restls1_2_domain = _StrConfigDscr(ConfigCategory.hidden)
    restls1_3_domain = _StrConfigDscr(ConfigCategory.hidden)
    show_usage_in_sublink = _BoolConfigDscr(ConfigCategory.general)
    # the Hiddify app gets its subscription encrypted (hutils/config_encryption.py)
    sub_encrypt_enable = _BoolConfigDscr(ConfigCategory.general, hide_in_virtual_child=True)
    # automatic config health checks (proxy_v3/config_health): off unless turned on, they can look like a flood
    config_health_enable = _BoolConfigDscr(ConfigCategory.general, hide_in_virtual_child=True)
    cloudflare = _StrConfigDscr(ConfigCategory.too_advanced)
    license = _StrConfigDscr(ConfigCategory.hidden)
    country = _StrConfigDscr(ConfigCategory.general, ApplyMode.reinstall, hide_in_virtual_child=True)
    package_mode = _StrConfigDscr(ConfigCategory.advanced, hide_in_virtual_child=True)
    utls = _StrConfigDscr(ConfigCategory.advanced)
    telegram_bot_token = _StrConfigDscr(ConfigCategory.telegram, hide_in_virtual_child=True)
    # Animated custom emoji as the bot's button icons (needs the bot owner's Telegram Premium), and the custom emoji
    # sets they come from (comma separated, empty: the built-in list in telegrambot/icons.py). Set on the Telegram Bot
    # page, and in the settings form only where that page is not (TELEGRAM_BOT_PAGE_SETTINGS).
    telegram_bot_animated_icons = _BoolConfigDscr(ConfigCategory.telegram, hide_in_virtual_child=True)
    telegram_bot_icon_sets = _StrConfigDscr(ConfigCategory.telegram, hide_in_virtual_child=True)

    additional_configs_urls = _StrConfigDscr(ConfigCategory.hidden)
    additional_configs_singbox = _StrConfigDscr(ConfigCategory.hidden)
    additional_configs_xrayjson = _StrConfigDscr(ConfigCategory.hidden)

    # region child-parent
    # deprecated
    is_parent = _BoolConfigDscr(ConfigCategory.hidden)
    # parent panel domain
    parent_panel = _StrConfigDscr(ConfigCategory.admin)
    node_name = _StrConfigDscr(ConfigCategory.admin)
    parent_domain = _StrConfigDscr(ConfigCategory.hidden)  # deprecated
    parent_admin_proxy_path = _StrConfigDscr(ConfigCategory.hidden)  # deprecated

    # deprecated: derived instead (hutils.node.panel_mode): a node has parent_panel, a parent has nodes
    panel_mode = _TypedConfigDscr(PanelMode, ConfigCategory.hidden, hide_in_virtual_child=True)
    # endregion

    log_level = _TypedConfigDscr(LogLevel, ConfigCategory.hidden, ApplyMode.reinstall, hide_in_virtual_child=True)

    unique_id = _StrConfigDscr(ConfigCategory.hidden)
    last_hash = _StrConfigDscr(ConfigCategory.hidden)
    cdn_forced_host = _StrConfigDscr(ConfigCategory.hidden)  # removed
    lang = _TypedConfigDscr(Lang, ConfigCategory.branding, admin_overridable=True)
    admin_lang = _TypedConfigDscr(Lang, ConfigCategory.admin)
    admin_secret = _StrConfigDscr(ConfigCategory.hidden)  # removed

    default_useragent_string = _StrConfigDscr(ConfigCategory.general)
    use_ip_in_config = _BoolConfigDscr(ConfigCategory.hidden)
    # tls
    tls_ports = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)

    # ACME (Let's Encrypt / ZeroSSL) certificates issued by the panel (hiddifypanel/acme)
    acme_email = _StrConfigDscr(ConfigCategory.tls, ApplyMode.nothing, hide_in_virtual_child=True)
    acme_accounts = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.nothing, hide_in_virtual_child=True)

    # Per-domain FinalMask tricks (Domains → Advanced); kept hidden so old DBs still migrate.
    tls_fragment_enable = _BoolConfigDscr(ConfigCategory.hidden)
    tls_fragment_size = _StrConfigDscr(ConfigCategory.hidden)
    tls_fragment_sleep = _StrConfigDscr(ConfigCategory.hidden)
    tls_fragment_packets = _StrConfigDscr(ConfigCategory.hidden)
    tls_mixed_case = _BoolConfigDscr(ConfigCategory.tls_trick)
    tls_padding_enable = _BoolConfigDscr(ConfigCategory.tls_trick, ApplyMode.apply_config)
    tls_padding_length = _StrConfigDscr(ConfigCategory.tls_trick, ApplyMode.apply_config)
    tls_ech_enable = _BoolConfigDscr(ConfigCategory.tls, ApplyMode.apply_config)

    # mux
    mux_enable = _BoolConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_protocol = _StrConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_max_connections = _IntConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_min_streams = _IntConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_max_streams = _IntConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_padding_enable = _BoolConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_brutal_enable = _BoolConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_brutal_up_mbps = _IntConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)
    mux_brutal_down_mbps = _IntConfigDscr(ConfigCategory.mux, ApplyMode.apply_config)

    http_ports = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    mieru_tcp_ports = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    mieru_udp_ports = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    kcp_ports = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    kcp_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    decoy_domain = _StrConfigDscr(ConfigCategory.general, ApplyMode.apply_config, hide_in_virtual_child=True)

    dnstt_enable = _BoolConfigDscr(ConfigCategory.dnstt, ApplyMode.reinstall, hide_in_virtual_child=True)
    dnstt_resolvers = _StrConfigDscr(ConfigCategory.dnstt, ApplyMode.apply_config, hide_in_virtual_child=True)
    dnstt_private_key = _StrConfigDscr(ConfigCategory.dnstt, ApplyMode.apply_config, hide_in_virtual_child=True)
    dnstt_public_key = _StrConfigDscr(ConfigCategory.dnstt, ApplyMode.apply_config, hide_in_virtual_child=True)
    master_dns_encrypt_key = _StrConfigDscr(ConfigCategory.dnstt, ApplyMode.apply_config, hide_in_virtual_child=True)

    # will be deprecated
    proxy_path = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    proxy_path_admin = _StrConfigDscr(ConfigCategory.too_advanced, ApplyMode.apply_config, hide_in_virtual_child=True)
    proxy_path_client = _StrConfigDscr(ConfigCategory.too_advanced, ApplyMode.apply_config, hide_in_virtual_child=True)
    health_secret_path = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    firewall = _BoolConfigDscr(ConfigCategory.general, ApplyMode.apply_config, hide_in_virtual_child=True)
    netdata = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall)  # removed
    http_proxy_enable = _BoolConfigDscr(ConfigCategory.http)
    block_iran_sites = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config, hide_in_virtual_child=True)
    allow_invalid_sni = _BoolConfigDscr(ConfigCategory.tls, ApplyMode.apply_config, hide_in_virtual_child=True)
    auto_update = _BoolConfigDscr(ConfigCategory.hidden if os.environ.get("HIDDIFY_DISABLE_UPDATE", "").lower() in {"1", "true"} else ConfigCategory.general, ApplyMode.apply_config, True, hide_in_virtual_child=True)
    speed_test = _BoolConfigDscr(ConfigCategory.general, ApplyMode.reinstall, hide_in_virtual_child=True)
    only_ipv4 = _BoolConfigDscr(ConfigCategory.general, ApplyMode.apply_config, hide_in_virtual_child=True)
    max_proxy_ips_per_version = _IntConfigDscr(ConfigCategory.general, ApplyMode.apply_config, hide_in_virtual_child=True)
    backup_keep_days = _IntConfigDscr(ConfigCategory.general, hide_in_virtual_child=True)

    shared_secret = _StrConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config, hide_in_virtual_child=True)

    telegram_enable = _BoolConfigDscr(ConfigCategory.telegram, ApplyMode.reinstall)
    # telegram_secret=auto()
    telegram_adtag = _StrConfigDscr(ConfigCategory.telegram, ApplyMode.reinstall, hide_in_virtual_child=True)
    # Always "telemt" now (the other Telegram proxies are deprecated): not shown.
    telegram_lib = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall, hide_in_virtual_child=True)
    #: Legacy (no longer used): Telegram MTProxy is an SNI proxy on the domains assigned to it.
    telegram_fakedomain = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall, hide_in_virtual_child=True)
    telegram_webproxy_enable = _BoolConfigDscr(ConfigCategory.telegram, ApplyMode.apply_config)
    telegram_base_path = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    #: Custom proxies the config tester turned off, for Restore: JSON ``[[proxy id, unix time], …]`` (proxy_v3/config_tester_proxies)
    config_tester_disabled = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.nothing, hide_in_virtual_child=True)

    v2ray_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall)
    torrent_block = _BoolConfigDscr(ConfigCategory.general, ApplyMode.apply_config)

    tuic_enable = _BoolConfigDscr(ConfigCategory.tuic, ApplyMode.apply_config)
    tuic_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)

    # the hysteria is refereing to hysteria2
    hysteria_enable = _BoolConfigDscr(ConfigCategory.hysteria, ApplyMode.apply_config)
    hysteria_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    # if be enable hysteria2 will be use salamander as obfs
    hysteria_obfs_enable = _BoolConfigDscr(ConfigCategory.hysteria, ApplyMode.apply_config)
    hysteria_up_mbps = _StrConfigDscr(ConfigCategory.hysteria, ApplyMode.apply_config)
    hysteria_down_mbps = _StrConfigDscr(ConfigCategory.hysteria, ApplyMode.apply_config)

    shadowsocks2022_enable = _BoolConfigDscr(ConfigCategory.shadowsocks, ApplyMode.apply_config)
    shadowsocks2022_method = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    shadowsocks2022_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    ssfaketls_enable = _BoolConfigDscr(ConfigCategory.shadowsocks, ApplyMode.reinstall)
    #: Legacy (no longer used): SS FakeTLS is an SNI proxy on the domains assigned to it.
    ssfaketls_fakedomain = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    shadowtls_enable = _BoolConfigDscr(ConfigCategory.shadowsocks, ApplyMode.apply_config)
    #: Legacy (no longer used): ShadowTLS is an SNI proxy whose handshake goes to the domain assigned to the proxy.
    shadowtls_fakedomain = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)

    ssr_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    # ssr_secret="ssr_secret"
    ssr_fakedomain = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)

    vmess_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    domain_fronting_domain = _StrConfigDscr(ConfigCategory.hidden)  # removed
    domain_fronting_http_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)  # removed
    domain_fronting_tls_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)  # removed

    ws_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    grpc_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    httpupgrade_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    xhttp_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    xhttp_different_up_down_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)

    naive_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    naive_port = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)
    mieru_enable = _BoolConfigDscr(ConfigCategory.mieru, ApplyMode.apply_config)
    mieru_multiplexing = _TypedConfigDscr(MieruMultiplexing, ConfigCategory.mieru)
    mieru_handshake = _TypedConfigDscr(MieruHandshake, ConfigCategory.mieru)
    vless_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    vless_flow = _StrConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config, hide_in_virtual_child=True)
    vless_encryption = _StrConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config, hide_in_virtual_child=True)
    vless_decryption = _StrConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config, hide_in_virtual_child=True)
    trojan_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    reality_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    tcp_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    quic_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)

    xtls_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config)  # deprecated
    h2_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)  # deprecated

    db_version = _StrConfigDscr(ConfigCategory.hidden)
    last_priodic_usage_check = _IntConfigDscr(ConfigCategory.hidden)
    last_users_sync = _StrConfigDscr(ConfigCategory.hidden)
    #: Where this node is in its parent's change feed (hutils/node/sync_feed.py), as JSON; empty: from the start.
    parent_sync_cursor = _StrConfigDscr(ConfigCategory.hidden)

    branding_title = _StrConfigDscr(ConfigCategory.branding, admin_overridable=True)
    branding_site = _StrConfigDscr(ConfigCategory.branding, admin_overridable=True)
    branding_freetext = _StrConfigDscr(ConfigCategory.branding, admin_overridable=True)
    #: how domains without an alias are named in config names, profile titles and subscription names
    domain_label_mode = _TypedConfigDscr(DomainLabelMode, ConfigCategory.general)
    # the support box's title and "View More" button (edited in branding_freetext's HTML editor): empty text: the default
    branding_support_title = _StrConfigDscr(ConfigCategory.branding)
    branding_support_title_show = _BoolConfigDscr(ConfigCategory.branding)
    branding_support_more = _StrConfigDscr(ConfigCategory.branding)
    branding_support_more_show = _BoolConfigDscr(ConfigCategory.branding)
    # the support box's Full text, shown by "Read More" on the user page (branding_freetext is the Lite text shown in the
    # box); empty: Read More shows the Lite text when it does not fit. Edited in branding_freetext's HTML editor.
    branding_freetext_full = _StrConfigDscr(ConfigCategory.branding, admin_overridable=True)
    # the user page: a static site (e.g. a hiddify-user-front build on GitHub Pages) the panel serves; empty: built-in
    user_page_url = _StrConfigDscr(ConfigCategory.branding, admin_overridable=True)
    not_found = _StrConfigDscr(ConfigCategory.hidden)
    path_vmess = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_vless = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_trojan = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_naive = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_v2ray = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)  # deprecated
    path_ss = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)

    path_xhttp = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_httpupgrade = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_ws = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_tcp = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_http = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    path_grpc = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)

    # subs
    sub_full_singbox_enable = _BoolConfigDscr(ConfigCategory.hidden)
    sub_singbox_ssh_enable = _BoolConfigDscr(ConfigCategory.hidden)
    sub_full_xray_json_enable = _BoolConfigDscr(ConfigCategory.proxies)
    sub_full_links_enable = _BoolConfigDscr(ConfigCategory.hidden)
    sub_full_links_b64_enable = _BoolConfigDscr(ConfigCategory.hidden)
    sub_full_clash_enable = _BoolConfigDscr(ConfigCategory.hidden)
    sub_full_clash_meta_enable = _BoolConfigDscr(ConfigCategory.hidden)

    # ssh host keys
    ssh_host_rsa_pk = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_rsa_pub = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_ed25519_pk = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_ed25519_pub = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_ecdsa_pk = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_ecdsa_pub = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_dsa_pk = _StrConfigDscr(ConfigCategory.hidden)
    ssh_host_dsa_pub = _StrConfigDscr(ConfigCategory.hidden)

    anytls_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    snell_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    # OpenVPN, served by hiddify-core (an "openvpn-server" endpoint). The server certificate is self-signed: the clients
    # get it in their config (no CA, no domain needed). Users log in with their uuid.
    openvpn_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    openvpn_certificate = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    openvpn_private_key = _StrConfigDscr(ConfigCategory.hidden, ApplyMode.apply_config, hide_in_virtual_child=True)
    # The other VPN servers of hiddify-core 6.2+, on the certificate the IP based proxies share. Users log in with their uuid.
    sstp_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    ikev2_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    masque_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)
    socks_enable = _BoolConfigDscr(ConfigCategory.proxies, ApplyMode.apply_config)

    hiddifycli_enable = _BoolConfigDscr(ConfigCategory.hidden, ApplyMode.reinstall)

    @classmethod
    def __missing__(cls, value):
        return ConfigEnum.not_found

    def __contains__(self, other):
        return other in self.name

    def __str__(self):
        return self.name

    def __eq__(self, other):
        return f"{self}" == f"{other}"

    def __neg__(self, other):
        return not self.__eq__(other)

    def endswith(self, other):
        return self.name.endswith(other)  # type: ignore

    def startswith(self, other):
        return self.name.startswith(other)  # type: ignore


#: Settings edited on admin_v2's Telegram Bot page instead of in the settings form. A node keeps them in its form: its
#: admin UI has no such page, and it may run a bot of its own (settings_form.on_telegram_bot_page).
TELEGRAM_BOT_PAGE_SETTINGS = frozenset({ConfigEnum.telegram_bot_animated_icons, ConfigEnum.telegram_bot_icon_sets})


def config_enum_members() -> list["ConfigEnum"]:
    """Real config keys only — skips dbvalues and non-member entries."""
    members: list[ConfigEnum] = []
    for cfg in ConfigEnum:
        name = getattr(cfg, "name", None)
        if not name or name == "dbvalues":
            continue
        members.append(cfg)
    return members


def is_protocol_switch(key: "ConfigEnum") -> bool:
    """Global on/off protocol/transport switches (the ``*_enable`` settings of the proxy page)."""
    # Sub-options edited elsewhere, not global switches.
    excluded = (ConfigEnum.mux_brutal_enable, ConfigEnum.mux_padding_enable, ConfigEnum.hysteria_obfs_enable)
    return key.category != "hidden" and key.endswith("_enable") and key not in excluded
