"""NGA public profile and author listing. Fail closed for unsupported HTML."""

import re
from urllib.parse import urljoin, urlsplit, parse_qs, urlencode
from html.parser import HTMLParser
from .sources import Fault, event

BASE = "https://bbs.nga.cn"


def decode(raw):
    return (
        raw.decode("utf-8")
        if b"charset=utf-8" in raw.lower()
        else raw.decode("gb18030", "replace")
    )


def public_ref(href):
    """Normalize an explicit public reply permalink; ignore non-reply and other hosts."""
    u = urlsplit(urljoin(BASE, href))
    if (
        u.scheme != "https"
        or u.hostname != "bbs.nga.cn"
        or u.path != "/read.php"
        or u.username
        or u.password
    ):
        return None
    q = parse_qs(u.query)
    pid = q.get("pid", [""])[0]
    if not pid:
        match = re.fullmatch(r"pid([0-9]+)(?:Anchor)?", u.fragment, re.I)
        pid = match[1] if match else ""
    if not re.fullmatch(r"[0-9]{1,20}", pid) or int(pid) <= 0:
        return None
    params = {"pid": pid}
    tid = q.get("tid", [""])[0]
    if re.fullmatch(r"[0-9]{1,20}", tid):
        params["tid"] = tid
    return {"pid": pid, "link": BASE + "/read.php?" + urlencode(params)}


def listing_refs(hrefs, author, number):
    refs = {}
    more = False
    for href in hrefs:
        ref = public_ref(href)
        if ref:
            refs.setdefault(ref["pid"], ref)
        u = urlsplit(urljoin(BASE, href))
        q = parse_qs(u.query)
        if (
            u.scheme == "https"
            and u.hostname == "bbs.nga.cn"
            and u.path == "/thread.php"
        ):
            if q.get("page", [""])[0] == str(number + 1) and q.get("authorid", [""])[
                0
            ] == str(author):
                more = True
    return list(refs.values()), str(number + 1) if more else ""


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)


def identity(src, name, scope):
    if not name.isdigit():
        raise ValueError("NGA target must be a numeric UID")
    raw, _ = src.get(BASE + "/nuke.php?func=ucp&uid=" + name, scope)
    match = re.search(r'__UCPUSER\s*=\s*\{\s*"uid"\s*:\s*(\d+)', decode(raw))
    if not match or match[1] != name:
        raise Fault("identity_unverified")
    return name


def listing(src, t, cursor):
    page = int(cursor or 1)
    if src.cfg.get("nga_session", {}).get("enabled"):
        from .nga_auth import session_call

        response = session_call(src.cfg, "list", uid=t["actor"], page=page)
        refs, next_page = response["refs"], response["next_page"]
    else:
        raw, _ = src.get(
            f"{BASE}/thread.php?authorid={t['actor']}&searchpost=1&page={page}",
            t["scope"],
        )
        s = decode(raw)
        if "你必须登录" in s or "后访问" in s and "[登录]" in s:
            raise Fault("login_required")
        if "没有权限" in s:
            raise Fault(403)
        links = Links()
        links.feed(s)
        refs, next_page = listing_refs(links.hrefs, t["actor"], page)
    if not refs:
        raise Fault("unrecognized_or_empty_listing")
    records = []
    for ref in refs:
        verified = public_ref(ref["link"])
        if not verified or verified["pid"] != ref["pid"]:
            raise Fault("invalid_post_ref")
        # The permalink itself must be readable anonymously. Never send
        # the authorized browser session to the public permalink reader.
        try:
            post = read_public(src, ref["pid"], verified["link"])
        except Fault as exc:
            if exc.code == "post_not_public":
                continue
            raise
        if post["author"] == t["actor"]:
            records.append(post)
    return records, next_page, {}


class PostHTML(HTMLParser):
    """Extract one identified post block, with author, timestamp and body from that block."""

    void = {
        "br",
        "hr",
        "img",
        "input",
        "meta",
        "link",
        "source",
        "wbr",
        "area",
        "base",
        "embed",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.posts = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        block, field = self.stack[-1][1:] if self.stack else (None, None)
        ident = d.get("id", "") or ""
        if re.fullmatch(r"post1?\d+", ident) and tag in ("tr", "table", "div"):
            block = {"content": [], "time": [], "uid": "", "pid": "", "postno": ""}
            self.posts.append(block)
            field = None
        if block is not None:
            if ident.startswith("postcontent"):
                field = "content"
            elif ident.startswith("postdate"):
                field = "time"
            if ident.startswith("postauthor") and d.get("href"):
                block["uid"] = parse_qs(urlsplit(d["href"]).query).get("uid", [""])[0]
            anchor = re.fullmatch(r"pid(\d+)Anchor", ident, re.I)
            if anchor:
                block["pid"] = anchor[1]
            href = d.get("href", "") or ""
            if href and (ident.startswith("pid") or ident.startswith("postnum")):
                q = parse_qs(urlsplit(href).query)
                if q.get("pid"):
                    block["pid"] = q["pid"][0]
            if tag == "br" and field:
                block[field].append("\n")
        if tag not in self.void:
            self.stack.append((tag, block, field))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, text):
        if self.stack:
            _, block, field = self.stack[-1]
            if block is not None and field:
                block[field].append(text)


def read_public(src, pid, permalink=None):
    if not pid.isdigit() or int(pid) <= 0:
        raise Fault("invalid_post_ref")
    uri = permalink or BASE + "/read.php?pid=" + pid
    raw, _ = src.get(uri, "public")
    s = decode(raw)
    if "你必须登录" in s or "后访问" in s and "[登录]" in s or "没有权限" in s:
        raise Fault("post_not_public")
    parser = PostHTML()
    parser.feed(s)
    for b in parser.posts:
        if b["pid"] != pid or not b["uid"].isdigit():
            continue
        text = "".join(b["content"]).strip()
        match = re.search(
            r"\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2}(?::\d{2})?", "".join(b["time"])
        )
        if not text or not match:
            continue
        from datetime import datetime
        from zoneinfo import ZoneInfo

        fmt = "%Y-%m-%d %H:%M:%S" if match[0].count(":") == 2 else "%Y-%m-%d %H:%M"
        published = (
            datetime.strptime(match[0], fmt)
            .replace(tzinfo=ZoneInfo("Asia/Shanghai"))
            .timestamp()
        )
        return event(
            "nga:pid:" + pid, b["uid"], text, uri, published, "reply", native=pid
        )
    raise Fault("public_post_identity_or_format_unverified")
