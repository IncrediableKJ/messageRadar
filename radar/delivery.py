"""Optional HTTPS receipt protocol. External side effects use approved destinations."""

import json
from urllib.parse import quote
from .sources import Fault, request


def webhook(cfg, ch, row, snapshot, previous=None):
    opts = cfg["allowed_hosts"]
    key = row["key"]
    heads = {"Idempotency-Key": key}
    if row["status"] == "unknown" and ch.get("lookup_url"):
        try:
            raw, _ = request(
                ch["lookup_url"].replace("{key}", quote(key, safe="")),
                opts,
                headers=heads,
            )
            receipt = json.loads(raw)
            if receipt.get("accepted") is True:
                return str(receipt.get("id") or key)
            if receipt.get("accepted") is not False:
                raise Fault("transport")
        except Fault as ex:
            if ex.code != 404:
                raise
    dest = ch["url"]
    if ch.get("edit_url") and previous and row["kind"] in ("update", "withdraw"):
        dest = ch["edit_url"].replace("{id}", quote(previous, safe=""))
    raw, _ = request(
        dest,
        opts,
        payload={"id": key, "kind": row["kind"], "notice": snapshot},
        headers=heads,
    )
    try:
        body = json.loads(raw)
        return str(body.get("id") or key) if isinstance(body, dict) else key
    except (UnicodeError, ValueError):
        return key
