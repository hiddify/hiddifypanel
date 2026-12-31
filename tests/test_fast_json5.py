"""JSON5 reading and plain-JSON storing, done with the standard json module (no native JSON library)."""

import json
import subprocess
import sys

import pytest

from hiddifypanel.proxy_v3 import fast_json5


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"a": 1, "b": [1.5, true, null]}', {"a": 1, "b": [1.5, True, None]}),
        (b'{"a": "\xd8\xb3"}', {"a": "س"}),
        ('{"a": 1, // note\n /* "b": 2, */ "c": [1, 2,],}', {"a": 1, "c": [1, 2]}),
        ('{"url": "https://example.com/*x*/", "t": "a,]",}', {"url": "https://example.com/*x*/", "t": "a,]"}),
        ("{a: 'x', b: 0x10}", {"a": "x", "b": 16}),
    ],
)
def test_loads(text, expected):
    assert fast_json5.loads(text) == expected


def test_loads_invalid_raises_value_error():
    with pytest.raises(ValueError):
        fast_json5.loads("{bad")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{ "a": [["x", 1], []], }', '{"a":[["x",1],[]]}'),
        ('{"name": "سلام"}', '{"name":"سلام"}'),
        ("{a: NaN, b: [-Infinity, 1]}", '{"a":null,"b":[null,1]}'),
        ('{"a": 1e999}', '{"a":null}'),
        ("{bad json", "{bad json"),
        ("", "{}"),
        ("null", "{}"),
        (None, "{}"),
    ],
)
def test_normalize(text, expected):
    assert fast_json5.normalize(text) == expected


def test_normalize_nested_arrays_and_mixed_lists():
    """The shapes that overflow orjson's output buffer (CVE-2026-120506, CVE-2026-111186)."""
    value = {"nested": [[[[[[]]]]]] * 200, "mixed": ["x" * 500] * 50 + list(range(500))}
    assert json.loads(fast_json5.normalize(json.dumps(value))) == value


@pytest.mark.parametrize("text", [None, "", "{}", "[1, 2, 3]", "{bad json"])
def test_loads_object_falls_back_to_empty(text):
    assert fast_json5.loads_object(text) == {}


def test_orjson_is_not_loaded():
    code = "import sys; from hiddifypanel.proxy_v3 import fast_json5; sys.exit('orjson' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
