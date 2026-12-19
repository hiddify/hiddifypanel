"""A panel whose domain list has an IPv6 address (an IP certificate makes it a usable host): its URLs have the
address in brackets, as a URL needs (https://[2001:db8::1]/), or requests fails with LocationParseError."""

from __future__ import annotations

from urllib.parse import urlparse

from hiddifypanel.hutils.node import endpoints
from hiddifypanel.hutils.node.endpoints import PanelHost, base_url, host_key, ordered_bases, url_host


def test_url_host_brackets_only_an_ipv6_address():
    assert url_host("2001:db8::1") == "[2001:db8::1]"
    assert url_host("[2001:db8::1]") == "[2001:db8::1]"
    assert url_host("[2001:db8::1]:8443") == "[2001:db8::1]:8443"
    assert url_host("192.0.2.1") == "192.0.2.1"
    assert url_host("panel.example.com") == "panel.example.com"
    assert url_host("panel.example.com:8443") == "panel.example.com:8443"


def test_a_base_url_on_an_ipv6_host_parses():
    url = base_url("2001:db8::1", "/admin-path/")
    assert url == "https://[2001:db8::1]/admin-path/"
    assert urlparse(url).hostname == "2001:db8::1"


def test_the_primary_on_an_ipv6_host_takes_that_hosts_place():
    primary = "https://[2001:db8::1]/admin-path/"
    hosts = [PanelHost("panel.example.com", "direct"), PanelHost("2001:db8::1", "direct")]
    assert ordered_bases(primary, hosts, "/admin-path/") == ["https://panel.example.com/admin-path/", primary]
    assert endpoints.ordered_bases("https://panel.example.com/p/", [PanelHost("2001:db8::1", "relay")], "/p/") == [
        "https://panel.example.com/p/",
        "https://[2001:db8::1]/p/",
    ]


def test_url_host_writes_one_form_of_an_address():
    assert url_host("2001:DB8:0:0::1") == "[2001:db8::1]"
    assert url_host("2001:db8::1%eth0") == "2001:db8::1%eth0"  # a zone: not a panel's address, left as it is


def test_two_forms_of_the_same_ipv6_host_are_one_address():
    primary = "https://[2001:db8:0:0::1]/p/"
    assert ordered_bases(primary, [PanelHost("2001:db8::1", "direct")], "/p/") == [primary]


def test_a_panel_link_on_an_ipv6_host_is_read():
    from hiddifypanel.hutils.flask import extract_parent_info_from_url

    uuid = "00000000-0000-4000-8000-000000000000"
    assert extract_parent_info_from_url(f"https://[2001:db8::1]/admin-path/{uuid}/#/") == ("https://[2001:db8::1]/admin-path/", uuid)
    assert extract_parent_info_from_url(f"https://[2001:db8::1]:8443/admin-path/{uuid}/") == ("https://[2001:db8::1]:8443/admin-path/", uuid)
    assert extract_parent_info_from_url(f"https://panel.example.com/admin-path/{uuid}/") == ("https://panel.example.com/admin-path/", uuid)
    assert extract_parent_info_from_url(f"https://2001:db8::1/admin-path/{uuid}/") == (None, None)
    # one form: the same panel gives the same base URL (also for the "this is the panel itself" check)
    assert extract_parent_info_from_url(f"https://[2001:DB8:0:0::1]/admin-path/{uuid}/")[0] == "https://[2001:db8::1]/admin-path/"


def test_host_key_is_one_form_and_never_raises():
    assert host_key("[2001:db8:0:0::1]:443") == host_key("2001:db8::1") == host_key("https://[2001:db8::1]/p/") == "2001:db8::1"
    assert host_key("Panel.Example.com:8443") == "panel.example.com"
    assert host_key("https://2001:db8::1/p/") == "2001:db8::1"  # an old URL written without brackets
    assert host_key("[a:b]") == "a:b"


def test_a_primary_on_another_port_is_another_address():
    primary = "https://panel.example.com:8443/p/"
    assert ordered_bases(primary, [PanelHost("panel.example.com", "direct")], "/p/") == [primary, "https://panel.example.com/p/"]
    assert ordered_bases("https://[2001:db8::1]:443/p/", [PanelHost("2001:db8::1", "direct")], "/p/") == ["https://[2001:db8::1]:443/p/"]


def test_brackets_around_no_ipv6_address_are_not_a_panel_link():
    from hiddifypanel.hutils.flask import extract_parent_info_from_url

    uuid = "00000000-0000-4000-8000-000000000000"
    assert extract_parent_info_from_url(f"https://[192.0.2.1]/p/{uuid}/") == (None, None)
    assert extract_parent_info_from_url(f"https://[::::]/p/{uuid}/") == (None, None)


def test_an_ipv6_address_with_a_port_is_not_another_ipv6_address():
    from hiddifypanel.hutils.node.endpoints import _address_key

    assert _address_key("https://[2001:db8::1]:8443/p/") != _address_key("2001:db8::1:8443")
    assert _address_key("https://[2001:db8::1]:99999/p/") != _address_key("https://[2001:db8::1]/p/")
    assert _address_key("https://[2001:DB8:0::1]:443/p/") == _address_key("2001:db8::1")


def test_url_host_with_a_port_and_ipv4_in_brackets():
    assert url_host("[2001:DB8:0::1]:8443") == "[2001:db8::1]:8443"
    assert url_host("[192.0.2.1]") == "192.0.2.1"
    assert base_url("[192.0.2.1]", "p") == "https://192.0.2.1/p/"


def test_a_port_that_is_no_number_is_never_443():
    from hiddifypanel.hutils.node.endpoints import _address_key

    assert _address_key("https://parent.example.com:99999/p/") != _address_key("parent.example.com")
    assert _address_key("https://parent.example.com:0/p/") != _address_key("parent.example.com")
    assert _address_key("https://2001:db8::1/p/") == _address_key("2001:db8::1")  # an old URL without brackets
