import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from radar.web import Console, WebServer


class WebConsoleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        cfg = {
            "database": str(Path(temp.name) / "live.db"),
            "channels": {"inbox": {"type": "inbox"}},
            "allowed_hosts": ["example.org"],
            "timezone": "Asia/Shanghai",
        }
        self.console = Console(cfg)
        self.key = "test-key-" + "x" * 40
        self.server = WebServer(("127.0.0.1", 0), self.console, self.key)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cookie = ""

    def request(self, path, data=None, use_cookie=True, protected=True):
        headers = {}
        if use_cookie and self.cookie:
            headers["Cookie"] = self.cookie
        method = "GET"
        body = None
        if data is not None:
            method = "POST"
            body = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
            if protected:
                headers["X-Radar-Request"] = "1"
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        try:
            conn.request(method, path, body=body, headers=headers)
            response = conn.getresponse()
            cookie = response.getheader("Set-Cookie")
            if cookie:
                self.cookie = cookie.split(";", 1)[0]
            content = response.read()
            return response.status, json.loads(content)
        finally:
            conn.close()

    def login(self):
        status, _ = self.request("/api/login", {"key": self.key})
        self.assertEqual(status, 200)

    def test_auth_and_csrf(self):
        self.assertEqual(self.request("/api/state")[0], 401)
        self.assertEqual(self.request("/api/login", {"key": "wrong"})[0], 401)
        self.login()
        self.assertEqual(self.request("/api/state")[0], 200)
        self.assertEqual(self.request("/api/inbox/read", {}, protected=False)[0], 403)
        self.assertEqual(self.request("/api/logout", {})[0], 200)
        self.assertEqual(self.request("/api/state")[0], 401)

    def test_demo_isolated_and_evidence(self):
        self.login()
        _, live = self.request("/api/state")
        self.assertEqual(live["stats"]["received"], 0)
        _, demo = self.request("/api/state?mode=demo")
        self.assertEqual(demo["stats"]["received"], 6)
        self.assertEqual(demo["stats"]["unread"], 6)
        target = next(r for r in demo["feed"] if r["event"]["text"] == "上午减了一半")
        _, detail = self.request(f"/api/event/{target['id']}?mode=demo")
        self.assertIn("甲公司", detail["evidence"][0]["event"]["text"])
        self.assertEqual(
            self.request(
                "/api/inbox/read", {"id": demo["inbox"][0]["id"], "mode": "demo"}
            )[0],
            200,
        )
        self.assertEqual(self.request("/api/state?mode=demo")[1]["stats"]["unread"], 5)
        self.assertEqual(
            self.request(
                "/api/subscription/action", {"id": 1, "action": "pause", "mode": "demo"}
            )[0],
            403,
        )
        self.assertEqual(self.request("/api/state")[1]["subscriptions"], [])

    def test_subscription_controls(self):
        self.login()
        status, sub = self.request(
            "/api/subscriptions",
            {
                "source": "feed",
                "name": "https://example.org/rss",
                "topic": "all",
                "label": "独立测试",
                "channel": "inbox",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(sub["status"], "active")
        command = {"id": sub["id"], "mode": "live"}
        self.assertEqual(
            self.request("/api/subscription/action", command | {"action": "sync"})[1][
                "queued"
            ],
            True,
        )
        self.assertEqual(
            self.request("/api/subscription/action", command | {"action": "pause"})[1][
                "status"
            ],
            "paused",
        )
        self.assertEqual(
            self.request("/api/subscription/action", command | {"action": "sync"})[0],
            400,
        )
        self.assertEqual(
            self.request("/api/subscription/action", command | {"action": "resume"})[1][
                "status"
            ],
            "active",
        )
        self.assertEqual(
            self.request("/api/state")[1]["subscriptions"][0]["user_label"], "独立测试"
        )
        self.assertEqual(
            self.request(
                "/api/subscriptions",
                {
                    "source": "feed",
                    "name": "https://not-approved.example/rss",
                    "topic": "all",
                },
            )[0],
            400,
        )


if __name__ == "__main__":
    unittest.main()
