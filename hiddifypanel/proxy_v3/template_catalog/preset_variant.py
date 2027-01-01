"""Built-in proxies that share the templates of one protocol: Snell v5 and v6, Hysteria2 and Hysteria2 WebRTC.

Each row of the proxy matrix carries its variant in ``l3``. The builders put a ``{% set ... %}`` line in front of the
generated server, client and link templates, and the shared templates of the protocol read it (they have a default for
when it is not set)."""

from __future__ import annotations

import re

from .proxy_matrix import HYSTERIA2_WEBRTC_L3

#: (proto, l3) -> the template variable and its value
VARIANTS: dict[tuple[str, str], tuple[str, str]] = {
    ("snell", "snell_v5"): ("snell_version", "5"),
    ("snell", "snell_v6"): ("snell_version", "6"),
    ("hysteria2", HYSTERIA2_WEBRTC_L3): ("hysteria2_webrtc", "true"),
}


def with_variant(content: str, combo) -> str:
    """``content`` with the variant set for the templates it includes (inside its first block, if it has one)."""
    variant = VARIANTS.get((str(combo.proto).lower(), str(combo.l3).lower()))
    if variant is None:
        return content
    line = "{{% set {} = {} %}}".format(*variant)
    match = re.search(r"\{%-?\s*block\s+\w+\s*-?%\}", content)
    if match:
        return content[: match.end()] + "\n" + line + content[match.end():]
    return line + "\n" + content
