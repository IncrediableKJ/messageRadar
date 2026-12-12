"""RADAR personal collector: a single account, a single isolated local workspace."""
import argparse
import getpass
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from radar.cli import config
from radar.control import schedule_sync, set_status
from radar.nga_auth import session_call, session_status
from radar.runtime import serve as run_radar
from radar.sources import Fault
from radar.web import Console

SITE = "https://radar-workspace.incrediablekj.chatgpt.site"
ROOT = Path(__file__).resolve().parent
HOME = Path.home() / ".radar-workspace"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def remote(token, path, payload=None):
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    raw = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(SITE + path, data=raw, headers=headers)
    try:
        r = urllib.request.build_opener(NoRedirect()).open(req, timeout=30)
    except urllib.error.HTTPError as exc:
        r = exc
    with r:
        try:
            return r.code, json.loads(r.read(5_000_001))
        except (ValueError, UnicodeError):
            return r.code, {}


def pair():
    token = getpass.getpass("请粘贴平台授权页显示的采集端配对码：").strip()
    if not re.fullmatch("[a-f0-9]{64}", token):
        raise SystemExit("配对码格式不正确")
    status, account = remote(token, "/bridge/identity")
    if status != 200 or not re.fullmatch(r"[0-9a-f-]{36}", str(account.get("id", ""))):
        raise SystemExit("配对失败。请在网页生成新的配对码。")
    return token, account


class Collector:
    def __init__(self, token, account):
        self.token, self.account = token, account
        self.path = HOME / account["id"]
        self.path.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path.chmod(0o700)
        self.config_path = self.path / "config.toml"
        if not self.config_path.exists():
            shutil.copy2(ROOT / "config.toml", self.config_path)
        self.cfg = config(self.config_path, None)
        self.console = Console(self.cfg)
        self.stop = threading.Event()
        self.broker = None

    def start_browser(self, headless):
        if self.broker and self.broker.poll() is None:
            return
        # Explicitly use only this account's own configured profile directory.
        script = ("from radar.nga_session import serve; from radar.cli import config;"
                  "import sys,shutil; serve(config(sys.argv[1],None),headless=sys.argv[2]=='1',chromium=shutil.which('chromium'))")
        self.broker = subprocess.Popen([sys.executable, "-c", script, str(self.config_path), "1" if headless else "0"], cwd=ROOT)
        for _ in range(20):
            if session_status(self.cfg)["state"] not in ("offline", "busy"):
                return
            if self.broker.poll() is not None:
                break
            time.sleep(0.7)
        raise RuntimeError("无法启动授权浏览器，请检查采集端")

    def authorize(self, sub_id):
        state = session_status(self.cfg)
        if state["state"] not in ("offline", "disabled"):
            try:
                r = self.console.nga_authorization(sub_id, "authorize")
                if not r.get("desktop_required"):
                    return r
            except Fault:
                raise
        if self.broker and self.broker.poll() is None:
            session_call(self.cfg, "stop")
            self.broker.wait(timeout=15)
        self.start_browser(False)
        return self.console.nga_authorization(sub_id, "authorize")

    def execute(self, command):
        method, path, d = command.get("method"), command.get("path"), command.get("data")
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
        if method != "POST" or not isinstance(d, dict) or u.query:
            raise ValueError("无效操作")
        mode = d.get("mode", "live")
        if u.path == "/api/inbox/read" and mode in ("live", "demo"):
            return c.read(mode, int(d["id"]) if "id" in d else None)
        if mode != "live":
            raise ValueError("回放为只读")
        if u.path == "/api/subscriptions":
            return c.add(d)
        sub_id = d.get("id")
        if not isinstance(sub_id, int) or isinstance(sub_id, bool) or sub_id < 1:
            raise ValueError("无效订阅")
        a = d.get("action")
        if u.path == "/api/nga/session":
            # Validate the supplied subscription against this tenant before opening a browser.
            if not c.live.store.rows("SELECT s.id FROM subs s JOIN targets t ON t.id=s.target WHERE s.id=? AND t.source='nga'",(sub_id,)):
                raise ValueError("NGA 订阅不存在")
            if a == "authorize":
                return self.authorize(sub_id)
            if a in ("check", "disconnect"):
                return c.nga_authorization(sub_id, a)
        if u.path == "/api/subscription/action":
            if a in ("pause", "resume"):
                return set_status(c.live, sub_id, a)
            if a == "sync":
                return schedule_sync(c.live, sub_id)
            if a == "check":
                return c.check_source(sub_id)
            if a == "verify":
                return c.check_source(sub_id, d.get("samples"))
        raise ValueError("无效操作")

    def run(self):
        threading.Thread(target=run_radar, args=(self.console.live,self.stop), daemon=True).start()
        profile=self.path/"var/nga-session/profile"
        if profile.exists() and not (profile.parent/"revoked").exists():
            try:
                self.start_browser(True)
            except Exception:
                logging.warning("NGA 会话需重新授权")
        print("已绑定账号："+self.account["username"]+"；保持此窗口运行，返回网页管理订阅。",flush=True)
        last=0
        result=None
        while True:
            try:
                payload={"accept":True}
                if time.monotonic()-last>8 or result:
                    snapshots={m:self.console.state(m) for m in ("live","demo")}
                    for data in snapshots.values():
                        if len(json.dumps(data,ensure_ascii=False).encode())>1_300_000:
                            data["feed"]=data["feed"][:30];data["inbox"]=data["inbox"][:30]
                    payload["snapshots"]=snapshots
                if result:
                    payload["result"]=result
                status,reply=remote(self.token,"/bridge/exchange",payload)
                if status==401:
                    print("采集端配对已撤销或失效。请重新配对。");return
                if status!=200 or not reply.get("ok"):
                    time.sleep(8);continue
                if "snapshots" in payload:last=time.monotonic()
                result=None
                command=reply.get("command")
                if command:
                    try:
                        body=self.execute(command);code=200
                    except Fault as exc:
                        body={"error":"平台需要登录或暂不可用："+str(exc.code)};code=409
                    except (ValueError,RuntimeError,KeyError,TypeError) as exc:
                        body={"error":str(exc)[:200]};code=400
                    except Exception:
                        body={"error":"暂不可确认结果，请刷新状态"};code=503
                    result={"id":command["id"],"status":code,"body":body}
                    continue
                time.sleep(2)
            except (OSError,ValueError,RuntimeError):
                print("连接暂不可用，正在自动重试。",flush=True);time.sleep(8)

    def close(self):
        self.stop.set()
        if self.broker and self.broker.poll() is None:
            try:session_call(self.cfg,"stop");self.broker.wait(timeout=15)
            except Exception:self.broker.terminate()


def main():
    os.umask(0o077)
    HOME.mkdir(exist_ok=True,mode=0o700)
    token,account=pair()
    collector=Collector(token,account)
    # No shared desktop or existing browser profile is used; each account has a
    # separate directory even if several accounts are used on the same machine.
    lock=collector.path/"collector.lock"
    import fcntl
    with lock.open("w") as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit("此雷达账号的采集端已在运行")
        try:collector.run()
        except KeyboardInterrupt:pass
        finally:collector.close()


if __name__=="__main__":
    main()
