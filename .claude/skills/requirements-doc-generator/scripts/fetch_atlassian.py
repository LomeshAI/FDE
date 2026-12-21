#!/usr/bin/env python3
"""
Fetch requirement source material from JIRA / Confluence Cloud via REST and
print it as Markdown. Fallback for when no Atlassian MCP server is connected.

Environment:
  ATLASSIAN_BASE_URL   https://your-site.atlassian.net
  ATLASSIAN_EMAIL      account email
  ATLASSIAN_API_TOKEN  API token

Usage:
  python fetch_atlassian.py jira ABC-123 [-o out.md]
  python fetch_atlassian.py jql "project = ABC AND labels = x" [-o out.md]
  python fetch_atlassian.py confluence 123456789 [-o out.md]
  python fetch_atlassian.py confluence-search "Page title words" [-o out.md]

Standard library only.
"""

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

ISSUE_FIELDS = ",".join([
    "summary", "description", "issuetype", "priority", "status", "labels",
    "components", "fixVersions", "parent", "subtasks", "issuelinks", "comment",
])
MAX_CHILDREN = 50


# ---------------------------------------------------------------- HTTP

def _env(name):
    val = os.environ.get(name, "").strip()
    if not val:
        sys.exit(f"Missing environment variable {name}. See the script header for setup.")
    return val


BASE = None
AUTH = None


def _init():
    global BASE, AUTH
    BASE = _env("ATLASSIAN_BASE_URL").rstrip("/")
    token = f"{_env('ATLASSIAN_EMAIL')}:{_env('ATLASSIAN_API_TOKEN')}"
    AUTH = "Basic " + base64.b64encode(token.encode()).decode()


def get(path, params=None):
    url = BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": AUTH, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code} for {path}: {body}") from None


# ---------------------------------------------------------------- JIRA

def search_jql(jql, limit=MAX_CHILDREN):
    params = {"jql": jql, "fields": ISSUE_FIELDS, "maxResults": limit}
    try:  # newer Cloud endpoint
        data = get("/rest/api/2/search/jql", params)
    except RuntimeError:
        data = get("/rest/api/2/search", params)
    return data.get("issues", [])


def issue_md(issue, heading="##", with_comments=True):
    f = issue.get("fields", {})
    name = lambda x: (x or {}).get("name", "")
    lines = [f"{heading} {issue['key']}: {f.get('summary', '')}", ""]
    meta = [
        ("Type", name(f.get("issuetype"))), ("Status", name(f.get("status"))),
        ("Priority", name(f.get("priority"))), ("Labels", ", ".join(f.get("labels") or [])),
        ("Components", ", ".join(c["name"] for c in f.get("components") or [])),
        ("Fix versions", ", ".join(v["name"] for v in f.get("fixVersions") or [])),
        ("Parent", (f.get("parent") or {}).get("key", "")),
    ]
    lines += [f"- **{k}:** {v}" for k, v in meta if v]
    lines += ["", "**Description**", "", (f.get("description") or "_(none)_").strip(), ""]
    if with_comments:
        comments = (f.get("comment") or {}).get("comments", [])
        if comments:
            lines += ["**Comments (oldest first)**", ""]
            for c in comments:
                who = (c.get("author") or {}).get("displayName", "unknown")
                when = (c.get("created") or "")[:10]
                lines += [f"- _{who}, {when}:_ {c.get('body', '').strip()}"]
            lines.append("")
    return "\n".join(lines)


def fetch_jira(key):
    issue = get(f"/rest/api/2/issue/{key}", {"fields": ISSUE_FIELDS})
    out = [f"# Source: JIRA {key}", "", issue_md(issue)]
    f = issue["fields"]

    children = search_jql(f'parent = "{key}"')
    if not children and name_of(f.get("issuetype")) == "Epic":
        try:
            children = search_jql(f'"Epic Link" = "{key}"')
        except RuntimeError:
            pass
    if children:
        out.append(f"## Child issues ({len(children)}{'+, capped' if len(children) >= MAX_CHILDREN else ''})\n")
        out += [issue_md(c, "###") for c in children]

    links = f.get("issuelinks") or []
    if links:
        out.append("## Linked issues (one level)\n")
        for ln in links:
            other = ln.get("outwardIssue") or ln.get("inwardIssue")
            rel = ln["type"]["outward"] if "outwardIssue" in ln else ln["type"]["inward"]
            try:
                li = get(f"/rest/api/2/issue/{other['key']}", {"fields": "summary,description,status,issuetype"})
                out.append(f"_Relationship: {rel}_\n")
                out.append(issue_md(li, "###", with_comments=False))
            except RuntimeError as e:
                out.append(f"- {other['key']} ({rel}): could not read: {e}\n")

    try:
        remote = get(f"/rest/api/2/issue/{key}/remotelink")
        pages = [r for r in remote if "confluence" in json.dumps(r).lower()]
        for r in pages:
            m = re.search(r"pageId=(\d+)|/pages/(\d+)", r.get("object", {}).get("url", ""))
            if m:
                out.append(fetch_confluence(m.group(1) or m.group(2), heading="##"))
    except RuntimeError:
        pass
    return "\n".join(out)


def name_of(x):
    return (x or {}).get("name", "")


def fetch_jql(jql):
    issues = search_jql(jql)
    out = [f"# Source: JQL `{jql}` ({len(issues)} issues)", ""]
    out += [issue_md(i) for i in issues]
    return "\n".join(out)


# ---------------------------------------------------------------- Confluence

class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "li", "table"}

    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("- ")
        if re.fullmatch(r"h[1-6]", tag):
            self.parts.append("#" * (int(tag[1]) + 2) + " ")
        if tag in ("td", "th"):
            self.parts.append(" | ")

    def handle_data(self, data):
        self.parts.append(data)

    def text(self):
        return re.sub(r"\n{3,}", "\n\n", "".join(self.parts)).strip()


def html_to_text(html):
    p = _Text()
    p.feed(html or "")
    return p.text()


def fetch_confluence(page_id, heading="#"):
    page = get(f"/wiki/rest/api/content/{page_id}", {"expand": "body.storage,version,space"})
    title = page.get("title", "")
    space = (page.get("space") or {}).get("key", "")
    ver = (page.get("version") or {}).get("number", "")
    body = html_to_text(page.get("body", {}).get("storage", {}).get("value", ""))
    return f"{heading} Source: Confluence \"{title}\" (space {space}, id {page_id}, v{ver})\n\n{body}\n"


def confluence_search(text):
    cql = f'type = page AND (title ~ "{text}" OR text ~ "{text}")'
    data = get("/wiki/rest/api/search", {"cql": cql, "limit": 10})
    results = data.get("results", [])
    if not results:
        return f"No Confluence pages found for: {text}"
    lines = [f"# Confluence search: {text}", ""]
    for r in results:
        c = r.get("content", {})
        lines.append(f"- {c.get('title', r.get('title'))} (id {c.get('id', '')})")
    lines += ["", "Pass the chosen id to: fetch_atlassian.py confluence <id>"]
    return "\n".join(lines)


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["jira", "jql", "confluence", "confluence-search"])
    ap.add_argument("target")
    ap.add_argument("-o", "--output", help="write Markdown to this file instead of stdout")
    args = ap.parse_args()

    _init()
    try:
        md = {
            "jira": fetch_jira, "jql": fetch_jql,
            "confluence": fetch_confluence, "confluence-search": confluence_search,
        }[args.kind](args.target)
    except RuntimeError as e:
        sys.exit(f"Error: {e}")

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(md)
        print(f"Wrote {args.output}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(md)


if __name__ == "__main__":
    main()
