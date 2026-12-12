import argparse
import json
import os
import signal
import sqlite3
import statistics
import sys
import threading
import tomllib
from pathlib import Path
from .engine import Radar
from .runtime import serve
from .store import restore, pack
from .sources import Fault
from .replay import replay


def parser():
    p = argparse.ArgumentParser(prog="radar", description="Personal information radar")
    p.add_argument("--config", default=os.getenv("RADAR_CONFIG", "config.toml"))
    p.add_argument("--db", default=os.getenv("RADAR_DB"))
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("init", "health", "doctor", "usage", "run", "dead"):
        sub.add_parser(name)
    sub.add_parser("report").add_argument("--days", type=int, default=7)
    s = (
        sub.add_parser("source")
        .add_subparsers(dest="act", required=True)
        .add_parser("probe")
    )

    def target(s):
        s.add_argument("source", choices=("nga", "bluesky", "mastodon", "feed"))
        s.add_argument("name")
        s.add_argument("--scope", default="public")

    target(s)
    s.add_argument("--samples", help="JSON array of independently verified reply links")
    subs = sub.add_parser("sub").add_subparsers(dest="act", required=True)
    a = subs.add_parser("add")
    target(a)
    a.add_argument("--label", help="user-provided display label")
    a.add_argument("--topic", default="person")
    a.add_argument("--channel", default="inbox")
    a.add_argument("--instant", action="store_true")
    subs.add_parser("list")
    for name in ("pause", "resume"):
        subs.add_parser(name).add_argument("id", type=int)
    sy = sub.add_parser("sync")
    sy.add_argument("id", type=int, help="subscription id")
    for name, act in [("feed", "list"), ("inbox", "list"), ("event", "show")]:
        b = (
            sub.add_parser(name)
            .add_subparsers(dest="act", required=True)
            .add_parser(act)
        )
        if name == "event":
            b.add_argument("id", type=int, help="observation id")
    sub.add_parser("replay").add_argument("--dest")
    sub.add_parser("digest").add_argument("--send", action="store_true")
    sub.add_parser("evaluate").add_argument("cases")
    si = (
        sub.add_parser("symbols")
        .add_subparsers(dest="act", required=True)
        .add_parser("import")
    )
    si.add_argument("file")
    sub.add_parser("backup").add_argument("path")
    r = sub.add_parser("restore")
    r.add_argument("path")
    r.add_argument("--dest", required=True)
    return p


def config(path, db):
    file = Path(path).resolve()
    with file.open("rb") as f:
        cfg = tomllib.load(f)
    cfg["database"] = str(
        Path(db).resolve() if db else file.parent / cfg.get("database", "var/radar.db")
    )
    if "symbols" in cfg:
        cfg["symbols"] = str(file.parent / cfg["symbols"])
    local_symbols = Path(cfg["database"]).parent / "symbols.csv"
    if "symbols" not in cfg and local_symbols.is_file():
        cfg["symbols"] = str(local_symbols)
    return cfg


def report(a, days):
    if days < 1:
        raise ValueError("positive window required")
    now = a.now()
    since = now - days * 86400
    rows = a.store.rows(
        "SELECT * FROM observations WHERE ok AND seen BETWEEN ? AND ? AND json_extract(body,'$.kind')='reply'",
        (since, now),
    )
    outs = a.store.rows(
        "SELECT * FROM outbox WHERE kind='first' AND created BETWEEN ? AND ?",
        (since, now),
    )

    def stats(v):
        s = sorted(v)
        return {
            "n": len(s),
            "p50_s": statistics.median(s) if s else None,
            "p95_s": s[max(0, (95 * len(s) + 99) // 100 - 1)] if s else None,
        }

    counts = {}
    over = []
    for n in outs:
        counts[n["status"]] = counts.get(n["status"], 0) + 1
    delays = []
    published = {}
    for r in rows:
        when = json.loads(r["body"])["published"]
        if when and when <= r["seen"]:
            published[r["id"]] = when
            delays.append(r["seen"] - when)
            if delays[-1] > 300:
                over.append(r["id"])
    return {
        "window": {"from": since, "until": now, "days": days},
        "observed_replies": len(rows),
        "discovery": stats(delays),
        "over_5min_observations": over,
        "delivery": stats(
            [n["accepted"] - n["created"] for n in outs if n["accepted"]]
        ),
        "end_to_end": stats(
            [
                n["accepted"] - published[n["obs"]]
                for n in outs
                if n["accepted"] and n["obs"] in published
            ]
        ),
        "first_by_status": counts,
        "coverage": [
            json.loads(t["proof"]) for t in a.store.rows("SELECT proof FROM targets")
        ],
        "gaps": a.store.rows("SELECT * FROM gaps"),
    }


def execute(args):
    cmd = args.cmd
    if cmd == "replay":
        return replay(args.dest)
    if cmd == "restore":
        return {"restored_frozen": restore(args.path, args.dest)}
    a = Radar(config(args.config, args.db))
    st = a.store
    if cmd == "init":
        return {"database": str(st.path), "schema": 1}
    if cmd == "run":
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        serve(a, stop)
        return {"stopped": True}
    if cmd == "source":
        t = a.target(args.source, args.name, args.scope)
        if args.samples:
            samples = json.loads(Path(args.samples).read_text())
            if not isinstance(samples, list) or not all(
                (isinstance(x, str) and x)
                or (isinstance(x, dict) and isinstance(x.get("ref"), str) and x["ref"])
                for x in samples
            ):
                raise ValueError("samples must be a list of references")
            return a.probe(t, samples)
        try:
            page, nxt, _ = a.source.page(t)
            return {
                "stable_actor": t["actor"],
                "visible_items": len(page),
                "has_next": bool(nxt),
                "verified": False,
            }
        except Fault as e:
            with st.tx() as db:
                db.execute(
                    "UPDATE targets SET error=? WHERE id=?", (str(e.code), t["id"])
                )
            raise
    if cmd == "sub":
        from .control import add_subscription, set_status, subscriptions

        if args.act == "add":
            return add_subscription(
                a,
                args.source,
                args.name,
                args.topic,
                args.channel,
                args.instant,
                args.label,
                args.scope,
            )
        if args.act == "list":
            return subscriptions(a)
        return set_status(a, args.id, args.act)
    if cmd == "sync":
        r = st.rows("SELECT target FROM subs WHERE id=?", (args.id,))
        if not r:
            raise ValueError("unknown subscription")
        tid = r[0]["target"]
        return {
            "ran": a.sync(tid),
            "target": st.rows(
                "SELECT last_ok,error,state FROM targets WHERE id=?", (tid,)
            )[0],
        }
    if cmd in ("health", "doctor"):
        return {
            "database": str(st.path),
            "targets": st.rows(
                "SELECT id,source,name,verified,last_ok,error,failures,due FROM targets"
            ),
            "queue": st.rows(
                "SELECT status,count(*) n,min(created) oldest FROM outbox GROUP BY status"
            ),
            "jobs": st.rows("SELECT count(*) n,min(due) oldest_due FROM jobs")[0],
            "state": st.rows("SELECT * FROM meta"),
            "gaps": st.rows("SELECT * FROM gaps"),
        }
    if cmd == "feed":
        return st.rows(
            "SELECT id,object,seen,body FROM observations WHERE ok ORDER BY seen DESC LIMIT 200"
        )
    if cmd == "event":
        return {
            "observation": st.rows("SELECT * FROM observations WHERE id=?", (args.id,)),
            "analysis": st.rows("SELECT * FROM analyses WHERE obs=?", (args.id,)),
            "dependencies": st.rows("SELECT * FROM deps WHERE obs=?", (args.id,)),
            "notifications": st.rows("SELECT * FROM outbox WHERE obs=?", (args.id,)),
        }
    if cmd == "inbox":
        return [
            dict(r, snapshot=json.loads(r["snapshot"]) if r["snapshot"] else None)
            for r in st.rows(
                "SELECT id,kind,channel,accepted,snapshot FROM outbox WHERE status='accepted' ORDER BY id DESC LIMIT 200"
            )
        ]
    if cmd == "dead":
        return st.rows(
            "SELECT id,kind,channel,status,error,attempt FROM outbox WHERE status IN ('dead','unknown')"
        )
    if cmd == "usage":
        return st.rows(
            "SELECT day,model,state,count(*) calls,sum(reserved) reserved,sum(charged) charged,sum(input) input,sum(output) output FROM usage GROUP BY day,model,state"
        )
    if cmd == "digest":
        return a.digest(force=True, preview=not args.send)
    if cmd == "report":
        return report(a, args.days)
    if cmd == "evaluate":
        from .evaluation import score

        return score(a, json.loads(Path(args.cases).read_text()))
    if cmd == "symbols":
        import hashlib
        import tempfile
        from .analysis import symbols

        names = symbols({"symbols": args.file})
        if not names:
            raise ValueError("empty securities dictionary")
        raw = Path(args.file).read_bytes()
        dest = Path(a.cfg.get("symbols", st.path.parent / "symbols.csv"))
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as f:
            f.write(raw)
            tmp = f.name
        os.replace(tmp, dest)
        version = hashlib.sha256(raw).hexdigest()
        with st.tx() as db:
            db.execute(
                "INSERT INTO audit VALUES(?,?,?)", (a.now(), "symbols_import", version)
            )
        return {
            "version": version,
            "aliases": len(names),
            "file": str(dest),
            "activation": "on worker restart",
        }
    if cmd == "backup":
        return {"backup": st.backup(args.path)}


def main():
    os.umask(0o077)
    args = parser().parse_args()
    try:
        print(json.dumps(execute(args), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, Fault, OSError, sqlite3.Error) as e:
        print(pack({"error": str(e), "category": type(e).__name__}), file=sys.stderr)
        sys.exit(
            3 if isinstance(e, Fault) and e.code in (401, 403, "login_required") else 2
        )


if __name__ == "__main__":
    main()
