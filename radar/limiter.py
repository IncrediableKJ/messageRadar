"""Coordinate HTTP 429 deadlines across poll, analysis and reconciliation workers."""

import threading
from urllib.parse import urlsplit
from .sources import Fault


class LimitedSources:
    def __init__(self, sources, store, now):
        self.inner = sources
        self.store = store
        self.now = now
        self.lock = threading.Lock()
        self.sems = {}
        self.raw = sources.get
        sources.get = self.get

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def get(self, uri, scope, headers=None):
        host = urlsplit(uri).hostname
        key = "limit:" + str(host) + ":" + scope
        with self.lock:
            sem = self.sems.setdefault(key, threading.BoundedSemaphore(2))
        with sem:
            rows = self.store.rows("SELECT v FROM meta WHERE k=?", (key,))
            wait = float(rows[0]["v"]) - self.now() if rows else 0
            if wait > 0:
                raise Fault(429, wait)
            try:
                return self.raw(uri, scope, headers)
            except Fault as exc:
                if exc.code == 429:
                    until = self.now() + max(2, exc.delay)
                    with self.store.tx() as db:
                        db.execute(
                            """INSERT INTO meta VALUES(?,?) ON CONFLICT(k) DO UPDATE SET
                                  v=max(cast(v as real),cast(excluded.v as real))""",
                            (key, str(until)),
                        )
                raise
