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
        named = dict(zip(self.__wrapped__.__code__.co_varnames, args))
        return tuple(sorted({**named, **kwargs}.items(), key=lambda kv: kv[0]))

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
    f.invalidate(key="k", child_id=1)
    assert [dict(k) for op, k in cached.keys] == [{"key": "k", "child_id": 3}, {"key": "k", "child_id": 1}]
    assert f.__wrapped__("k") == "k@3"
    f.invalidate_all()
    assert cached.keys[-1] == ("del-all", ())


def test_public_functions_are_wrapped():
    for f in (hconfig, get_hconfigs, get_hconfigs_json):
        assert f.cached.__wrapped__.__code__.co_varnames[f.cached.__wrapped__.__code__.co_argcount - 1] == "child_id"
        assert callable(f.invalidate) and callable(f.invalidate_all) and callable(f.__wrapped__)
