from pathlib import Path
import tempfile
from .engine import Radar
from .sources import event, Fault


class Clock:
    def __init__(self):
        self.t = 1800000000

    def __call__(self):
        return self.t


class ReplaySource:
    def __init__(self, clock):
        self.clock = clock
        self.start = clock()

    def resolve(self, *args):
        return "author"

    def page(self, t, cursor="", validators=None):
        seq = list(range(5, 0, -1))
        start = int(cursor or 0)
        return (
            [
                event(
                    f"r{i}",
                    "author",
                    "上午减了一半" if i == 3 else "收到",
                    f"https://example.org/r{i}",
                    self.start + i,
                    "reply",
                    "p3" if i == 3 else "",
                )
                for i in seq[start : start + 2]
            ],
            str(start + 2) if start + 2 < 5 else "",
            {},
        )

    def context(self, t, ref):
        if self.clock() < self.start + 75:
            raise Fault(404)
        return event(
            "p3",
            "other",
            "甲公司这只还持有吗？",
            "https://example.org/p3",
            self.start - 1,
            "post",
        )


def replay(dest=None):
    path = (
        Path(dest)
        if dest
        else Path(tempfile.mkdtemp(prefix="radar-replay-")) / "replay.db"
    )
    if path.exists():
        raise ValueError("replay requires a new isolated database")
    clk = Clock()
    cfg = {"database": str(path), "channels": {"inbox": {"type": "inbox"}}, "jitter": 0}
    src = ReplaySource(clk)
    a = Radar(cfg, src, clk)
    t = a.target("replay", "author", "public")
    proof = a.probe(t, ["r1", "r2", "r3", "r4", "r5"])
    t = a.target("replay", "author", "public")
    a.subscribe(t, "person", "inbox")
    clk.t += 5
    a.sync()
    for second in range(400):
        clk.t += 1
        if second == 40:
            a = Radar(cfg, src, clk)
        while a.analyze():
            pass
        while a.send():
            pass
    a.sync(t["id"])
    counts = {
        r["kind"]: r["n"]
        for r in a.store.rows(
            "SELECT kind,count(*) n FROM outbox WHERE status='accepted' GROUP BY kind"
        )
    }
    result = {
        "execution": "offline",
        "database": str(path),
        "verified": proof,
        "replies": len(
            a.store.rows("SELECT * FROM observations WHERE object LIKE 'r%'")
        ),
        "first": counts.get("first", 0),
        "updates": counts.get("update", 0),
    }
    if (result["replies"], result["first"], result["updates"]) != (5, 5, 1):
        raise RuntimeError(result)
    return result
