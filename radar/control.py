"""Shared application operations for management clients."""


def subscriptions(app):
    return app.store.rows(
        """SELECT s.*,t.name,t.actor,t.source,t.verified,t.error,t.last_ok,t.due,
        l.display_name AS user_label FROM subs s JOIN targets t ON t.id=s.target
        LEFT JOIN labels l ON l.uid=cast(t.id as text) ORDER BY s.id"""
    )


def add_subscription(
    app,
    source,
    name,
    topic="person",
    channel="inbox",
    instant=False,
    label=None,
    scope="public",
):
    target = app.target(source, name, scope)
    result = app.subscribe(target, topic, channel, instant)
    if label:
        with app.store.tx() as db:
            db.execute(
                "INSERT OR REPLACE INTO labels VALUES(?,?)",
                (str(target["id"]), label),
            )
    return result


def set_status(app, sub_id, action):
    if action not in {"pause", "resume"}:
        raise ValueError("unknown action")
    with app.store.tx() as db:
        row = db.execute(
            "SELECT s.*,t.verified FROM subs s JOIN targets t ON t.id=s.target WHERE s.id=?",
            (sub_id,),
        ).fetchone()
        if row is None:
            raise ValueError("unknown subscription")
        status = (
            "paused"
            if action == "pause"
            else (
                "active" if row["topic"] != "person" or row["verified"] else "pending"
            )
        )
        if row["status"] != status:
            db.execute(
                "UPDATE subs SET status=?,since=? WHERE id=?",
                (status, app.now(), sub_id),
            )
            db.execute(
                "INSERT INTO audit VALUES(?,?,?)", (app.now(), action, str(sub_id))
            )
            if action == "pause":
                db.execute("DELETE FROM matches WHERE sub=?", (sub_id,))
        return {"id": sub_id, "status": status}


def schedule_sync(app, sub_id):
    """Ask the existing worker to collect now, preserving its current lease."""
    with app.store.tx() as db:
        row = db.execute(
            "SELECT target,status FROM subs WHERE id=?", (sub_id,)
        ).fetchone()
        if not row:
            raise ValueError("unknown subscription")
        if row["status"] != "active":
            raise ValueError("only active subscriptions can sync")
        db.execute(
            "UPDATE targets SET due=min(due,?) WHERE id=?", (app.now(), row["target"])
        )
        return {"queued": True, "id": sub_id}
