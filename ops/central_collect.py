"""RADAR hosted public-source collection, one isolated SQLite workspace per user.

No browser sessions or provider credentials are accepted by this service.
The site supplies only the enrolled tenant IDs and scoped control operations.
"""
import argparse
import fcntl
import json
import logging
import os
import re
import signal
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# This is the existing application, not the separate per-device connector.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from radar.cli import config
from radar.control import schedule_sync, set_status
from radar.runtime import serve as run_radar
from radar.sources import Fault
from radar.web import Console

SITE = "https://radar-workspace.incrediablekj.chatgpt.site"
TENANTS = ROOT / "var/central-tenants"
LIMIT = 8
MAX_SUBSCRIPTIONS = 20
ALLOWED = {"bluesky", "mastodon", "feed"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Remote:
    def __init__(self, key):
        self.key = key
        self.opener = urllib.request.build_opener(NoRedirect())

    def call(self, path, payload=None):
        if path not in ("/central/tenants", "/central/exchange"):
            raise ValueError("unsupported relay path")
        raw = None if payload is None else json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        req = urllib.request.Request(
            SITE + path, data=raw,
            headers={"X-Radar-Central": self.key, "Content-Type": "application/json"},
        )
        try:
            response = self.opener.open(req, timeout=20)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            code = response.code
            try:
                body = json.loads(response.read(5_000_001))
            except (ValueError, UnicodeError):
                body = {}
        return code, body


def tenant_config(uid, root=TENANTS):
    if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", uid):
        raise ValueError("invalid tenant")
    path = root / uid
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    # Intentionally construct a new public-only config. No private credentials,
    # source scope, existing db, symbols, or NGA browser profile are inherited.
    return {
        "database": str(path / "radar.db"),
        "poll_seconds": 180, "jitter": 30, "timezone": "Asia/Shanghai",
        "digest_hour": 21, "backup_days": 7,
        "allowed_hosts": ["public.api.bsky.app","mastodon.social","www.python.org","blog.python.org","peps.python.org"],
        "official_hosts": ["blog.python.org","peps.python.org"],
        "channels": {"inbox": {"type":"inbox"}},
        "nga_session": {"enabled":False},
    }


class Tenant:
    def __init__(self, remote, uid, generation, root=TENANTS):
        self.remote, self.uid, self.generation = remote, uid, generation
        self.cfg = tenant_config(uid, root)
        self.console = Console(self.cfg)
        self.stop = threading.Event()
        self.runtime = None
        self.relay = None

    def execute(self, command):
        method, path, data = command.get("method"), command.get("path"), command.get("data")
        u = urllib.parse.urlsplit(path or "")
        if u.scheme or u.netloc or not (path or "").startswith("/api/"):
            raise ValueError("无效操作")
        c = self.console
        if method == "GET":
            mode = urllib.parse.parse_qs(u.query).get("mode", ["live"])[0]
            if mode not in ("live", "demo"):
                raise ValueError("无效工作区")
            if re.fullmatch(r"/api/event/[0-9]+", u.path):
                return c.detail(mode, int(u.path.rsplit("/", 1)[1]))
            if u.path == "/api/digest":
                return c.select(mode).digest(force=True, preview=True)
        if method != "POST" or u.query or not isinstance(data, dict):
            raise ValueError("无效操作")
        mode = data.get("mode", "live")
        if u.path == "/api/inbox/read" and mode in ("live","demo"):
            return c.read(mode, int(data["id"]) if "id" in data else None)
        if mode != "live":
            raise ValueError("回放空间为只读")
        if u.path == "/api/subscriptions":
            if data.get("source") not in ALLOWED:
                raise ValueError("平台托管仅支持公开来源；NGA 登录授权尚未接入")
            if c.live.store.rows("SELECT count(*) AS n FROM subs")[0]["n"] >= MAX_SUBSCRIPTIONS:
                raise ValueError("每账号最多 20 个平台托管订阅")
            return c.add(data)
        if u.path != "/api/subscription/action":
            raise ValueError("不支持该操作")
        sub = data.get("id")
        if not isinstance(sub, int) or isinstance(sub,bool) or sub < 1:
            raise ValueError("无效订阅")
        rows = c.live.store.rows("SELECT t.source FROM subs s JOIN targets t ON t.id=s.target WHERE s.id=?", (sub,))
        if not rows or rows[0]["source"] not in ALLOWED:
            raise ValueError("订阅不存在或不支持")
        a = data.get("action")
        if a in ("pause", "resume"):
            return set_status(c.live,sub,a)
        if a=="sync":
            return schedule_sync(c.live,sub)
        if a=="check":
            return c.check_source(sub)
        if a=="verify":
            return c.check_source(sub,data.get("samples"))
        raise ValueError("不支持该操作")

    def snapshots(self):
        states = {mode:self.console.state(mode) for mode in ("live", "demo")}
        for state in states.values():
            if len(json.dumps(state,ensure_ascii=False).encode())>1_300_000:
                state["feed"]=state["feed"][:30];state["inbox"]=state["inbox"][:30]
            if len(json.dumps(state,ensure_ascii=False).encode())>1_300_000:
                raise ValueError("snapshot too large")
        return states

    def relay_loop(self):
        last=0
        result=None
        while not self.stop.is_set():
            try:
                payload={"user_id":self.uid,"generation":self.generation,"accept":True}
                if result is not None or time.monotonic()-last>8:
                    payload["snapshots"]=self.snapshots()
                if result is not None:
                    payload["result"]=result
                code,reply=self.remote.call("/central/exchange",payload)
                if code==401:
                    self.stop.set()
                    return
                if code!=200 or not reply.get("ok"):
                    logging.warning("Central relay HTTP %s",code)
                    self.stop.wait(8)
                    continue
                if "snapshots" in payload:
                    last=time.monotonic()
                result=None
                command=reply.get("command")
                if command and not self.stop.is_set():
                    try:
                        body=self.execute(command);status=200
                    except Fault as e:
                        body={"error":"来源暂不可用："+str(e.code)};status=409
                    except (ValueError,KeyError,TypeError) as e:
                        body={"error":str(e)[:200]};status=400
                    except Exception:
                        body={"error":"暂不可确认结果，请刷新状态"};status=503
                    result={"id":command["id"],"status":status,"body":body}
                    continue
                self.stop.wait(2)
            except (OSError,ValueError,RuntimeError):
                logging.warning("Central relay interrupted")
                self.stop.wait(8)

    def start(self):
        self.runtime=threading.Thread(target=run_radar,args=(self.console.live,self.stop),daemon=True)
        self.relay=threading.Thread(target=self.relay_loop,daemon=True)
        self.runtime.start()
        self.relay.start()

    def close(self):
        self.stop.set()
        for t in (self.runtime,self.relay):
            if t:
                t.join(timeout=5)


def supervise(remote, stop):
    active={}
    last_ok=time.monotonic()
    while not stop.is_set():
        try:
            code,data=remote.call("/central/tenants")
            if code!=200 or not isinstance(data.get("tenants"),list):
                raise RuntimeError("central roster unavailable")
            wanted={r["user_id"]:r["generation"] for r in data["tenants"][:LIMIT] if isinstance(r,dict)}
            last_ok=time.monotonic()
            for uid,t in list(active.items()):
                if wanted.get(uid)!=t.generation or t.stop.is_set():
                    t.close();del active[uid]
            for uid,generation in wanted.items():
                if uid not in active:
                    try:
                        t=Tenant(remote,uid,generation)
                        active[uid]=t;t.start()
                    except (RuntimeError,ValueError,OSError):
                        logging.warning("Tenant initialization failed")
            logging.info("Hosted tenant count: %s",len(active))
        except (OSError,RuntimeError,KeyError,ValueError):
            logging.warning("Central roster connection interrupted")
            if time.monotonic()-last_ok>45:
                while active:
                    _,t=active.popitem();t.close()
        stop.wait(5)
    for t in active.values():
        t.close()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--daemon",action="store_true")
    args=parser.parse_args()
    key=sys.stdin.readline().strip()
    if not re.fullmatch(r"[0-9a-f]{64}",key):
        raise SystemExit("Missing central service key")
    os.umask(0o077)
    TENANTS.mkdir(exist_ok=True,mode=0o700)
    lock=(TENANTS/"service.lock").open("w")
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise SystemExit("Central service already running")
    if args.daemon:
        if os.fork():print("Central service started");return
        os.setsid()
        if os.fork():os._exit(0)
        with open(os.devnull,"rb") as source,(TENANTS/"service.log").open("a") as log:
            os.dup2(source.fileno(),0);os.dup2(log.fileno(),1);os.dup2(log.fileno(),2)
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
    stop=threading.Event()
    signal.signal(signal.SIGTERM,lambda *_:stop.set())
    signal.signal(signal.SIGINT,lambda *_:stop.set())
    supervise(Remote(key),stop)

if __name__=="__main__":
    main()
