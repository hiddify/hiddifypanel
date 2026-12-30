"""The codes of the ``geosite.dat`` / ``geoip.dat`` shipped with this server's Xray.

Xray refuses its whole config, and so does not start, when a routing rule names a code its dat file does not
have (``geosite:google-cn`` is in some third-party files, not in the official one). The outbound lists are the
admin's text, so they are checked against these files.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from loguru import logger

from hiddifypanel.proxy_v3.outbound_custom import XRAY_BIN

#: Xray reads its dat files from the directory of its binary.
ASSET_DIR = XRAY_BIN.parent


def _varint(data: bytes, pos: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7


@lru_cache(maxsize=4)
def _read_codes(path: Path, _mtime: int, _size: int) -> frozenset[str]:
    """The dat is a protobuf list (field 1) of entries, each starting with its code (field 1)."""
    data = path.read_bytes()
    codes, pos = set(), 0
    while pos < len(data):
        if data[pos] != 0x0A:
            raise ValueError("not a geo dat file")
        length, start = _varint(data, pos + 1)
        pos = start + length
        if pos > len(data) or data[start] != 0x0A:
            raise ValueError("truncated or not a geo dat file")
        size, name = _varint(data, start + 1)
        codes.add(data[name : name + size].decode().lower())
    return frozenset(codes)


def _codes(kind: str) -> frozenset[str] | None:
    """The codes of ``<kind>.dat``, or ``None`` when it can not be read (then nothing can be said about a code)."""
    path = ASSET_DIR / f"{kind}.dat"
    try:
        stat = path.stat()
        return _read_codes(path, stat.st_mtime_ns, stat.st_size) or None
    except FileNotFoundError:
        return None  # Xray is not installed on this machine
    except (OSError, ValueError, IndexError) as e:
        logger.warning(f"{path} could not be read, geosite / geoip entries are not checked: {e}")
        return None


def is_unknown(entry: str) -> bool:
    """A ``geosite:…`` / ``geoip:…`` entry whose code Xray would not find."""
    kind, _, code = entry.partition(":")
    codes = _codes(kind)
    if codes is None:
        return False
    if kind == "geoip":
        code = code.removeprefix("!")  # "every address not in this list"
    return code.split("@", 1)[0] not in codes  # @… filters a list's domains by attribute
