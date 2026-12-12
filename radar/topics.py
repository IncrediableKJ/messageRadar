"""Conservative topic reducer. Provenance is only merged on configured official links."""

import re
from urllib.parse import urlsplit, urlunsplit


def cluster(events, cfg):
    official = set(cfg.get("official_hosts", []))
    groups = {}
    for e in events:
        candidates = re.findall(r'https://[^\s<>"，。]+', e["text"])
        links = [e["link"], *candidates]
        origin = next((x for x in links if urlsplit(x).hostname in official), "")
        key = origin or e["link"] or e["key"]
        if origin:
            u = urlsplit(origin)
            key = urlunsplit((u.scheme, u.netloc, u.path.rstrip("/"), u.query, ""))
        g = groups.setdefault(
            key,
            {
                "link": key,
                "headline": e["text"].splitlines()[0] if e["text"] else "",
                "published": e["published"],
                "sources": [],
                "origins": [],
                "findings": [],
            },
        )
        if e["author"] not in g["sources"]:
            g["sources"].append(e["author"])
        original = key if origin else e["author"]
        if original not in g["origins"]:
            g["origins"].append(original)
        if re.search(r"实测|测评|benchmark|measured", e["text"], re.I):
            g["findings"].append({"text": e["text"][:500], "link": e["link"]})
        g["hot"] = (
            bool(origin and urlsplit(e["link"]).hostname in official)
            or len(g["origins"]) >= 2
            or g.get("hot", False)
        )
    return list(groups.values())
