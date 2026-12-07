"""Restore without the nodes: only the main panel and its own rows are left in the backup (a node's row left in would
bring the node back half made)."""

import unittest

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

    def test_a_backup_without_childs(self):
        out = without_nodes({"domains": [{"domain": "x", "child_unique_id": "self"}, {"domain": "y", "child_unique_id": "other"}]})
        self.assertNotIn("childs", out)
        self.assertEqual([d["domain"] for d in out["domains"]], ["x"])


if __name__ == "__main__":
    unittest.main()
