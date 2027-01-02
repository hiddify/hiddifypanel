"""Subscriptions encrypted for the Hiddify app (hutils/config_encryption.py, setting sub_encrypt_enable)."""

import base64
import sys
import zlib

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import Flask

from hiddifypanel import g
from hiddifypanel.hutils import config_encryption as enc
from hiddifypanel.hutils.flask import UserAgentInfo
from hiddifypanel.panel.user.user import subscription_response

TEXT = '{"outbounds": [{"type": "vless", "tag": "نام"}]}'


def _raw(key) -> bytes:
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def _open(text: str, private: X25519PrivateKey) -> str:
    """What the app does (hiddify-sing-box hiddify/secret, OpenBytes)."""
    assert text.startswith("henc://")
    raw = enc._b64decode(text.removeprefix("henc://"))
    header, nonce, sealed = raw[:33], raw[33:45], raw[45:]
    assert header[0] == 0x22  # version 2, deflate
    shared = private.exchange(X25519PublicKey.from_public_bytes(header[1:]))
    key = HKDF(hashes.SHA256(), 32, header[1:] + _raw(private.public_key()), b"hiddify-secret-2 content").derive(shared)
    return zlib.decompress(ChaCha20Poly1305(key).decrypt(nonce, sealed, header), -zlib.MAX_WBITS).decode()


def test_only_the_private_key_opens_it():
    private = X25519PrivateKey.generate()
    public = base64.urlsafe_b64encode(_raw(private.public_key())).decode().rstrip("=")
    text = enc.encrypt_for_app(TEXT, public)
    assert _open(text, private) == TEXT
    assert enc.encrypt_for_app(TEXT, public) != text  # a new key each time
    with pytest.raises(InvalidTag):
        _open(text, X25519PrivateKey.generate())


@pytest.mark.parametrize(
    ("enabled", "version", "token", "encrypted"),
    [
        (True, [6, 5, 0], "", True),
        (True, [6, 2, 0], "", True),
        (True, [6, 2, 0], "guessed", True),
        (True, [6, 1, 9], "", False),  # can not open it
        (True, None, "", False),  # another app
        (True, [6, 5, 0], "tester", False),  # the config tester asks as the app
        (False, [6, 5, 0], "", False),
    ],
)
def test_who_gets_it_encrypted(monkeypatch, enabled, version, token, encrypted):
    user_page = sys.modules[subscription_response.__module__]
    monkeypatch.setattr(user_page, "hconfig", lambda key: enabled)
    monkeypatch.setattr(enc, "is_plain_token", lambda value: value == "tester")
    monkeypatch.setattr(user_page, "add_headers", lambda text, c, mimetype="text/plain": (text, mimetype))
    with Flask(__name__).test_request_context(headers={enc.PLAIN_HEADER: token}):
        g.user_agent = UserAgentInfo(is_hiddify=version is not None, hiddify_version=version)
        text, mimetype = subscription_response(TEXT, {}, "application/json")
    assert text.startswith("henc://") is encrypted
    assert (text == TEXT) is not encrypted
    assert mimetype == ("text/plain" if encrypted else "application/json")


def test_the_testers_token_ends_with_its_request(monkeypatch):
    import hiddifypanel.cache

    class FakeRedis(dict):
        def set(self, key, value, ex):
            self[key] = value

        def delete(self, key):
            self.pop(key, None)

        def exists(self, key):
            return int(key in self)

    monkeypatch.setattr(hiddifypanel.cache, "redis_client", FakeRedis())
    token = enc.new_plain_token(60)
    assert enc.is_plain_token(token)
    enc.drop_plain_token(token)
    assert not enc.is_plain_token(token) and not enc.is_plain_token("") and not enc.is_plain_token(None)
