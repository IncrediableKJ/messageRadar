"""Score independently supplied annotations; synthetic cases have separate denominators."""

from .analysis import evaluate


def score(app, cases):
    groups = {}
    errors = []
    for c in cases:
        kind = "reviewed" if c.get("human_reviewed") is True else "fixture"
        g = groups.setdefault(
            kind,
            dict(
                cases=0,
                assertions=0,
                correct=0,
                required=0,
                found=0,
                evidence=0,
                valid_evidence=0,
                ambiguous=0,
                abstained=0,
                blocking_errors=0,
            ),
        )
        g["cases"] += 1
        e = c["event"]
        ctx = c.get("contexts", [])
        answer = evaluate(e, ctx, app.cfg)
        text = {obj["key"]: obj["text"] for obj in [e, *ctx]}
        vals = {
            (x["field"], x["value"])
            for x in answer["claims"]
            if x["field"] in ("action", "entity")
        }
        expected = {tuple(x) for x in c["required"]}
        extra = vals - expected
        g["assertions"] += len(vals)
        g["correct"] += len(vals & expected)
        g["required"] += len(expected)
        g["found"] += len(vals & expected)
        g["evidence"] += len(answer["claims"])
        g["valid_evidence"] += sum(
            bool(x["quote"]) and x["quote"] in text.get(x["source"], "")
            for x in answer["claims"]
        )
        if c.get("ambiguous"):
            g["ambiguous"] += 1
            g["abstained"] += not any(field == "entity" for field, _ in vals)
        forbidden = {tuple(x) for x in c.get("forbidden", [])}
        g["blocking_errors"] += len(vals & forbidden)
        if expected - vals or extra or vals & forbidden:
            errors.append(
                {
                    "case": c["id"],
                    "missing": sorted(expected - vals),
                    "extra": sorted(extra),
                    "forbidden": sorted(vals & forbidden),
                }
            )
    for g in groups.values():
        for key, a, b in [
            ("precision", "correct", "assertions"),
            ("recall", "found", "required"),
            ("evidence_validity", "valid_evidence", "evidence"),
            ("abstention", "abstained", "ambiguous"),
        ]:
            g[key] = g[a] / g[b] if g[b] else None
    reviewed = groups.get("reviewed", {})
    return {
        "route": "rules",
        "groups": groups,
        "errors": errors,
        "reviewed_sample_gate": reviewed.get("cases", 0) >= 100,
    }
