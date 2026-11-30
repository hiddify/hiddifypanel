"""Is there a newer panel? The latest hiddifypanel release on GitHub against this panel's version.

The answer is kept 24 hours (so the panel asks GitHub at most once a day, whoever opens it); ``?force=1`` (the
"Check for updates" button) asks again at once. A release install looks only at releases; a beta or develop install also
at pre-releases. The answer also names the latest release and the latest pre-release, so the admin sees both tracks.

The changelog between two versions (``/panel-version/changes/``) is built from GitHub's compare of their tags: the
commits, grouped by their Conventional Commits type. A pair of tags never changes, so its answer is kept a week.
"""

from __future__ import annotations

import json
import re
import time

from flask import abort, request
from flask.views import MethodView
from packaging.version import InvalidVersion, Version

from hiddifypanel import __version__ as current_version
from hiddifypanel.auth import login_required
from hiddifypanel.cache import redis_client
from hiddifypanel.hutils import LazyLoader
from hiddifypanel.models import Role
from hiddifypanel.models.config import ConfigEnum, hconfig

requests = LazyLoader("requests")

CHECK_EVERY_S = 24 * 3600
#: a failed look is tried again sooner than a day
RETRY_AFTER_ERROR_S = 3600
REDIS_KEY = "hiddify:panel_update_check"
RELEASES_URL = "https://api.github.com/repos/hiddify/hiddifypanel/releases?per_page=30"
COMPARE_URL = "https://api.github.com/repos/hiddify/hiddifypanel/compare/v{base}...v{head}"
COMPARE_HTML = "https://github.com/hiddify/hiddifypanel/compare/v{base}...v{head}"
COMMIT_HTML = "https://github.com/hiddify/hiddifypanel/commit/{sha}"
PR_HTML = "https://github.com/hiddify/hiddifypanel/pull/{number}"
CHANGES_KEY = "hiddify:panel_changes:{base}:{head}"
CHANGES_KEEP_S = 7 * 24 * 3600
#: release notes the release workflow writes when it has none
EMPTY_NOTES = ("", "error in change log")
#: ``type(scope)!: text (#123)``
COMMIT_RE = re.compile(r"^(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?!?:\s*(?P<text>.+)$")
PR_RE = re.compile(r"\s*\(#(\d+)\)\s*$")
#: the groups of the changelog, in the order they are shown; any other type goes to ``other``
GROUPS = ("feat", "fix", "perf", "style", "other")
#: commits that only make the release, not a change
SKIP_TYPES = ("release", "chore", "ci", "build", "test", "tests")
GITHUB_HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "hiddify-panel"}


def _version(text: str) -> Version | None:
    try:
        return Version(text.lstrip("vV"))
    except InvalidVersion:
        return None


def _channel() -> str:
    """The package mode: ``release`` (releases only), ``beta`` or ``develop`` (pre-releases too)"""
    mode = hconfig(ConfigEnum.package_mode) or "release"
    return mode if mode in ("release", "beta", "develop") else "release"


def _notes(body) -> str:
    """The release's own notes, or '' when the release workflow left none"""
    text = str(body or "").strip()
    return "" if text.lower() in EMPTY_NOTES else text[:6000]


def _fetch_releases(channel: str) -> dict:
    """The highest version on the channel, and the latest release and pre-release; raises when GitHub cannot be asked."""
    response = requests.get(RELEASES_URL, timeout=10, headers=GITHUB_HEADERS)
    response.raise_for_status()
    found: list[tuple[Version, dict]] = []
    for release in response.json():
        if release.get("draft"):
            continue
        version = _version(str(release.get("tag_name", "")))
        if version:
            found.append((version, release))
    found.sort(key=lambda pair: pair[0], reverse=True)

    def track(prerelease: bool) -> list[dict]:
        return [
            {"version": str(version), "date": release.get("published_at"), "url": release.get("html_url"), "notes": _notes(release.get("body"))}
            for version, release in found
            if bool(release.get("prerelease") or version.is_prerelease) == prerelease
        ]

    releases, prereleases = track(False), track(True)
    release = releases[0] if releases else None
    # a pre-release only counts while it is ahead of the latest release
    prerelease = prereleases[0] if prereleases and (not release or Version(prereleases[0]["version"]) > Version(release["version"])) else None
    best = release if channel == "release" else max((r for r in (release, prerelease) if r), key=lambda r: Version(r["version"]), default=None)
    if best is None:
        raise ValueError("no release found")
    return {
        "latest": best["version"],
        "release": release,
        "prerelease": prerelease,
        "previous_release": releases[1]["version"] if len(releases) > 1 else None,
        "versions": [str(version) for version, _ in found],
    }


def _stored() -> dict:
    try:
        return json.loads(redis_client.get(REDIS_KEY) or "{}")
    except Exception:
        return {}


def panel_update_status(force: bool = False) -> dict:
    """``current``, ``latest``, ``outdated``, ``channel``, ``checked_at`` (unix seconds), ``error`` (a failed look), and
    the two tracks: ``release`` and ``prerelease`` (``version``, ``date``, ``url``, ``notes``) and ``previous_release``."""
    channel = _channel()
    stored = _stored()
    age = time.time() - float(stored.get("checked_at") or 0)
    # "release" was added later: an answer stored before it is asked again
    fresh = stored.get("channel") == channel and "release" in stored and age < (RETRY_AFTER_ERROR_S if stored.get("error") else CHECK_EVERY_S)
    if force or not fresh:
        try:
            stored = {**_fetch_releases(channel), "error": None}
        except Exception as e:
            # a failed look keeps the last answer it had
            keep = stored if stored.get("channel") == channel else {}
            stored = {key: keep.get(key) for key in ("latest", "release", "prerelease", "previous_release", "versions")}
            stored["error"] = str(e)[:200]
        stored.update(channel=channel, checked_at=int(time.time()))
        try:
            redis_client.set(REDIS_KEY, json.dumps(stored), ex=CHECK_EVERY_S * 2)
        except Exception:
            pass
    latest = stored.get("latest")
    now, new = _version(current_version), _version(latest or "")
    return {
        "current": current_version,
        "latest": latest,
        "outdated": bool(now and new and new > now),
        "channel": channel,
        "checked_at": stored.get("checked_at"),
        "error": stored.get("error"),
        "release": stored.get("release"),
        "prerelease": stored.get("prerelease"),
        "previous_release": stored.get("previous_release"),
    }


def _change(commit: dict) -> tuple[str, dict] | None:
    """One commit as ``(group, {text, scope, sha, url, date, pr})``, or None for merges and release chores"""
    info = commit.get("commit") or {}
    title = str(info.get("message") or "").split("\n", 1)[0].strip()
    if not title or len(commit.get("parents") or []) > 1 or title.startswith("Merge "):
        return None
    match = COMMIT_RE.match(title)
    kind, scope, text = (match["type"], match["scope"] or "", match["text"]) if match else ("other", "", title)
    if kind in SKIP_TYPES:
        return None
    pr = PR_RE.search(text)
    text = PR_RE.sub("", text).strip()
    sha = str(commit.get("sha") or "")
    return (kind if kind in GROUPS else "other"), {
        "text": text[:1].upper() + text[1:],
        "scope": scope[:40],
        "sha": sha[:7],
        "url": COMMIT_HTML.format(sha=sha),
        "date": (info.get("committer") or {}).get("date"),
        "pr": PR_HTML.format(number=pr[1]) if pr else None,
    }


def panel_changes(base: str, head: str) -> dict:
    """What changed from ``base`` to ``head`` (two released versions): the groups of commits, newest first"""
    key = CHANGES_KEY.format(base=base, head=head)
    try:
        cached = redis_client.get(key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass
    response = requests.get(COMPARE_URL.format(base=base, head=head), timeout=15, headers=GITHUB_HEADERS)
    response.raise_for_status()
    data = response.json()
    groups: dict[str, list] = {group: [] for group in GROUPS}
    seen: set[str] = set()
    for commit in reversed(data.get("commits") or []):
        change = _change(commit)
        # the same title twice (a cherry-pick, a re-applied fix) is one change
        if change and change[1]["text"].lower() not in seen:
            seen.add(change[1]["text"].lower())
            groups[change[0]].append(change[1])
    answer = {
        "base": base,
        "head": head,
        "total": int(data.get("total_commits") or 0),
        # GitHub lists at most 250 commits of a compare
        "partial": int(data.get("total_commits") or 0) > len(data.get("commits") or []),
        "url": COMPARE_HTML.format(base=base, head=head),
        "groups": [{"kind": group, "items": items} for group, items in groups.items() if items],
    }
    try:
        redis_client.set(key, json.dumps(answer), ex=CHANGES_KEEP_S)
    except Exception:
        pass
    return answer


class PanelVersionApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """System: Panel version and the latest release"""
        return panel_update_status(force=request.args.get("force") in ("1", "true", "yes"))


class PanelChangesApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """System: What changed between two panel versions"""
        base, head = request.args.get("base", ""), request.args.get("head", "")
        # only versions GitHub listed (or this panel's own): nothing else goes into the GitHub URL
        known = set(_stored().get("versions") or []) | {str(_version(current_version) or "")}
        if not base or not head or base == head or base not in known or head not in known:
            abort(400, "unknown versions")
        try:
            return panel_changes(base, head)
        except Exception as e:
            abort(502, str(e)[:200])
