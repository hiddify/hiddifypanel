"""Subscriptions encrypted for the Hiddify app ("full" mode of hiddify-core's docs/config-encryption.md).

Only an official build of the app, which holds the private key, opens the text. It runs the configs and does not show them.

    henc:// + base64url(header | nonce (12) | ChaCha20-Poly1305 of the compressed content, the header is authenticated)
    header = version 2 << 4 | compression (1 byte) | one-time X25519 public key (32 bytes)
"""

import base64
import os
import secrets
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

PREFIX = "henc://"
#: The app's public key (``hiddify-core config pubkey``).
APP_PUBLIC_KEY = "tCR34Gq2ONm7iPx1ylwWpQ-re_gj5cZk9x_vC05aG0k"
#: The first app version that opens this format.
MIN_APP_VERSION = [6, 2, 0]

#: The config tester asks with the Hiddify app's user agent, but has to read the configs: it sends a token that only
#: this panel's Redis knows, for as long as its request takes.
PLAIN_HEADER = "X-Hiddify-Plain"
_PLAIN_KEY = "plain-subscription:"

_VERSION = 2 << 4
_DEFLATE = 1 << 1


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def encrypt_for_app(content: str, public_key: str = APP_PUBLIC_KEY) -> str:
    """``content`` (a subscription in any format) as one ``henc://`` line."""
    app_key = _b64decode(public_key)
    one_time = X25519PrivateKey.generate()
    one_time_public = one_time.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    shared = one_time.exchange(X25519PublicKey.from_public_bytes(app_key))
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=one_time_public + app_key, info=b"hiddify-secret-2 content").derive(shared)
    deflate = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)  # raw deflate, as Go's compress/flate reads it
    body = deflate.compress(content.encode()) + deflate.flush()
    header = bytes([_VERSION | _DEFLATE]) + one_time_public
    nonce = os.urandom(12)
    sealed = header + nonce + ChaCha20Poly1305(key).encrypt(nonce, body, header)
    return PREFIX + base64.urlsafe_b64encode(sealed).decode().rstrip("=")


def app_opens_it(user_agent) -> bool:
    """Whether the client (a ``UserAgentInfo``) is a Hiddify app that reads encrypted subscriptions."""
    return bool(user_agent["is_hiddify"]) and (user_agent["hiddify_version"] or [0]) >= MIN_APP_VERSION


def new_plain_token(seconds: int) -> str:
    from hiddifypanel.cache import redis_client

    token = secrets.token_urlsafe(24)
    redis_client.set(_PLAIN_KEY + token, 1, ex=seconds)
    return token


def drop_plain_token(token: str) -> None:
    from hiddifypanel.cache import redis_client

    redis_client.delete(_PLAIN_KEY + token)


def is_plain_token(token: str | None) -> bool:
    from hiddifypanel.cache import redis_client

    return bool(token) and bool(redis_client.exists(_PLAIN_KEY + token))
