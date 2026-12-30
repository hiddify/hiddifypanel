"""A batch of the parent's changes is written again when the database picks it to end a deadlock."""

from __future__ import annotations

from unittest import mock

import pytest
from sqlalchemy.exc import OperationalError

from hiddifypanel.hutils.node import sync_feed


def lost(code: int) -> OperationalError:
    return OperationalError("UPDATE user", {}, Exception(code, "try restarting transaction"))


def write(*results):
    with mock.patch.object(sync_feed, "_write_batch", side_effect=list(results)) as w, mock.patch.object(sync_feed.time, "sleep"):
        try:
            return sync_feed.apply_batch({}), w.call_count
        except OperationalError:
            return None, w.call_count


def test_a_deadlock_is_tried_again():
    assert write(lost(1213), lost(1213), "applied") == ("applied", 3)


@pytest.mark.parametrize(("code", "tries"), [(1213, 4), (1205, 2)])
def test_not_for_ever(code, tries):
    """A lock wait timeout comes after 50 s each: once more only."""
    assert write(*[lost(code)] * 9) == (None, tries)


def test_what_a_written_batch_needs_is_kept_when_the_answer_can_not_be_sent():
    import asyncio
    from types import SimpleNamespace

    from hiddifypanel.hutils.node import ws_client

    async def in_app(app, fn, *args):
        return sync_feed.Applied(users=1, admins=0, users_changed=True, outbounds_changed=False)

    async def send(message):
        raise ConnectionError("the parent went away")

    session = SimpleNamespace(pending=ws_client._Pending(), send=send, rows=0)
    with mock.patch.object(ws_client, "in_app", in_app), mock.patch.object(ws_client.ws_proto, "parse_changes", return_value={"cursor": {}, "more": False}), pytest.raises(ConnectionError):
        asyncio.run(ws_client._Client(None)._received(session, {"type": "changes"}))
    assert session.pending.users


def test_another_database_error_is_not_tried_again():
    assert write(lost(2006), "applied") == (None, 1)
