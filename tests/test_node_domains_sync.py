"""The main panel stores a node's domains before it writes when the node was last heard from: that goes over a connection of
its own, which would wait for the node's row that a new domain keeps locked until the commit."""

from __future__ import annotations

from unittest import mock

from apiflask import APIFlask


def test_the_domains_are_committed_before_the_nodes_time_is_written():
    from hiddifypanel.models.child import Child

    with APIFlask("node-domains-sync-test").app_context():  # its decorators need an app
        from hiddifypanel.panel.commercial.restapi.v2.parent import sync_api

    steps = []
    node = Child(unique_id="n")
    with (
        mock.patch.object(sync_api.Domain, "bulk_register", side_effect=lambda *a, **k: steps.append("domains")),
        mock.patch("hiddifypanel.models.child.db") as db,
        mock.patch("hiddifypanel.models.child.inspect", return_value=mock.Mock(persistent=True, modified=False)),
        mock.patch("hiddifypanel.models.child.set_committed_value"),
        mock.patch.object(sync_api, "cache"),
        mock.patch.object(sync_api, "db"),
    ):
        db.session.commit.side_effect = lambda: steps.append("commit")
        db.engine.begin.side_effect = lambda: steps.append("own connection") or mock.MagicMock()
        sync_api.SyncApi._store({"domains": [{"domain": "new.example.com"}]}, node)
    assert steps == ["domains", "commit", "own connection"]
