"""Read-only live smoke, run inside deployed image via stdin. All writes are isolated."""

import json
import tempfile
import time
from pathlib import Path
from radar.cli import config
from radar.engine import Radar

with tempfile.TemporaryDirectory() as directory:
    cfg = config("config.toml", str(Path(directory) / "live.db"))
    app = Radar(cfg)
    results = {}
    for source, name in [
        ("bluesky", "bsky.app"),
        ("mastodon", "https://mastodon.social/@Mastodon"),
        ("feed", "https://blog.python.org/feeds/posts/default"),
    ]:
        try:
            target = app.target(source, name, "public")
            page, cursor, _ = app.source.page(target)
            if not page:
                raise ValueError("empty public listing")
            results[source] = {
                "items_on_first_page": len(page),
                "has_next_page": bool(cursor),
                "coverage_verified": False,
            }
            if source == "feed":
                # Historical window selected only in the isolated smoke database.
                since = max(e["published"] for e in page) - 1
                app.now = lambda: since
                sub = app.subscribe(target, "all", "inbox", True)
                app.now = time.time
                app.sync(target["id"])
                while app.analyze():
                    pass
                while app.send():
                    pass
                counts = app.store.rows(
                    "SELECT kind,status,count(*) n FROM outbox GROUP BY kind,status"
                )
                if not any(
                    r["kind"] == "first" and r["status"] == "accepted" for r in counts
                ):
                    raise ValueError("no local receipt")
                results[source]["historical_smoke_receipts"] = counts
                results[source]["digest_preview_items"] = sum(
                    len(r["items"]) for r in app.digest(force=True, preview=True)
                )
        except Exception as e:
            results[source] = {"error": str(e), "type": type(e).__name__}
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if any("error" in v for v in results.values()):
        raise SystemExit(1)
