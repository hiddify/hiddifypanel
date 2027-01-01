"""A removed node leaves nothing behind: no "cannot be reached" notice, no record of its usage reports. And the notice never
shows a node's secret path."""

from __future__ import annotations

import datetime
import time
from unittest import mock

import pytest
from apiflask import APIFlask

from hiddifypanel.database import db


@pytest.fixture
def panel():
    from hiddifypanel.models import AppliedUsageBatch, Child, ChildMode

    app = APIFlask("node-removal-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.test_request_context(), mock.patch("hiddifypanel.cache.cache.invalidate", return_value=True), mock.patch("hiddifypanel.cache.cache.invalidate_all_cached_functions"):
        db.create_all()
        db.session.add(Child(id=1, unique_id="me", name="me", mode=ChildMode.virtual))
        for i in (2, 3):
            db.session.add(Child(id=i, unique_id=f"n{i}", name=f"n{i}", mode=ChildMode.remote))
            AppliedUsageBatch.record(i, f"batch{i}", datetime.datetime.now())
        db.session.commit()
        yield Child
        db.session.remove()
        db.drop_all()


def test_a_removed_node_is_not_reported_as_unreachable(panel):
    from hiddifypanel import hutils
    from hiddifypanel.panel.commercial.restapi.v2.admin import nodes_api

    rows = [{"id": i, "name": f"n{i}", "code": "timeout", "detail": ""} for i in (2, 3)]
    with mock.patch.dict(nodes_api._problems, at=time.monotonic(), rows=rows), mock.patch.object(hutils.node, "is_child", return_value=False):
        answer = nodes_api.NodeProblemsApi.get
        assert [p["id"] for p in answer(None)["problems"]] == [2, 3]
        hutils.node.parent.remove_node(panel.by_id(2))
        assert [p["id"] for p in answer(None)["problems"]] == [3]


def test_the_record_of_its_usage_reports_goes_too(panel):
    from hiddifypanel import hutils
    from hiddifypanel.models import AppliedUsageBatch

    hutils.node.parent.remove_node(panel.by_id(2))
    assert [b.child_id for b in AppliedUsageBatch.query.all()] == [3]


@pytest.mark.parametrize(
    "text",
    [
        "HTTPSConnectionPool(host='node.example.com', port=443): Max retries exceeded with url: /SecretPath/api/v2/panel/ping/ (Caused by ConnectTimeoutError('timed out'))",
        "404 Client Error: Not Found for url: https://node.example.com/SecretPath/api/v2/panel/ping/",
    ],
)
def test_the_secret_path_is_cut(text):
    from hiddifypanel.hutils.node.api_client import NodeApiErrorSchema
    from hiddifypanel.hutils.node.shared import contact_error

    for answer in (NodeApiErrorSchema(msg=text, stacktrace="", code=0, reason="ConnectTimeout"), text):
        detail = contact_error(answer)[1]
        assert "SecretPath" not in detail
        assert "node.example.com" in detail


def test_a_failed_registration_does_not_show_it_either():
    from hiddifypanel.hutils.node.parent import NodeRegisterError

    error = NodeRegisterError("unreachable", "node.example.com: Max retries exceeded with url: /SecretPath/api/v2/panel/ping/", "between")
    assert "SecretPath" not in error.detail and "SecretPath" not in str(error)
