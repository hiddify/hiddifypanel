"""The JSON of a custom outbound may come as text (the page) or as an object (an API client): never a 500."""

import pytest

from hiddifypanel.models.outbound import OutboundMode
from hiddifypanel.proxy_v3.outbound_custom import CustomOutboundError, parse

ITEM = {"protocol": "socks", "settings": {"servers": [{"address": "192.0.2.1", "port": 1080}]}}


def test_an_object_is_taken_as_its_text():
    import json

    assert parse(OutboundMode.xray_outbound, ITEM).item == parse(OutboundMode.xray_outbound, json.dumps(ITEM)).item == ITEM


@pytest.mark.parametrize("value", [[ITEM], 5, True, None, "", {}, '{"protocol": ' + "9" * 5000 + "}", "[" * 100_000])
def test_anything_else_is_refused_with_a_reason(value):
    with pytest.raises(CustomOutboundError):
        parse(OutboundMode.xray_outbound, value)
