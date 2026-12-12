import datetime as dt
import hashlib
import json
import random
import time
from zoneinfo import ZoneInfo
from .analysis import evaluate, infer, symbols
from .sources import Fault, Sources
from .store import Store, pack


def digest_key(*parts):
    return hashlib.sha256(pack(parts).encode()).hexdigest()


class Radar:
    def __init__(self, cfg, sources=None, clock=time.time):
        self.cfg = cfg
        self.cfg["_symbols"] = symbols(cfg)
        self.store = Store(cfg["database"])
        from .limiter import LimitedSources

        self.source = sources or LimitedSources(Sources(cfg), self.store, clock)
        self.now = clock

    def target(self, source, name, scope):
        if source == "nga" and name.isdigit():
            existing = self.store.rows(
                "SELECT * FROM targets WHERE source=? AND name=? AND scope=?",
                (source, name, scope),
            )
            if existing:
                return existing[0]
        actor = self.source.resolve(source, name, scope)
        if source == "bluesky":
            name = actor
        with self.store.tx() as db:
            db.execute(
                "INSERT OR IGNORE INTO targets(source,name,scope,actor) VALUES(?,?,?,?)",
                (source, name, scope, actor),
            )
            return dict(
                db.execute(
                    "SELECT * FROM targets WHERE source=? AND name=? AND scope=?",
                    (source, name, scope),
                ).fetchone()
            )

    def probe(self, t, samples):
        if t["source"] == "feed" or not samples:
            raise ValueError(
                "person verification requires author source and independent reply references"
            )
        cases = {s.get("case") for s in samples if isinstance(s, dict)}
        samples = [s["ref"] if isinstance(s, dict) else s for s in samples]
        if t["source"] == "nga":
            from .nga import public_ref

            normalized = []
            for sample in samples:
                ref = public_ref(sample)
                normalized.append("nga:pid:" + ref["pid"] if ref else sample)
            if len(set(normalized)) < 2:
                raise ValueError("NGA 核验需要两个不同的公开回复")
            samples = normalized
        found = set()
        cursor = ""
        for _ in range(30):
            page, cursor, _ = self.source.page(t, cursor)
            for e in page:
                if e["public"] and e["kind"] == "reply" and e["author"] == t["actor"]:
                    found.update((e["key"], e["link"]))
            if not cursor or set(samples) <= found:
                break
        missing = sorted(set(samples) - found)
        missing_cases = (
            sorted({"third_party", "nested"} - cases)
            if t["source"] in ("nga", "bluesky", "mastodon")
            else []
        )
        qualified = not missing and not missing_cases
        proof = dict(
            verified=qualified,
            missing_cases=missing_cases,
            expected=len(set(samples)),
            matched=len(set(samples) & found),
            missing=missing,
            checked=self.now(),
            adapter_version=1,
        )
        with self.store.tx() as db:
            db.execute(
                "UPDATE targets SET proof=?,verified=? WHERE id=?",
                (pack(proof), qualified, t["id"]),
            )
            db.execute(
                "UPDATE subs SET status=? WHERE target=? AND topic='person' AND status IN ('pending','active','auth_required')",
                ("active" if qualified else "pending", t["id"]),
            )
            if qualified:
                db.execute(
                    "UPDATE targets SET error=NULL,due=min(due,?) WHERE id=?",
                    (self.now(), t["id"]),
                )
        return proof

    def subscribe(self, t, topic, channel, instant=False):
        if channel not in self.cfg["channels"]:
            raise ValueError("unknown channel")
        if topic == "person" and t["source"] == "feed":
            raise ValueError("feed lacks verified author replies")
        status = "active" if topic != "person" or t["verified"] else "pending"
        with self.store.tx() as db:
            db.execute(
                "INSERT OR IGNORE INTO subs(target,topic,channel,status,since,instant) VALUES(?,?,?,?,?,?)",
                (t["id"], topic, channel, status, self.now(), instant),
            )
            return dict(
                db.execute(
                    "SELECT * FROM subs WHERE target=? AND topic=? AND channel=?",
                    (t["id"], topic, channel),
                ).fetchone()
            )

    def observe(self, db, t, e, now):
        old = db.execute(
            "SELECT * FROM observations WHERE target=? AND object=?",
            (t["id"], e["key"]),
        ).fetchone()
        if not e["public"]:
            if old:
                self.purge(db, old, now)
            return None
        body = pack(e)
        if old and old["body"] == body and old["ok"]:
            return old["id"]
        db.execute("INSERT OR IGNORE INTO objects VALUES(?)", (e["key"],))
        if old:
            rev = old["revision"] + 1
            db.execute(
                "UPDATE observations SET body=?,revision=?,ok=1 WHERE id=?",
                (body, rev, old["id"]),
            )
            oid = old["id"]
        else:
            rev = 1
            oid = db.execute(
                "INSERT INTO observations(target,object,revision,body,seen) VALUES(?,?,?,?,?)",
                (t["id"], e["key"], rev, body, now),
            ).lastrowid
        db.execute("INSERT INTO versions VALUES(?,?,?)", (oid, rev, body))
        if old:
            refs = [
                r[0] for r in db.execute("SELECT obs FROM deps WHERE parent=?", (oid,))
            ]
            for affected in [oid, *refs]:
                self.queue(db, affected, now)
        return oid

    def queue(self, db, obs, now):
        db.execute(
            """INSERT INTO jobs(obs,due) VALUES(?,?) ON CONFLICT(obs) DO UPDATE SET
                      due=excluded.due,lease=0,fence=fence+1,attempt=0""",
            (obs, now),
        )

    def purge(self, db, old, now):
        oid = old["id"]
        refs = [r[0] for r in db.execute("SELECT obs FROM deps WHERE parent=?", (oid,))]
        db.execute(
            "UPDATE observations SET ok=0,body='{}',revision=revision+1 WHERE id=?",
            (oid,),
        )
        db.execute("DELETE FROM versions WHERE obs=?", (oid,))
        db.execute("DELETE FROM model_cache")
        db.execute(
            """UPDATE outbox SET snapshot=NULL,status=CASE WHEN status IN ('pending','ready') THEN 'suppressed' ELSE status END
                    WHERE kind='digest' AND snapshot IS NOT NULL AND channel IN
                    (SELECT s.channel FROM matches m JOIN subs s ON m.sub=s.id WHERE m.obs=?)""",
            (oid,),
        )
        for item in [oid, *refs]:
            db.execute("DELETE FROM analyses WHERE obs=?", (item,))
            db.execute("UPDATE outbox SET snapshot=NULL WHERE obs=?", (item,))
            if item != oid:
                self.queue(db, item, now)
        db.execute("DELETE FROM jobs WHERE obs=?", (oid,))
        for row in db.execute(
            "SELECT * FROM outbox WHERE obs=? AND kind='first' AND status='accepted'",
            (oid,),
        ).fetchall():
            self.notice(
                db,
                old["object"],
                row["channel"],
                "withdraw",
                old["revision"] + 1,
                oid,
                now,
                now,
                {"withdrawn": True, "object": old["object"]},
            )

    def notice(self, db, obj, ch, kind, ordinal, obs, now, due, snapshot=None):
        db.execute(
            """INSERT OR IGNORE INTO outbox(key,object,channel,kind,ordinal,obs,created,due,status,snapshot)
                      VALUES(?,?,?,?,?,?,?,?,'pending',?)""",
            (
                digest_key(ch, obj, kind, ordinal),
                obj,
                ch,
                kind,
                ordinal,
                obs,
                now,
                due,
                pack(snapshot) if snapshot else None,
            ),
        )

    def ingest(self, db, t, e, now):
        oid = self.observe(db, t, e, now)
        if not oid:
            return
        for s in db.execute(
            "SELECT * FROM subs WHERE target=? AND status='active'", (t["id"],)
        ).fetchall():
            if (e["published"] or now) < s["since"]:
                continue
            if (
                s["topic"] not in ("person", "all")
                and s["topic"].casefold() not in e["text"].casefold()
            ):
                continue
            new = db.execute(
                "INSERT OR IGNORE INTO matches VALUES(?,?)", (s["id"], oid)
            ).rowcount
            if (
                new
                and not db.execute(
                    "SELECT 1 FROM analyses WHERE obs=?", (oid,)
                ).fetchone()
            ):
                self.queue(db, oid, now)
            if (s["topic"] == "person" and e["kind"] == "reply") or s["instant"]:
                self.notice(db, e["key"], s["channel"], "first", 0, oid, now, now + 30)

    def sync(self, target=None):
        now = self.now()
        with self.store.tx() as db:
            condition = "t.id=?" if target is not None else "due<=?"
            row = db.execute(
                "SELECT * FROM targets t WHERE "
                + condition
                + " AND lease<=? AND EXISTS(SELECT 1 FROM subs WHERE target=t.id AND status='active') ORDER BY due LIMIT 1",
                (target if target is not None else now, now),
            ).fetchone()
            if not row:
                return False
            t = dict(row)
            fence = t["fence"] + 1
            db.execute(
                "UPDATE targets SET lease=?,fence=? WHERE id=?",
                (now + 90, fence, t["id"]),
            )
        st = json.loads(t["state"])
        try:
            for _ in range(3):
                cursor = st.get("cursor", "")
                items, nxt, validators = self.source.page(
                    t, cursor, st.get("validators") if not cursor else None
                )
                now = self.now()
                with self.store.tx() as db:
                    if not db.execute(
                        "SELECT 1 FROM targets WHERE id=? AND fence=? AND lease>?",
                        (t["id"], fence, now),
                    ).fetchone():
                        return True
                    since = db.execute(
                        "SELECT min(since) FROM subs WHERE target=? AND status='active'",
                        (t["id"],),
                    ).fetchone()[0]
                    if since is None:
                        break
                    boundary = st.get("boundary")
                    keys = [e["key"] for e in items]
                    if not cursor:
                        st["head"] = keys[0] if keys else boundary
                    for e in items:
                        self.ingest(db, t, e, now)
                    reached = (
                        boundary in keys
                        if boundary
                        else any(
                            e["published"] and e["published"] <= since for e in items
                        )
                    )
                    done = reached or not nxt
                    if done:
                        if (
                            boundary
                            and not reached
                            and keys
                            and (t["source"] != "feed" or len(keys) > 1)
                        ):
                            db.execute(
                                "INSERT INTO gaps(target,start,end,reason) VALUES(?,?,?,?)",
                                (
                                    t["id"],
                                    t["last_ok"] or since,
                                    now,
                                    "boundary unavailable",
                                ),
                            )
                        st = {
                            "boundary": st.get("head") or boundary,
                            "validators": validators,
                        }
                    else:
                        st["cursor"] = nxt
                    due = (
                        now
                        + self.cfg.get("poll_seconds", 120)
                        + random.uniform(0, self.cfg.get("jitter", 15))
                        if done
                        else now
                    )
                    db.execute(
                        "UPDATE targets SET state=?,due=?,lease=?,last_ok=?,error=NULL,failures=0 WHERE id=?",
                        (
                            pack(st),
                            due,
                            0 if done else now + 90,
                            now if done else t["last_ok"],
                            t["id"],
                        ),
                    )
                if done:
                    return True
            with self.store.tx() as db:
                db.execute(
                    "UPDATE targets SET lease=0 WHERE id=? AND fence=?",
                    (t["id"], fence),
                )
        except Exception as ex:
            with self.store.tx() as db:
                if not db.execute(
                    "SELECT 1 FROM targets WHERE id=? AND fence=?", (t["id"], fence)
                ).fetchone():
                    return True
                code = ex.code if isinstance(ex, Fault) else type(ex).__name__
                delay = max(
                    getattr(ex, "delay", 0), min(300, 2 ** min(t["failures"] + 1, 9))
                )
                if code in (401, "login_required"):
                    db.execute(
                        "UPDATE subs SET status='auth_required' WHERE target=? AND status='active'",
                        (t["id"],),
                    )
                st = json.loads(
                    db.execute(
                        "SELECT state FROM targets WHERE id=?", (t["id"],)
                    ).fetchone()[0]
                )
                if st.get("cursor") and code in (400, 410):
                    st.pop("cursor", None)
                    db.execute(
                        "INSERT INTO gaps(target,start,end,reason) VALUES(?,?,?,?)",
                        (t["id"], t["last_ok"], self.now(), "expired cursor"),
                    )
                db.execute(
                    "UPDATE targets SET lease=0,error=?,failures=failures+1,due=?,state=? WHERE id=?",
                    (str(code), self.now() + delay, pack(st), t["id"]),
                )
        return True

    def context(self, t, ref):
        now = self.now()
        cache = self.store.rows(
            """SELECT c.status,o.ok,o.body FROM context_cache c LEFT JOIN observations o ON o.id=c.obs
                WHERE c.target=? AND c.ref=? AND c.next_check>?""",
            (t["id"], ref, now),
        )
        if cache:
            if cache[0]["status"] == "ok" and cache[0]["ok"]:
                return json.loads(cache[0]["body"])
            raise Fault(
                int(cache[0]["status"]) if cache[0]["status"].isdigit() else 404
            )
        try:
            parent = self.source.context(t, ref)
        except Fault as ex:
            if ex.code in (403, 404):
                with self.store.tx() as db:
                    previous = db.execute(
                        "SELECT obs FROM context_cache WHERE target=? AND ref=?",
                        (t["id"], ref),
                    ).fetchone()
                    if previous and previous["obs"]:
                        db.execute("DELETE FROM model_cache")
                        for r in db.execute(
                            "SELECT obs FROM deps WHERE parent=?", (previous["obs"],)
                        ).fetchall():
                            db.execute("DELETE FROM analyses WHERE obs=?", (r[0],))
                            db.execute(
                                "UPDATE outbox SET snapshot=NULL WHERE obs=?", (r[0],)
                            )
                            self.queue(db, r[0], now)
                    db.execute(
                        "INSERT OR REPLACE INTO context_cache VALUES(?,?,NULL,?,?)",
                        (
                            t["id"],
                            ref,
                            now + (3600 if ex.code == 403 else 60),
                            str(ex.code),
                        ),
                    )
            raise
        with self.store.tx() as db:
            oid = self.observe(db, t, parent, now)
            db.execute(
                "INSERT OR REPLACE INTO context_cache VALUES(?,?,?,?,?)",
                (t["id"], ref, oid, now + 300, "ok" if oid else "403"),
            )
        return parent

    def reconcile(self):
        """Re-read recent pages in independent slices without moving the live boundary."""
        now = self.now()
        rows = self.store.rows(
            """SELECT t.*,s.cursor AS scan_cursor,s.started FROM targets t LEFT JOIN sweeps s ON s.target=t.id
            WHERE t.last_ok IS NOT NULL AND t.lease<=? AND coalesce(s.due,0)<=?
            AND EXISTS(SELECT 1 FROM subs WHERE target=t.id AND status='active') ORDER BY coalesce(s.due,0) LIMIT 1""",
            (now, now),
        )
        if not rows:
            return False
        t = rows[0]
        gaps = self.store.rows(
            "SELECT * FROM gaps WHERE target=? ORDER BY start LIMIT 1", (t["id"],)
        )
        lower = (gaps[0]["start"] if gaps else t["last_ok"] - 3600) or t[
            "last_ok"
        ] - 3600
        try:
            page, cursor, _ = self.source.page(t, t["scan_cursor"] or "")
            with self.store.tx() as db:
                for e in page:
                    self.ingest(db, t, e, now)
                reaches = any(e["published"] and e["published"] <= lower for e in page)
                if reaches and gaps and t["source"] != "feed":
                    db.execute("DELETE FROM gaps WHERE id=?", (gaps[0]["id"],))
                    db.execute(
                        "INSERT INTO audit VALUES(?,?,?)",
                        (now, "gap_rescanned", str(gaps[0]["id"])),
                    )
                more = bool(cursor) and not reaches
                db.execute(
                    "INSERT OR REPLACE INTO sweeps VALUES(?,?,?,?)",
                    (
                        t["id"],
                        cursor if more else "",
                        t["started"] or now,
                        now + (15 if more else 1800),
                    ),
                )
        except Fault as ex:
            with self.store.tx() as db:
                db.execute(
                    "INSERT OR REPLACE INTO sweeps VALUES(?,?,?,?)",
                    (t["id"], "", now, now + max(300, ex.delay)),
                )
        return True

    def analyze(self):
        now = self.now()
        with self.store.tx() as db:
            job = db.execute(
                "SELECT * FROM jobs WHERE due<=? AND lease<=? ORDER BY due LIMIT 1",
                (now, now),
            ).fetchone()
            if not job:
                return False
            obs = dict(
                db.execute(
                    "SELECT * FROM observations WHERE id=?", (job["obs"],)
                ).fetchone()
            )
            t = dict(
                db.execute(
                    "SELECT * FROM targets WHERE id=?", (obs["target"],)
                ).fetchone()
            )
            f = job["fence"] + 1
            db.execute(
                "UPDATE jobs SET fence=?,lease=? WHERE obs=?", (f, now + 120, obs["id"])
            )
        ev = json.loads(obs["body"])
        chain = []
        seen = set()
        ref = ev.get("parent")
        unavailable = False
        for _ in range(3):
            if not ref or ref in seen:
                break
            seen.add(ref)
            try:
                parent = self.context(t, ref)
                with self.store.tx() as db:
                    pid = self.observe(db, t, parent, self.now())
                    if not pid:
                        break
                    rev = db.execute(
                        "SELECT revision FROM observations WHERE id=?", (pid,)
                    ).fetchone()[0]
                chain.append((pid, rev, parent))
                ref = parent["parent"]
            except Fault as ex:
                unavailable = ex.code not in (401, 403)
                break
        parents = [p for _, _, p in chain]
        result = infer(
            self.store, self.cfg, t, ev, parents, evaluate(ev, parents, self.cfg), now
        )
        with self.store.tx() as db:
            if not db.execute(
                "SELECT 1 FROM jobs WHERE obs=? AND fence=? AND lease>?",
                (obs["id"], f, self.now()),
            ).fetchone():
                return True
            for pid, rev in [
                (obs["id"], obs["revision"]),
                *((i, r) for i, r, _ in chain),
            ]:
                if not db.execute(
                    "SELECT 1 FROM observations WHERE id=? AND revision=? AND ok=1",
                    (pid, rev),
                ).fetchone():
                    self.queue(db, obs["id"], self.now())
                    return True
            db.execute("DELETE FROM deps WHERE obs=?", (obs["id"],))
            db.executemany(
                "INSERT INTO deps VALUES(?,?,?)",
                [(obs["id"], i, r) for i, r, _ in chain],
            )
            db.execute(
                "INSERT OR REPLACE INTO analyses VALUES(?,?,?)",
                (obs["id"], obs["revision"], pack(result)),
            )
            db.execute(
                "UPDATE outbox SET due=? WHERE obs=? AND kind='first' AND status='pending' AND snapshot IS NULL",
                (self.now(), obs["id"]),
            )
            self.updates(db, obs["id"], self.now())
            if unavailable and job["attempt"] < 3:
                db.execute(
                    "UPDATE jobs SET due=?,attempt=attempt+1,lease=0 WHERE obs=?",
                    (self.now() + [60, 300, 1800][job["attempt"]], obs["id"]),
                )
            else:
                db.execute("DELETE FROM jobs WHERE obs=?", (obs["id"],))
        return True

    def snapshot(self, db, oid):
        row = db.execute(
            "SELECT * FROM observations WHERE id=? AND ok=1", (oid,)
        ).fetchone()
        if not row:
            return None
        ev = json.loads(row["body"])
        analysis = db.execute(
            "SELECT result FROM analyses WHERE obs=? AND rev=?", (oid, row["revision"])
        ).fetchone()
        return {
            "object": ev["key"],
            "text": ev["text"],
            "link": ev["link"],
            "published": ev["published"],
            "analysis": json.loads(analysis[0])
            if analysis
            else evaluate(ev, [], self.cfg),
        }

    def updates(self, db, oid, now):
        snap = self.snapshot(db, oid)
        if not snap:
            return
        for first in db.execute(
            "SELECT * FROM outbox WHERE obs=? AND kind='first' AND status='accepted'",
            (oid,),
        ).fetchall():
            latest = db.execute(
                "SELECT * FROM outbox WHERE channel=? AND object=? AND kind IN ('first','update') ORDER BY ordinal DESC LIMIT 1",
                (first["channel"], first["object"]),
            ).fetchone()
            if latest["snapshot"] == pack(snap):
                continue
            if (
                latest["status"] in ("pending", "ready")
                and latest["kind"] == "update"
                and not latest["attempt"]
            ):
                db.execute(
                    "UPDATE outbox SET snapshot=? WHERE id=?",
                    (pack(snap), latest["id"]),
                )
            elif latest["status"] == "accepted":
                self.notice(
                    db,
                    first["object"],
                    first["channel"],
                    "update",
                    latest["ordinal"] + 1,
                    oid,
                    now,
                    now,
                    snap,
                )

    def send(self):
        now = self.now()
        with self.store.tx() as db:
            db.execute(
                "UPDATE outbox SET status='unknown',error='interrupted send',due=? WHERE status='sending' AND lease<=?",
                (now, now),
            )
            if db.execute("SELECT 1 FROM meta WHERE k='frozen' AND v='1'").fetchone():
                return False
            row = db.execute(
                """SELECT * FROM outbox WHERE (status IN ('pending','ready') OR
                (status='unknown' AND attempt<2)) AND due<=?
                ORDER BY (kind='digest'),due,id LIMIT 1""",
                (now,),
            ).fetchone()
            if row is None:
                return False
            ch = self.cfg["channels"].get(row["channel"], {})
            snap = json.loads(row["snapshot"]) if row["snapshot"] else None
            if row["kind"] == "digest" and not snap:
                db.execute(
                    "UPDATE outbox SET status='suppressed' WHERE id=?", (row["id"],)
                )
                return True
            if row["kind"] in ("first", "update"):
                m = db.execute(
                    """SELECT m.obs FROM matches m JOIN subs s ON s.id=m.sub JOIN observations o ON o.id=m.obs
                WHERE o.object=? AND o.ok AND s.channel=? AND s.status='active' AND (s.instant OR
                (s.topic='person' AND json_extract(o.body,'$.kind')='reply')) ORDER BY (m.obs=?) DESC LIMIT 1""",
                    (row["object"], row["channel"], row["obs"]),
                ).fetchone()
                if not m:
                    db.execute(
                        "UPDATE outbox SET status='suppressed' WHERE id=?", (row["id"],)
                    )
                    return True
                current = self.snapshot(db, m[0])
                if not row["attempt"] or not snap:
                    snap = current
                elif snap != current:
                    db.execute(
                        "UPDATE outbox SET status='unknown',attempt=max(attempt,2),error='changed during uncertain delivery' WHERE id=?",
                        (row["id"],),
                    )
                    return True
            f = row["fence"] + 1
            db.execute(
                "UPDATE outbox SET snapshot=?,status='sending',attempt=attempt+1,fence=?,lease=? WHERE id=?",
                (pack(snap), f, now + 45, row["id"]),
            )
            aid = db.execute(
                "INSERT INTO attempts(notice,started,result) VALUES(?,?,'sending')",
                (row["id"], now),
            ).lastrowid
        status, remote, error, delay = "accepted", None, None, 0
        try:
            if ch.get("type") == "inbox":
                remote = "inbox-" + str(row["id"])
            elif ch.get("type") == "webhook":
                from .delivery import webhook

                prior = self.store.rows(
                    "SELECT remote FROM outbox WHERE channel=? AND object=? AND kind='first' AND status='accepted'",
                    (row["channel"], row["object"]),
                )
                remote = webhook(
                    self.cfg, ch, row, snap, prior[0]["remote"] if prior else None
                )
            else:
                raise ValueError("invalid channel")
        except Fault as ex:
            error = str(ex.code)
            if ex.code == 429:
                status, delay = "ready", max(10, ex.delay)
            elif ex.code == "transport" or isinstance(ex.code, int) and ex.code >= 500:
                status, delay = "unknown", 30
            else:
                status = "dead"
            if row["attempt"] >= 4 and status == "ready":
                status = "dead"
        except (ValueError, KeyError):
            status, error = "dead", "channel configuration"
        with self.store.tx() as db:
            changed = db.execute(
                """UPDATE outbox SET status=?,remote=?,error=?,accepted=?,due=?,lease=0
                                  WHERE id=? AND fence=? AND status='sending'""",
                (
                    status,
                    remote,
                    error,
                    self.now() if status == "accepted" else None,
                    self.now() + delay,
                    row["id"],
                    f,
                ),
            ).rowcount
            db.execute("UPDATE attempts SET result=? WHERE id=?", (status, aid))
            if changed and status == "accepted":
                if row["kind"] == "digest":
                    db.execute(
                        "INSERT OR REPLACE INTO digests VALUES(?,?,?)",
                        (row["channel"], snap["zone"], snap["until"]),
                    )
                if row["kind"] in ("first", "update"):
                    self.updates(db, row["obs"], self.now())
        return True

    def digest(self, force=False, preview=False):
        now = self.now()
        zone = self.cfg.get("timezone", "Asia/Shanghai")
        local = dt.datetime.fromtimestamp(now, ZoneInfo(zone))
        cutoff = local.replace(
            hour=self.cfg.get("digest_hour", 21), minute=0, second=0, microsecond=0
        )
        if not force and local < cutoff:
            cutoff -= dt.timedelta(days=1)
        until = now if force else cutoff.timestamp()
        day = dt.datetime.fromtimestamp(until, ZoneInfo(zone)).date().isoformat()
        results = []
        with self.store.tx() as db:
            for (ch,) in db.execute(
                "SELECT DISTINCT channel FROM subs WHERE status='active'"
            ).fetchall():
                last = db.execute(
                    "SELECT until FROM digests WHERE channel=? AND zone=?", (ch, zone)
                ).fetchone()
                since = (
                    last[0]
                    if last
                    else db.execute(
                        "SELECT min(since) FROM subs WHERE channel=?", (ch,)
                    ).fetchone()[0]
                )
                if since >= until:
                    continue
                if db.execute(
                    "SELECT 1 FROM outbox WHERE channel=? AND kind='digest' AND status IN ('pending','ready','unknown','sending')",
                    (ch,),
                ).fetchone():
                    continue
                rec = db.execute(
                    """SELECT DISTINCT o.object,o.body,o.seen FROM observations o JOIN matches m ON o.id=m.obs JOIN subs s ON m.sub=s.id
                WHERE s.channel=? AND s.status='active' AND o.ok AND o.seen>=? AND o.seen<? ORDER BY o.seen""",
                    (ch, since, until),
                )
                from .topics import cluster

                items = cluster([json.loads(r["body"]) for r in rec], self.cfg)
                snap = {
                    "date": day,
                    "zone": zone,
                    "since": since,
                    "until": until,
                    "items": items,
                    "gaps": [
                        dict(g)
                        for g in db.execute(
                            "SELECT DISTINCT g.* FROM gaps g JOIN subs s ON s.target=g.target WHERE s.channel=? AND g.end>=?",
                            (ch, since),
                        )
                    ],
                }
                results.append(snap)
                if not preview:
                    self.notice(
                        db, zone + "/" + day, ch, "digest", 0, None, now, now, snap
                    )
        return results
