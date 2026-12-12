"""Project-owned browser session for normal, user-performed NGA authentication.

Run from the desktop or a normal terminal. The control socket intentionally does not
provide arbitrary navigation, access to browser cookies, or access to the user's
other browser profile. A user must authenticate personally on the official site.
"""

import argparse
import json
import logging
import os
import re
import signal
import socket
import socketserver
import sqlite3
import time
from pathlib import Path

from .cli import config
from .nga import BASE, listing_refs
from .nga_auth import session_socket
from .sources import Fault

LOGIN = BASE + "/nuke.php?__lib=login&__act=account&login"


def authorize_page(uid, page=1):
    if not re.fullmatch(r"[0-9]{1,20}", str(uid)) or not 1 <= page <= 100:
        raise ValueError("invalid author or page")
    return f"{BASE}/thread.php?authorid={uid}&searchpost=1&page={page}"


class BrowserSession:
    def __init__(self, context, interactive, revoked, author_allowed):
        self.context = context
        self.interactive = interactive
        self.revoked = revoked
        self.author_allowed = author_allowed
        self.state = "login_required" if revoked.exists() else "unconfirmed"
        self.last_check = None
        self.login_page = None
        self.list_page = None
        self.cache = {}
        self.last_read = 0.0
        self.login_started_at = None

    def status(self):
        login_hint = False
        if self.state == "login_pending" and (
            self.login_page is None or self.login_page.is_closed()
        ):
            self.state = "login_required"
        if (
            self.state == "login_pending"
            and self.login_page
            and not self.login_page.is_closed()
        ):
            # Observe only the provider's navigation/visible sign-out control.
            # No credential fields, cookies, or page bodies are read.
            from urllib.parse import urlsplit

            page = urlsplit(self.login_page.url)
            if page.scheme == "https" and page.hostname == "bbs.nga.cn":
                login_hint = page.path not in ("/nuke.php", "") or page.path == "/"
                if not login_hint:
                    sign_out = self.login_page.get_by_text("退出登录", exact=True)
                    login_hint = bool(sign_out.count() and sign_out.first.is_visible())
        return {
            "state": "login_required" if self.revoked.exists() else self.state,
            "interactive": self.interactive,
            "last_check": self.last_check,
            "login_started_at": self.login_started_at,
            "login_finished_hint": login_hint,
        }

    def begin(self):
        if not self.interactive:
            raise Fault("nga_interactive_required")
        if (
            self.state == "login_pending"
            and self.login_page is not None
            and not self.login_page.is_closed()
            and not self.revoked.exists()
        ):
            # A second click focuses the existing window, without resetting login.
            self.login_page.bring_to_front()
            return self.status()
        if self.revoked.exists():
            self.context.clear_cookies()
        if self.login_page is None or self.login_page.is_closed():
            self.login_page = self.context.new_page()
        self.login_page.goto(LOGIN, wait_until="domcontentloaded", timeout=15000)
        self.login_page.bring_to_front()
        self.revoked.unlink(missing_ok=True)
        self.state = "login_pending"
        self.login_started_at = time.time()
        self.cache.clear()
        return self.status()

    def disconnect(self):
        # Clear the dedicated authorization profile's cookies only, by explicit user action.
        self.context.clear_cookies()
        self.revoked.touch(mode=0o600)
        self.cache.clear()
        self.state = "login_required"
        self.last_check = None
        old_pages = list(self.context.pages)
        self.context.new_page()
        for page in old_pages:
            page.close()
        self.login_page = self.list_page = None
        return self.status()

    def require_login(self):
        # If the user has an open login window, an early check must not reset
        # the authorization flow or trigger a second navigation to login.
        if not (
            self.state == "login_pending"
            and self.login_page is not None
            and not self.login_page.is_closed()
        ):
            self.state = "login_required"
        self.cache.clear()
        raise Fault("login_required")

    def read_listing(self, uid, number):
        if not self.author_allowed(uid):
            raise Fault("nga_authorization_scope")
        if self.revoked.exists():
            raise Fault("login_required")
        destination = authorize_page(uid, number)
        cache_key = (uid, number)
        cached = self.cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < 8:
            return cached[1]
        remaining = 2 - (time.monotonic() - self.last_read)
        if remaining > 0:
            time.sleep(remaining)
        if self.list_page is None or self.list_page.is_closed():
            self.list_page = self.context.new_page()
        self.last_read = time.monotonic()
        response = self.list_page.goto(
            destination, wait_until="domcontentloaded", timeout=15000
        )
        if response is None:
            raise Fault("nga_authorization_network")
        if response.status == 429:
            raise Fault(429, 60)
        if response.status == 403:
            raise Fault(403)
        if not response.ok:
            raise Fault("nga_authorization_network")

        # Only navigate the fixed official author listing. No credential or arbitrary
        # URL operations are available through the broker. Authentication is confirmed
        # by a readable listing, rather than inspecting session secrets.
        from urllib.parse import parse_qs, urlsplit

        final = urlsplit(self.list_page.url)
        final_query = parse_qs(final.query)
        if (
            final.scheme != "https"
            or final.hostname != "bbs.nga.cn"
            or final.path != "/thread.php"
            or final_query.get("authorid", [None])[0] != uid
        ):
            self.require_login()
        title = self.list_page.title()
        gate = self.list_page.get_by_text("你必须登录", exact=False).count()
        if gate or "你必须登录" in title:
            self.require_login()
        if self.list_page.get_by_text("没有权限", exact=False).count():
            raise Fault(403)

        # Extract only visible links on the authorized listing; never serialize its
        # page body or inspect the browser's credential storage.
        hrefs = self.list_page.locator("a[href]").evaluate_all(
            "(nodes) => nodes.filter(a => a.getClientRects().length > 0).map(a => a.href)"
        )
        refs, next_page = listing_refs(hrefs, uid, number)
        if not refs:
            self.state = "listing_unrecognized"
            raise Fault("unrecognized_or_empty_listing")
        self.last_check = time.time()
        self.state = "ready"
        result = {"refs": refs, "next_page": next_page, "last_check": self.last_check}
        self.cache[cache_key] = (time.monotonic(), result)
        return result

    def dispatch(self, request):
        action = request.get("action")
        if action == "status":
            return self.status()
        if action == "begin":
            return self.begin()
        if action == "disconnect":
            return self.disconnect()
        if action in {"check", "list"}:
            if action == "list" and self.state == "login_pending":
                raise Fault("login_required")
            uid = str(request.get("uid", ""))
            page = int(request.get("page", 1))
            if action == "check":
                self.cache.clear()
            result = self.read_listing(uid, page)
            if action == "check":
                return {**self.status(), "visible_reply_links": len(result["refs"])}
            return result
        raise ValueError("unsupported session operation")


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(3)
        try:
            line = self.rfile.readline(4097)
            if len(line) > 4096:
                raise ValueError("request too large")
            request = json.loads(line)
            if not isinstance(request, dict):
                raise ValueError("invalid request")
            if request.get("action") == "stop":
                self.server.running = False
                result = {"stopped": True}
            else:
                result = self.server.session.dispatch(request)
            reply = {"ok": True, "result": result}
        except Fault as exc:
            reply = {"ok": False, "error": exc.code, "retry_after": exc.delay}
        except (TypeError, ValueError):
            reply = {"ok": False, "error": "nga_authorization_protocol"}
        except Exception as exc:
            # Avoid printing browser diagnostics which could describe a login page.
            logging.warning("NGA session operation failed: %s", type(exc).__name__)
            reply = {"ok": False, "error": "nga_authorization_network"}
        try:
            self.wfile.write(json.dumps(reply, ensure_ascii=False).encode() + b"\n")
        except (BrokenPipeError, OSError):
            pass


def prepare_profile(path):
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    default = path / "Default"
    default.mkdir(exist_ok=True, mode=0o700)
    prefs = default / "Preferences"
    if not prefs.exists():
        # A dedicated login browser must not offer to save account passwords.
        prefs.write_text(
            json.dumps(
                {
                    "credentials_enable_service": False,
                    "profile": {"password_manager_enabled": False},
                }
            ),
            encoding="utf-8",
        )
        prefs.chmod(0o600)


def serve(cfg, *, headless=False, chromium=None):
    from playwright.sync_api import sync_playwright

    path = session_socket(cfg)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.parent.chmod(0o700)
    if path.exists():
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as test:
            test.settimeout(1)
            try:
                test.connect(str(path))
            except ConnectionRefusedError:
                if not path.is_socket():
                    raise SystemExit("unexpected authorization path")
                path.unlink()
            else:
                raise SystemExit("NGA authorization service is already running")
    profile = path.parent / "profile"
    prepare_profile(profile)

    def author_allowed(uid):
        database = Path(cfg["database"]).resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(database, uri=True) as conn:
            return (
                conn.execute(
                    "SELECT 1 FROM targets WHERE source='nga' AND actor=? LIMIT 1",
                    (uid,),
                ).fetchone()
                is not None
            )

    # Keep Chromium's sandbox enabled and never attach to a pre-existing user browser.
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            str(profile),
            headless=headless,
            executable_path=chromium,
            chromium_sandbox=True,
            viewport={"width": 1180, "height": 800},
        )
        try:
            session = BrowserSession(
                context, not headless, path.parent / "revoked", author_allowed
            )
            with socketserver.UnixStreamServer(str(path), Handler) as server:
                path.chmod(0o600)
                server.session = session
                server.timeout = 1
                server.running = True

                def stop(*_):
                    server.running = False

                signal.signal(signal.SIGINT, stop)
                signal.signal(signal.SIGTERM, stop)
                if not headless:
                    session.begin()
                logging.info("NGA authorization service ready")
                while server.running:
                    server.handle_request()
        finally:
            context.close()
            if path.is_socket():
                path.unlink()


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description="NGA dedicated browser authorization")
    p.add_argument("--config", default="config.toml")
    p.add_argument("--headless", action="store_true")
    p.add_argument("--stop", action="store_true")
    p.add_argument("--chromium", default="/usr/bin/chromium")
    args = p.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    cfg = config(args.config, None)
    if args.stop:
        from .nga_auth import session_call

        session_call(cfg, "stop")
        return
    serve(cfg, headless=args.headless, chromium=args.chromium)


if __name__ == "__main__":
    main()
