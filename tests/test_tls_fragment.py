"""Per-domain TLS fragment via FinalMask (#5647)."""

from __future__ import annotations

import unittest

from hiddifypanel.proxy_v3 import tls_fragment as tf

FRAGMENT = {"packets": "tlshello", "lengths": ["3-5", "6-8", "10-20"], "delays": ["10-20"], "maxSplit": "3-6"}
FINALMASK = {"tcp": [{"type": "fragment", "settings": FRAGMENT}]}


class TlsFragmentResolveTest(unittest.TestCase):
    def test_set_writes_a_finalmask_with_one_tcp_layer(self):
        out = tf.set_tls_fragment({"other": 1}, {"mode": "on", **FRAGMENT})
        self.assertEqual(out, {"other": 1, "tricks": {"template": "tls_fragment", "finalmask": FINALMASK}})

    def test_set_off_clears_it_and_keeps_the_rest(self):
        start = tf.set_tls_fragment({"other": 1}, {"mode": "on", **FRAGMENT})
        self.assertEqual(tf.set_tls_fragment(start, {"mode": "off"}), {"other": 1})

    def test_empty_fields_get_the_defaults(self):
        out = tf.set_tls_fragment({}, {"mode": "on"})
        settings = out["tricks"]["finalmask"]["tcp"][0]["settings"]
        self.assertEqual(settings, {"packets": "tlshello", "lengths": ["10-100"], "delays": ["50-200"], "maxSplit": "3-6"})

    def test_a_cdn_or_worker_domain_uses_what_was_set(self):
        extra = tf.set_tls_fragment({}, {"mode": "on", **FRAGMENT})
        for mode in ("cdn", "worker"):
            with self.subTest(mode=mode):
                r = tf.resolve(domain_mode=mode, extra=extra)
                self.assertTrue(r["enable"])
                self.assertEqual({k: r[k] for k in FRAGMENT}, FRAGMENT)
                self.assertEqual(tf.to_finalmask(r), FINALMASK)
                self.assertEqual(tf.finalmask_of(extra, domain_mode=mode), FINALMASK)

    def test_off_when_nothing_is_set(self):
        r = tf.resolve(domain_mode="cdn", extra={})
        self.assertFalse(r["enable"])
        self.assertIsNone(tf.to_finalmask(r))
        self.assertIsNone(tf.finalmask_of({}, domain_mode="cdn"))

    def test_direct_never_enables(self):
        r = tf.resolve(domain_mode="direct", extra=tf.set_tls_fragment({}, {"mode": "on", **FRAGMENT}))
        self.assertFalse(r["enable"])
        self.assertIsNone(tf.to_finalmask(r))

    def test_the_older_stored_formats_still_work(self):
        for extra in ({"tricks": {"finalmask": {"type": "fragment", "settings": FRAGMENT}}}, {"tricks": {"tls_fragment": {"mode": "on", **FRAGMENT}}}):
            with self.subTest(extra=extra):
                self.assertEqual(tf.finalmask_of(extra, domain_mode="cdn"), FINALMASK)


if __name__ == "__main__":
    unittest.main()
