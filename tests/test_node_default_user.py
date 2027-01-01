"""A new node does not bring the unused "default" user of its first setup to the parent; any other user comes along."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from unittest import mock

import pytest

from hiddifypanel.hutils.node import child


def user(name="default", usage=0, start=None, limit=3000, days=3650, comment="", telegram_id=None):
    return SimpleNamespace(name=name, current_usage=usage, start_date=start, usage_limit_GB=limit, package_days=days, comment=comment, telegram_id=telegram_id)


@pytest.mark.parametrize(
    ("users", "stays"),
    [
        ([user()], True),
        ([user(usage=5)], False),
        ([user(start=datetime.date(2026, 1, 1))], False),
        ([user(name="Ali")], False),
        ([user(limit=50)], False),  # the admin changed it, and may have given it out
        ([user(days=30)], False),
        ([user(comment="Sara")], False),
        ([user(telegram_id=5)], False),
        ([user(), user(name="Ali")], False),
        ([], False),
    ],
)
def test_only_the_unused_default_user_stays_home(users, stays):
    with mock.patch.object(child, "User") as model:
        model.query.filter.return_value.limit.return_value.all.return_value = users
        assert child._only_unused_default_user() is stays
