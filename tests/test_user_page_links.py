"""Addresses the user page gives out: they must be answered, not end in a 404 / 500."""

from pathlib import Path

import hiddifypanel
from hiddifypanel.panel.user.user import UserView

HAPROXY = Path(hiddifypanel.__file__).parent / "proxy_v3/proxy_templates/haproxy/server"


def test_doh_address_has_a_haproxy_route():
    """restapi/v2/user/info_api.py gives https://<host>/<client path>/dns/dns-query."""
    paths = (HAPROXY / "maps/path_v10.j2").read_text()
    assert "/{{ ctx.hconfig.proxy_path_client}}/dns/dns-query doh_upstream" in paths
    assert "\nbackend doh_upstream\n" in (HAPROXY / "backends/routing.j2").read_text()


def test_old_ssh_addresses_give_the_full_config(monkeypatch):
    """/singbox-ssh/ and /singbox.json ended in a 500 (KeyError on the SSH host keys)."""
    monkeypatch.setattr(UserView, "full_singbox_imp", lambda self: "full config")
    view = UserView.singbox_ssh
    while hasattr(view, "__wrapped__"):  # without the login check
        view = view.__wrapped__
    assert view(UserView()) == "full config"
