import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from radar.engine import Radar
from radar.nga import BASE, listing_refs
from radar.nga_auth import session_status
from radar.nga_session import BrowserSession, authorize_page, prepare_profile
from radar.sources import Fault, Sources
from radar.web import Console


def post(pid, uid="99"):
    return (
        f'<table id="post0"><tr><td><a id="pid{pid}Anchor"></a>'
        f'<a id="postauthor0" href="nuke.php?func=ucp&amp;uid={uid}">Author</a>'
        '<span id="postdate0">2026-12-11 12:00:00</span>'
        f'<div id="postcontent0">公开回复 {pid}</div></td></tr></table>'
    ).encode("gb18030")


def refs(pids):
    return {
        "refs": [
            {"pid": str(pid), "link": BASE + "/read.php?pid=" + str(pid)}
            for pid in pids
        ],
        "next_page": "",
    }


class NGAAuthTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cfg = {
            "database": str(self.root / "live.db"),
            "channels": {"inbox": {"type": "inbox"}},
            "allowed_hosts": ["bbs.nga.cn"],
            "nga_session": {"enabled": True},
        }

    def test_refs_only_explicit_public_links(self):
        links = [
            BASE + "/read.php?pid=123&tid=456",
            BASE + "/read.php?tid=456#pid124",
            BASE + "/read.php?pid=123",
            "https://other.example/read.php?pid=999",
            BASE + "/read.php?tid=111",
            BASE + "/thread.php?authorid=99&searchpost=1&page=2",
        ]
        actual, nxt = listing_refs(links, "99", 1)
        self.assertEqual([r["pid"] for r in actual], ["123", "124"])
        self.assertEqual(nxt, "2")
        with self.assertRaises(ValueError):
            authorize_page("99&uid=other", 1)

    def test_session_revoke_persists_and_is_scoped(self):
        ctx = Mock()
        ctx.pages = []
        marker = self.root / "revoked"
        session = BrowserSession(ctx, True, marker, lambda uid: uid == "99")
        self.assertEqual(session_status(self.cfg)["state"], "offline")
        self.assertEqual(session.disconnect()["state"], "login_required")
        self.assertTrue(marker.is_file())
        with self.assertRaises(Fault) as exc:
            session.read_listing("99", 1)
        self.assertEqual(exc.exception.code, "login_required")
        with self.assertRaises(Fault) as exc:
            session.read_listing("100", 1)
        self.assertEqual(exc.exception.code, "nga_authorization_scope")
        restarted = BrowserSession(ctx, False, marker, lambda uid: uid == "99")
        self.assertEqual(restarted.status()["state"], "login_required")
        ctx.clear_cookies.assert_called_once()

    def test_repeat_begin_only_focuses_existing_login(self):
        ctx = Mock()
        page = ctx.new_page.return_value
        page.is_closed.return_value = False
        page.url = BASE + "/nuke.php"
        page.get_by_text.return_value.count.return_value = 0
        session = BrowserSession(
            ctx, True, self.root / "revoked", lambda uid: uid == "99"
        )
        first = session.begin()
        second = session.begin()
        self.assertEqual(first["state"], "login_pending")
        self.assertEqual(first["login_started_at"], second["login_started_at"])
        ctx.new_page.assert_called_once()
        page.goto.assert_called_once()
        self.assertEqual(page.bring_to_front.call_count, 2)
        with self.assertRaises(Fault):
            session.require_login()
        self.assertEqual(session.status()["state"], "login_pending")
        page.is_closed.return_value = True
        self.assertEqual(session.status()["state"], "login_required")

    def test_profile_no_saved_password_initial_settings(self):
        directory = self.root / "profile"
        prepare_profile(directory)
        self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
        self.assertIn(
            '"password_manager_enabled": false',
            (directory / "Default" / "Preferences").read_text(),
        )

    def test_one_click_uses_existing_session_or_opens_official_login(self):
        console = Console(self.cfg)
        app = console.live
        with app.store.tx() as db:
            tid = db.execute(
                "INSERT INTO targets(source,name,scope,actor) VALUES('nga','99','public','99')"
            ).lastrowid
        target = app.store.rows("SELECT * FROM targets WHERE id=?", (tid,))[0]
        sub = app.subscribe(target, "person", "inbox")
        with patch(
            "radar.web.session_status",
            return_value={"state": "offline", "interactive": False},
        ):
            self.assertTrue(
                console.nga_authorization(sub["id"], "authorize")["desktop_required"]
            )
        with (
            patch(
                "radar.web.session_status",
                return_value={"state": "unconfirmed", "interactive": False},
            ),
            patch("radar.web.session_call", side_effect=Fault("login_required")),
        ):
            self.assertTrue(
                console.nga_authorization(sub["id"], "authorize")["desktop_required"]
            )
        with (
            patch(
                "radar.web.session_status",
                return_value={"state": "unconfirmed", "interactive": True},
            ),
            patch(
                "radar.web.session_call",
                side_effect=[
                    Fault("login_required"),
                    {"state": "login_pending", "interactive": True},
                ],
            ) as call,
        ):
            self.assertEqual(
                console.nga_authorization(sub["id"], "authorize")["state"],
                "login_pending",
            )
            self.assertEqual(
                [item.args[1] for item in call.call_args_list], ["check", "begin"]
            )
        with (
            patch(
                "radar.web.session_status",
                return_value={"state": "unconfirmed", "interactive": False},
            ),
            patch(
                "radar.web.session_call",
                return_value={"state": "ready", "visible_reply_links": 2},
            ),
        ):
            self.assertEqual(
                console.nga_authorization(sub["id"], "authorize")["state"], "ready"
            )
        self.assertEqual(
            app.store.rows("SELECT status FROM subs")[0]["status"], "pending"
        )

    def test_authorization_to_collection_and_delivery(self):
        cfg = self.cfg | {"poll_seconds": 120, "jitter": 0}
        public_reads = []

        def public_get(uri, scope, headers=None):
            self.assertEqual(scope, "public")
            public_reads.append(uri)
            if "nuke.php" in uri:
                return b'__UCPUSER = {"uid":99}', {}
            from urllib.parse import parse_qs, urlsplit

            pid = parse_qs(urlsplit(uri).query)["pid"][0]
            if pid == "125":
                return "<title>你必须登录</title>".encode("gb18030"), {}
            if pid == "126":
                return post(pid, "100"), {}
            return post(pid), {}

        with (
            patch.object(Sources, "get", side_effect=public_get),
            patch(
                "radar.nga_auth.session_call", return_value=refs([123, 124, 125, 126])
            ) as broker,
        ):
            app = Radar(cfg, clock=lambda: 1796940000)
            target = app.target("nga", "99", "public")
            sub = app.subscribe(target, "person", "inbox")
            self.assertEqual(sub["status"], "pending")
            proof = app.probe(
                target,
                [
                    {"case": "third_party", "ref": BASE + "/read.php?tid=555&pid=123"},
                    {"case": "nested", "ref": BASE + "/read.php?tid=556#pid124"},
                ],
            )
            self.assertTrue(proof["verified"])
            with app.store.tx() as db:
                # Fixture replies are intentionally inside the active subscription window.
                db.execute("UPDATE subs SET since=0 WHERE id=?", (sub["id"],))
            self.assertTrue(app.sync(target["id"]))
            self.assertTrue(app.sync(target["id"]))
            while app.analyze():
                pass
            while app.send():
                pass
            rows = app.store.rows(
                "SELECT object,status FROM outbox WHERE kind='first' ORDER BY object"
            )
            self.assertEqual(
                rows,
                [
                    {"object": "nga:pid:123", "status": "accepted"},
                    {"object": "nga:pid:124", "status": "accepted"},
                ],
            )
            self.assertEqual(len(app.store.rows("SELECT * FROM observations")), 2)
            self.assertTrue(all("thread.php" not in uri for uri in public_reads))
            self.assertTrue(
                all(call.args[1] == "list" for call in broker.call_args_list)
            )
        with patch("radar.nga_auth.session_call", side_effect=Fault("login_required")):
            app.sync(target["id"])
        self.assertEqual(
            app.store.rows("SELECT status FROM subs")[0]["status"], "auth_required"
        )

        console = Console(cfg)
        with patch(
            "radar.web.session_call",
            return_value={"state": "ready", "visible_reply_links": 2},
        ):
            result = console.nga_authorization(sub["id"], "check")
        self.assertTrue(result["coverage_verified"])
        self.assertEqual(
            app.store.rows("SELECT status FROM subs")[0]["status"], "active"
        )
        with patch("radar.web.session_call", return_value={"state": "login_required"}):
            console.nga_authorization(sub["id"], "disconnect")
        self.assertEqual(
            app.store.rows("SELECT status FROM subs")[0]["status"], "auth_required"
        )


if __name__ == "__main__":
    unittest.main()
