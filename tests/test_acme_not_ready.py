"""HAProxy of this server is down: no CA was asked to check it, so the next renewal tries again at once (no back-off)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

import pytest

from hiddifypanel.acme import issue, renew


@pytest.fixture(autouse=True)
def haproxy():
    with mock.patch.object(issue.challenges, "ready", return_value=True) as ready:
        yield ready


def test_no_order_is_made_while_haproxy_is_down(haproxy):
    haproxy.return_value = False
    order, client, dns = failing(AssertionError("asked"))
    with order, client as asked, dns, pytest.raises(issue.IssueError) as e:
        issue.issue("panel.example.com")
    assert e.value.retry_soon and not asked.called


def test_a_refusal_before_haproxy_went_down_still_counts():
    refused = issue.IssueError("rate limited", rate_limited=True, retry_after=3600)
    order, client, dns = failing([refused, issue.IssueError("down", not_ready=True)])
    with order, client, dns, pytest.raises(issue.IssueError) as e:
        issue.issue("panel.example.com")
    assert not e.value.retry_soon and "rate limited" in str(e.value) and e.value.retry_after == 3600


def failing(error: Exception):
    return mock.patch.object(issue, "_order", side_effect=error), mock.patch.object(issue.client, "get", return_value=mock.Mock()), mock.patch.object(issue, "check_dns", return_value=None)


def test_no_other_ca_is_asked():
    order, client, dns = failing(issue.IssueError("HAProxy does not answer", not_ready=True))
    with order as asked, client, dns, pytest.raises(issue.IssueError) as e:
        issue.issue("panel.example.com")
    assert e.value.not_ready and e.value.retry_soon
    assert asked.call_count == 1


def test_every_ca_is_asked_after_a_refusal():
    order, client, dns = failing(issue.IssueError("refused"))
    with order as asked, client, dns, pytest.raises(issue.IssueError) as e:
        issue.issue("panel.example.com")
    assert not e.value.retry_soon
    assert asked.call_count == len(issue.cas_for("panel.example.com"))


@pytest.mark.parametrize(("error", "waits"), [(issue.IssueError("down", not_ready=True), False), (issue.IssueError("late", timed_out=True), False), (issue.IssueError("refused"), True)])
def test_only_a_refusal_makes_the_next_renewal_wait(error, waits):
    with (
        mock.patch.object(renew.acme_issue, "issue", side_effect=error),
        mock.patch.object(renew, "wants_rsa", return_value=False),
        mock.patch.object(renew, "_failed", side_effect=lambda d, res, text, **_: res),
        mock.patch.object(renew.state, "set_job"),
        mock.patch.object(renew.state, "add_failure") as failure,
    ):
        renew._issue(SimpleNamespace(id=1), renew.DomainResult(1, "panel.example.com"))
    assert failure.called is waits
