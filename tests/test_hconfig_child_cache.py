"""Settings are cached per child: hconfig(key) read for a node (g.child) and for this panel must not share one cache
entry (a Protocols switch saved as off on a panel with nodes showed on again)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from flask import Flask

from hiddifypanel import g
from hiddifypanel.models.config import _with_child, get_hconfigs, get_hconfigs_json, hconfig


class FakeCached:
    """Stands in for a redis_cache function: records the arguments the cache would build its key from."""

    def __init__(self, fn):
        self.__wrapped__ = fn
        self.__name__ = self.__qualname__ = f"_{fn.__name__}"
        self.__doc__ = fn.__doc__
        self.keys: list[tuple] = []

    def _key(self, args, kwargs):
        # in the order given, as redis_cache's key (a pickled dict built from args, then kwargs)
        named = dict(zip(self.__wrapped__.__code__.co_varnames, args, strict=False))
        return tuple({**named, **kwargs}.items())

    def __call__(self, *args, **kwargs):
        self.keys.append(("get", self._key(args, kwargs)))
        return self.__wrapped__(*args, **kwargs)

    def invalidate(self, *args, **kwargs):
        self.keys.append(("del", self._key(args, kwargs)))

    def invalidate_all(self):
        self.keys.append(("del-all", ()))


def setting(key, child_id):
    return f"{key}@{child_id}"


@pytest.fixture
def app():
    app = Flask("hconfig-child-cache-test")
    with app.app_context():
        yield app


def test_key_has_the_resolved_child(app):
    cached = FakeCached(setting)
    f = _with_child(cached)

    g.child = SimpleNamespace(id=2)
    assert f("wireguard_enable") == "wireguard_enable@2"
    g.child = SimpleNamespace(id=0)
    assert f("wireguard_enable") == "wireguard_enable@0"
    assert f("wireguard_enable", 2) == "wireguard_enable@2"
    assert f("wireguard_enable", child_id=2) == "wireguard_enable@2"
    assert f(key="wireguard_enable", child_id=None) == "wireguard_enable@0"

    keys = [k for op, k in cached.keys if op == "get"]
    assert all(dict(k)["child_id"] is not None for k in keys)
    assert dict(keys[0])["child_id"] == 2 and dict(keys[1])["child_id"] == 0


def test_invalidate_and_uncached_resolve_the_child(app):
    cached = FakeCached(setting)
    f = _with_child(cached)
    g.child = SimpleNamespace(id=3)

    f.invalidate("k")
    f.invalidate(child_id=1, key="k")
    assert [k for op, k in cached.keys] == [(("key", "k"), ("child_id", 3)), (("key", "k"), ("child_id", 1))]
    assert f.__wrapped__("k") == "k@3"
    f.invalidate_all()
    assert cached.keys[-1] == ("del-all", ())


def test_every_call_form_is_one_key(app):
    cached = FakeCached(setting)
    f = _with_child(cached)
    g.child = SimpleNamespace(id=0)

    f("k", 2)
    f("k", child_id=2)
    f(key="k", child_id=2)
    f(child_id=2, key="k")
    f.invalidate(child_id=2, key="k")
    assert len({k for op, k in cached.keys}) == 1
    with pytest.raises(TypeError):
        f(child_id=2)
    with pytest.raises(TypeError):
        f("k", 2, other=1)


def test_public_functions_are_wrapped():
    for f in (hconfig, get_hconfigs, get_hconfigs_json):
        assert f.cached.__wrapped__.__code__.co_varnames[f.cached.__wrapped__.__code__.co_argcount - 1] == "child_id"
        assert callable(f.invalidate) and callable(f.invalidate_all) and callable(f.__wrapped__)


def test_bookkeeping_settings_are_not_cached(app):
    cached = FakeCached(setting)
    f = _with_child(cached, uncached_keys=frozenset({"parent_sync_cursor"}))
    g.child = SimpleNamespace(id=0)
    assert f("parent_sync_cursor") == "parent_sync_cursor@0"
    assert f("other") == "other@0"
    assert [dict(k)["key"] for op, k in cached.keys] == ["other"]  # only the other one went through the cache


@pytest.fixture
def db_app():
    from hiddifypanel.database import db

    app = Flask("hconfig-forget-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context():
        db.create_all()
        yield db
        db.session.remove()
        db.drop_all()


def test_cache_is_cleared_by_the_outer_commit_not_a_savepoint(db_app):
    # outbounds._config_changed saves inside begin_nested(): releasing that SAVEPOINT fires after_commit too
    from unittest import mock

    from hiddifypanel.cache import CacheMode, cache
    from hiddifypanel.models import BoolConfig, ConfigEnum

    with mock.patch.object(cache, "invalidate") as invalidate, mock.patch("hiddifypanel.hutils.node.child.schedule_notify_parent_config_changed"):
        db_app.session.add(BoolConfig(key=ConfigEnum.wireguard_enable, value=True, child_id=0))
        db_app.session.flush()
        with db_app.session.begin_nested():
            db_app.session.add(BoolConfig(key=ConfigEnum.vless_enable, value=True, child_id=0))
        invalidate.assert_not_called()
        try:
            with db_app.session.begin_nested():
                db_app.session.add(BoolConfig(key=ConfigEnum.trojan_enable, value=True, child_id=0))
                db_app.session.flush()
                raise ValueError
        except ValueError:
            pass
        invalidate.assert_not_called()
        db_app.session.commit()
        assert invalidate.call_count == 1 and CacheMode.settings in invalidate.call_args.args


def test_a_written_setting_is_forgotten_again_when_the_transaction_ends(db_app):
    # a read before the end may cache a value that is rolled back (also by a SAVEPOINT), or the old value from another
    # request: the written keys are cleared once more at the end of the outermost transaction, whatever its outcome
    from unittest import mock

    from hiddifypanel.cache import cache
    from hiddifypanel.models import config
    from hiddifypanel.models.config_enum import ConfigEnum

    k = ConfigEnum.wireguard_enable
    with (
        mock.patch.object(config.hconfig, "invalidate") as forget,
        mock.patch.object(config.get_hconfigs, "invalidate") as forget_dict,
        mock.patch.object(config.get_hconfigs_json, "invalidate"),
        mock.patch.object(cache, "invalidate"),
        mock.patch("hiddifypanel.hutils.node.child.schedule_notify_parent_config_changed"),
    ):
        for end in (db_app.session.rollback, db_app.session.close, db_app.session.commit):
            forget.reset_mock()
            forget_dict.reset_mock()
            config.set_hconfig(k, True, child_id=0, commit=False)
            config.set_hconfig(ConfigEnum.vless_enable, True, child_id=0, commit=False)
            with db_app.session.begin_nested():
                pass
            assert forget.call_count == 2  # before each write; a SAVEPOINT release is not the end
            end()
            assert forget.call_args_list[2:] in ([mock.call(k, 0), mock.call(ConfigEnum.vless_enable, 0)], [mock.call(ConfigEnum.vless_enable, 0), mock.call(k, 0)]), end.__name__
            assert forget_dict.call_args_list == [mock.call(0)] * 3, end.__name__  # 2 writes + once per child at the end

        # bookkeeping settings are not cached by hconfig(): only the dicts are cleared at the end
        forget.reset_mock()
        forget_dict.reset_mock()
        config.set_hconfig(ConfigEnum.parent_sync_cursor, "7", child_id=0, commit=False)
        db_app.session.commit()
        assert forget.call_count == 1 and forget_dict.call_count == 2

        # a Redis error on one clear does not stop the others
        forget.reset_mock()
        forget_dict.reset_mock()
        forget.side_effect = [None, None, ConnectionError("redis down"), None]
        config.set_hconfig(k, True, child_id=0, commit=False)
        config.set_hconfig(ConfigEnum.vless_enable, True, child_id=0, commit=False)
        db_app.session.rollback()
        assert forget.call_count == 4 and forget_dict.call_count == 3
