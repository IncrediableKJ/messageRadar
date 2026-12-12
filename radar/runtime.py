import datetime as dt
import logging
import threading


def serve(app, stop):
    def lane(name, action, idle):
        while not stop.is_set():
            try:
                worked = action()
            except Exception as e:
                logging.error("%s worker: %s", name, type(e).__name__)
                worked = False
            stop.wait(0.02 if worked else idle)

    def maintenance():
        now = app.now()
        today = dt.datetime.fromtimestamp(now, dt.UTC).date().isoformat()
        store = app.store
        path = store.path.parent / "backups" / (today + ".sqlite")
        if not path.exists():
            store.backup(path)
        for old in path.parent.glob("????-??-??.sqlite"):
            if now - old.stat().st_mtime > 86400 * app.cfg.get("backup_days", 7):
                old.unlink()
        app.digest()
        with store.tx() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES('heartbeat',?)", (str(now),))
        return False

    workers = [
        ("poll", app.sync, 1),
        ("poll-2", app.sync, 1),
        ("reconcile", app.reconcile, 10),
        ("analysis", app.analyze, 0.3),
        ("delivery", app.send, 0.15),
        ("maintenance", maintenance, 10),
    ]
    threads = [threading.Thread(target=lane, args=w, name=w[0]) for w in workers]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
