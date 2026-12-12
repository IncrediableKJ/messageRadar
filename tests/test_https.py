"""Real loopback TLS provider/receiver; no external model bill or destination."""

import json
import os
import ssl
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from radar.analysis import infer, evaluate
from radar.engine import Radar
from radar.replay import Clock, ReplaySource
from radar.sources import event
from radar.delivery import webhook


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def answer(self, payload):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append((self.path, data))
        if self.path == "/model":
            claims = [
                dict(
                    field="project",
                    value="Project",
                    quote="Project",
                    subject="author",
                    source="r",
                )
            ]
            self.answer(
                {
                    "usage": {"prompt_tokens": 18, "completion_tokens": 8},
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps({"claims": claims, "unknown": []})
                            }
                        }
                    ],
                }
            )
        else:
            self.answer({"id": "remote-message-1"})

    def do_GET(self):
        self.server.seen.append((self.path, None))
        self.answer({"accepted": True, "id": "remote-message-1"})


class HTTPSIntegration(unittest.TestCase):
    def test_provider_and_channel(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cert, key = root / "cert.pem", root / "key.pem"
            subprocess.run(
                [
                    "openssl",
                    "req",
                    "-x509",
                    "-newkey",
                    "rsa:2048",
                    "-nodes",
                    "-days",
                    "1",
                    "-subj",
                    "/CN=localhost",
                    "-addext",
                    "subjectAltName=DNS:localhost",
                    "-keyout",
                    str(key),
                    "-out",
                    str(cert),
                ],
                check=True,
                capture_output=True,
            )
            srv = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
            srv.seen = []
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert, key)
            srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)
            uri = f"https://localhost:{srv.server_port}"
            cfg = {
                "database": str(root / "db"),
                "allowed_hosts": ["localhost"],
                "channels": {
                    "fixture": {
                        "type": "webhook",
                        "url": uri + "/send",
                        "edit_url": uri + "/edit/{id}",
                        "lookup_url": uri + "/lookup/{key}",
                    }
                },
                "models": {
                    "daily_limit_micros": 100000,
                    "allow_sources": ["replay"],
                    "small": {
                        "name": "fixture",
                        "url": uri + "/model",
                        "key_env": "RADAR_FIXTURE_TOKEN",
                        "input_micros_per_million": 1000000,
                        "output_micros_per_million": 1000000,
                    },
                },
            }
            clk = Clock()
            a = Radar(cfg, ReplaySource(clk), clk)
            t = a.target("replay", "author", "public")
            with patch.dict(
                os.environ,
                {"SSL_CERT_FILE": str(cert), "RADAR_FIXTURE_TOKEN": "fixture"},
            ):
                e = event(
                    "r",
                    "author",
                    "Project news",
                    "https://example.org/r",
                    clk(),
                    "reply",
                )
                res = infer(a.store, cfg, t, e, [], evaluate(e, [], cfg), clk())
                self.assertEqual(res["claims"][0]["value"], "Project")
                self.assertEqual(
                    a.store.rows("SELECT charged FROM usage")[0]["charged"], 26
                )
                a.probe(t, ["r1"])
                a.subscribe(a.target("replay", "author", "public"), "person", "fixture")
                clk.t += 5
                a.sync()
                clk.t += 30
                while a.send():
                    pass
                self.assertEqual(
                    len(
                        a.store.rows(
                            "SELECT * FROM outbox WHERE status='accepted' AND remote='remote-message-1'"
                        )
                    ),
                    5,
                )
                row = {"key": "k", "kind": "first", "status": "unknown"}
                self.assertEqual(
                    webhook(cfg, cfg["channels"]["fixture"], row, {}),
                    "remote-message-1",
                )
                webhook(
                    cfg,
                    cfg["channels"]["fixture"],
                    row | {"kind": "update", "status": "pending"},
                    {},
                    previous="id1",
                )
                self.assertIn(("/lookup/k", None), srv.seen)
                self.assertEqual(srv.seen[-1][0], "/edit/id1")
