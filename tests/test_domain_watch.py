"""The domains' DNS problems that are kept for the Domains page and told in Telegram (panel/domain_watch.py, telegrambot/domain_alerts.py)."""

from __future__ import annotations

import ipaddress
import json
from types import SimpleNamespace

import pytest
from requests.exceptions import ReadTimeout

from hiddifypanel.hutils.network import domain_dns
from hiddifypanel.models import DomainType, FakeMode
from hiddifypanel.panel import domain_watch
from hiddifypanel.panel.commercial.telegrambot import domain_alerts, domain_card, outage, rich, servers, topics
from hiddifypanel.panel.commercial.telegrambot.texts import _ROOT, LANGUAGES, T

V4, OTHER = "192.0.2.1", "198.51.100.1"
GONE, ELSEWHERE, UNKNOWN = {"kind": "no_dns", "ips": []}, {"kind": "elsewhere", "ips": [OTHER]}, {"kind": "unknown", "ips": []}


class FakeRedis(dict):
    """With expiry, by the ``now`` of the test."""

    def __init__(self, clock):
        super().__init__()
        self.clock, self.until = clock, {}

    def set(self, key, value, ex=None, nx=False):
        if nx and self.get(key) is not None:
            return None
        self[key], self.until[key] = value, self.clock.now + (ex or 1e12)
        return True

    def expire(self, key, seconds):
        self.until[key] = self.clock.now + seconds

    def delete(self, key):
        self.pop(key, None)

    def get(self, key, default=None):
        return super().get(key, default) if self.clock.now < self.until.get(key, 0) else default


def row(id, domain, mode=DomainType.direct, fake_mode=FakeMode.valid, cdn_ip=""):
    return SimpleNamespace(id=id, domain=domain, mode=mode, fake_mode=fake_mode, cdn_ip=cdn_ip, usable_server_domain=lambda: None)


@pytest.fixture
def world(monkeypatch):
    """``rows``: the domains; ``dns``: what a check finds by id; ``sent``: Telegram messages; ``reachable``: Telegram works."""
    w = SimpleNamespace(rows=[row(1, "a.example"), row(2, "cdn.example", DomainType.cdn)], dns={}, now=1_000_000.0, published=[], sent=[], reachable=True, url="https://panel.example/x/?to=domains")
    w.redis = redis = FakeRedis(w)
    monkeypatch.setattr(domain_watch, "redis_client", redis)
    monkeypatch.setattr(domain_alerts, "redis_client", redis)
    monkeypatch.setattr(domain_watch, "_domains", lambda _child: [d for d in w.rows if domain_watch.needs_dns(d)])
    monkeypatch.setattr(domain_watch, "own_addresses", lambda _child: {ipaddress.ip_address(V4)})
    monkeypatch.setattr(domain_watch.db.session, "commit", lambda: None)
    monkeypatch.setattr(domain_watch.time, "time", lambda: w.now)
    monkeypatch.setattr(domain_dns, "check_hosts", lambda hosts, _mine: {i: w.dns[i] for i in hosts if i in w.dns})
    monkeypatch.setattr("hiddifypanel.live.changes.publish", w.published.append)
    monkeypatch.setattr(servers, "_operators", lambda: [SimpleNamespace(telegram_id=7)])
    monkeypatch.setattr(domain_alerts, "lang_of", lambda *_a, **_k: "en")
    monkeypatch.setattr(domain_alerts, "tg_time", lambda _at, _fmt, text: text)
    monkeypatch.setattr("hiddifypanel.panel.commercial.telegrambot.ops.app_url", lambda _page: w.url)
    monkeypatch.setattr("hiddifypanel.panel.commercial.telegrambot.icons.enabled", lambda: False)
    # A card (with its picture) while ``cards`` is a list, else Telegram takes no rich messages: the text alone
    w.cards = None
    monkeypatch.setattr(topics, "deliver", lambda _chat, _key, _lang, send: send({"message_thread_id": 5}))
    monkeypatch.setattr(rich, "send_card", lambda _chat, text, markup, png, *, thread: None if w.cards is None else w.cards.append((text, markup, png, thread)) or {"message_id": 1})
    monkeypatch.setattr(outage, "_send", lambda _chat, text, markup, _lang: w.reachable and not w.sent.append((text, markup)))

    def tick(seconds=180):
        w.now += seconds
        domain_alerts.tell([domain_watch.check(0)])

    w.tick = tick
    return w


def kinds(w):
    return {i: p["kind"] for i, p in domain_watch.known_problems(0, w.rows).items()}


def test_the_page_opens_with_what_the_last_check_found(world):
    world.dns = {1: ELSEWHERE, 2: GONE}
    domain_watch.check(0)
    assert kinds(world) == {1: "elsewhere", 2: "no_dns"}
    assert world.published == [[domain_watch.TAG]]
    domain_watch.check(0)
    assert len(world.published) == 1  # nothing new


def test_a_domain_that_can_not_be_checked_now_stays_as_it_was(world):
    world.dns = {1: GONE}
    since = domain_watch.check(0).problems[1]["since"]
    world.now += 180
    world.dns = {1: UNKNOWN, 2: UNKNOWN}
    state = domain_watch.check(0)
    assert state.unknown == [1, 2] and list(state.problems) == [1] and state.problems[1]["since"] == since
    world.dns = {}
    domain_watch.check(0)
    assert kinds(world) == {}


@pytest.mark.parametrize("changed", [row(1, "b.example"), row(1, "a.example", DomainType.cdn), row(1, "a.example", fake_mode=FakeMode.reality)])
def test_a_problem_is_not_shown_on_a_domain_changed_since(world, changed):
    world.dns = {1: GONE}
    domain_watch.check(0)
    world.rows = [changed]
    assert kinds(world) == {}


def test_redis_down_only_loses_the_marks(world, monkeypatch):
    def down(*_a, **_k):
        raise ConnectionError

    monkeypatch.setattr(domain_watch, "redis_client", SimpleNamespace(get=down, set=down))
    world.dns = {1: GONE}
    assert list(domain_watch.check(0).problems) == [1] and kinds(world) == {}


def test_a_problem_is_told_once_and_its_end_too(world):
    world.dns = {1: ELSEWHERE}
    world.tick()
    assert world.sent == []  # may be a hiccup
    world.tick()
    world.tick()
    assert len(world.sent) == 1
    text, markup = world.sent[0]
    assert "<code>a.example</code>" in text and OTHER in text and V4 in text
    assert markup.keyboard[0][0].web_app.url == world.url
    world.dns = {}
    world.tick()
    world.tick()
    assert len(world.sent) == 2 and "a.example" in world.sent[1][0]


def test_a_cdn_domain_is_not_told_to_point_here(world):
    world.dns = {2: GONE}
    world.tick()
    world.tick()
    assert "cdn.example" in world.sent[0][0] and V4 not in world.sent[0][0]


def test_each_breakdown_is_told_once_and_each_end_once(world):
    for n in range(1, 4):
        world.dns = {1: GONE}
        for _ in range(5):
            world.tick()
        assert len(world.sent) == 2 * n - 1
        world.dns = {}
        for _ in range(5):
            world.tick()
        assert len(world.sent) == 2 * n


def test_another_kind_of_problem_meanwhile_is_not_told_again(world):
    world.dns = {1: GONE}
    world.tick()
    world.tick()
    since = domain_watch.known_problems(0, world.rows)[1]["since"]
    world.dns = {1: ELSEWHERE}
    world.tick()
    world.tick()
    assert len(world.sent) == 1 and domain_watch.known_problems(0, world.rows)[1]["since"] == since


def test_the_bell_hears_that_a_domain_works_again(world):
    def back():
        return list(domain_watch.works_again(0, world.rows))

    world.dns = {1: GONE, 2: GONE}
    world.tick()
    world.tick()
    world.dns = {1: UNKNOWN}
    world.tick()
    assert back() == [2]
    world.dns = {2: GONE}
    world.tick()
    assert back() == [1]  # 2 is broken again
    world.now += domain_watch.BACK_KEEP
    assert back() == []


def test_a_changed_domain_does_not_work_again(world):
    world.dns = {1: GONE}
    world.tick()
    world.rows, world.dns = [row(1, "b.example")], {}
    world.tick()
    assert domain_watch.works_again(0, world.rows) == {}


def test_a_check_that_got_no_answer_is_no_news(world):
    world.dns = {1: GONE}
    world.tick()
    world.dns = {1: UNKNOWN}
    world.tick()
    assert world.sent == []  # not confirmed: DNS did not answer
    world.dns = {1: GONE}
    world.tick()
    assert len(world.sent) == 1
    world.redis.pop(domain_watch._KEY.format(0))
    world.dns = {1: UNKNOWN}
    world.tick()
    assert len(world.sent) == 1  # not "works again"
    world.dns = {}
    world.tick()
    assert len(world.sent) == 2


def test_works_again_is_tried_again_too(world):
    world.dns = {1: GONE}
    world.tick()
    world.tick()
    world.dns, world.reachable = {}, False
    world.tick()
    world.reachable = True
    world.tick()
    world.tick()
    assert len(world.sent) == 2


@pytest.fixture
def clockwork(world, monkeypatch):
    """The scheduler's ticks (every 3 minutes); ``checks``: at which minutes DNS was asked."""
    checks, start = [], world.now

    def run():
        checks.append(round((world.now - start) / 60))
        states = [domain_watch.check(0)]
        return states, domain_alerts.tell(states)

    monkeypatch.setattr(domain_watch, "run", run)

    def ticks(minutes):
        for _ in range(minutes // 3):
            domain_watch.run_when_due()
            world.now += 180

    return SimpleNamespace(checks=checks, ticks=ticks)


def test_working_domains_are_asked_about_every_half_an_hour(clockwork):
    clockwork.ticks(120)
    assert clockwork.checks == [0, 30, 60, 90]


def test_a_new_problem_is_looked_at_again_soon_then_rarely(world, clockwork):
    clockwork.ticks(30)
    world.dns = {1: UNKNOWN}
    clockwork.ticks(3)
    world.dns = {1: GONE}
    clockwork.ticks(117)
    assert clockwork.checks[:4] == [0, 30, 33, 36] and len(clockwork.checks) <= 9 and len(world.sent) == 1


def test_telegram_is_tried_again_soon(world, clockwork):
    world.dns = {1: GONE}
    clockwork.ticks(60)
    assert len(world.sent) == 1
    world.dns, world.reachable, before = {}, False, len(clockwork.checks)
    while len(clockwork.checks) == before:
        clockwork.ticks(3)
    assert len(world.sent) == 1
    world.reachable = True
    clockwork.ticks(6)
    assert len(world.sent) == 2


def test_a_failing_domain_is_told_next_to_one_that_is_never_answered(world, clockwork, monkeypatch):
    """With the real rules of domain_dns (a failure counts at the second look), and the real times between the checks."""
    failing = {"cdn.example"}
    monkeypatch.setattr(domain_dns, "redis_client", world.redis)
    monkeypatch.setattr(domain_dns.time, "time", lambda: world.now)
    monkeypatch.setattr(domain_dns, "lookup", lambda host: domain_dns.DnsAnswer(failed=True) if host in failing else domain_dns.DnsAnswer(frozenset({"2001:db8::9" if host == "a.example" else V4}), complete=True))
    monkeypatch.setattr(domain_dns, "check_hosts", lambda hosts, mine: {i: f for i, (h, here) in hosts.items() if (f := domain_dns.check_host(h, mine, must_be_here=here, dns_works=lambda: True))})
    failing.clear()
    monkeypatch.setattr(domain_watch, "own_addresses", lambda _child: {ipaddress.ip_address(V4)})  # no IPv6: a.example can not be judged
    world.rows = [row(1, "a.example"), row(2, "cdn.example", DomainType.cdn)]
    clockwork.ticks(120)
    assert world.sent == []
    failing.add("cdn.example")
    clockwork.ticks(60)
    assert len(world.sent) == 1 and "cdn.example" in world.sent[0][0]
    assert domain_dns.FIRST_FAILURE_SECONDS > domain_watch.EVERY


def test_domains_that_take_turns_or_change_address_do_not_keep_dns_busy(world, clockwork):
    n = 0
    while world.now < 1_000_000 + 6 * 3600:
        n += 1
        world.dns = {1: {"kind": "elsewhere", "ips": [f"198.51.100.{n % 250}"]}, 2: UNKNOWN} if n % 2 else {1: {"kind": "elsewhere", "ips": [f"198.51.100.{n % 250}"]}}
        clockwork.ticks(3)
    assert len(clockwork.checks) <= 12 + 2 * domain_watch.MAX_QUICK and len(world.sent) == 1


def test_a_child_that_breaks_is_checked_again_soon(world, monkeypatch):
    runs = []
    monkeypatch.setattr(domain_watch, "run", lambda: runs.append(world.now) or ([domain_watch.State(failed=len(runs) == 1)], True))
    for _ in range(12):
        domain_watch.run_when_due()
        world.now += 180
    assert [round((at - runs[0]) / 60) for at in runs] == [0, 3, 33]


def test_only_one_run_at_a_time(world, monkeypatch):
    runs = []

    def run():
        runs.append(1)
        domain_watch.run_when_due()  # the scheduler of another worker, meanwhile
        return [domain_watch.State()], True

    monkeypatch.setattr(domain_watch, "run", run)
    domain_watch.run_when_due()
    assert runs == [1] and world.redis.get(domain_watch._RUNNING) is None


def test_a_domain_that_is_never_answered_is_not_asked_about_all_the_time(world, clockwork):
    world.dns = {1: UNKNOWN}
    clockwork.ticks(180)
    assert len(clockwork.checks) <= 9
    world.dns = {1: UNKNOWN, 2: GONE}
    clockwork.ticks(39)
    assert "cdn.example" in world.sent[0][0]  # a new problem of another domain is still made sure of soon


def test_a_problem_the_page_found_is_told_without_the_half_an_hour(world, clockwork):
    clockwork.ticks(6)
    world.dns = {1: GONE}
    domain_watch.check(0)  # the page
    clockwork.ticks(9)
    assert len(world.sent) == 1


def test_a_check_that_breaks_is_no_news(world):
    world.dns = {1: GONE}
    world.tick()
    world.tick()
    assert domain_alerts.tell([domain_watch.State(failed=True)])
    world.tick()
    assert len(world.sent) == 1  # not told again
    world.dns = {}
    world.tick()
    assert len(world.sent) == 2


def test_an_error_in_one_childs_check_does_not_forget_what_was_told(world, monkeypatch):
    """The whole way, run() and tell(): one database error, then the domain is still broken, then it works again."""
    broken = set()

    def domains(child):
        if child in broken:
            raise RuntimeError("database")
        return [d for d in world.rows if d.id == (1 if child == 0 else 2)]

    query = SimpleNamespace(filter=lambda *_a: SimpleNamespace(all=lambda: [SimpleNamespace(id=5)]))
    monkeypatch.setattr(domain_watch, "Child", SimpleNamespace(current=lambda: SimpleNamespace(id=0), query=query, mode=None))
    monkeypatch.setattr(domain_watch, "_domains", domains)
    monkeypatch.setattr(domain_watch.db.session, "rollback", lambda: None)
    monkeypatch.setattr("hiddifypanel.models.hconfig", lambda _key: "token")

    def run():
        world.now += 180
        domain_watch.run()

    world.dns = {1: GONE, 2: GONE}
    run()
    run()
    assert len(world.sent) == 2
    broken.add(5)
    run()
    broken.clear()
    run()
    assert len(world.sent) == 2  # not told a second time
    broken.add(5)
    world.dns = {}
    run()
    assert len(world.sent) == 3 and "a.example" in world.sent[2][0]  # the other child's goes on
    broken.clear()
    run()
    run()
    assert len(world.sent) == 4 and "cdn.example" in world.sent[3][0]


def test_a_message_without_an_answer(world, monkeypatch):
    tries, reachable = [], []

    def no_answer(*_a, **_k):
        tries.append(1)
        raise ReadTimeout

    monkeypatch.setattr(rich, "send_card", no_answer)
    monkeypatch.setattr(domain_alerts, "_reachable", lambda: bool(reachable))
    world.dns, world.reachable = {1: GONE}, False
    for _ in range(4):  # Telegram is filtered: nothing went out, so it is tried again
        world.tick()
    assert len(tries) == 3 and world.sent == []
    reachable.append(1)  # it works, only that answer was lost: taken as sent, and not sent as text too
    world.reachable = True
    for _ in range(4):
        world.tick()
    assert len(tries) == 4 and world.sent == []


def test_a_kept_dns_answer_confirms_nothing(world):
    world.dns = {1: GONE}
    domain_watch.check(0)
    world.now += 5
    domain_watch.check(0)  # the page, opened just after: the same answer again
    world.now += 180
    world.dns = {}
    domain_watch.check(0)
    assert domain_watch.works_again(0, world.rows) == {}


def test_a_problem_kept_by_the_version_before_counts_as_confirmed(world):
    world.dns = {1: GONE}
    domain_watch.check(0)
    key = domain_watch._KEY.format(0)
    kept = json.loads(world.redis[key])
    del kept["1"]["confirmed"]
    world.redis[key] = json.dumps(kept)
    world.dns = {}
    domain_watch.check(0)
    assert list(domain_watch.works_again(0, world.rows)) == [1]


def test_a_hiccup_is_no_recovery_for_the_bell(world):
    world.dns = {1: GONE}
    world.tick()
    world.dns = {}
    world.tick()
    assert domain_watch.works_again(0, world.rows) == {} and world.sent == []


def test_one_child_that_fails_does_not_stop_the_others(monkeypatch):
    done, told = [], []

    def check(i):
        if i == 0:
            raise RuntimeError
        done.append(i)
        return domain_watch.State()

    query = SimpleNamespace(filter=lambda *_a: SimpleNamespace(all=lambda: [SimpleNamespace(id=5)]))
    monkeypatch.setattr(domain_watch, "Child", SimpleNamespace(current=lambda: SimpleNamespace(id=0), query=query, mode=None))
    monkeypatch.setattr(domain_watch, "check", check)
    monkeypatch.setattr(domain_watch.db.session, "rollback", lambda: None)
    monkeypatch.setattr("hiddifypanel.models.hconfig", lambda _key: "token")
    monkeypatch.setattr(domain_alerts, "tell", lambda states: told.append(states) or True)
    states, all_told = domain_watch.run()
    assert done == [5] and [s.failed for s in told[0]] == [True, False] and all_told and states == told[0]


def test_a_deleted_domain_is_not_told_to_work_again(world):
    world.dns = {1: GONE}
    world.tick()
    world.tick()
    world.rows, world.dns = [], {}
    world.tick()
    assert len(world.sent) == 1


def test_telegram_not_reachable_is_tried_again(world):
    world.dns, world.reachable = {1: GONE}, False
    world.tick()
    world.tick()
    world.reachable = True
    world.tick()
    assert len(world.sent) == 1


def test_the_button_does_not_use_the_broken_domain(world):
    world.url = "https://a.example/x/?to=domains"
    world.dns = {1: GONE}
    world.tick()
    world.tick()
    assert world.sent[0][1] is None


def test_many_domains_are_one_message(world):
    world.rows = [row(i, f"d{i}.example") for i in range(12)]
    world.dns = {i: GONE for i in range(12)}
    world.tick()
    world.tick()
    assert len(world.sent) == 1 and "d4.example" in world.sent[0][0] and "d5.example" not in world.sent[0][0] and "➕ 7" in world.sent[0][0]


def test_a_few_domains_are_a_message_each(world):
    world.dns = {1: ELSEWHERE, 2: GONE}
    world.tick()
    world.tick()
    assert ["a.example" in text for text, _ in world.sent] == [True, False] and "cdn.example" in world.sent[1][0]


def test_a_card_has_its_picture_and_is_sent_once(world):
    world.cards, world.dns = [], {1: GONE}
    world.tick()
    world.tick()
    world.dns = {}
    world.tick()
    assert world.sent == [] and len(world.cards) == 2
    (text, markup, png, thread), (back, _, green, _) = world.cards
    assert "a.example" in text and "a.example" in back and thread == 5 and markup["inline_keyboard"][0][0]["web_app"]["url"] == world.url
    assert png == domain_card.render("a.example", "no_dns") and green == domain_card.render("a.example", "back") and png != green


@pytest.mark.parametrize("name", ["a.example", "x" * 63 + "." + "y" * 63 + ".example", "دامنه.example", "*.a.example", ""])
@pytest.mark.parametrize("kind", ["no_dns", "elsewhere", "back"])
def test_every_picture_can_be_drawn(name, kind):
    png = domain_card.render(name, kind)
    assert png.startswith(b"\x89PNG") and len(png) < 300_000


def test_a_picture_that_can_not_be_drawn_does_not_stop_the_message(world, monkeypatch):
    monkeypatch.setattr(domain_card, "_name", lambda *_a: 1 / 0)
    domain_card._draw.cache_clear()
    world.cards, world.dns = [], {1: GONE}
    world.tick()
    world.tick()
    assert world.cards == [] and len(world.sent) == 1


@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_language_has_the_texts_and_they_fit(lang):
    keys = [k for k in T if k.value.startswith("da_")]
    own = json.loads((_ROOT / f"{lang}.json").read_text(encoding="utf-8"))  # not the English ones it falls back to
    bell = ("open", "back", "why", "why_no_dns", "why_elsewhere", "effect", "fix", "now", "should", "no_dns_1", "no_dns_2", "no_dns_3", "elsewhere_1", "elsewhere_2", "back_hint")
    assert len(keys) == 19 and all(own["bot"].get(k.value) for k in keys) and all(own["adminV2"]["domains"]["notice"].get(k) for k in bell)
    long, address = "a-rather-long-name-of-a-domain.shop.example", "2001:db8:1111:2222:3333:4444:5555:6666"
    problems = [({"domain": long, "kind": kind, "ips": ips, "since": 0.0, "about": "", "direct": True}, (address,) * 4) for kind, ips in (("no_dns", []), ("elsewhere", [address] * 4)) for _ in range(40)]
    text = domain_alerts.problem_text(problems, lang)
    assert long in text and text.count("➕ 35") == 2 and len(text) <= 4096 and text.count("<blockquote>") == text.count("</blockquote>") == 2
    text = domain_alerts.back_text([{"domain": long, "since": 0.0}] * 90, lang)
    assert "➕ 80" in text and len(text) <= 4096
