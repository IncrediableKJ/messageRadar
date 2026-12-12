"""Connect the private Sites workbench to Radar using outbound HTTPS.

Secrets (Site service access and separate bridge secret) are accepted via stdin
only and retained in process memory. No browser session or NGA credentials cross
this interface. No arbitrary URLs or shell operations may be relayed.
"""
import argparse
import fcntl
import http.cookiejar
import json
import logging
import os
import re
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:3000"
SITE = "https://personal-message-radar.incrediablekj.chatgpt.site"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def rpc_allowed(method, path, data):
    u = urllib.parse.urlsplit(path)
    if u.scheme or u.netloc or not path.startswith("/api/"):
        return False
    if method == "GET":
        mode = urllib.parse.parse_qs(u.query).get("mode", ["live"])[0]
        return mode in ("live", "demo") and (
            re.fullmatch(r"/api/event/[0-9]+", u.path) is not None
            or u.path == "/api/digest"
        )
    if method != "POST" or not isinstance(data, dict) or u.query:
        return False
    mode = data.get("mode", "live")
    ident = data.get("id")
    valid_id = isinstance(ident, int) and not isinstance(ident, bool) and ident > 0
    if u.path == "/api/inbox/read":
        return mode in ("live", "demo") and ("id" not in data or valid_id)
    if mode != "live":
        return False
    if u.path == "/api/nga/session":
        return valid_id and data.get("action") in {"authorize", "check", "disconnect"}
    if u.path == "/api/subscription/action":
        return valid_id and data.get("action") in {"pause", "resume", "sync", "verify", "check"}
    if u.path == "/api/subscriptions":
        return data.get("source") in {"nga", "feed", "mastodon", "bluesky"} and isinstance(data.get("name"), str) and len(data["name"]) <= 600
    return False


class Bridge:
    def __init__(self, site_token, bridge_key):
        self.site_token = site_token
        self.bridge_key = bridge_key
        self.local = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            NoRedirect(),
        )
        self.remote = urllib.request.build_opener(NoRedirect())
        self.last_sync = 0
        self.pending_result = None
        self.was_online = False

    @staticmethod
    def call(opener, url, method="GET", data=None, headers=None, timeout=35):
        headers = dict(headers or {})
        raw = None
        if data is not None:
            headers["Content-Type"] = "application/json"
            raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        request = urllib.request.Request(url, data=raw, headers=headers, method=method)
        try:
            response = opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            status = response.code
            try:
                body = json.loads(response.read(5_000_001))
            except (ValueError, UnicodeError):
                body = {"error": "服务返回了非 JSON 数据"}
        return status, body

    def local_call(self, method, path, data=None):
        headers = {"X-Radar-Request": "1"}
        status, result = self.call(self.local, BASE + path, method, data, headers)
        if status == 401:
            # The existing console key stays on the Cloud machine; it is never
            # transmitted to Sites or included in a snapshot.
            key = (ROOT / "var/web-access.key").read_text().strip()
            auth_status, _ = self.call(self.local, BASE + "/api/login", "POST", {"key": key}, headers)
            if auth_status != 200:
                raise RuntimeError("local console login failed")
            status, result = self.call(self.local, BASE + path, method, data, headers)
        return status, result

    def snapshots(self):
        states = {}
        for mode in ("live", "demo"):
            status, result = self.local_call("GET", "/api/state?mode=" + mode)
            if status != 200:
                raise RuntimeError("local state unavailable")
            encoded = json.dumps(result, ensure_ascii=False, separators=(",", ":")).encode()
            if len(encoded) > 1_500_000:
                # Keep a bounded recent view without changing the underlying DB.
                result["feed"] = result.get("feed", [])[:40]
                result["inbox"] = result.get("inbox", [])[:40]
                if len(json.dumps(result, ensure_ascii=False).encode()) > 1_500_000:
                    raise RuntimeError("local snapshot too large")
            states[mode] = result
        return states

    def loop(self):
        while True:
            try:
                payload = {"accept": True}
                sync_due = time.monotonic() - self.last_sync > 8 or self.pending_result is not None
                if sync_due:
                    try:
                        payload["snapshots"] = self.snapshots()
                        self.was_online = True
                    except (OSError, RuntimeError, ValueError):
                        payload["accept"] = False
                        self.was_online = False
                elif not self.was_online:
                    payload["accept"] = False
                if self.pending_result is not None:
                    payload["result"] = self.pending_result
                status, reply = self.call(
                    self.remote, SITE + "/bridge/exchange", "POST", payload,
                    {"OAI-Sites-Authorization": "Bearer " + self.site_token,
                     "X-Radar-Bridge": self.bridge_key}, timeout=15,
                )
                if status != 200 or not reply.get("ok"):
                    logging.warning("Sites relay HTTP %s", status)
                    time.sleep(8)
                    continue
                if "snapshots" in payload:
                    self.last_sync = time.monotonic()
                self.pending_result = None
                command = reply.get("command")
                if command:
                    ident = command.get("id")
                    method, path, data = command.get("method"), command.get("path"), command.get("data")
                    if not isinstance(ident, str) or not isinstance(path, str) or not rpc_allowed(method, path, data):
                        status, result = 400, {"error": "操作不在雷达允许范围内"}
                    else:
                        try:
                            status, result = self.local_call(method, path, data)
                        except (OSError, RuntimeError, ValueError):
                            status, result = 503, {"error": "操作结果暂不可确认，请刷新状态"}
                    self.pending_result = {"id": ident, "status": status, "body": result}
                    continue
                time.sleep(2)
            except (OSError, RuntimeError, ValueError):
                logging.warning("Sites relay connection interrupted; retrying")
                time.sleep(8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--daemon", action="store_true")
    args = parser.parse_args()
    conf = json.loads(sys.stdin.readline())
    if not all(isinstance(conf.get(k), str) and conf[k] for k in ("site_token", "bridge_key")):
        raise SystemExit("Missing bridge credentials")
    os.umask(0o077)
    lock = (ROOT / "var/site-bridge.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Site bridge is already running")
    if args.daemon:
        if os.fork():
            print("Sites bridge started")
            return
        os.setsid()
        if os.fork():
            os._exit(0)
        with open(os.devnull, "rb") as source, (ROOT / "var/site-bridge.log").open("a") as log:
            os.dup2(source.fileno(), 0)
            os.dup2(log.fileno(), 1)
            os.dup2(log.fileno(), 2)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Sites relay starting")
    Bridge(conf["site_token"], conf["bridge_key"]).loop()


if __name__ == "__main__":
    main()
