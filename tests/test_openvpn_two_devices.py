from pathlib import Path

import hiddifypanel.proxy_v3 as proxy_v3


def test_a_user_can_be_connected_with_two_devices():
    template = Path(proxy_v3.__file__).parent / "proxy_templates/hiddify-core/server/protocols/openvpn.j2"
    assert '"duplicate_cn": true' in template.read_text()
