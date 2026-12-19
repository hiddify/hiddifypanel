"""Each node turns its own WARP on or off: an import of the parent's outbounds keeps the node's WARP (its setting decides
the WARP row) and a parent without the WARP terms does not take the node's acceptance back."""

from __future__ import annotations

from unittest import mock

import pytest
from flask import Flask

from hiddifypanel.database import db
from hiddifypanel.hutils.node.api_client import NodeApiErrorSchema


@pytest.fixture
def node():
    """A panel with the built-in outbounds, its settings in a dict (``settings``) instead of the cached hconfig."""
    import hiddifypanel.models as models
    from hiddifypanel.models import ConfigEnum
    from hiddifypanel.proxy_v3 import outbounds as ob

    app = Flask("warp-per-node-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    settings = {ConfigEnum.warp_mode: "disable", ConfigEnum.warp_tos_accepted: False}

    def get(key, child_id=None):
        return settings.get(key)

    get.__wrapped__ = get  # the stored value (as hconfig.__wrapped__)

    def put(key, value, child_id=None, commit=True):
        settings[key] = value
        if key == ConfigEnum.warp_node_own:  # also as a row, as the panel stores it
            row = db.session.query(models.BoolConfig).filter_by(key=key, child_id=0).first()
            if row is None:
                db.session.add(models.BoolConfig(key=key, value=value, child_id=0))
            else:
                row.value = value
            db.session.flush()

    with (
        app.app_context(),
        mock.patch.object(models, "hconfig", get),
        mock.patch.object(models, "set_hconfig", put),
        mock.patch.object(ob, "_is_child_panel", return_value=True),
    ):
        db.create_all()
        ob.sync_builtin_outbounds(0, commit=False)
        ob.on_warp_mode_changed(0, "disable")
        db.session.commit()
        yield ob, settings
        db.session.remove()
        db.drop_all()


def warp_row(ob):
    from hiddifypanel.models.outbound import OutboundMode

    rows = ob.ordered_rows()
    warp = next(r for r in rows if r.mode == OutboundMode.warp)
    return warp, ob.default_row(rows) is warp


def parent_items(ob, *, accepted=False):
    """What a parent with WARP off sends (its rows as they are now: WARP off, not the default)."""
    items = ob.export_rows()
    for item in items:
        if str(item.mode).endswith("warp"):
            item.tos_accepted = accepted
    return items


def test_a_nodes_own_warp_stays_on_after_an_import(node):
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    items = parent_items(ob)
    # the node's admin turns its WARP on (terms accepted on the node): its WARP is its own from now on
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_tos_accepted] = True
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")
    db.session.commit()
    assert warp_row(ob) == (warp_row(ob)[0], True) and warp_row(ob)[0].enabled

    # the parent (WARP off, no terms) sends its outbounds: the node's WARP stays on and the default, its terms stay
    changed = ob.import_rows(items)
    db.session.commit()
    warp, is_default = warp_row(ob)
    assert warp.enabled and is_default
    assert settings[ConfigEnum.warp_mode] == "all"
    assert settings[ConfigEnum.warp_tos_accepted] is True
    assert changed is False  # nothing of the node's changed: no apply for nothing
    # and again: still nothing
    assert ob.import_rows(items) is False


def test_a_node_with_warp_off_keeps_it_off_when_the_parent_has_it_on(node):
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")  # the parent's rows: WARP on and the default
    items = parent_items(ob, accepted=True)
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "disable"
    ob.on_warp_mode_changed(0, "disable")
    db.session.commit()

    ob.import_rows(items)
    db.session.commit()
    warp, is_default = warp_row(ob)
    assert not warp.enabled and not is_default
    assert ob.default_row(ob.ordered_rows()) is not None  # another row (Direct) carries the traffic
    # the parent's acceptance is taken (a grant, not a revoke)
    assert settings[ConfigEnum.warp_tos_accepted] is True


def test_a_node_that_never_set_its_warp_follows_the_parent(node):
    # every node before this change, and a new one: the parent's WARP and terms, as before
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")  # the parent's rows: WARP on and the default
    items = parent_items(ob, accepted=True)
    settings[ConfigEnum.warp_mode] = "disable"
    settings[ConfigEnum.warp_tos_accepted] = False
    ob.on_warp_mode_changed(0, "disable")
    db.session.commit()

    assert ob.import_rows(items) is True
    db.session.commit()
    assert settings[ConfigEnum.warp_mode] == "all" and settings[ConfigEnum.warp_tos_accepted] is True
    warp, is_default = warp_row(ob)
    assert warp.enabled and is_default
    # an acceptance is not taken back by a parent without one: the node's admin may have given it on the node
    ob.import_rows(parent_items(ob, accepted=False))
    assert settings[ConfigEnum.warp_tos_accepted] is True


def test_a_change_of_the_setting_by_itself_does_not_make_the_warp_its_own(node):
    # a restore or the parent's sync writes the setting too: only the admin's save (settings API) marks the node
    from types import SimpleNamespace

    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob._config_changed(conf=SimpleNamespace(key=ConfigEnum.warp_mode, value="all", child_id=0), old_value="disable")
    assert ob.warp_is_nodes_own() is False
    assert not warp_row(ob)[0].enabled  # a following node's rows stay the parent's (a restore writing the setting)
    # an own node's setting drives its row
    ob.make_warp_nodes_own()
    ob._config_changed(conf=SimpleNamespace(key=ConfigEnum.warp_mode, value="all", child_id=0), old_value="disable")
    warp, is_default = warp_row(ob)
    assert warp.enabled and is_default


def test_a_restore_brings_the_mark_with_the_warp_setting():
    # a node's own backup (e.g. restored on a new server) brings its WARP setting and whether it is the node's own
    from hiddifypanel.models import ConfigEnum, config
    from hiddifypanel.models.external_model.node import HConfigModel

    with mock.patch.object(config, "set_hconfig") as written:
        config.upsert_config(HConfigModel.coerce({"key": "warp_node_own", "value": True}), child_id=0)
    written.assert_called_once()
    assert written.call_args.args[:3] == (ConfigEnum.warp_node_own, True, 0)


def test_applying_the_configs_aligns_an_own_nodes_warp_row(node):
    # a sync at the same moment as a save may leave the row behind the setting: the apply puts it right
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "all"  # the setting, without its row (as left by such a race)
    db.session.commit()
    assert not warp_row(ob)[0].enabled
    assert ob.align_nodes_own_warp() is True
    warp, is_default = warp_row(ob)
    assert warp.enabled and is_default
    db.session.commit()
    assert ob.align_nodes_own_warp() is True  # an own node: the caller commits (the mark's lock goes)
    db.session.commit()
    assert warp_row(ob)[0].enabled


def test_following_the_parent_again_pulls_its_warp_at_once(node):
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    # the parent: WARP on and the default, terms accepted
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")
    items = parent_items(ob, accepted=True)
    # the node: its own WARP, off
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "disable"
    ob.on_warp_mode_changed(0, "disable")
    db.session.commit()

    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items):
        assert ob.follow_parents_warp() == ("changed", "")
    assert ob.warp_is_nodes_own() is False
    assert settings[ConfigEnum.warp_mode] == "all"
    warp, is_default = warp_row(ob)
    assert warp.enabled and is_default


def test_an_unreachable_parent_leaves_the_node_its_own_warp(node):
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")
    db.session.commit()
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=NodeApiErrorSchema(msg="timed out", code=0, reason="ConnectTimeout")):
        assert ob.follow_parents_warp() == ("unreachable", "")
    assert ob.warp_is_nodes_own() is True
    assert warp_row(ob)[0].enabled


def test_following_takes_the_parents_setting_even_when_the_rows_are_equal(node):
    # the node's own setting may differ from its rows (a save racing a sync): following takes the parent's setting
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    items = parent_items(ob, accepted=False)  # the parent: WARP off
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "all"  # but the rows still the parent's (off)
    db.session.commit()
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items):
        assert ob.follow_parents_warp() == ("changed", "")
    assert settings[ConfigEnum.warp_mode] == "disable"
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items):
        assert ob.follow_parents_warp() == ("already", "")


def test_an_old_parent_or_a_failure_leaves_the_node_its_own_warp(node):
    import hiddifypanel.models as models
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    items = parent_items(ob, accepted=False)
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")
    db.session.commit()
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=None):
        assert ob.follow_parents_warp() == ("old_parent", "")
    assert ob.warp_is_nodes_own() is True
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items), \
            mock.patch.object(ob, "import_rows", side_effect=RuntimeError("boom")):
        assert ob.follow_parents_warp() == ("failed", "")
    # rolled back: the stored mark (the settings dict here is no transaction)
    assert db.session.query(models.BoolConfig).filter_by(key=ConfigEnum.warp_node_own, child_id=0).one().value is True
    assert warp_row(ob)[0].enabled


def test_following_the_same_warp_is_unchanged(node):
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    settings[ConfigEnum.warp_mode] = "all"
    settings[ConfigEnum.warp_tos_accepted] = True
    ob.on_warp_mode_changed(0, "all")
    items = parent_items(ob, accepted=True)
    ob.make_warp_nodes_own()  # own, but the same WARP (and terms) as the parent
    db.session.commit()
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items):
        assert ob.follow_parents_warp() == ("unchanged", "")
    assert ob.warp_is_nodes_own() is False


def test_a_parent_that_refuses_says_why_and_the_node_keeps_its_own_warp(node):
    ob, _ = node
    ob.make_warp_nodes_own()
    db.session.commit()
    refused = NodeApiErrorSchema(msg='HTTP 404 | body={"message": "Unknown node"}', code=404, reason="")
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=refused):
        result, why = ob.follow_parents_warp()
    assert result == "refused" and "Unknown node" in why
    challenge = NodeApiErrorSchema(msg="403 Client Error: Forbidden for url: x | body=<!DOCTYPE html>", code=403, reason="Forbidden")
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=challenge):
        assert ob.follow_parents_warp() == ("unreachable", "")  # a CDN's page, not the parent: try later
    gateway = NodeApiErrorSchema(msg="Bad gateway", code=502, reason="")
    with mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=gateway):
        assert ob.follow_parents_warp() == ("unreachable", "")
    assert ob.warp_is_nodes_own() is True


def test_a_sync_during_the_fetch_makes_it_fetch_again(node):
    # a sync that brings the parent's outbounds while they are fetched: the fetched ones may be older, so fetch again
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob.make_warp_nodes_own()
    settings[ConfigEnum.warp_mode] = "all"
    ob.on_warp_mode_changed(0, "all")
    db.session.commit()
    items = parent_items(ob, accepted=False)
    calls = []

    def fetch_with_a_sync_meanwhile():
        calls.append(1)
        row = ob.ordered_rows()[-1]
        row.name = f"{row.name}-{len(calls)}"  # what a sync committed meanwhile
        db.session.commit()
        return items

    with (
        mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", side_effect=fetch_with_a_sync_meanwhile),
        mock.patch("time.sleep"),
    ):
        assert ob.follow_parents_warp() == ("busy", "")
    assert len(calls) == 3 and ob.warp_is_nodes_own() is True


def test_a_sync_holding_the_lock_makes_it_busy_without_fetching_again(node):
    from sqlalchemy.exc import OperationalError

    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob.make_warp_nodes_own()
    db.session.commit()
    items = parent_items(ob)
    real = ob.warp_is_nodes_own

    def locked_by_a_sync(*, lock=False, nowait=False):
        if nowait:
            raise OperationalError("SELECT ... FOR UPDATE NOWAIT", {}, Exception(1205, "Lock wait timeout exceeded"))
        return real(lock=lock)

    with (
        mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items) as fetch,
        mock.patch.object(ob, "warp_is_nodes_own", side_effect=locked_by_a_sync),
        mock.patch("time.sleep"),
    ):
        assert ob.follow_parents_warp() == ("busy", "")
    assert fetch.call_count == 1 and real() is True



def test_a_sync_does_not_write_over_a_save_that_makes_warp_the_nodes_own(node):
    # a following node: the parent's outbounds change while a save holds the mark (it makes WARP the node's own)
    from sqlalchemy.exc import OperationalError

    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    settings[ConfigEnum.warp_mode] = "all"  # what the save is writing
    items = parent_items(ob)
    for item in items:
        item.name = f"{item.name} (renamed on the parent)"
    real = ob.warp_is_nodes_own

    def held_by_the_save(*, lock=False, nowait=False):
        if nowait:
            raise OperationalError("SELECT ... FOR UPDATE NOWAIT", {}, Exception(3572, "Statement aborted because lock(s) could not be acquired"))
        return real(lock=lock)

    with mock.patch.object(ob, "warp_is_nodes_own", side_effect=held_by_the_save):
        assert ob.import_rows(items) is True  # the rows are the parent's
    assert settings[ConfigEnum.warp_mode] == "all"  # the save's setting is not written over


def test_an_import_during_the_fetch_that_left_the_rows_as_they_were_makes_it_fetch_again(node):
    # an own node: a sync that changed only the parent's WARP leaves the rows as they were (its WARP is put back)
    from hiddifypanel.models import ConfigEnum

    ob, settings = node
    ob.make_warp_nodes_own()
    db.session.commit()
    items = parent_items(ob)
    counts = iter([1, 2, 2, 2])  # an import between the first look and the lock, then none

    with (
        mock.patch("hiddifypanel.hutils.node.child.fetch_parent_outbounds", return_value=items) as fetch,
        mock.patch.object(ob, "_imports_count", side_effect=lambda: next(counts)),
        mock.patch("time.sleep"),
    ):
        assert ob.follow_parents_warp()[0] in ("changed", "unchanged")
    assert fetch.call_count == 2 and ob.warp_is_nodes_own() is False
