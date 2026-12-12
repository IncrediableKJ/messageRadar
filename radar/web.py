"""Private, multi-device control plane with a JSON API and bundled browser client."""

import argparse
import copy
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import secrets
import threading
import time
from collections import deque
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from .cli import config, report
from .control import add_subscription, schedule_sync, set_status, subscriptions
from .engine import Radar
from .nga_auth import session_call, session_socket, session_status
from .replay import replay
from .sources import Fault
from .store import pack

STATIC = Path(__file__).with_name("web_static")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/icon.svg": ("icon.svg", "image/svg+xml"),
    "/taste-motion.css": ("taste-motion.css", "text/css; charset=utf-8"),
    "/taste-motion.js": ("taste-motion.js", "text/javascript; charset=utf-8"),
    "/geist.woff2": ("geist.woff2", "font/woff2"),
}
AUTH_COOKIE = "radar_session"


class Console:
    def __init__(self, cfg):
        self.cfg = cfg
        self.live = Radar(copy.deepcopy(cfg))
        demo_path = self.live.store.path.parent / "web-demo" / "golden.db"
        if not demo_path.exists():
            demo_path.parent.mkdir(parents=True, exist_ok=True)
            replay(demo_path)
        demo_cfg = {
            **cfg,
            "database": str(demo_path),
            "channels": {"inbox": {"type": "inbox"}},
            "models": {},
        }
        self.demo = Radar(demo_cfg)
        end = self.demo.store.rows("SELECT max(seen) AS last FROM observations")[0][
            "last"
        ]
        self.demo.now = lambda: (end or 1800000000) + 600
        for app in (self.live, self.demo):
            with app.store.tx() as db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS web_reads (notice INTEGER PRIMARY KEY REFERENCES outbox(id), read_at REAL NOT NULL)"
                )

    def select(self, mode):
        if mode == "demo":
            return self.demo
        if mode == "live":
            return self.live
        raise ValueError("unknown workspace")

    def state(self, mode):
        app = self.select(mode)
        st = app.store
        subs = subscriptions(app)
        targets = st.rows(
            "SELECT id,source,name,verified,last_ok,error,failures,due FROM targets ORDER BY id"
        )
        feed = st.rows("""
            SELECT o.id,o.object,o.seen,o.body,t.source,t.name,l.display_name AS label,a.result
            FROM observations o JOIN targets t ON t.id=o.target
            LEFT JOIN labels l ON l.uid=cast(t.id as text)
            LEFT JOIN analyses a ON a.obs=o.id AND a.rev=o.revision
            WHERE o.ok ORDER BY o.seen DESC,o.id DESC LIMIT 200
        """)
        for row in feed:
            row["event"] = json.loads(row.pop("body"))
            row["analysis"] = json.loads(row.pop("result") or "null")
        inbox = st.rows("""
            SELECT o.id,o.kind,o.channel,o.accepted,o.snapshot,o.obs,r.read_at
            FROM outbox o LEFT JOIN web_reads r ON o.id=r.notice
            WHERE o.status='accepted' ORDER BY o.accepted DESC,o.id DESC LIMIT 200
        """)
        for row in inbox:
            row["snapshot"] = json.loads(row["snapshot"] or "null")
        stats = st.rows("""
            SELECT (SELECT count(*) FROM observations WHERE ok) AS events,
            (SELECT count(*) FROM outbox WHERE status='accepted') AS received,
            (SELECT count(*) FROM outbox o LEFT JOIN web_reads r ON o.id=r.notice
             WHERE o.status='accepted' AND r.notice IS NULL) AS unread,
            (SELECT count(*) FROM jobs) AS jobs
        """)[0]
        hb = st.rows("SELECT v FROM meta WHERE k='heartbeat'")
        heartbeat = float(hb[0]["v"]) if hb else None
        zone = ZoneInfo(app.cfg.get("timezone", "Asia/Shanghai"))
        day = dt.datetime.fromtimestamp(app.now(), zone).date()
        trend = []
        for offset in range(6, -1, -1):
            date = day - dt.timedelta(days=offset)
            start = dt.datetime.combine(date, dt.time.min, zone).timestamp()
            finish = dt.datetime.combine(
                date + dt.timedelta(days=1), dt.time.min, zone
            ).timestamp()
            count = st.rows(
                "SELECT count(*) AS n FROM outbox WHERE status='accepted' AND accepted>=? AND accepted<?",
                (start, finish),
            )[0]["n"]
            trend.append({"date": date.isoformat(), "count": count})
        usage = st.rows("""
            SELECT day,model,state,count(*) AS calls,sum(reserved) AS reserved,
             sum(charged) AS charged,sum(input) AS input,sum(output) AS output
            FROM usage GROUP BY day,model,state ORDER BY day DESC LIMIT 100
        """)
        model_cfg = app.cfg.get("models", {})
        return {
            "mode": mode,
            "now": app.now(),
            "stats": stats,
            "subscriptions": subs,
            "feed": feed,
            "inbox": inbox,
            "targets": targets,
            "trend": trend,
            "heartbeat": heartbeat,
            "healthy": heartbeat is not None and 0 <= app.now() - heartbeat < 60,
            "queue": st.rows(
                "SELECT status,count(*) AS n,min(created) AS oldest FROM outbox GROUP BY status"
            ),
            "gaps": st.rows("SELECT * FROM gaps ORDER BY id DESC LIMIT 100"),
            "failures": st.rows(
                "SELECT id,kind,channel,status,error,attempt FROM outbox WHERE status IN ('dead','unknown') ORDER BY id DESC LIMIT 100"
            ),
            "usage": usage,
            "report": report(app, 7),
            "nga_session": session_status(app.cfg)
            if mode == "live"
            else {"state": "disabled", "interactive": False},
            "settings": {
                "poll_seconds": app.cfg.get("poll_seconds", 120),
                "timezone": app.cfg.get("timezone", "Asia/Shanghai"),
                "digest_hour": app.cfg.get("digest_hour", 21),
                "backup_days": app.cfg.get("backup_days", 7),
                "channels": [
                    {"name": n, "type": c.get("type")}
                    for n, c in app.cfg["channels"].items()
                ],
                "allowed_hosts": app.cfg.get("allowed_hosts", []),
                "models": [
                    {
                        "tier": tier,
                        "name": model_cfg[tier].get("name"),
                        "credential_ready": bool(
                            os.getenv(model_cfg[tier].get("key_env", ""))
                        ),
                    }
                    for tier in ("small", "large")
                    if tier in model_cfg
                ],
                "budget": model_cfg.get("daily_limit_micros", 0),
            },
        }

    def detail(self, mode, obs):
        app = self.select(mode)
        rows = app.store.rows(
            """
            SELECT o.id,o.body,o.seen,o.revision,t.source,a.result FROM observations o
            JOIN targets t ON o.target=t.id LEFT JOIN analyses a ON a.obs=o.id AND a.rev=o.revision
            WHERE o.id=? AND o.ok
        """,
            (obs,),
        )
        if not rows:
            raise ValueError("event unavailable")
        row = rows[0]
        row["event"] = json.loads(row.pop("body"))
        row["analysis"] = json.loads(row.pop("result") or "null")
        row["evidence"] = [
            {
                "id": item["id"],
                "revision": item["revision"],
                "event": json.loads(item["body"]),
            }
            for item in app.store.rows(
                "SELECT o.id,o.revision,o.body FROM deps d JOIN observations o ON o.id=d.parent WHERE d.obs=? AND o.ok AND d.rev=o.revision",
                (obs,),
            )
        ]
        return row

    def read(self, mode, notice=None):
        app = self.select(mode)
        with app.store.tx() as db:
            if notice is None:
                db.execute(
                    "INSERT OR REPLACE INTO web_reads SELECT id,? FROM outbox WHERE status='accepted'",
                    (time.time(),),
                )
            else:
                db.execute(
                    "INSERT OR REPLACE INTO web_reads SELECT id,? FROM outbox WHERE status='accepted' AND id=?",
                    (time.time(), notice),
                )
        return {"ok": True}

    def add(self, data):
        source = data.get("source")
        name = data.get("name", "").strip()
        label = data.get("label", "").strip()
        topic = data.get("topic", "person").strip()
        channel = data.get("channel", "inbox")
        if (
            source not in {"nga", "bluesky", "mastodon", "feed"}
            or not name
            or len(name) > 600
            or len(label) > 100
            or not topic
            or len(topic) > 100
        ):
            raise ValueError("请检查来源、账号或主题")
        if source == "nga" and (not name.isdigit() or len(name) > 20):
            raise ValueError("NGA 请输入数字 UID")
        if source in {"mastodon", "feed"}:
            url = urlsplit(name)
            if (
                url.scheme != "https"
                or url.hostname not in self.live.cfg["allowed_hosts"]
                or url.username
                or url.password
                or url.port not in (None, 443)
            ):
                raise ValueError("请使用已批准来源的 HTTPS 地址")
        if channel not in self.live.cfg["channels"]:
            raise ValueError("unknown channel")
        return add_subscription(
            self.live, source, name, topic, channel, bool(data.get("instant")), label
        )

    def check_source(self, sub_id, samples=None):
        app = self.live
        rows = app.store.rows(
            "SELECT t.* FROM targets t JOIN subs s ON s.target=t.id WHERE s.id=?",
            (sub_id,),
        )
        if not rows:
            raise ValueError("unknown subscription")
        target = rows[0]
        try:
            if samples:
                if (
                    len(samples) != 2
                    or {s.get("case") for s in samples} != {"third_party", "nested"}
                    or not all(
                        isinstance(s.get("ref"), str) and 0 < len(s["ref"]) <= 1000
                        for s in samples
                    )
                ):
                    raise ValueError("需要两个独立核验样本")
                result = app.probe(target, samples)
            else:
                page, cursor, _ = app.source.page(target)
                result = {
                    "items": len(page),
                    "has_next": bool(cursor),
                    "verified": bool(target["verified"]),
                }
            with app.store.tx() as db:
                db.execute("UPDATE targets SET error=NULL WHERE id=?", (target["id"],))
            return result
        except Fault as exc:
            with app.store.tx() as db:
                db.execute(
                    "UPDATE targets SET error=? WHERE id=?",
                    (str(exc.code), target["id"]),
                )
            raise

    def nga_authorization(self, sub_id, action):
        app = self.live
        rows = app.store.rows(
            "SELECT t.* FROM targets t JOIN subs s ON s.target=t.id WHERE s.id=? AND t.source='nga'",
            (sub_id,),
        )
        if not rows:
            raise ValueError("NGA 订阅不存在")
        target = rows[0]
        if action == "status":
            return session_status(app.cfg)
        if action == "authorize":
            state = session_status(app.cfg)
            if state["state"] in ("offline", "disabled"):
                return {**state, "desktop_required": True}
            if state["state"] in ("login_pending", "busy"):
                return state
            try:
                return self.nga_authorization(sub_id, "check")
            except Fault as exc:
                if exc.code not in (401, "login_required"):
                    raise
                if state.get("interactive"):
                    return self.nga_authorization(sub_id, "begin")
                return {
                    "state": "login_required",
                    "interactive": False,
                    "desktop_required": True,
                }
        if action not in {"begin", "check", "disconnect"}:
            raise ValueError("unknown authorization operation")
        if action == "disconnect":
            # Persist revocation before requesting the browser to discard its session.
            # This also prevents a stopped browser from silently resuming credentials.
            marker = session_socket(app.cfg).parent / "revoked"
            marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            marker.touch(mode=0o600)
            try:
                result = session_call(app.cfg, "disconnect")
            except Fault:
                result = {"state": "login_required", "local_revocation": True}
        else:
            try:
                result = session_call(
                    app.cfg, action, uid=target["actor"] if action == "check" else None
                )
            except Fault as exc:
                with app.store.tx() as db:
                    db.execute(
                        "UPDATE targets SET error=? WHERE id=?",
                        (str(exc.code), target["id"]),
                    )
                    if exc.code in (401, "login_required"):
                        db.execute(
                            "UPDATE subs SET status='auth_required' WHERE target=? AND status='active'",
                            (target["id"],),
                        )
                raise
        with app.store.tx() as db:
            if action in {"begin", "disconnect"}:
                db.execute(
                    "UPDATE subs SET status='auth_required' WHERE status='active' AND target IN (SELECT id FROM targets WHERE source='nga')"
                )
                db.execute(
                    "UPDATE targets SET error='login_required' WHERE source='nga'"
                )
            if action == "check":
                db.execute(
                    "UPDATE targets SET error=NULL,due=min(due,?) WHERE id=?",
                    (app.now(), target["id"]),
                )
                if target["verified"]:
                    db.execute(
                        "UPDATE subs SET status='active' WHERE target=? AND status='auth_required'",
                        (target["id"],),
                    )
                result["coverage_verified"] = bool(target["verified"])
            db.execute(
                "INSERT INTO audit VALUES(?,?,?)",
                (app.now(), "nga_authorization_" + action, str(target["id"])),
            )
        return result


class WebServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, console, key):
        self.console = console
        self.key = key.encode()
        self.failures = deque()
        self.auth_lock = threading.Lock()
        super().__init__(address, Handler)

    def issue(self):
        body = f"{int(time.time() + 7 * 86400)}.{secrets.token_hex(16)}"
        sig = hmac.new(self.key, body.encode(), hashlib.sha256).hexdigest()
        return body + "." + sig

    def valid(self, token):
        try:
            expiry, nonce, sig = token.split(".")
            body = expiry + "." + nonce
            return int(expiry) > time.time() and hmac.compare_digest(
                sig, hmac.new(self.key, body.encode(), hashlib.sha256).hexdigest()
            )
        except (ValueError, TypeError):
            return False

    def login(self, supplied):
        with self.auth_lock:
            now = time.monotonic()
            while self.failures and self.failures[0] < now - 60:
                self.failures.popleft()
            if len(self.failures) >= 12:
                return 429
            if not hmac.compare_digest(supplied.encode(), self.key):
                self.failures.append(now)
                return 401
            self.failures.clear()
            return 200


class Handler(BaseHTTPRequestHandler):
    server_version = "RadarConsole/1.0"

    def log_message(self, format, *args):
        # Avoid logging URL parameters, message bodies, and authentication data.
        logging.info(
            "web request %s %s", self.command, urlsplit(self.path).path.split("/")[1:3]
        )

    def authorized(self):
        try:
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            return AUTH_COOKIE in cookies and self.server.valid(
                cookies[AUTH_COOKIE].value
            )
        except Exception:
            return False

    def cookie(self, value, max_age):
        secure = (
            "; Secure"
            if self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip()
            == "https"
            else ""
        )
        return f"{AUTH_COOKIE}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}{secure}"

    def respond(
        self, status, value, mime="application/json; charset=utf-8", headers=None
    ):
        body = value if isinstance(value, bytes) else pack(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'self'",
        )
        for key, val in (headers or {}).items():
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        if path in ASSETS:
            filename, mime = ASSETS[path]
            self.respond(200, (STATIC / filename).read_bytes(), mime)
            return
        if path == "/healthz":
            self.respond(200, {"ok": True})
            return
        if path == "/api/session":
            self.respond(200, {"authenticated": self.authorized()})
            return
        if not self.authorized():
            self.respond(401, {"error": "请先解锁控制台"})
            return
        mode = parse_qs(parsed.query).get("mode", ["live"])[0]
        try:
            if path == "/api/state":
                self.respond(200, self.server.console.state(mode))
            elif path.startswith("/api/event/"):
                self.respond(
                    200, self.server.console.detail(mode, int(path.rsplit("/", 1)[-1]))
                )
            elif path == "/api/digest":
                self.respond(
                    200,
                    self.server.console.select(mode).digest(force=True, preview=True),
                )
            else:
                self.respond(404, {"error": "页面不存在"})
        except (ValueError, KeyError, TypeError):
            self.respond(400, {"error": "无效的请求或记录已不可用"})
        except Exception:
            logging.exception("console read failed")
            self.respond(500, {"error": "读取失败，请稍后重试"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if (
            self.headers.get("X-Radar-Request") != "1"
            or self.headers.get_content_type() != "application/json"
        ):
            self.respond(403, {"error": "无效的请求来源"})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 32768:
                raise ValueError("invalid size")
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError("invalid data")
        except (ValueError, TypeError):
            self.respond(400, {"error": "请求格式不正确"})
            return
        if path == "/api/login":
            key = data.get("key")
            code = self.server.login(key if isinstance(key, str) else "")
            if code == 200:
                self.respond(
                    200,
                    {"ok": True},
                    headers={"Set-Cookie": self.cookie(self.server.issue(), 7 * 86400)},
                )
            else:
                self.respond(
                    code,
                    {
                        "error": "访问密钥不正确"
                        if code == 401
                        else "尝试过于频繁，请一分钟后重试"
                    },
                )
            return
        if not self.authorized():
            self.respond(401, {"error": "请先解锁控制台"})
            return
        if path == "/api/logout":
            self.respond(200, {"ok": True}, headers={"Set-Cookie": self.cookie("", 0)})
            return
        console = self.server.console
        try:
            if path == "/api/inbox/read":
                self.respond(
                    200,
                    console.read(
                        data.get("mode", "live"),
                        int(data["id"]) if "id" in data else None,
                    ),
                )
            elif data.get("mode", "live") != "live":
                self.respond(403, {"error": "回放空间为只读，无法修改订阅"})
            elif path == "/api/subscriptions":
                self.respond(200, console.add(data))
            elif path == "/api/nga/session":
                self.respond(
                    200, console.nga_authorization(int(data["id"]), data.get("action"))
                )
            elif path == "/api/subscription/action":
                sub_id = int(data["id"])
                action = data.get("action")
                if action in {"pause", "resume"}:
                    result = set_status(console.live, sub_id, action)
                elif action == "sync":
                    result = schedule_sync(console.live, sub_id)
                elif action == "check":
                    result = console.check_source(sub_id)
                elif action == "verify":
                    result = console.check_source(sub_id, data.get("samples"))
                else:
                    raise ValueError("unknown action")
                self.respond(200, result)
            else:
                self.respond(404, {"error": "接口不存在"})
        except Fault as exc:
            error = {
                "login_required": "来源需要登录授权",
                401: "来源需要登录授权",
                403: "来源禁止访问",
                429: "来源触发限流，请稍后重试",
                "transport": "来源网络暂不可用",
                "nga_authorization_offline": "NGA 专属授权浏览器未启动或暂时不可用",
                "nga_authorization_busy": "授权浏览器正在处理请求，请稍后检查",
                "nga_interactive_required": "当前为后台会话，请使用专属图形浏览器重新授权",
                "nga_authorization_disabled": "NGA 专属授权尚未启用",
                "nga_authorization_scope": "该作者未登记为 NGA 订阅目标",
                "unrecognized_or_empty_listing": "作者页面未找到可识别的回复链接，需核验页面格式",
            }.get(exc.code, f"来源返回状态 {exc.code}")
            self.respond(409, {"error": error})
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            self.respond(400, {"error": str(exc)[:200] or "请求参数不正确"})
        except Exception:
            logging.exception("console operation failed")
            self.respond(500, {"error": "操作未完成，请稍后刷新状态"})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="Radar Web Console")
    parser.add_argument("--config", default=os.getenv("RADAR_CONFIG", "config.toml"))
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument(
        "--key-file", default=os.getenv("RADAR_WEB_KEY_FILE", "var/web-access.key")
    )
    args = parser.parse_args()
    key = Path(args.key_file).read_text(encoding="utf-8").strip()
    if len(key) < 32:
        raise SystemExit("Web access key must contain at least 32 characters")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    server = WebServer((args.host, args.port), Console(config(args.config, None)), key)
    logging.info("Radar Web listening on %s:%d", args.host, args.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
