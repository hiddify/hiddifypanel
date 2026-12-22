"""The subscription caches hold the clean IPs picked for the user's operator, so their key must name what the pick
depends on (clean_ip_cache_token): every user got the first user's operator for 10 minutes."""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

import pytest
from flask import Flask

from hiddifypanel.hutils.network import auto_ip_selector as sel

FIELD = "mci.cdn.test MCI\nmtn.cdn.test MTN\nas12880.cdn.test AS12880\nother.cdn.test OTHER"
CODES = frozenset({"MCI", "MTN", "AS12880", "OTHER"})
APP = Flask("clean-ip-token-test")


@pytest.fixture
def req():
    """Runs ``fn`` in a request of a user (MaxMind answer, ?asn=), with the CDN IP field FIELD."""

    def run(fn, asn: str = "", *, country: str = "IR", short_name: str = "MCI", as_number: str = "197207", codes=CODES, sent=None):
        app = APP
        info = SimpleNamespace(short_name=short_name, asn=as_number, country=country)
        with (
            app.test_request_context(f"/x?asn={asn}" if asn else "/x"),
            mock.patch.object(sel, "_operator_codes_in_use", return_value=codes) if not isinstance(sel._operator_codes_in_use, mock.Mock) else mock.patch.object(sel, "_x_unused", create=True),
            mock.patch.object(sel, "get_real_user_ip", return_value="203.0.113.7"),
            mock.patch.object(sel, "panel_country_iso", return_value="ir"),
            mock.patch.object(sel.maxmind, "get_ip_info", return_value=info),
            mock.patch.object(sel, "pick_clean_ip", side_effect=sel.pick_clean_ip.__wrapped__),
        ):
            if sent:
                sel.set_sent_operator(*sent)
            return fn()

    return run


def token_and_pick(req, *args, **kwargs):
    return req(lambda: (sel.clean_ip_cache_token(), sel.get_clean_ip(FIELD)[0]), *args, **kwargs)


def test_operators_get_their_own_key_and_ip(req):
    assert token_and_pick(req, short_name="MCI") == ("MCI|", "mci.cdn.test")
    assert token_and_pick(req, short_name="MTN", as_number="44244") == ("MTN|", "mtn.cdn.test")
    assert token_and_pick(req, short_name="RIGHTEL", as_number="12880") == ("|12880", "as12880.cdn.test")


def test_same_key_means_same_pick(req):
    # operators without rows of their own all use the OTHER rows: one key, one pick, whatever their AS
    a = token_and_pick(req, short_name="SHATEL", as_number="31549")
    b = token_and_pick(req, short_name="unknown", as_number="")
    assert a == b == ("|", "other.cdn.test")


def test_at_home_the_link_operator_is_ignored(req):
    assert token_and_pick(req, "MTN", short_name="MCI") == ("MCI|", "mci.cdn.test")


def test_abroad_the_link_operator_decides(req):
    assert token_and_pick(req, "MTN", country="DE", short_name="HETZNER") == ("MTN|", "mtn.cdn.test")
    # any other text a client sends ends in the OTHER rows: no cache entry per value
    assert token_and_pick(req, "x1", country="DE") == token_and_pick(req, "x2", country="DE") == ("|", "other.cdn.test")


def test_a_node_uses_the_operator_its_parent_sent(req):
    # the request comes from the parent server, whose own operator must not decide
    assert token_and_pick(req, short_name="HETZNER", as_number="24940", sent=("MTN", "44244")) == ("MTN|", "mtn.cdn.test")


def test_no_key_when_no_domain_lists_ips_per_operator(req):
    assert req(sel.clean_ip_cache_token, codes=frozenset()) == ""


def test_an_address_without_a_code_on_its_line_is_for_the_others(req):
    # "a.cdn.test" alone on its line is an OTHER row; it must not join the next line's MCI
    field = "plain.cdn.test\nmci.cdn.test MCI"
    codes = frozenset({"MCI", "OTHER"})
    pick = lambda: sel.get_clean_ip(field)[0]  # noqa: E731
    assert {req(pick, short_name="MCI", codes=codes) for _ in range(20)} == {"mci.cdn.test"}
    assert {req(pick, short_name="MTN", as_number="44244", codes=codes) for _ in range(20)} == {"plain.cdn.test"}


def test_each_request_works_out_its_own_operator(req):
    # one app context, several requests (CLI, jobs, tests): the operator of the first must not stick
    with APP.app_context():
        assert token_and_pick(req, short_name="MCI")[0] == "MCI|"
        assert token_and_pick(req, short_name="MTN", as_number="44244")[0] == "MTN|"


def test_the_parent_sends_each_node_the_operator_reduced_to_that_nodes_codes(req):
    # the parent holds the nodes' domains: a code only a node lists is kept for that node, and users with the same
    # picks there share one request (no request per ?asn= value or AS number)
    per_child = {None: frozenset({"MCI", "OTHER"}), 0: frozenset({"MCI", "OTHER"}), 2: frozenset({"MTN", "OTHER"})}
    with mock.patch.object(sel, "_operator_codes_in_use", side_effect=lambda child_id=None: per_child[child_id]):
        node = lambda: sel.operator_for_node(2)  # noqa: E731
        assert req(node, short_name="MTN", as_number="44244") == ("MTN", "")
        assert req(node, short_name="MCI", as_number="197207") == req(node, short_name="SHATEL", as_number="31549") == ("", "")
        assert req(node, "AS1", country="DE") == req(node, "AS2", country="DE") == ("", "")


def test_maxmind_unknown_is_no_operator(req):
    assert req(sel.raw_user_operator, short_name="unknown", as_number="unknown") == ("", "")


def test_a_node_takes_only_real_codes_from_its_parent(req):
    assert req(sel.raw_user_operator, sent=("free text", "12a")) == ("", "")


def test_a_range_without_codes_gives_one_address(req):
    picks = {req(lambda: sel.get_clean_ip("2001:db8::/126")[0], codes=frozenset()) for _ in range(10)}
    assert picks and all("/" not in p for p in picks)


def test_no_usable_address_is_no_clean_ip():
    from hiddifypanel.models.domain import Domain

    with mock.patch.object(sel, "get_clean_ip", return_value=("", "MCI")):
        assert Domain(cdn_ip="MCI").auto_cdn_ip() is None
