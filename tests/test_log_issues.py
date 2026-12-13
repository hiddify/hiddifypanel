"""The Logs list marks a log red only for real errors of the last 24 hours (apply_api._scan_issues / _log_issues)."""

from __future__ import annotations

import os
import time

import pytest

from hiddifypanel.panel.commercial.restapi.v2.admin import apply_api as a


def now_stamp(offset_s: int = 0) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + offset_s))


def scan(tmp_path, text: str, recent_from: int = 0) -> dict:
    p = tmp_path / "x.err.log"
    p.write_text(text)
    return a._scan_issues(p, p.stat().st_size, recent_from)


def test_timed_errors_old_and_new(tmp_path):
    r = scan(tmp_path, f"{now_stamp(-3 * 86400)} | ERROR | old\n{now_stamp()} | ERROR | new\n{now_stamp()} | WARNING | w\n", recent_from=10**9)
    assert r == {"errors": 2, "recent": 1}


def test_untimed_errors_are_recent_only_in_the_new_bytes(tmp_path):
    old = "\x1b[31mERROR\x1b[0m[0001] reload service: missing resolver\n"
    r = scan(tmp_path, old + "FATAL[0002] start service: bind: address already in use\n", recent_from=len(old))
    assert r == {"errors": 2, "recent": 1}


def test_routine_network_errors_are_not_counted(tmp_path):
    r = scan(tmp_path, "ERROR[0042] inbound/vless: process connection from a client: EOF\nERROR i/o timeout\n")
    assert r["errors"] == 0


def test_a_traceback_and_its_chained_ones_count_once(tmp_path):
    text = (
        f"{now_stamp()} | ERROR | broke\nTraceback (most recent call last):\n  File \"x\"\nValueError: b\n\n"
        "During handling of the above exception, another exception occurred:\n\nTraceback (most recent call last):\n  File \"y\"\nKeyError: k\n"
    )
    assert scan(tmp_path, text)["errors"] == 1


@pytest.mark.parametrize(
    "line,counted",
    [("<11>Dec  6 12:00:00 haproxy[1]: Server be/s1 is DOWN", True), ("<14>Dec  6 12:00:00 haproxy[1]: info", False), ("[ALERT] (1) : cannot bind", True), ("fatal error: concurrent map writes", True), ("2026/12/06 [Error] app: failed", True), ("E: Unable to locate package x", True), ("H3_NO_ERROR (local)", False)],
)
def test_formats(tmp_path, line, counted):
    assert scan(tmp_path, line + "\n")["errors"] == (1 if counted else 0)


def test_explicit_offsets_and_future_times(tmp_path):
    utc_now = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
    assert scan(tmp_path, f"[{utc_now} +0000] [ERROR] worker died\n", recent_from=10**9)["recent"] == 1
    # a time in the future is not trusted (taken as untimed: recent only by position)
    assert scan(tmp_path, f"{now_stamp(86400)} | ERROR | future\n", recent_from=10**9)["recent"] == 0


def test_sizes_over_time_tell_new_bytes(tmp_path, monkeypatch):
    store: dict = {}
    monkeypatch.setattr(a, "_issues_state", lambda: dict(store))
    monkeypatch.setattr(a, "_save_issues_state", lambda st: store.update(st))
    log = tmp_path / "core.err.log"
    log.write_text("ERROR[0001] old trouble\n")
    first = a._log_issues([(log, log.stat())])["core.err.log"]
    assert first == {"errors": 1, "recent": 0}  # first sight: an untimed error is not taken as new
    with log.open("a") as fh:
        fh.write("ERROR[0002] new trouble\n")
    os.utime(log, (time.time() + 1, time.time() + 1))
    second = a._log_issues([(log, log.stat())])["core.err.log"]
    assert second == {"errors": 2, "recent": 1}
    assert "core.err.log" in store
