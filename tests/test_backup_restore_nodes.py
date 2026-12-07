"""Restore without the nodes: only the main panel and its own rows are left in the backup (a node's row left in would
bring the node back half made)."""

import copy
import unittest
from unittest import mock

from hiddifypanel.panel import hiddify
from hiddifypanel.panel.commercial.restapi.v2.admin import backup_api
from hiddifypanel.panel.commercial.restapi.v2.admin.backup_api import without_nodes

BACKUP = {
    "childs": [{"unique_id": "main-1", "name": "main"}, {"unique_id": "node-1", "name": "n1"}, {"unique_id": "node-2"}],
    "domains": [
        {"domain": "a.example", "child_unique_id": "main-1"},
        {"domain": "b.example", "child_unique_id": "node-1"},
        {"domain": "c.example", "child_unique_id": ""},
        {"domain": "d.example"},
    ],
    "hconfigs": [{"key": "k", "child_unique_id": "main-1"}, {"key": "k", "child_unique_id": "node-2"}, {"key": "g", "child_unique_id": None}],
    "proxies": [{"name": "p", "child_unique_id": "self"}, {"name": "q", "child_unique_id": "node-1"}],
    "users": [{"uuid": "u1"}, {"uuid": "u2"}],
    "admin_users": [{"uuid": "a1"}],
    "tags": [{"name": "t"}],
    "settings_note": "not a list",
}


class WithoutNodes(unittest.TestCase):
    def test_only_the_main_panel_is_left(self):
        out = without_nodes(BACKUP)
        self.assertEqual(out["childs"], [{"unique_id": "main-1", "name": "main"}])

    def test_rows_of_the_nodes_are_dropped_the_main_panels_kept(self):
        out = without_nodes(BACKUP)
        self.assertEqual([d["domain"] for d in out["domains"]], ["a.example", "c.example", "d.example"])
        self.assertEqual([c["key"] for c in out["hconfigs"]], ["k", "g"])
        self.assertEqual([p["name"] for p in out["proxies"]], ["p"])

    def test_sections_without_a_panel_are_untouched(self):
        out = without_nodes(BACKUP)
        for key in ("users", "admin_users", "tags", "settings_note"):
            self.assertIs(out[key], BACKUP[key])

    def test_the_backup_itself_is_not_changed(self):
        before = {k: list(v) if isinstance(v, list) else v for k, v in BACKUP.items()}
        without_nodes(BACKUP)
        self.assertEqual({k: list(v) if isinstance(v, list) else v for k, v in BACKUP.items()}, before)

    def test_a_backup_without_childs_is_left_whole(self):
        # an older backup without `childs` has no nodes: all its rows are the main panel's (even with a real panel id)
        data = {"domains": [{"domain": "x", "child_unique_id": "self"}, {"domain": "y", "child_unique_id": "real-panel-id"}]}
        out = without_nodes(data)
        self.assertNotIn("childs", out)
        self.assertEqual([d["domain"] for d in out["domains"]], ["x", "y"])

    def test_rows_without_a_panel_id_stay(self):
        out = without_nodes({"childs": [{"unique_id": "m"}, {"unique_id": "n"}], "custom_proxies": [{"slug": "a", "is_builtin": True}, {"slug": "b", "child_unique_id": "n"}]})
        self.assertEqual([r["slug"] for r in out["custom_proxies"]], ["a"])


class Nodes(unittest.TestCase):
    def test_the_parent_row_of_a_node_is_not_a_node(self):
        data = {"childs": [{"unique_id": "me"}, {"unique_id": "up", "mode": "parent"}, {"unique_id": "n1", "mode": "remote"}]}
        self.assertEqual([c["unique_id"] for c in hiddify.backup_nodes(data)], ["n1"])

    def test_no_childs_no_nodes(self):
        self.assertEqual(hiddify.backup_nodes({}), [])


class RunRestore(unittest.TestCase):
    def run_with(self, options):
        payload = {"options": options, "data": copy.deepcopy(BACKUP)}
        stashed = copy.deepcopy(payload["data"])
        seen = {}

        def fake_restore(data, **kwargs):
            seen["data"] = data
            for row in data.get("domains", []):  # the real restore rewrites rows in place
                row["child_unique_id"] = "rewritten"

        with mock.patch.object(backup_api.hiddify, "set_db_from_json", fake_restore), mock.patch("hiddifypanel.models.set_hconfig"), mock.patch.object(backup_api, "db"):
            backup_api.run_restore(payload)
        self.assertEqual(payload["data"], stashed, "the stashed backup must stay as it was (a retry uses it)")
        return seen["data"]

    def test_nodes_off_restores_only_the_main_panel(self):
        data = self.run_with({"settings": True, "users": True, "domains": True, "nodes": False})
        self.assertEqual(len(data["childs"]), 1)
        self.assertEqual(len(data["domains"]), 3)

    def test_nodes_on_or_not_sent_restores_all(self):
        for options in ({"settings": True, "nodes": True}, {"settings": True}):
            data = self.run_with(options)
            self.assertEqual(len(data["childs"]), 3)
            self.assertEqual(len(data["domains"]), 4)


if __name__ == "__main__":
    unittest.main()
