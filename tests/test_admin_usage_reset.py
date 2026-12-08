"""Agents' quotas: a usage reset an admin makes for a sub-agent frees its whole traffic quota, and the super admin has no
limits and takes from nobody's quota. What is free is marked on the users (User.quota_free_*) and on an agent's own
limits (AdminUser.gift_*), so taking it back (a delete, a lower limit) takes the mark back too."""

from __future__ import annotations

import uuid

import pytest
from flask import Flask, g

from hiddifypanel.database import db
from hiddifypanel.models import AdminUser, User
from hiddifypanel.models.admin import AdminMode
from hiddifypanel.models.quota_notice import quota_snapshot

G = 1024**3


@pytest.fixture(autouse=True)
def not_a_node(monkeypatch):
    import hiddifypanel.hutils.node as node  # the real module (hutils loads it lazily)

    monkeypatch.setattr(node, "is_child", lambda: False)


@pytest.fixture()
def app():
    app = Flask("admin-quota-test")
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite://"
    db.init_app(app)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def _admin(name, mode=AdminMode.agent, parent=None, limit=None, users=100) -> AdminUser:
    a = AdminUser(uuid=str(uuid.uuid4()), name=name, mode=mode, max_total_usage_GB=limit, max_users=users, max_active_users=users, spent_traffic=0)
    db.session.add(a)
    db.session.flush()
    a.parent_admin_id = parent.id if parent else a.id
    return a


def _user(owner, gb, used_gb=0.0) -> User:
    u = User(uuid=str(uuid.uuid4()), name="u", added_by=owner.id, usage_limit=int(gb * G), current_usage=int(used_gb * G), enable=True, package_days=30)
    db.session.add(u)
    db.session.flush()
    return u


@pytest.fixture()
def tree(app):
    owner = _admin("owner", AdminMode.super_admin)
    reseller = _admin("reseller", parent=owner, limit=1000, users=100)
    agent = _admin("agent", parent=reseller, limit=500, users=10)
    users = [_user(agent, 50, used_gb=30), _user(agent, 50, used_gb=10)]
    agent.spent_traffic = 20 * G  # a user it reset before
    db.session.commit()
    g.account = None
    return owner, reseller, agent, users


@pytest.fixture()
def as_super(tree):
    g.account = tree[0]
    yield tree
    g.account = None


def _left(a: AdminUser, key="max_total_usage_GB") -> float:
    return a.quota_left(key)


# ---------------------------------------------------------------- an admin's reset of a sub-agent


def test_the_reset_frees_the_whole_quota_and_users_keep_their_data(tree):
    _, reseller, agent, users = tree
    assert agent.given_traffic_GB() == pytest.approx(120)
    assert reseller.given_traffic_GB() == pytest.approx(500)  # the quota it gave the agent
    agent.reset_usage(by_parent=True)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)
    assert _left(agent) == pytest.approx(500)
    assert [(u.usage_limit, u.current_usage, u.enable) for u in users] == [(50 * G, 30 * G, True), (50 * G, 10 * G, True)]
    assert reseller.given_traffic_GB() == pytest.approx(620)  # the parent's quota paid for it


def test_new_traffic_counts_again_after_the_reset(tree):
    _, _, agent, _ = tree
    agent.reset_usage(by_parent=True)
    _user(agent, 40)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(40)
    assert AdminUser.traffic_fits({agent.id: 460})
    assert not AdminUser.traffic_fits({agent.id: 461})


def test_what_was_reset_is_not_freed_a_second_time(tree):
    _, _, agent, users = tree
    agent.reset_usage(by_parent=True)
    _user(agent, 100)  # new traffic first
    db.session.commit()
    users[0].remove(commit=False, drivers=False)  # an old user: its 50 GB were freed already
    users[1].usage_limit = 10 * G  # and a lower limit for the other
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(100)


def test_resetting_a_freed_user_again_counts(tree):
    _, _, agent, users = tree
    agent.reset_usage(by_parent=True)
    db.session.commit()
    users[0].reset_usage_by_admin()  # it gives the 30 GB it used again: that is the agent's now
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(30)
    users[0].reset_usage_by_admin()  # nothing used since: nothing more
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(30)


def test_the_periodic_reset_is_as_before(tree):
    _, reseller, agent, _ = tree
    agent.reset_usage()  # its own period, with a limit of its own: the spent traffic starts again, the users' limits stay
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(100)
    assert reseller.given_traffic_GB() == pytest.approx(500)


def test_a_deleted_agents_users_keep_their_marks(tree):
    _, reseller, agent, _ = tree
    agent.reset_usage(by_parent=True)
    db.session.commit()
    g.account = reseller
    agent.remove(commit=True)
    # its 500 GB quota is back with the reseller; the users the reset freed stay free (the reseller paid for them)
    assert reseller.given_traffic_GB() == pytest.approx(120)


# ---------------------------------------------------------------- the super admin has no limits


def test_the_super_admins_reset_takes_nothing_from_the_agent_above(as_super):
    _, reseller, agent, _ = as_super
    agent.reset_usage(by_parent=True, by_super=True)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)
    assert reseller.given_traffic_GB() == pytest.approx(500)


def test_a_quota_the_super_admin_raises_is_its_gift_and_comes_back_first(as_super):
    _, reseller, agent, _ = as_super
    before = quota_snapshot(agent)
    agent.max_total_usage_GB = 800
    agent.note_quota_change(before, by_super=True)
    db.session.commit()
    assert reseller.given_traffic_GB() == pytest.approx(500)
    assert _left(agent) == pytest.approx(680)
    before = quota_snapshot(agent)
    agent.max_total_usage_GB = 500
    agent.note_quota_change(before, by_super=True)
    db.session.commit()
    assert agent.quota_gift("max_total_usage_GB") == pytest.approx(0)
    assert reseller.given_traffic_GB() == pytest.approx(500)


def test_the_agent_above_raising_it_still_pays(tree):
    _, reseller, agent, _ = tree
    before = quota_snapshot(agent)
    agent.max_total_usage_GB = 600
    agent.note_quota_change(before, by_super=False)
    db.session.commit()
    assert reseller.given_traffic_GB() == pytest.approx(600)


def test_a_gifted_agent_can_be_raised_by_what_its_parent_can_pay(tree):
    _, reseller, agent, _ = tree
    agent.max_total_usage_GB = 600
    agent.gift_traffic = 100 * G  # the super admin gave 100 of it: the reseller pays 500
    db.session.commit()
    gift = AdminUser.gift_if(agent, "max_total_usage_GB", 1100, by_super=False)
    assert reseller.sub_quota_problem("max_total_usage_GB", 1100, child=agent, gift=gift) is None  # costs it 1000
    gift = AdminUser.gift_if(agent, "max_total_usage_GB", 1101, by_super=False)
    assert reseller.sub_quota_problem("max_total_usage_GB", 1101, child=agent, gift=gift)


def test_users_the_super_admin_gives_come_out_of_nobodys_quota(as_super):
    _, reseller, agent, _ = as_super
    limits = quota_snapshot(agent)
    users_left, traffic_left = _left(agent, "max_users"), _left(agent)
    assert AdminUser.traffic_fits({agent.id: 2000})  # far over the agent's 500 GB: still fits
    assert agent.room_for_users(10_000, 1000) == 10_000
    gifted = _user(agent, 2000)
    db.session.commit()
    assert (gifted.quota_free_user, gifted.quota_free_traffic) == (True, 2000 * G)
    assert (_left(agent, "max_users"), _left(agent)) == (pytest.approx(users_left), pytest.approx(traffic_left))
    assert quota_snapshot(agent) == limits  # its limits are not raised
    assert reseller.given_traffic_GB() == pytest.approx(500)
    gifted.remove(commit=False, drivers=False)  # and when it goes, nothing is left behind
    db.session.commit()
    assert (_left(agent, "max_users"), _left(agent)) == (pytest.approx(users_left), pytest.approx(traffic_left))


def test_more_data_the_super_admin_gives_is_its_gift_and_comes_back_first(as_super):
    _, _, agent, users = as_super
    left = _left(agent)
    users[1].usage_limit = 150 * G
    db.session.commit()
    assert users[1].quota_free_traffic == 100 * G
    assert _left(agent) == pytest.approx(left)
    users[1].usage_limit = 100 * G  # the super admin takes 50 back: off its gift
    db.session.commit()
    assert users[1].quota_free_traffic == 50 * G
    g.account = agent  # the agent lowers it to 50: off its own share first
    users[1].usage_limit = 50 * G
    db.session.commit()
    assert users[1].quota_free_traffic == 50 * G
    assert agent.given_traffic_GB() == pytest.approx(70)  # 50 (u0) + 0 (u1) + 20 spent


def test_a_user_the_super_admin_moves_is_its_gift_there(as_super):
    _, reseller, agent, users = as_super
    other = _admin("other", parent=reseller, limit=100, users=1)
    db.session.commit()
    users[0].added_by = other.id
    db.session.commit()
    assert other.given_traffic_GB() == pytest.approx(0)
    assert _left(other, "max_users") == pytest.approx(1)


def test_the_super_admins_user_reset_is_its_gift(as_super):
    _, _, agent, users = as_super
    users[0].reset_usage_by_admin()
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(120)  # nothing more spent


def test_a_restore_marks_nothing(as_super):
    _, _, agent, users = as_super
    other = _admin("other", parent=as_super[1], limit=100)
    db.session.commit()
    # a backup row: another limit and another owner
    User.bulk_register([{"uuid": users[1].uuid, "name": "u", "usage_limit_GB": 80, "added_by_uuid": other.uuid}], commit=True)
    assert users[1].added_by == other.id
    assert users[1].usage_limit == 80 * G
    assert (users[1].quota_free_traffic, bool(users[1].quota_free_user)) == (0, False)  # a restore is not the super admin's gift


def test_turning_on_by_the_super_admin_counts_for_nobody(as_super):
    _, _, agent, users = as_super
    g.account = agent
    users[1].enable = False
    db.session.commit()
    active_left = _left(agent, "max_active_users")
    g.account = as_super[0]
    users[1].enable = True
    db.session.commit()
    assert users[1].quota_free_active is True
    assert _left(agent, "max_active_users") == pytest.approx(active_left)
    g.account = agent
    users[1].enable = False  # off again: on again by the agent counts
    db.session.commit()
    assert users[1].quota_free_active is False


def test_an_agent_is_still_limited(tree):
    _, _, agent, _ = tree
    g.account = agent
    assert not AdminUser.traffic_fits({agent.id: 2000})
    assert agent.room_for_users(10_000, 1000) == 0
    gifted = _user(agent, 10)
    db.session.commit()
    assert not gifted.quota_free_user


# ---------------------------------------------------------------- review round 2


def test_deleting_a_gifted_agent_keeps_the_gift_with_the_heir(as_super):
    _, reseller, agent, _ = as_super
    before = quota_snapshot(agent)
    agent.max_total_usage_GB = 1000  # 500 more from the super admin
    agent.note_quota_change(before, by_super=True)
    g.account = agent  # the agent gives out 900 GB of its own (counted)
    for _ in range(9):
        _user(agent, 100)
    db.session.commit()
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() <= reseller.max_total_usage_GB + 1e-6
    assert reseller.quota_gift("max_total_usage_GB") == pytest.approx(500)


def test_the_reset_frees_sub_agents_that_spend_the_agents_quota(tree):
    _, reseller, agent, _ = tree
    sub = _admin("sub", parent=agent, limit=None)
    db.session.commit()
    _user(sub, 200)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(320)
    agent.reset_usage(by_parent=True)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)
    assert reseller.given_traffic_GB() == pytest.approx(820)  # it paid for all 320


def test_an_old_free_on_mark_goes_when_the_agent_brings_it_back(as_super):
    _, _, agent, users = as_super
    u = users[1]
    g.account = agent
    u.enable = False
    db.session.commit()
    g.account = as_super[0]
    u.enable = True
    db.session.commit()
    assert u.quota_free_active is True
    u.current_usage = u.usage_limit + 1  # it runs out of data
    db.session.commit()
    g.account = agent
    u.reset_usage_by_admin()  # the agent renews it: being on counts again
    db.session.commit()
    assert u.quota_free_active is False


def test_the_super_admins_user_reset_of_an_ended_user_counts_for_nobody(as_super):
    _, _, agent, users = as_super
    u = users[1]
    u.current_usage = u.usage_limit + 1
    db.session.commit()
    active_used = agent.quota_used("max_active_users")
    u.reset_usage_by_admin()
    db.session.commit()
    assert u.quota_free_active is True
    assert agent.quota_used("max_active_users") == pytest.approx(active_used)


def test_an_agent_the_super_admin_moves_is_its_gift_there(as_super):
    _, reseller, agent, _ = as_super
    small = _admin("small", parent=reseller, limit=100)
    db.session.commit()
    gift = AdminUser.gift_if(agent, "max_total_usage_GB", 500, by_super=True, moved=True)
    assert small.sub_quota_problem("max_total_usage_GB", 500, child=agent, gift=gift) is None
    before = quota_snapshot(agent)
    agent.parent_admin_id = small.id
    agent.note_quota_change(before, by_super=True, whole=True)
    db.session.commit()
    assert small.given_traffic_GB() == pytest.approx(0)


def test_an_api_round_trip_keeps_the_marks(as_super):
    _, _, agent, users = as_super
    users[1].usage_limit = 150 * G  # the super admin's 100 GB gift
    db.session.commit()
    User.add_or_update(uuid=users[1].uuid, usage_limit_GB=150, quota_free_traffic=0, quota_free_user=False)
    db.session.commit()
    assert users[1].quota_free_traffic == 100 * G


def test_a_free_user_can_always_be_turned_on(tree):
    _, _, agent, users = tree
    users[1].quota_free_user = True
    agent.max_active_users = 0
    db.session.commit()
    g.account = agent
    assert AdminUser.can_turn_on(users[1])
    assert not AdminUser.can_turn_on(users[0])


def test_the_bulk_gift_is_set_before_the_limit():
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _bulk_values

    app = Flask("bulk-order")
    with app.app_context():
        g.account = AdminUser(mode=AdminMode.super_admin)
        values = _bulk_values("add_limits", 0, 10)
    assert values[0][0] is User.quota_free_traffic
    assert User.usage_limit in [c for c, _ in values]


# ---------------------------------------------------------------- review round 3


def test_the_bulk_enable_leaves_the_on_mark_to_after_the_update():
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _bulk_values

    app = Flask("bulk-enable")
    with app.app_context():
        g.account = AdminUser(mode=AdminMode.super_admin)
        cols = [c for c, _ in _bulk_values("enable", 0, 0)]
        off = dict(_bulk_values("disable", 0, 0))
    assert User.quota_free_active not in cols  # only users really back on get it (after the UPDATE)
    assert off[User.quota_free_active] is False


def test_a_lower_limit_keeps_the_free_part_already_used(tree):
    _, _, agent, users = tree
    agent.reset_usage(by_parent=True)  # u0: 50 GB limit, 30 used, all free
    db.session.commit()
    users[0].usage_limit = 10 * G
    db.session.commit()
    users[0].remove(commit=False, drivers=False)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)  # the parent paid those 30 GB already


def test_the_super_admin_lowering_a_used_gift_charges_nobody(as_super):
    _, _, agent, _ = as_super
    gifted = _user(agent, 50, used_gb=30)
    db.session.commit()
    gifted.usage_limit = 10 * G
    db.session.commit()
    gifted.remove(commit=False, drivers=False)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(120)  # as before it


def test_the_parent_pays_for_its_share_and_the_gift_is_used_last(tree):
    _, reseller, agent, _ = tree
    agent.max_total_usage_GB = 600
    agent.gift_traffic = 100 * G  # the reseller pays 500 for it
    db.session.commit()
    agent.reset_usage(by_parent=True)  # it had given 120, all within the reseller's 500
    db.session.commit()
    assert reseller.spent_traffic == 120 * G
    for _ in range(6):
        _user(agent, 100)  # 600: its 500 and the super admin's 100
    db.session.commit()
    agent.reset_usage(by_parent=True)
    db.session.commit()
    assert reseller.spent_traffic == (120 + 500) * G  # not the super admin's 100


def test_a_user_on_by_the_super_admin_moves_without_active_room(tree):
    _, reseller, agent, users = tree
    full = _admin("full", parent=reseller, limit=100, users=10)
    full.max_active_users = 0
    users[0].quota_free_active = True
    db.session.commit()
    g.account = reseller
    assert AdminUser.move_problem(users[0], agent.id, full.id) is None


def test_the_super_admins_own_users_are_not_marked(as_super):
    owner, _, _, _ = as_super
    own = _user(owner, 100)
    db.session.commit()
    assert not own.quota_free_user and not own.quota_free_traffic


def test_a_gifted_raise_needs_no_room_under_a_full_parent(as_super):
    _, reseller, agent, _ = as_super
    reseller.max_total_usage_GB = 400  # below the 500 it gave the agent: it is over
    db.session.commit()
    gift = AdminUser.gift_if(agent, "max_total_usage_GB", 510, by_super=True)
    assert reseller.sub_quota_problem("max_total_usage_GB", 510, child=agent, gift=gift) is None


# ---------------------------------------------------------------- review round 4 (paths through the APIs)


def test_the_super_admin_moving_its_own_user_to_an_agent_is_its_gift(as_super):
    owner, _, agent, _ = as_super
    own = _user(owner, 100)
    db.session.commit()
    before = _left(agent)
    own.added_by = agent.id
    db.session.commit()
    assert own.quota_free_user, "super moving its own user to an agent is not marked"


def test_a_user_the_super_admin_creates_through_the_api_is_its_gift(as_super):
    _, _, agent, _ = as_super
    before_users, before_traffic = _left(agent, "max_users"), _left(agent)
    u = User.add_or_update(uuid=str(uuid.uuid4()), name="api", usage_limit_GB=50, added_by_uuid=agent.uuid)
    db.session.commit()
    assert u.quota_free_user and u.quota_free_traffic == 50 * G


def test_a_restore_of_new_users_marks_nothing(as_super):
    _, _, agent, _ = as_super
    rows = [{"uuid": str(uuid.uuid4()), "name": f"r{i}", "usage_limit_GB": 10, "added_by_uuid": agent.uuid} for i in range(3)]
    User.bulk_register(rows, commit=True)
    got = [User.by_uuid(r["uuid"]) for r in rows]
    assert not any(x.quota_free_user for x in got)


def test_a_sync_with_remove_marks_nothing(as_super):
    _, _, agent, users = as_super
    rows = [{"uuid": u.uuid, "name": "u", "usage_limit_GB": 50, "added_by_uuid": agent.uuid} for u in users]
    rows.append({"uuid": str(uuid.uuid4()), "name": "new", "usage_limit_GB": 10, "added_by_uuid": agent.uuid})
    User.bulk_register(rows, commit=True, remove=True)
    x = User.by_uuid(rows[-1]["uuid"])
    assert not x.quota_free_user


def test_the_users_page_counts_a_reset_once(tree, app):
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _apply_fields
    _, _, agent, users = tree
    _user(agent, 350)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(470)
    g.account = agent
    with app.test_request_context():
        g.account = agent
        try:
            _apply_fields(users[0], {"reset_usage": True}, creating=False)
            ok = True
        except Exception as e:  # noqa: BLE001
            ok = repr(e)
    assert ok is True


def test_a_reset_with_a_move_is_charged_to_the_new_owner(tree, app):
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _apply_fields
    _, reseller, agent, users = tree
    other = _admin("other", parent=reseller, limit=100, users=10)
    db.session.commit()
    with app.test_request_context():
        g.account = reseller
        _apply_fields(users[0], {"reset_usage": True, "owner_uuid": other.uuid}, creating=False)
        db.session.commit()
        assert agent.spent_traffic == 20 * G


def test_a_second_reset_keeps_a_used_free_part(tree):
    _, reseller, agent, users = tree
    agent.reset_usage(by_parent=True)  # u0 50 limit 30 used: all free
    db.session.commit()
    users[0].usage_limit = 10 * G  # free stays 30 (used)
    db.session.commit()
    spent_before = reseller.spent_traffic
    agent.reset_usage(by_parent=True)  # second reset: free := usage_limit (10)
    db.session.commit()
    users[0].remove(commit=False, drivers=False)
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)


# ---------------------------------------------------------------- review round 5


def test_the_super_admin_deleting_an_agent_marks_nothing_at_the_heir(as_super):
    owner, reseller, agent, users = as_super
    agent.remove(commit=True)
    assert not any(u.quota_free_user for u in users)
    assert reseller.given_traffic_GB() == pytest.approx(120)


def test_a_periodic_reset_in_the_super_admins_request_is_nobodys_gift(as_super):
    from hiddifypanel.models.admin import quota_system_work

    owner, _, agent, users = as_super
    u = users[1]
    u.current_usage = u.usage_limit + 1
    db.session.commit()
    with quota_system_work():
        u.reset_usage(commit=False)
        db.session.commit()
    assert not u.quota_free_active


def test_a_super_move_keeps_a_used_free_part(as_super):
    owner, reseller, agent, users = as_super
    other = _admin("other", parent=reseller, limit=100, users=10)
    db.session.commit()
    g.account = reseller
    agent.reset_usage(by_parent=True)
    db.session.commit()
    users[0].usage_limit = 10 * G
    db.session.commit()
    g.account = owner
    users[0].added_by = other.id
    db.session.commit()
    users[0].remove(commit=False, drivers=False)
    db.session.commit()
    assert other.given_traffic_GB() == pytest.approx(0)


def test_the_super_admins_user_reset_drops_a_used_free_part(as_super):
    owner, reseller, agent, users = as_super
    g.account = reseller
    agent.reset_usage(by_parent=True)
    db.session.commit()
    users[0].usage_limit = 10 * G  # free stays 30 (used)
    db.session.commit()
    g.account = owner
    users[0].reset_usage_by_admin()
    db.session.commit()
    assert users[0].quota_free_traffic == 10 * G
    g.account = agent
    users[0].usage_limit = 50 * G  # the agent gives 40 GB more
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(40)


# ---------------------------------------------------------------- final review


def test_the_parent_pays_only_the_share_a_reset_frees(tree):
    _, reseller, agent, _ = tree
    agent.max_total_usage_GB = 600
    agent.gift_traffic = 100 * G  # the reseller's share is 500
    _admin("sub", parent=agent, limit=450)  # keeps its 450 after the reset
    db.session.commit()
    _user(agent, 30)  # its own: 50 + 50 + 30 + 20 spent = 150; used 600
    db.session.commit()
    agent.reset_usage(by_parent=True)
    db.session.commit()
    assert reseller.spent_traffic == 50 * G  # 500 of the share used before, 450 after


def _lowered_after_reset(as_super):
    owner, reseller, agent, users = as_super
    g.account = reseller
    agent.reset_usage(by_parent=True)
    db.session.commit()
    g.account = agent
    users[0].usage_limit = 10 * G  # 30 used: the free part stays 30
    db.session.commit()
    return owner, reseller, agent, users


def test_the_bulk_super_raise_counts_as_the_single_one(as_super):
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _bulk_values

    owner, _, agent, users = _lowered_after_reset(as_super)
    g.account = owner
    User.query.filter(User.id.in_([users[0].id])).update(_bulk_values("add_limits", 0, 20), synchronize_session=False, update_args={"preserve_parameter_order": True})
    db.session.commit()
    db.session.refresh(users[0])
    bulk_free = users[0].quota_free_traffic
    assert bulk_free == User.free_after_limit(30 * G, 10 * G, 30 * G, 30 * G, gift=True)
    g.account = agent
    users[0].usage_limit = 60 * G  # the agent adds 30 GB: all of it counts
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(30)


def test_a_reset_needs_room_only_for_what_it_adds(as_super, app):
    from hiddifypanel.panel.commercial.restapi.v2.admin.users_page_api import _apply_fields

    _, _, agent, users = _lowered_after_reset(as_super)
    _user(agent, 490)  # counted: it has 10 GB left
    db.session.commit()
    assert _left(agent) == pytest.approx(10)
    assert users[0].reset_cost() == 10 * G  # the reset adds its 10 GB limit, not the 30 it used
    with app.test_request_context():
        g.account = agent
        _apply_fields(users[0], {"reset_usage": True}, creating=False)
        db.session.commit()
    assert _left(agent) == pytest.approx(0)


def test_the_super_admin_bringing_a_user_back_from_deleted_is_its_gift(as_super):
    _, _, agent, users = as_super
    g.account = agent
    users[1].remove(commit=False, drivers=False)
    db.session.commit()
    users_left, traffic_left = _left(agent, "max_users"), _left(agent)
    g.account = as_super[0]
    back = User.add_or_update(uuid=users[1].uuid, name="back", usage_limit_GB=50, added_by_uuid=agent.uuid)
    db.session.commit()
    assert not back.deleted and back.quota_free_user
    assert (_left(agent, "max_users"), _left(agent)) == (pytest.approx(users_left), pytest.approx(traffic_left))


def test_reset_cost_rule():
    u = User(usage_limit=50 * G, current_usage=30 * G, quota_free_traffic=0)
    assert u.reset_cost() == 30 * G  # nothing free: it gives the 30 used again
    u.quota_free_traffic = 50 * G
    assert u.reset_cost() == 30 * G  # all free: the 30 used comes off the free part, which counts again
    u.usage_limit, u.quota_free_traffic = 10 * G, 30 * G
    assert u.reset_cost() == 10 * G  # free above the limit: only the limit counts again


def test_a_reset_the_parent_can_not_pay_is_refused(tree):
    _, reseller, agent, _ = tree
    reseller.spent_traffic = 450 * G  # 500 (the agent's quota) + 450: 50 GB left, the reset costs 120
    db.session.commit()
    g.account = reseller
    with pytest.raises(ValueError):
        agent.reset_by_admin(by_super=False)
    db.session.rollback()
    g.account = None
    agent.reset_by_admin(by_super=True)  # the super admin's: nothing to pay
    db.session.commit()
    assert agent.given_traffic_GB() == pytest.approx(0)


# ---------------------------------------------------------------- the super admin's unlimited gift


def _set_traffic(agent, value, *, by_super, sent=True, whole=False):
    before = quota_snapshot(agent)
    if sent:
        agent.max_total_usage_GB = value or None
    agent.note_quota_change(before, by_super=by_super, whole=whole)
    db.session.commit()


def test_the_super_admin_makes_an_agent_unlimited_as_its_gift(as_super):
    _, reseller, agent, _ = as_super
    assert reseller.sub_quota_problem("max_total_usage_GB", None, child=agent, by_super=True) is None
    assert reseller.sub_quota_problem("max_total_usage_GB", None, child=agent) is not None  # not for anyone else
    _set_traffic(agent, None, by_super=True)
    assert agent.quota_limit("max_total_usage_GB") is None and agent.quota_left("max_total_usage_GB") is None
    assert reseller.given_traffic_GB() == pytest.approx(500)  # it keeps paying its share, no more, no less
    g.account = agent
    assert AdminUser.traffic_fits({agent.id: 5000})
    _user(agent, 5000)
    db.session.commit()
    assert reseller.given_traffic_GB() == pytest.approx(500)


def test_the_agent_above_editing_it_keeps_it_unlimited(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    g.account = reseller
    assert reseller.sub_quota_problem("max_total_usage_GB", None, child=agent) is None  # saving it as it is
    _set_traffic(agent, None, by_super=False)
    assert agent.unlimited_gift("max_total_usage_GB")
    assert reseller.given_traffic_GB() == pytest.approx(500)


def test_a_limit_on_an_unlimited_agent(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    _set_traffic(agent, 800, by_super=True)  # the super admin: 300 above the reseller's 500 is its gift
    assert not agent.unlimited_gift("max_total_usage_GB")
    assert agent.quota_gift("max_total_usage_GB") == pytest.approx(300)
    assert reseller.given_traffic_GB() == pytest.approx(500)
    _set_traffic(agent, None, by_super=True)
    g.account = reseller
    _set_traffic(agent, 300, by_super=False)  # the reseller sets 300: all of it its own
    assert reseller.given_traffic_GB() == pytest.approx(300)


def test_a_no_limit_agent_the_super_admin_moves_under_a_limited_parent_is_its_gift(as_super):
    owner, reseller, agent, _ = as_super
    free = _admin("free", parent=owner, limit=None)
    x = _admin("x", parent=free, limit=None)
    db.session.commit()
    _user(x, 300)
    db.session.commit()
    assert x.parent_admin.id == free.id  # its old parent loaded, as the API does
    before = quota_snapshot(x)
    x.parent_admin_id = reseller.id
    x.note_quota_change(before, by_super=True, whole=True)
    db.session.commit()
    assert x.unlimited_gift("max_total_usage_GB")
    assert reseller.given_traffic_GB() == pytest.approx(500)  # it pays nothing for x


def test_the_super_admin_may_set_a_quota_below_the_use(as_super):
    _, reseller, agent, _ = as_super
    assert reseller.sub_quota_problem("max_total_usage_GB", 50, child=agent, by_super=True) is None
    assert reseller.sub_quota_problem("max_total_usage_GB", 50, child=agent)  # anyone else may not


def test_resetting_an_unlimited_agent_costs_at_most_the_share(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    g.account = agent
    _user(agent, 900)
    db.session.commit()
    g.account = reseller
    agent.reset_by_admin(by_super=False)
    db.session.commit()
    assert reseller.spent_traffic <= 500 * G


def test_deleting_an_unlimited_agent_keeps_its_users_free_at_the_heir(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    g.account = agent
    _user(agent, 900)
    db.session.commit()
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() <= reseller.max_total_usage_GB + 1e-6


def test_a_super_admin_save_that_leaves_traffic_out_changes_nothing(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=False)  # it spends the reseller's quota
    _set_traffic(agent, None, by_super=True, sent=False)  # the super admin renames it, raises its users...
    assert not agent.unlimited_gift("max_total_usage_GB")
    assert reseller.given_traffic_GB() == pytest.approx(120)


def test_setting_the_share_as_a_limit_ends_the_unlimited_gift(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    _set_traffic(agent, 500, by_super=True)
    assert not agent.unlimited_gift("max_total_usage_GB")
    assert agent.quota_limit("max_total_usage_GB") == 500 and reseller.given_traffic_GB() == pytest.approx(500)


def test_resetting_an_unlimited_agent_needs_room_for_the_share(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    g.account = agent
    _user(agent, 900)
    db.session.commit()
    reseller.spent_traffic = 500 * G  # the reseller is full
    db.session.commit()
    g.account = reseller
    with pytest.raises(ValueError):
        agent.reset_by_admin(by_super=False)


def test_deleting_an_unlimited_agent_frees_its_whole_branch_at_the_heir(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    sub = _admin("sub", parent=agent, limit=None)
    agent.spent_traffic = 300 * G
    db.session.commit()
    g.account = agent
    _user(sub, 400)
    db.session.commit()
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() <= 500 + 1e-6  # never more than the share it paid


def test_someone_else_moving_an_unlimited_agent_brings_its_share(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    small = _admin("small", parent=reseller, limit=10)
    db.session.commit()
    g.account = reseller
    assert small.sub_quota_problem("max_total_usage_GB", None, child=agent)  # 500 does not fit in 10
    assert reseller.sub_quota_problem("max_total_usage_GB", None, child=agent) is None  # kept where it is


def test_the_super_admin_moving_an_unlimited_agent_costs_the_new_parent_nothing(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)
    other = _admin("other", parent=reseller, limit=20)
    db.session.commit()
    agent.parent_admin_id = other.id
    _set_traffic(agent, None, by_super=True, whole=True)
    assert other.given_traffic_GB() == pytest.approx(0)


def test_an_admin_above_can_not_park_its_own_users_under_an_unlimited_gift(as_super, app):
    _, reseller, agent, users = as_super
    _set_traffic(agent, None, by_super=True)
    mine = _user(reseller, 400)
    db.session.commit()
    with app.test_request_context():
        g.account = reseller
        assert AdminUser.move_problem(mine, reseller.id, agent.id)
        assert AdminUser.placing_problem(agent)
        g.account = agent  # the agent itself may
        assert AdminUser.placing_problem(agent) is None


# ---------------------------------------------------------------- an admin above an unlimited gift


@pytest.fixture()
def unlimited(as_super):
    owner, reseller, agent, users = as_super
    _set_traffic(agent, None, by_super=True)
    sub = _admin("sub", parent=agent, limit=3000)
    db.session.commit()
    return owner, reseller, agent, sub


def test_an_admin_above_may_not_raise_a_quota_under_an_unlimited_gift(unlimited):
    _, reseller, agent, sub = unlimited
    g.account = reseller
    assert agent.sub_quota_problem("max_total_usage_GB", 1_000_000, child=sub)
    assert agent.sub_quota_problem("max_total_usage_GB", 100, child=sub) is None  # lowering is fine
    g.account = agent  # the agent itself may
    assert agent.sub_quota_problem("max_total_usage_GB", 1_000_000, child=sub) is None


def test_an_admin_above_may_not_place_or_give_under_an_unlimited_gift(unlimited):
    _, reseller, agent, sub = unlimited
    g.account = reseller
    assert AdminUser.placing_problem(sub)  # also under its limited sub-agent
    assert not AdminUser.traffic_fits({agent.id: 100})
    assert not AdminUser.traffic_fits({sub.id: 100})
    assert agent.room_for_users(5, 1) == 0
    g.account = sub
    assert AdminUser.placing_problem(sub) is None and AdminUser.traffic_fits({sub.id: 100})


def test_deleting_an_unlimited_agent_with_a_limited_sub_agent(unlimited):
    _, reseller, agent, sub = unlimited
    g.account = sub
    _user(sub, 3000)
    db.session.commit()
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() <= 500 + 1e-6


def test_the_heir_keeps_paying_the_used_part_of_the_share(as_super):
    _, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)  # share 500, it had given 120
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() == pytest.approx(120)  # as deleting it with its 500 limit would


# ---------------------------------------------------------------- pre-PR review


def test_an_agent_bringing_back_a_deleted_gift_user_counts_it(as_super):
    owner, _, agent, _ = as_super
    gifted = User.add_or_update(uuid=str(uuid.uuid4()), name="gift", usage_limit_GB=50, added_by_uuid=agent.uuid)
    db.session.commit()
    assert gifted.quota_free_user
    g.account = agent
    gifted.remove(commit=False, drivers=False)
    db.session.commit()
    back = User.add_or_update(uuid=gifted.uuid, name="back", usage_limit_GB=50, added_by_uuid=agent.uuid)
    db.session.commit()
    assert (back.quota_free_user, back.quota_free_traffic) == (False, 0)


def test_no_admin_acting_is_not_an_outsider(unlimited):
    _, _, agent, sub = unlimited
    g.account = None  # a stranger's free test in the bot, the panel's own work
    assert AdminUser.traffic_fits({agent.id: 5})
    assert not AdminUser.gift_outsider(sub)


def test_deleting_nested_unlimited_gifts_charges_the_heir_once(as_super):
    owner, reseller, agent, _ = as_super
    _set_traffic(agent, None, by_super=True)  # share 500 (it had 120 given out)
    x = _admin("x", parent=agent, limit=100)
    db.session.commit()
    i = _admin("i", parent=x, limit=30)
    db.session.commit()
    _set_traffic(i, None, by_super=True)  # nested: share 30
    g.account = reseller
    agent.remove(commit=True)
    assert reseller.given_traffic_GB() <= 500 + 1e-6


def test_an_admin_above_may_not_turn_on_or_reset_under_an_unlimited_gift(unlimited):
    _, reseller, agent, sub = unlimited
    u = _user(agent, 10)
    u.quota_free_user = True
    db.session.commit()
    g.account = reseller
    assert not AdminUser.can_turn_on(u)
    with pytest.raises(ValueError):
        sub.reset_by_admin(by_super=False)
    g.account = agent  # the agent itself may
    assert AdminUser.can_turn_on(u)
    sub.reset_by_admin(by_super=False)
