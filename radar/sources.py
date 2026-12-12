"""Read-only official transports. Adapter state is serializable and source specific."""

import datetime as dt
import email.utils
import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse as url
import urllib.request as req
import xml.etree.ElementTree as ET


class Fault(Exception):
    def __init__(self, code, delay=0):
        super().__init__(str(code))
        self.code, self.delay = code, delay


class NoRedirect(req.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(uri, hosts, *, payload=None, headers=None, timeout=12):
    u = url.urlsplit(uri)
    if u.scheme != "https" or u.hostname not in hosts or u.username or u.password:
        raise ValueError("HTTPS destination must be explicitly approved")
    h = {"User-Agent": "PersonalInformationRadar/2.0", **(headers or {})}
    data = None
    if payload is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(payload).encode()
    try:
        with req.build_opener(NoRedirect()).open(
            req.Request(uri, data=data, headers=h), timeout=timeout
        ) as res:
            raw = res.read(4_000_001)
            if len(raw) > 4_000_000:
                raise Fault("response_too_large")
            return raw, dict(res.headers.items())
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return b"", {}
        retry = exc.headers.get("Retry-After", "")
        try:
            delay = (
                float(retry)
                if retry.isdigit()
                else email.utils.parsedate_to_datetime(retry).timestamp() - time.time()
            )
        except (ValueError, TypeError, OverflowError):
            delay = 0
        raise Fault(exc.code, max(delay, 0)) from None
    except (OSError, TimeoutError):
        raise Fault("transport") from None


def timestamp(raw):
    if not raw:
        return 0
    try:
        return dt.datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
    except ValueError:
        try:
            return email.utils.parsedate_to_datetime(raw).timestamp()
        except (TypeError, ValueError):
            return 0


def plain(body):
    return html.unescape(re.sub("<[^>]+>", " ", body)).strip()


def event(key, author, text, link, when, kind, parent="", native="", public=True):
    return dict(
        key=key,
        author=author,
        text=text,
        link=link,
        published=when,
        kind=kind,
        parent=parent,
        native=native or key,
        public=public,
    )


def bpost(p):
    uri = p["uri"]
    r = p.get("record", {})
    parent = r.get("reply", {}).get("parent", {}).get("uri", "")
    did = p["author"]["did"]
    return event(
        uri,
        did,
        r.get("text", ""),
        "https://bsky.app/profile/" + did + "/post/" + uri.rsplit("/", 1)[-1],
        timestamp(r.get("createdAt")),
        "reply" if parent else "post",
        parent,
    )


def mpost(p):
    return event(
        p.get("uri") or p["url"],
        p["account"]["id"],
        plain(p.get("content", "")),
        p.get("url") or p["uri"],
        timestamp(p.get("created_at")),
        "reply" if p.get("in_reply_to_id") else "post",
        str(p.get("in_reply_to_id") or ""),
        str(p["id"]),
        p["visibility"] == "public",
    )


class Sources:
    def __init__(self, config):
        self.cfg = config

    def get(self, uri, scope, headers=None):
        h = dict(headers or {})
        env = self.cfg.get("scopes", {}).get(scope, {})
        if scope != "public" and env and url.urlsplit(uri).hostname == env["host"]:
            h["Authorization"] = "Bearer " + os.environ[env["token_env"]]
        return request(uri, self.cfg["allowed_hosts"], headers=h)

    def api(self, uri, scope):
        raw, h = self.get(uri, scope)
        return json.loads(raw), h

    def bsky(self, method, scope, **query):
        return self.api(
            "https://public.api.bsky.app/xrpc/app.bsky."
            + method
            + "?"
            + url.urlencode(query),
            scope,
        )[0]

    def resolve(self, source, name, scope):
        if source == "nga":
            from .nga import identity

            return identity(self, name, scope)
        if source == "bluesky":
            who = name.rstrip("/").rsplit("/", 1)[-1].lstrip("@")
            return self.bsky("actor.getProfile", scope, actor=who)["did"]
        if source == "mastodon":
            base, _, user = name.rstrip("/").rpartition("/")
            if not base or not user.startswith("@"):
                raise ValueError("expected https://instance/@author")
            return self.api(
                base + "/api/v1/accounts/lookup?" + url.urlencode({"acct": user[1:]}),
                scope,
            )[0]["id"]
        if source == "feed":
            return name
        raise ValueError("unknown source")

    def page(self, t, cursor="", validators=None):
        source, scope, actor = t["source"], t["scope"], t["actor"]
        if source == "nga":
            from .nga import listing

            return listing(self, t, cursor)
        if source == "bluesky":
            q = dict(actor=actor, filter="posts_with_replies", limit=50)
            if cursor:
                q["cursor"] = cursor
            data = self.bsky("feed.getAuthorFeed", scope, **q)
            return (
                [
                    bpost(x["post"])
                    for x in data["feed"]
                    if not x.get("reason") and x["post"]["author"]["did"] == actor
                ],
                data.get("cursor", ""),
                {},
            )
        if source == "mastodon":
            base = t["name"].rsplit("/", 1)[0]
            q = {"limit": 40}
            if cursor:
                q["max_id"] = cursor
            data, h = self.api(
                base
                + "/api/v1/accounts/"
                + url.quote(actor, safe="")
                + "/statuses?"
                + url.urlencode(q),
                scope,
            )
            nextid = ""
            for part in (h.get("Link") or h.get("link", "")).split(","):
                if 'rel="next"' in part and "<" in part:
                    nextid = url.parse_qs(
                        url.urlsplit(part.split("<")[1].split(">")[0]).query
                    ).get("max_id", [""])[0]
            return (
                [
                    mpost(p)
                    for p in data
                    if not p.get("reblog") and p["account"]["id"] == actor
                ],
                nextid,
                {},
            )
        raw, h = self.get(t["name"], scope, validators or {})
        if not raw:
            return [], "", validators or {}
        if re.search(rb"<!\s*(DOCTYPE|ENTITY)", raw, re.I):
            raise ValueError("unsupported XML declaration")
        root = ET.fromstring(raw)
        entries = []
        for node in root.iter():
            if node.tag.split("}")[-1] not in ("item", "entry"):
                continue
            fields = {x.tag.split("}")[-1]: x for x in node}

            def val(k):
                return "".join(fields[k].itertext()).strip() if k in fields else ""

            link = next(
                (
                    x.get("href") or x.text or ""
                    for x in node
                    if x.tag.split("}")[-1] == "link"
                    and x.get("rel", "alternate") == "alternate"
                ),
                "",
            )
            link = url.urljoin(t["name"], link) if link else ""
            title = val("title")
            weak = not (val("id") or val("guid") or link)
            key = (
                val("id")
                or val("guid")
                or link
                or hashlib.sha256((title + val("pubDate")).encode()).hexdigest()
            )
            entries.append(
                event(
                    "feed:" + t["name"] + "#" + key,
                    t["name"],
                    title
                    + "\n"
                    + plain(val("summary") or val("description") or val("content")),
                    link,
                    timestamp(val("published") or val("pubDate") or val("updated")),
                    "article",
                )
                | {"weak": weak}
            )
        checks = {}
        if h.get("ETag"):
            checks["If-None-Match"] = h["ETag"]
        if h.get("Last-Modified"):
            checks["If-Modified-Since"] = h["Last-Modified"]
        return entries, "", checks

    def context(self, t, ref):
        if t["source"] == "bluesky":
            node = self.bsky(
                "feed.getPostThread", t["scope"], uri=ref, depth=0, parentHeight=0
            )["thread"]
            if "post" not in node:
                raise Fault(404)
            return bpost(node["post"])
        if t["source"] == "mastodon":
            data, _ = self.api(
                t["name"].rsplit("/", 1)[0]
                + "/api/v1/statuses/"
                + url.quote(ref, safe=""),
                t["scope"],
            )
            return mpost(data)
        raise Fault(404)
