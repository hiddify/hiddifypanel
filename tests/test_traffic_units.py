"""Traffic amounts are binary (1 TB = 1024 GB) and read the same in the Python and Jinja profile names."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment

from hiddifypanel.hutils.utils import short_number

TEMPLATES = Path(__file__).resolve().parents[1] / "hiddifypanel/proxy_v3/proxy_templates"
NAMES = [
    "sublink/subscription_header.j2",
    "xray/client/subscription_status.j2",
    "xray/client/proxies_group.j2",
    "singbox/client/subscription_status.j2",
]
LIMITS = [(10.05, "10.05GB"), (100.0, "100GB"), (1000.0, "1000GB"), (1024.0, "1TB"), (1536.0, "1.5TB"), (2000.0, "1.953TB"), (2048.0, "2TB")]


@pytest.mark.parametrize("value, text", [(100.0, "100"), (10.05, "10.05"), (0, "0"), (None, "0"), (-0.0001, "0")])
def test_short_number(value, text):
    assert short_number(value) == text


def test_short_number_without_decimals_keeps_integer_zeros():
    assert short_number(100, 0) == "100"


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("limit, text", LIMITS)
def test_template_limit(name, limit, text):
    # only the amount part of the template: the rest needs a whole render context
    source = (TEMPLATES / name).read_text(encoding="utf-8")
    start = source.index("usage_limit_GB < 1024")
    start = source.rindex("{%", 0, start)
    end = source.index("endif", start)
    end = source.index("%}", end) + 2
    variable = "name" if "set name" in source else "tag"
    template = Environment().from_string("{% set " + variable + " = '' %}" + source[start:end] + "{{ " + variable + " }}")
    user = SimpleNamespace(usage_limit_GB=limit, current_usage_GB=0.0)
    assert f"/{text}" in template.render(ctx=SimpleNamespace(user=user))
    if limit >= 1024:
        assert text == f"{short_number(limit / 1024)}TB"
