"""Durable state. Each writer holds SQLite only for local work."""

import json
import sqlite3
import time
from contextlib import contextmanager, closing
from pathlib import Path


def pack(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY,v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS targets(id INTEGER PRIMARY KEY,source TEXT,name TEXT,scope TEXT,actor TEXT,
 verified INTEGER DEFAULT 0,proof TEXT DEFAULT '{}',state TEXT DEFAULT '{}',due REAL DEFAULT 0,
 fence INTEGER DEFAULT 0,lease REAL DEFAULT 0,last_ok REAL,error TEXT,failures INTEGER DEFAULT 0,
 UNIQUE(source,name,scope));
CREATE TABLE IF NOT EXISTS subs(id INTEGER PRIMARY KEY, target INTEGER REFERENCES targets,
 topic TEXT,channel TEXT,status TEXT,since REAL,instant INTEGER, UNIQUE(target,topic,channel));
CREATE TABLE IF NOT EXISTS objects(id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS observations(id INTEGER PRIMARY KEY,target INTEGER REFERENCES targets,
 object TEXT REFERENCES objects,revision INTEGER,body TEXT,seen REAL,ok INTEGER DEFAULT 1,
 UNIQUE(target,object));
CREATE TABLE IF NOT EXISTS versions(obs INTEGER REFERENCES observations,revision INTEGER,body TEXT,
 PRIMARY KEY(obs,revision));
CREATE TABLE IF NOT EXISTS matches(sub INTEGER REFERENCES subs,obs INTEGER REFERENCES observations,
 PRIMARY KEY(sub,obs));
CREATE TABLE IF NOT EXISTS jobs(obs INTEGER PRIMARY KEY REFERENCES observations,due REAL,fence INTEGER DEFAULT 0,
 lease REAL DEFAULT 0,attempt INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS analyses(obs INTEGER PRIMARY KEY REFERENCES observations,rev INTEGER,result TEXT);
CREATE TABLE IF NOT EXISTS deps(obs INTEGER REFERENCES observations,parent INTEGER REFERENCES observations,
 rev INTEGER,PRIMARY KEY(obs,parent));
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY,key TEXT UNIQUE,object TEXT,channel TEXT,kind TEXT,
 ordinal INTEGER,obs INTEGER,created REAL,due REAL,status TEXT,snapshot TEXT,attempt INTEGER DEFAULT 0,
 fence INTEGER DEFAULT 0,lease REAL DEFAULT 0,accepted REAL,remote TEXT,error TEXT);
CREATE INDEX IF NOT EXISTS out_due ON outbox(status,due);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY,notice INTEGER,started REAL,result TEXT);
CREATE TABLE IF NOT EXISTS gaps(id INTEGER PRIMARY KEY,target INTEGER,start REAL,end REAL,reason TEXT);
CREATE TABLE IF NOT EXISTS usage(id TEXT PRIMARY KEY,day TEXT,model TEXT,reserved INTEGER,charged INTEGER,
 input INTEGER,output INTEGER,state TEXT);
CREATE TABLE IF NOT EXISTS digests(channel TEXT,zone TEXT,until REAL,PRIMARY KEY(channel,zone));
CREATE TABLE IF NOT EXISTS model_cache(cache_key TEXT PRIMARY KEY,result TEXT);
CREATE TABLE IF NOT EXISTS labels(uid TEXT PRIMARY KEY,display_name TEXT);
CREATE TABLE IF NOT EXISTS context_cache(target INTEGER,ref TEXT,obs INTEGER,next_check REAL,status TEXT,PRIMARY KEY(target,ref));
CREATE TABLE IF NOT EXISTS sweeps(target INTEGER PRIMARY KEY,cursor TEXT,started REAL,due REAL);
CREATE TABLE IF NOT EXISTS audit(ts REAL,action TEXT,detail TEXT);
"""


class Store:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO meta VALUES('schema','1')")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=8, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def tx(self):
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def rows(self, sql, args=()):
        with closing(self.connect()) as db:
            return [dict(r) for r in db.execute(sql, args)]

    def backup(self, path):
        dest = Path(path).resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb"):
            pass
        with closing(self.connect()) as src, closing(sqlite3.connect(dest)) as out:
            src.backup(out)
            if out.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("backup integrity check failed")
        return str(dest)


def restore(src, dest):
    src = Path(src).resolve(strict=True)
    dest = Path(dest).resolve()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("xb"):
        pass
    with (
        closing(sqlite3.connect(src.as_uri() + "?mode=ro", uri=True)) as old,
        closing(sqlite3.connect(dest)) as db,
    ):
        old.backup(db)
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("invalid snapshot")
        db.execute("INSERT OR REPLACE INTO meta VALUES('frozen','1')")
        db.execute(
            "INSERT INTO audit VALUES(?,?,?)",
            (time.time(), "restore", "external delivery frozen"),
        )
        db.commit()
    return str(dest)
