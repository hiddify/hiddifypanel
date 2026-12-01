"""Is there a newer panel? The latest hiddifypanel release on GitHub against this panel's version.

The answer is kept 24 hours (so the panel asks GitHub at most once a day, whoever opens it); ``?force=1`` (the
"Check for updates" button) asks again at once. A release install looks only at releases; a beta or develop install also
at pre-releases. The answer also names the latest version of each track: release and beta always, and develop (the
newest commit of the dev branch) on a develop install, with the build this panel runs.

``/panel-version/changes/?track=`` is what changed in that track's latest version, nothing compared by the admin: a
release since the release before it, a beta since the version before it, develop since the latest tag. GitHub's release
notes are empty, so the changes are the commits of GitHub's compare, grouped by their Conventional Commits type.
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
from hiddifypanel.build_info import build_commit
from hiddifypanel.cache import redis_client
from hiddifypanel.hutils import LazyLoader
from hiddifypanel.models import Role
from hiddifypanel.models.config import ConfigEnum, hconfig

requests = LazyLoader("requests")

CHECK_EVERY_S = 24 * 3600
#: a failed look is tried again sooner than a day
RETRY_AFTER_ERROR_S = 3600
REDIS_KEY = "hiddify:panel_update_check"
API = "https://api.github.com/repos/hiddify/hiddifypanel"
HTML = "https://github.com/hiddify/hiddifypanel"
RELEASES_URL = f"{API}/releases?per_page=30"
#: the develop track: the newest commit of the dev branch
DEV_BRANCH = "dev"
DEV_COMMIT_URL = f"{API}/commits/{DEV_BRANCH}"
CHANGES_KEY = "hiddify:panel_changes:{base}:{head}"
#: two tags never change; develop's pair is named by its commit, so a new commit is a new key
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
TRACKS = ("release", "beta", "develop")


def _version(text: str) -> Version | None:
    try:
        return Version(text.lstrip("vV"))
    except InvalidVersion:
        return None


def _channel() -> str:
    """The package mode: ``release`` (releases only), ``beta`` or ``develop`` (pre-releases too)"""
    mode = hconfig(ConfigEnum.package_mode) or "release"
    return mode if mode in ("release", "beta", "develop") else "release"


def _develop_install() -> bool:
    """A develop panel: the develop channel, or a panel installed from a commit (the admin UI shows it as DEV)"""
    return _channel() == "develop" or bool(build_commit().commit)


def _notes(body) -> str:
    """The release's own notes, or '' when the release workflow left none"""
    text = str(body or "").strip()
    return "" if text.lower() in EMPTY_NOTES else text[:6000]


def _get(url: str, timeout: int = 10):
    response = requests.get(url, timeout=timeout, headers=GITHUB_HEADERS)
    response.raise_for_status()
    return response.json()


def _fetch_develop() -> dict:
    """The newest commit of the dev branch: ``version`` as a develop build names itself (MM-DDTHH:MM, UTC)"""
    data = _get(DEV_COMMIT_URL)
    sha = str(data.get("sha") or "")
    date = ((data.get("commit") or {}).get("committer") or {}).get("date") or ""
    # 2026-11-30T17:46:00Z -> 11-30T17:46
    return {"version": date[5:16], "commit": sha[:7], "sha": sha, "date": date or None, "url": f"{HTML}/commit/{sha}", "notes": ""}


def _fetch_releases(channel: str, develop: bool) -> dict:
    """The highest version on the channel, the latest of each track and every tag; raises when GitHub cannot be asked."""
    found: list[tuple[Version, dict]] = []
    for release in _get(RELEASES_URL):
        version = _version(str(release.get("tag_name", "")))
        if version and not release.get("draft"):
            found.append((version, release))
    found.sort(key=lambda pair: pair[0], reverse=True)

    def latest(prerelease: bool) -> dict | None:
        for version, release in found:
            if bool(release.get("prerelease") or version.is_prerelease) == prerelease:
                return {"version": str(version), "date": release.get("published_at"), "url": release.get("html_url"), "notes": _notes(release.get("body"))}
        return None

    release, beta = latest(False), latest(True)
    on_channel = [r for r in (release, beta if channel != "release" else None) if r]
    if not on_channel:
        raise ValueError("no release found")
    return {
        "latest": str(max(Version(r["version"]) for r in on_channel)),
        "release": release,
        "beta": beta,
        # a failed look at the dev branch only leaves that track out
        "develop": _try(_fetch_develop) if develop else None,
        "versions": [str(version) for version, _ in found],
    }


def _try(fetch):
    try:
        return fetch()
    except Exception:
        return None


def _stored() -> dict:
    try:
        return json.loads(redis_client.get(REDIS_KEY) or "{}")
    except Exception:
        return {}


def panel_update_status(force: bool = False) -> dict:
    """``current``, ``latest``, ``outdated``, ``channel``, ``checked_at`` (unix seconds), ``error`` (a failed look), the
    tracks ``release``, ``beta`` and, on a develop install, ``develop`` (``version``, ``date``, ``url``, ``notes``), and
    ``installed``: the build a develop panel runs (``version``, ``commit``), else null."""
    channel = _channel()
    develop = _develop_install()
    stored = _stored()
    age = time.time() - float(stored.get("checked_at") or 0)
    # an answer stored by an older panel (no "beta") or for another kind of install is asked again
    fresh = stored.get("channel") == channel and "beta" in stored and bool(stored.get("develop_install")) == develop
    fresh = fresh and age < (RETRY_AFTER_ERROR_S if stored.get("error") else CHECK_EVERY_S)
    if force or not fresh:
        try:
            stored = {**_fetch_releases(channel, develop), "error": None}
        except Exception as e:
            # a failed look keeps the last answer it had
            keep = stored if stored.get("channel") == channel else {}
            stored = {key: keep.get(key) for key in ("latest", "release", "beta", "develop", "versions")}
            stored["error"] = str(e)[:200]
        stored.update(channel=channel, develop_install=develop, checked_at=int(time.time()))
        try:
            redis_client.set(REDIS_KEY, json.dumps(stored), ex=CHECK_EVERY_S * 2)
        except Exception:
            pass
    latest = stored.get("latest")
    now, new = _version(current_version), _version(latest or "")
    build = build_commit()
    return {
        "current": current_version,
        "latest": latest,
        "outdated": bool(now and new and new > now),
        "channel": channel,
        "checked_at": stored.get("checked_at"),
        "error": stored.get("error"),
        "release": stored.get("release"),
        "beta": stored.get("beta"),
        "develop": stored.get("develop") if develop else None,
        "installed": {"version": build.version or current_version, "commit": build.commit} if develop else None,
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
        "url": f"{HTML}/commit/{sha}",
        "date": (info.get("committer") or {}).get("date"),
        "pr": f"{HTML}/pull/{pr[1]}" if pr else None,
    }


def _compare(base: str, head: str) -> dict:
    """The groups of commits from ``base`` to ``head`` (refs: tags or a commit), newest first; kept in Redis"""
    key = CHANGES_KEY.format(base=base, head=head)
    try:
        cached = redis_client.get(key)
        if cached:
            return json.loads(cached)
    except Exception:
        pass
    data = _get(f"{API}/compare/{base}...{head}", timeout=15)
    groups: dict[str, list] = {group: [] for group in GROUPS}
    seen: set[str] = set()
    for commit in reversed(data.get("commits") or []):
        change = _change(commit)
        # the same title twice (a cherry-pick, a re-applied fix) is one change
        if change and change[1]["text"].lower() not in seen:
            seen.add(change[1]["text"].lower())
            groups[change[0]].append(change[1])
    total = int(data.get("total_commits") or 0)
    answer = {
        "total": total,
        # GitHub lists at most 250 commits of a compare
        "partial": total > len(data.get("commits") or []),
        "url": f"{HTML}/compare/{base}...{head}",
        "groups": [{"kind": group, "items": items} for group, items in groups.items() if items],
    }
    try:
        redis_client.set(key, json.dumps(answer), ex=CHANGES_KEEP_S)
    except Exception:
        pass
    return answer


def _below(versions: list[str], version: str, release_only: bool) -> str | None:
    """The tag just below ``version`` (only releases when ``release_only``)"""
    mine = Version(version)
    lower = [Version(v) for v in versions if Version(v) < mine and not (release_only and Version(v).is_prerelease)]
    return str(max(lower)) if lower else None


def panel_changes(track: str) -> dict:
    """What changed in the track's latest version: ``track``, ``version``, ``base`` and the groups"""
    stored = _stored()
    versions = stored.get("versions") or []
    head_info = stored.get(track)
    if not head_info or not versions:
        raise LookupError("no version for this track yet")
    if track == "develop":
        # what the dev branch has that no tag has yet
        base = max(versions, key=Version)
        base_ref, head_ref = f"v{base}", head_info["sha"]
    else:
        base = _below(versions, head_info["version"], release_only=track == "release")
        if not base:
            raise LookupError("no version before this one")
        base_ref, head_ref = f"v{base}", f"v{head_info['version']}"
    return {"track": track, "version": head_info["version"], "base": base, **_compare(base_ref, head_ref)}


class PanelVersionApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """System: Panel version and the latest version of each track"""
        return panel_update_status(force=request.args.get("force") in ("1", "true", "yes"))


class PanelChangesApi(MethodView):
    decorators = [login_required({Role.super_admin})]

    def get(self):
        """System: What changed in a track's latest version"""
        track = request.args.get("track", "")
        if track not in TRACKS or (track == "develop" and not _develop_install()):
            abort(400, "unknown track")
        try:
            return panel_changes(track)
        except LookupError as e:
            abort(404, str(e))
        except Exception as e:
            abort(502, str(e)[:200])
