"""The VPN servers of a server known by its IP addresses: one certificate for IPv4 and IPv6 (cert.vpn_certificate)."""

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

from hiddifypanel.acme import default_cert
from hiddifypanel.proxy_v3.context_vars.cert import CertVar, vpn_certificate

V4, V6 = "203.0.113.1", "2001:db8::1"


def shared(name=V4, trusted=True):
    return CertVar(certificate="ONE", private_key="K1", valid_cert=True, self_signed=not trusted, server_name=name)


@pytest.fixture
def default(tmp_path):
    cert, key = tmp_path / "default.crt", tmp_path / "default.crt.key"
    cert.write_text("ALL")
    key.write_text("K2")

    def use(shared_cert, rsa_key=False, **fields):
        now = {"ips": frozenset({V4, V6}), "expires_at": datetime.utcnow() + timedelta(days=5), "self_signed": False, "rsa_key": True} | fields
        with patch.object(default_cert, "DEFAULT_CERT", cert), patch.object(default_cert, "DEFAULT_KEY", key), patch.object(default_cert, "current", lambda: default_cert.Current(**now)):
            result = vpn_certificate(shared_cert, rsa_key=rsa_key)
        return result.certificate, result.private_key

    return use


def test_the_certificate_of_all_addresses_is_used(default):
    assert default(shared(), rsa_key=True) == ("ALL", "K2")


def test_the_shared_one_stays_when_the_other_does_not_fit(default):
    one = ("ONE", "K1")
    assert default(shared("vpn.example")) == one  # clients connect by the name
    assert default(shared(trusted=False)) == one  # the app pins its key
    assert default(shared(), self_signed=True) == one
    assert default(shared(), ips=frozenset({V6})) == one
    assert default(shared(), expires_at=datetime.utcnow() - timedelta(hours=1)) == one
    assert default(shared(), rsa_key=True) == ("ALL", "K2")


def test_ikev2_waits_for_an_rsa_key(default, tmp_path):
    with patch.object(default_cert, "current", lambda: default_cert.Current(frozenset({V4, V6}), None, False, rsa_key=False)):
        assert vpn_certificate(shared(), rsa_key=True).certificate == "ONE"
