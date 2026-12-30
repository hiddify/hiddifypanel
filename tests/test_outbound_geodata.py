"""An outbound's geosite:/geoip: entry that xray does not have would stop xray: it is rejected on save, and one that is
already stored is left out of the server config."""

from __future__ import annotations

from unittest import mock

import pytest
from flask import Flask

from hiddifypanel.database import db
from hiddifypanel.proxy_v3 import outbounds as ob
from hiddifypanel.proxy_v3 import xray_geodata


def dat(*codes: str) -> bytes:
    """A geo dat file: entries of (1: code, 2: some content), long enough for a two byte length."""
    out = b""
    for code in codes:
        entry = bytes([0x0A, len(code)]) + code.encode() + bytes([0x12, 0xC8, 0x01]) + bytes(200)
        out += bytes([0x0A, 0x80 | (len(entry) & 0x7F), len(entry) >> 7]) + entry
    return out


@pytest.fixture
def assets(tmp_path):
    (tmp_path / "geosite.dat").write_bytes(dat("CN", "GOOGLE", "GEOLOCATION-!CN"))
    (tmp_path / "geoip.dat").write_bytes(dat("CN", "IR", "PRIVATE"))
    with mock.patch.object(xray_geodata, "ASSET_DIR", tmp_path):
        yield tmp_path


def test_unknown_entries_are_invalid(assets):
    good = ["geosite:google", "geosite:google@ads", "geosite:geolocation-!cn", "geoip:ir", "geoip:!cn"]
    bad = ["geosite:google-cn", "geoip:google", "geosite:!cn", "geoip:!zz"]
    assert ob.invalid_entries("geosites", good + bad) == bad


@pytest.mark.parametrize("content", [None, b"", b"not a dat file", dat("CN")[:-5]])
def test_nothing_is_judged_without_a_readable_dat(assets, content):
    (assets / "geosite.dat").unlink()
    if content is not None:
        (assets / "geosite.dat").write_bytes(content)
    assert ob.invalid_entries("geosites", ["geosite:google-cn"]) == []


def test_stored_unknown_entry_is_left_out_of_the_config(assets):
    from hiddifypanel.models.outbound import OutboundMode

    app = Flask("outbound-geodata-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context(), mock.patch.object(ob, "_is_child_panel", return_value=False), mock.patch.object(ob, "_warp_setting_enabled", return_value=False), mock.patch.object(ob, "_panel_routing_allowlist", return_value=([], [])), mock.patch.object(ob, "_user_routes", return_value=[]):
        db.create_all()
        ob.sync_builtin_outbounds(0, commit=False)
        block = next(r for r in ob.ordered_rows() if r.mode == OutboundMode.block)
        block.geosites = ["geosite:google-cn", "geosite:google", "geoip:ir", "geoip:zz"]
        db.session.commit()

        out = ob.build_outbounds_var(0, hconfig=mock.Mock(country="ir", warp_mode="disable", warp_tos_accepted=False))

        item = next(o for o in out.items if o.mode == str(OutboundMode.block))
        assert item.geosites == ["geosite:google"]
        assert item.geoips == ["geoip:ir"]
        db.session.remove()
        db.drop_all()
