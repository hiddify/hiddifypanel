"""admin_v2 strings and ``@``: vue-i18n reads a bare ``@`` as a linked message and throws when the string is used."""

import json
import re
from pathlib import Path

I18N = Path(__file__).resolve().parents[1] / "hiddifypanel" / "translations.i18n"


def _strings(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(value, f"{path}.{key}" if path else key)
    else:
        yield path, node


def test_admin_v2_strings_escape_the_at_sign():
    bare = [
        f"{file.name}: {key}"
        for file in sorted(I18N.glob("*.json"))
        for key, value in _strings(json.loads(file.read_text(encoding="utf-8")).get("adminV2", {}))
        if "@" in re.sub(r"\{'[^']*'\}", "", value)
    ]
    assert not bare, "write @ as {'@'} in: " + ", ".join(bare)
