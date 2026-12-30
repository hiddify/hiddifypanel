"""Android's own IKEv2 client takes a server certificate with an RSA key only (acme/renew.py wants_rsa)."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from hiddifypanel.acme import issue, renew

SHARED, OTHER = SimpleNamespace(id=1, child_id=0, domain="a.example"), SimpleNamespace(id=2, child_id=0, domain="b.example")


def certificate(key) -> str:
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "a.example")])
    now = datetime.now(UTC)
    builder = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
    return builder.not_valid_before(now).not_valid_after(now + timedelta(days=80)).sign(key, hashes.SHA256()).public_bytes(serialization.Encoding.PEM).decode()


EC = certificate(ec.generate_private_key(ec.SECP256R1()))
RSA = certificate(rsa.generate_private_key(public_exponent=65537, key_size=2048))


def due(domain, cert, *, ikev2):
    payload = {"valid_cert": True, "self_signed": False, "expires_at": datetime.utcnow() + timedelta(days=80)}
    with (
        patch.object(renew, "hconfig", lambda key, child_id: ikev2),
        patch.object(renew, "shared_certificate_domain_id", lambda: SHARED.id),
        patch.object(renew.TlsStore, "by_domain_id", lambda _id: SimpleNamespace(certificate=cert, private_key="k")),
        patch.object(renew, "tls_payload", lambda *_: payload),
    ):
        return renew.renewal_due(domain)


def test_only_the_shared_certificate_is_replaced_and_only_with_ikev2_on():
    assert due(SHARED, EC, ikev2=True) == "IKEv2 needs an RSA key"
    assert due(SHARED, RSA, ikev2=True) is None
    assert due(OTHER, EC, ikev2=True) is None
    assert due(SHARED, EC, ikev2=False) is None


@pytest.mark.parametrize("rsa_key", [True, False])
def test_the_order_uses_the_asked_key(rsa_key):
    keys = []

    class Stop(Exception):
        pass

    def make_csr(key_pem, _hosts):
        keys.append(serialization.load_pem_private_key(key_pem, None))
        raise Stop

    with patch.object(issue.crypto_util, "make_csr", make_csr), pytest.raises(Stop):
        issue._order(SimpleNamespace(), "a.example", [], rsa_key=rsa_key)
    assert isinstance(keys[0], rsa.RSAPrivateKey) == rsa_key
