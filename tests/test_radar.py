import concurrent.futures
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from radar.engine import Radar
from radar.store import restore
from radar.replay import Clock, ReplaySource, replay
from radar.sources import Fault, Sources, event
from radar.analysis import evaluate, infer
from radar.topics import cluster
from radar.nga import listing
from radar.cli import report


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.clock = Clock()
        self.cfg = {
            "database": str(Path(self.tmp.name) / "db"),
            "channels": {"inbox": {"type": "inbox"}},
            "jitter": 0,
        }
        self.src = ReplaySource(self.clock)
        self.a = Radar(self.cfg, self.src, self.clock)
        self.t = self.a.target("replay", "author", "public")
        self.a.probe(self.t, ["r1"])
        self.t = self.a.target("replay", "author", "public")
        self.sub = self.a.subscribe(self.t, "person", "inbox")
        self.clock.t += 5

    def sql(self, sql, args=()):
        return self.a.store.rows(sql, args)

    def drain(self):
        while self.a.analyze():
            pass
        while self.a.send():
            pass

    def test_golden_restart(self):
        result = replay(Path(self.tmp.name) / "gold")
        self.assertEqual(
            [result[k] for k in ("replies", "first", "updates")], [5, 5, 1]
        )

    def test_feed_person_gate(self):
        with self.assertRaises(ValueError):
            self.a.subscribe(self.t | {"source": "feed"}, "person", "inbox")

    def test_missing_truth(self):
        proof = self.a.probe(self.t, ["not-a-real-reply"])
        self.assertEqual(proof["matched"], 0)
        self.assertEqual(self.sql("select status from subs")[0]["status"], "pending")

    def test_overlapping_matches(self):
        self.a.subscribe(self.t, "收到", "inbox", True)
        self.clock.t -= 5
        with self.a.store.tx() as db:
            db.execute("update subs set since=?", (self.clock(),))
        self.clock.t += 5
        self.a.sync()
        self.assertEqual(len(self.sql("select * from outbox")), 5)
        self.assertEqual(len(self.sql("select * from matches")), 9)
        with self.a.store.tx() as db:
            db.execute("update subs set status='paused' where topic='person'")
        self.drain()
        self.assertEqual(
            len(self.sql("select * from outbox where status='accepted'")), 4
        )

    def test_cutoff_without_model(self):
        self.a.sync()
        self.assertFalse(self.a.send())
        self.clock.t += 30
        while self.a.send():
            pass
        self.assertEqual(
            len(self.sql("select * from outbox where accepted-created<=30")), 5
        )
        self.assertIn(
            "所指标的待确认",
            str(self.sql("select snapshot from outbox where object='r3'")),
        )

    def test_scope_isolation(self):
        self.a.sync()
        another = self.a.target("replay", "author", "restricted")
        e = event("r3", "author", "other visibility", "", self.clock(), "reply")
        with self.a.store.tx() as db:
            self.a.observe(db, another, e, self.clock())
        self.assertEqual(
            len(self.sql("select * from observations where object='r3'")), 2
        )

    def test_page_transaction_rollback(self):
        with patch.object(
            self.a, "notice", side_effect=sqlite3.IntegrityError("fixture")
        ):
            self.a.sync()
        self.assertFalse(self.sql("select * from observations"))
        self.assertEqual(self.sql("select state from targets")[0]["state"], "{}")
        self.a.sync(self.t["id"])
        self.assertEqual(len(self.sql("select * from outbox")), 5)

    def test_race(self):
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: self.a.sync(), range(2)))
        self.assertEqual(len(self.sql("select * from outbox")), 5)

    def test_backoff(self):
        with patch.object(self.src, "page", side_effect=Fault(429, 90)):
            self.a.sync()
        self.assertGreaterEqual(
            self.sql("select due from targets")[0]["due"], self.clock() + 90
        )

    def test_feed_digest_window(self):
        self.a.sync()
        self.clock.t += 1
        self.drain()
        self.a.digest(force=True)
        self.a.send()
        self.a.digest(force=True)
        self.assertEqual(len(self.sql("select * from digests")), 1)
        self.assertEqual(len(self.sql("select * from outbox where kind='digest'")), 1)

    def test_backup_freeze(self):
        self.a.sync()
        b = self.a.store.backup(Path(self.tmp.name) / "copy")
        r = restore(b, Path(self.tmp.name) / "recovered")
        restored = Radar(self.cfg | {"database": r}, self.src, self.clock)
        self.clock.t += 30
        self.assertFalse(restored.send())
        with self.assertRaises(FileExistsError):
            restore(b, r)

    def test_withdraw(self):
        self.a.sync()
        self.drain()
        e = self.src.page(self.t)[0][0] | {"public": False}
        with self.a.store.tx() as db:
            self.a.ingest(db, self.t, e, self.clock())
        self.a.send()
        self.assertEqual(
            self.sql(
                "select count(*) n from versions v join observations o on o.id=v.obs where o.object=?",
                (e["key"],),
            )[0]["n"],
            0,
        )
        self.assertTrue(
            self.sql(
                "select id from outbox where kind='withdraw' and status='accepted'"
            )
        )

    def test_unknown_receipt(self):
        self.cfg["channels"]["inbox"] = {
            "type": "webhook",
            "url": "https://example.org/hook",
        }
        self.cfg["allowed_hosts"] = ["example.org"]
        self.a.sync()
        self.clock.t += 30
        keys = []

        def lost(*args, **kw):
            keys.append(kw["headers"]["Idempotency-Key"])
            raise Fault("transport")

        with patch("radar.delivery.request", side_effect=lost):
            for i in range(3):
                while self.a.send():
                    pass
                self.clock.t += 31
        self.assertEqual(len(keys), 10)
        self.assertEqual(len(set(keys)), 5)
        self.assertEqual(
            len(self.sql("select * from outbox where status='unknown'")), 5
        )

    def test_report_zero(self):
        self.assertIsNone(report(self.a, 7)["end_to_end"]["p95_s"])

    def test_model_budget(self):
        params = {
            "name": "m",
            "input_micros_per_million": 1_000_000,
            "output_micros_per_million": 1_000_000,
            "key_env": "TEST_RADAR_KEY",
            "url": "https://model.example.org",
        }
        cfg = self.cfg | {
            "allowed_hosts": ["model.example.org"],
            "models": {
                "allow_sources": ["replay"],
                "daily_limit_micros": 2000,
                "small": params,
            },
        }
        ev = event("r", "author", "明日发布", "", 0, "reply")
        base = evaluate(ev, [], cfg)
        with (
            patch.dict(os.environ, TEST_RADAR_KEY="fixture"),
            patch("radar.analysis.request", side_effect=Fault("transport")) as calls,
        ):
            for _ in range(10):
                infer(self.a.store, cfg, self.t, ev, [], base, self.clock())
        self.assertGreater(calls.call_count, 0)
        self.assertLess(calls.call_count, 10)
        self.assertLessEqual(
            self.sql("select sum(reserved) s from usage")[0]["s"], 2000
        )

    def test_context_change(self):
        self.clock.t += 80
        self.a.sync()
        self.drain()
        p = self.src.context(self.t, "p3") | {"text": "乙公司"}
        with self.a.store.tx() as db:
            self.a.observe(db, self.t, p, self.clock())
        self.drain()
        self.assertTrue(
            self.sql(
                "select snapshot from outbox where kind='update' and snapshot like '%乙公司%'"
            )
        )


class SourcesAndRules(unittest.TestCase):
    def test_feed(self):
        src = Sources({})
        data = b"<rss><channel><item><title>A</title><guid>1</guid><link>/news</link></item></channel></rss>"
        t = dict(
            source="feed", name="https://foo.example/feed", scope="public", actor="x"
        )
        with patch.object(src, "get", return_value=(data, {"ETag": "e"})):
            p, nxt, cond = src.page(t)
        self.assertEqual(cond, {"If-None-Match": "e"})
        self.assertEqual(p[0]["link"], "https://foo.example/news")
        with patch.object(src, "get", return_value=(b"", {})):
            self.assertEqual(src.page(t, validators=cond), ([], "", cond))

    def test_nga_gate(self):
        gate = "<title>你必须登录</title>".encode("gb18030")
        with (
            patch.object(Sources, "get", return_value=(gate, {})),
            self.assertRaises(Fault) as err,
        ):
            listing(Sources({}), {"actor": "99", "scope": "public"}, "")
        self.assertEqual(err.exception.code, "login_required")

    def test_nga_bound_author(self):
        page = b"<a href='/read.php?pid=123'>reply</a>"
        post = b"""<table id='post0'><tr><td><a id='pid123Anchor'></a><a id='postauthor0' href='nuke.php?func=ucp&amp;uid=99'>A</a><span id='postdate0'>2026-12-10 10:00</span><div id='postcontent0'>Hello</div></td></tr></table>"""
        with patch.object(Sources, "get", side_effect=[(page, {}), (post, {})]) as call:
            entries, _, _ = listing(Sources({}), {"actor": "99", "scope": "read"}, "")
        self.assertEqual(entries[0]["text"], "Hello")
        self.assertEqual(call.call_args.args[-1], "public")

    def test_rules(self):
        ev = event("r", "x", "上午减了一半", "", 0, "reply", "p")
        p = event("p", "y", "甲公司和乙公司呢", "", 0, "post")
        self.assertIn("所指标的有多个候选", evaluate(ev, [p], {})["unknown"])
        for text, expected in [
            ("明天才减一半", "条件或计划"),
            ("他说要减，我还没动", "作者自述尚未行动"),
        ]:
            self.assertIn(expected, str(evaluate(ev | {"text": text}, [p], {})))

    def test_cluster(self):
        a = event("a", "official", "v1", "https://official.example/v1", 0, "article")
        b = a | {
            "author": "B",
            "link": "https://b.example/news",
            "text": "转载 https://official.example/v1",
        }
        c = b | {
            "author": "C",
            "link": "https://c.example/story",
            "text": "实测 10ms https://official.example/v1",
        }
        result = cluster([a, b, c], {"official_hosts": ["official.example"]})
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["origins"]), 1)
        self.assertEqual(len(result[0]["findings"]), 1)
