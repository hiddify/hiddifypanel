"""Restoring a backup on another server: the helpers of set_db_from_json that need no database."""

from __future__ import annotations

import ipaddress

from hiddifypanel.panel import hiddify


def test_ip_names_are_recognised():
    assert hiddify._ip_in_domain_name("192.0.2.4") == ipaddress.ip_address("192.0.2.4")
    assert hiddify._ip_in_domain_name("192.0.2.4.sslip.io") == ipaddress.ip_address("192.0.2.4")
    assert hiddify._ip_in_domain_name("2001-0db8-0000-0000-0000-0000-0000-0001.sslip.io") == ipaddress.ip_address("2001:db8::1")
    assert hiddify._ip_in_domain_name("2001-db8--1.sslip.io") == ipaddress.ip_address("2001:db8::1")


def test_real_domains_are_not_ip_names():
    for name in ("example.com", "sub.example.com", "my-site.sslip.io", "", "192.0.2.example.com"):
        assert hiddify._ip_in_domain_name(name) is None


def test_parents_come_before_their_sub_admins():
    admins = [
        {"uuid": "owner", "parent_admin_uuid": "owner"},
        {"uuid": "x", "parent_admin_uuid": "y"},  # moved under a newer admin
        {"uuid": "y", "parent_admin_uuid": "owner"},
        {"uuid": "z", "parent_admin_uuid": "x"},
    ]
    order = [a["uuid"] for a in hiddify._parents_first(admins)]
    assert sorted(order) == ["owner", "x", "y", "z"]
    for admin in admins:
        parent = admin["parent_admin_uuid"]
        if parent != admin["uuid"]:
            assert order.index(parent) < order.index(admin["uuid"])


def test_a_parent_loop_keeps_every_admin_once():
    admins = [{"uuid": "a", "parent_admin_uuid": "b"}, {"uuid": "b", "parent_admin_uuid": "a"}]
    assert sorted(a["uuid"] for a in hiddify._parents_first(admins)) == ["a", "b"]


def test_admins_without_parent():
    admins = {
        "owner": {"uuid": "owner", "parent_admin_uuid": "owner"},
        "a": {"uuid": "a", "parent_admin_uuid": "owner"},
        "b": {"uuid": "b", "parent_admin_uuid": "gone"},
        "c": {"uuid": "c"},
    }
    assert sorted(hiddify.get_ids_without_parent(admins)) == ["b", "c", "owner"]


def test_backup_db_version():
    assert hiddify._backup_db_version({"hconfigs": [{"key": "db_version", "value": "160"}, {"key": "lang", "value": "en"}]}) == 160
    assert hiddify._backup_db_version({"hconfigs": []}) == 0
    assert hiddify._backup_db_version({}) == 0


def test_every_backup_section_has_one_restore_option():
    """Each section of a backup comes back with exactly one option (the nodes' rows: with settings or domains)."""
    import inspect
    import re

    dumped = set(re.findall(r'^\s+"(\w+)":', inspect.getsource(hiddify.dump_db_to_dict), re.M))
    owned = [s for sections in hiddify.RESTORE_PARTS.values() for s in sections]
    assert len(owned) == len(set(owned)), "a section belongs to two options"
    assert dumped - {"childs"} == set(owned)


def test_data_fixes_name_known_parts():
    for parts in hiddify._RESTORE_DATA_FIXES.values():
        assert parts and parts <= set(hiddify.RESTORE_PARTS)
