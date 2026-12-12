"""Client for the project-owned NGA authorization window.

Only public reply identifiers cross the local socket. Credentials and authenticated
page bodies never leave the browser profile.
"""

import json
import socket
from pathlib import Path

from .sources import Fault


def session_socket(cfg):
    return Path(cfg["database"]).parent / "nga-session" / "session.sock"


def session_call(cfg, action, *, uid=None, page=None):
    if not cfg.get("nga_session", {}).get("enabled"):
        raise Fault("nga_authorization_disabled")
    message = {"action": action}
    if uid is not None:
        message["uid"] = str(uid)
    if page is not None:
        message["page"] = int(page)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(25 if action != "status" else 2)
            conn.connect(str(session_socket(cfg)))
            conn.sendall(json.dumps(message, separators=(",", ":")).encode() + b"\n")
            with conn.makefile("rb") as stream:
                raw = stream.readline(512_001)
            if not raw or len(raw) > 512_000:
                raise Fault("nga_authorization_protocol")
            payload = json.loads(raw)
    except TimeoutError as exc:
        raise Fault("nga_authorization_busy") from exc
    except OSError as exc:
        raise Fault("nga_authorization_offline") from exc
    except ValueError as exc:
        raise Fault("nga_authorization_protocol") from exc
    if not payload.get("ok"):
        raise Fault(
            payload.get("error", "nga_authorization_failed"),
            payload.get("retry_after", 0),
        )
    return payload["result"]


def session_status(cfg):
    if not cfg.get("nga_session", {}).get("enabled"):
        return {"state": "disabled", "interactive": False}
    try:
        return session_call(cfg, "status")
    except Fault as exc:
        if exc.code == "nga_authorization_busy":
            return {"state": "busy", "interactive": False}
        return {"state": "offline", "interactive": False}
