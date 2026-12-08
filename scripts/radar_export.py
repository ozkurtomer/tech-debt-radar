#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tech-debt-radar exporter
========================

Opens tracker tickets for selected items of a radar_scan.py JSON report, on
GitHub Issues or Jira. Standard library only. Python 3.8+.

It is a dry run unless you pass --create: by default it prints what it would
open. Each ticket carries the item's fingerprint, so running it again never
opens a duplicate (closed tickets count too, so a closed won't-fix stays closed).

    # GitHub Issues (token from GITHUB_TOKEN or GH_TOKEN)
    python3 radar_export.py radar.json --github OWNER/REPO --ids TDR-001,TDR-004 --create
    python3 radar_export.py radar.json --github OWNER/REPO --min-priority critical --assign --create

    # Jira Cloud (JIRA_EMAIL + JIRA_API_TOKEN) or Jira Server/Data Center (JIRA_PAT)
    python3 radar_export.py radar.json --jira-url https://acme.atlassian.net --jira-project DEBT --top 5 --create

Exit codes: 0 = success (or dry run), 1 = some tickets failed, 2 = invalid arguments.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

PRIORITY_ORDER = ["critical", "high", "medium", "low"]
BUCKET_LABELS = {
    "fix_now": "Fix now",
    "schedule": "Schedule",
    "remove_candidate": "Removal candidate",
    "monitor": "Monitor",
}
HOMEPAGE = "https://github.com/ozkurtomer/tech-debt-radar"
JIRA_PRIORITY = {"critical": "Highest", "high": "High", "medium": "Medium", "low": "Low"}
USER_AGENT = "tech-debt-radar-export"


def eprint(*args):
    print(*args, file=sys.stderr)


def fp_marker(fp):
    return "<!-- tech-debt-radar:fp=%s -->" % fp


def age_text(days):
    if days is None:
        return "unknown"
    if days < 60:
        return "%d days" % days
    if days < 730:
        return "%d months" % (days // 30)
    return "%.1f years" % (days / 365.0)


def select_items(report, args):
    items = report.get("items") or []
    if args.ids:
        wanted = [i.strip().upper() for i in args.ids.split(",") if i.strip()]
        by_id = {it["id"]: it for it in items}
        missing = [i for i in wanted if i not in by_id]
        if missing:
            eprint("warning: not in the report: %s" % ", ".join(missing))
        items = [by_id[i] for i in wanted if i in by_id]
    else:
        limit = PRIORITY_ORDER.index(args.min_priority)
        items = [it for it in items if PRIORITY_ORDER.index(it["priority"]) <= limit]
    if args.bucket:
        items = [it for it in items if it["bucket"] in args.bucket]
    if args.top:
        items = items[: args.top]
    return items


def title_for(it):
    note = (it.get("text") or "").strip() or "empty note"
    if len(note) > 80:
        note = note[:77] + "..."
    return "[tech debt] %s in %s: %s" % (it["tag"], os.path.basename(it["file"]), note)


def link_for(args, it):
    if not args.link_base:
        return None
    return "%s/%s#L%d" % (args.link_base.rstrip("/"), it["file"], it["line"])


def body_markdown(it, args):
    g = it.get("git") or {}
    own = it.get("ownership") or {}
    loc = "`%s:%d`" % (it["file"], it["line"])
    link = link_for(args, it)
    if link:
        loc = "[%s](%s)" % (loc, link)
    lines = [
        "**%s** · score **%d/100** · %s · %s" % (it["priority"].capitalize(), it["score"], it["tag"],
                                               BUCKET_LABELS.get(it["bucket"], it["bucket"])),
        "",
        "**Where:** %s" % loc,
        "**Note:** %s" % ((it.get("text") or "").strip() or "_(empty)_"),
        "**Age:** %s%s" % (age_text(g.get("age_days")),
                           " (added by %s in `%s`)" % (g["author"], g["commit"]) if g.get("author") and g.get("commit") else ""),
    ]
    if g.get("file_commits_window") is not None:
        lines.append("**File activity:** %s commits, %s bug-fix commits in the churn window%s" % (
            g.get("file_commits_window") or 0, g.get("file_fix_commits_window") or 0,
            " (hotspot)" if g.get("hotspot") else ""))
    if it.get("domains"):
        lines.append("**Impact:** %s" % ", ".join(it["domains"]))
    if it.get("tickets"):
        lines.append("**Referenced tickets:** %s" % ", ".join(it["tickets"]))
    if own.get("suggested"):
        lines.append("**Suggested owner:** %s (from %s)" % (own["suggested"], own.get("source")))
    lines += ["", "### Why it scored this way", ""]
    lines += ["- %s" % r for r in it.get("reasons", [])] or ["- (no reasons recorded)"]
    if it.get("signals"):
        lines += ["", "Signals: %s" % ", ".join("`%s`" % s for s in it["signals"])]
    lines += [
        "",
        "### Done when",
        "",
        "- [ ] The underlying problem is fixed, or the note is deleted because it no longer applies.",
        "- [ ] The %s comment is removed from `%s`." % (it["tag"], it["file"]),
        "",
        "<sub>Opened by [tech-debt-radar](%s) from item %s.</sub>" % (HOMEPAGE, it["id"]),
        fp_marker(it.get("fingerprint") or "%s-%d" % (it["file"], it["line"])),
    ]
    return "\n".join(lines)


def body_jira(it, args):
    # Jira wiki markup (REST API v2 accepts plain strings).
    md = body_markdown(it, args)
    md = re.sub(r"\*\*(.+?)\*\*", r"*\1*", md)
    md = re.sub(r"`([^`]+)`", r"{{\1}}", md)
    md = re.sub(r"\[(\{\{.+?\}\})\]\((.+?)\)", r"[\1|\2]", md)
    md = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"[\1|\2]", md)
    md = md.replace("### ", "h3. ").replace("- [ ] ", "* ").replace("<sub>", "").replace("</sub>", "")
    md = re.sub(r"^- ", "* ", md, flags=re.M)
    md = re.sub(r"<!-- .*? -->", "", md)
    return md.strip()


def http(method, url, headers, payload=None, timeout=30):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", USER_AGENT)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"message": raw[:300]}


# ---------------------------------------------------------------------------
# GitHub
# ---------------------------------------------------------------------------


class GitHub(object):
    def __init__(self, repo, token, api):
        self.repo = repo
        self.api = api.rstrip("/")
        self.headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            self.headers["Authorization"] = "Bearer " + token

    def existing_fingerprints(self, label):
        found = {}
        for page in range(1, 21):
            url = "%s/repos/%s/issues?state=all&per_page=100&page=%d&labels=%s" % (
                self.api, self.repo, page, urllib.parse.quote(label))
            status, data = http("GET", url, self.headers)
            if status != 200 or not isinstance(data, list):
                break
            for issue in data:
                for fp in re.findall(r"tech-debt-radar:fp=([0-9a-zA-Z_.:\-]+)", issue.get("body") or ""):
                    found[fp] = issue.get("html_url")
            if len(data) < 100:
                break
        return found

    def ensure_labels(self, labels):
        colors = {"tech-debt": "5319e7", "priority:critical": "b60205", "priority:high": "d93f0b",
                  "priority:medium": "fbca04", "priority:low": "c5def5"}
        for name in labels:
            status, _ = http("GET", "%s/repos/%s/labels/%s" % (self.api, self.repo, urllib.parse.quote(name, safe="")),
                             self.headers)
            if status == 404:
                http("POST", "%s/repos/%s/labels" % (self.api, self.repo), self.headers,
                     {"name": name, "color": colors.get(name, "ededed"), "description": "Created by tech-debt-radar"})

    def create(self, title, body, labels, assignees):
        payload = {"title": title, "body": body, "labels": labels}
        if assignees:
            payload["assignees"] = assignees
        status, data = http("POST", "%s/repos/%s/issues" % (self.api, self.repo), self.headers, payload)
        if status == 422 and assignees:
            # assignee without access to the repo: open it unassigned rather than fail
            payload.pop("assignees")
            status, data = http("POST", "%s/repos/%s/issues" % (self.api, self.repo), self.headers, payload)
        if status not in (200, 201):
            raise RuntimeError("GitHub API %s: %s" % (status, (data or {}).get("message")))
        return data["html_url"]


def github_login(it):
    """Return a GitHub login if the suggested owner looks like one (@user, not @org/team)."""
    own = it.get("ownership") or {}
    candidates = [own.get("note_owner")] + list(own.get("codeowners") or [])
    for c in candidates:
        if not c:
            continue
        c = c.strip()
        if c.startswith("@") and "/" not in c:
            return c[1:]
        if c == own.get("note_owner") and re.match(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$", c):
            return c
    return None


# ---------------------------------------------------------------------------
# Jira
# ---------------------------------------------------------------------------


class Jira(object):
    def __init__(self, base, project, issue_type):
        self.base = base.rstrip("/")
        self.project = project
        self.issue_type = issue_type
        self.headers = {"Accept": "application/json"}
        email, token, pat = os.environ.get("JIRA_EMAIL"), os.environ.get("JIRA_API_TOKEN"), os.environ.get("JIRA_PAT")
        if email and token:
            raw = ("%s:%s" % (email, token)).encode("utf-8")
            self.headers["Authorization"] = "Basic " + base64.b64encode(raw).decode("ascii")
        elif pat:
            self.headers["Authorization"] = "Bearer " + pat
        else:
            self.headers = None

    def exists(self, fp):
        jql = 'project = "%s" AND labels = "tdr-%s"' % (self.project, fp)
        status, data = http("POST", self.base + "/rest/api/3/search/jql", self.headers,
                            {"jql": jql, "maxResults": 1, "fields": ["key"]})
        if status in (404, 405, 410):
            q = urllib.parse.urlencode({"jql": jql, "maxResults": 1, "fields": "key"})
            status, data = http("GET", self.base + "/rest/api/2/search?" + q, self.headers)
        if status == 200 and data and data.get("issues"):
            return "%s/browse/%s" % (self.base, data["issues"][0]["key"])
        return None

    def create(self, it, title, body, extra_labels, set_priority):
        fields = {
            "project": {"key": self.project},
            "summary": title[:250],
            "description": body,
            "issuetype": {"name": self.issue_type},
            "labels": ["tech-debt", "tdr-%s" % it.get("fingerprint")] + extra_labels,
        }
        if set_priority:
            fields["priority"] = {"name": JIRA_PRIORITY[it["priority"]]}
        status, data = http("POST", self.base + "/rest/api/2/issue", self.headers, {"fields": fields})
        if status == 400 and set_priority:
            fields.pop("priority")  # priority field not on this screen
            status, data = http("POST", self.base + "/rest/api/2/issue", self.headers, {"fields": fields})
        if status not in (200, 201):
            raise RuntimeError("Jira API %s: %s" % (status, json.dumps(data)[:300]))
        return "%s/browse/%s" % (self.base, data["key"])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser():
    p = argparse.ArgumentParser(prog="radar_export.py",
                                description="Open GitHub Issues or Jira tickets for tech-debt-radar items.")
    p.add_argument("report", help="JSON report from radar_scan.py --format json")
    target = p.add_argument_group("target (pick one)")
    target.add_argument("--github", metavar="OWNER/REPO", help="open GitHub issues in this repository")
    target.add_argument("--github-api", default=os.environ.get("GITHUB_API_URL", "https://api.github.com"),
                        help="GitHub API URL (GitHub Enterprise Server: https://HOST/api/v3)")
    target.add_argument("--jira-url", metavar="URL", help="Jira base URL, e.g. https://acme.atlassian.net")
    target.add_argument("--jira-project", metavar="KEY", help="Jira project key")
    target.add_argument("--jira-issue-type", default="Task", help="Jira issue type (default Task)")
    target.add_argument("--jira-priority", action="store_true", help="map radar priority to the Jira priority field")
    sel = p.add_argument_group("which items")
    sel.add_argument("--ids", help="comma-separated item IDs, e.g. TDR-001,TDR-004 (overrides --min-priority)")
    sel.add_argument("--min-priority", choices=PRIORITY_ORDER, default="high",
                     help="export items at or above this priority (default high)")
    sel.add_argument("--bucket", action="append", choices=list(BUCKET_LABELS), help="only this bucket (repeatable)")
    sel.add_argument("--top", type=int, default=10, help="at most N tickets per run (default 10, 0 = no limit)")
    p.add_argument("--label", action="append", default=[], help="extra label (repeatable)")
    p.add_argument("--assign", action="store_true",
                   help="GitHub: assign the suggested owner when it is a GitHub login (@user)")
    p.add_argument("--link-base", help="link locations, e.g. https://github.com/OWNER/REPO/blob/main")
    p.add_argument("--create", action="store_true", help="really open tickets (default is a dry run)")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if bool(args.github) == bool(args.jira_url):
        eprint("error: choose exactly one target: --github OWNER/REPO or --jira-url URL")
        return 2
    if args.jira_url and not args.jira_project:
        eprint("error: --jira-url needs --jira-project")
        return 2
    try:
        with open(args.report, "r", encoding="utf-8") as fh:
            report = json.load(fh)
    except (OSError, ValueError) as exc:
        eprint("error: cannot read report: %s" % exc)
        return 2
    if args.github and not args.link_base:
        head = ((report.get("meta") or {}).get("git") or {}).get("head")
        if head:
            args.link_base = "https://github.com/%s/blob/%s" % (args.github, head)
    items = select_items(report, args)
    if not items:
        print("Nothing to export: no items match the selection.")
        return 0

    tracker = None
    existing = {}
    if args.github:
        token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if args.create and not token:
            eprint("error: set GITHUB_TOKEN or GH_TOKEN to create issues")
            return 2
        tracker = GitHub(args.github, token, args.github_api)
        if token:
            existing = tracker.existing_fingerprints("tech-debt")
    else:
        tracker = Jira(args.jira_url, args.jira_project, args.jira_issue_type)
        if tracker.headers is None:
            if args.create:
                eprint("error: set JIRA_EMAIL + JIRA_API_TOKEN (Cloud) or JIRA_PAT (Server/Data Center)")
                return 2

    failures = 0
    mode = "CREATE" if args.create else "DRY RUN"
    print("%s: %d item(s) -> %s" % (mode, len(items), args.github or "%s (%s)" % (args.jira_url, args.jira_project)))
    for it in items:
        fp = it.get("fingerprint") or "%s-%d" % (it["file"], it["line"])
        title = title_for(it)
        if args.github:
            if fp in existing:
                print("  skip %s: already tracked at %s" % (it["id"], existing[fp]))
                continue
            labels = ["tech-debt", "priority:%s" % it["priority"]] + args.label
            assignees = []
            if args.assign:
                login = github_login(it)
                if login:
                    assignees = [login]
            if not args.create:
                print("  would open: %s%s" % (title, "  (assign @%s)" % assignees[0] if assignees else ""))
                continue
            try:
                tracker.ensure_labels(labels)
                url = tracker.create(title, body_markdown(it, args), labels, assignees)
                existing[fp] = url
                print("  opened %s: %s" % (it["id"], url))
            except (RuntimeError, urllib.error.URLError, OSError) as exc:
                failures += 1
                eprint("  failed %s: %s" % (it["id"], exc))
        else:
            if tracker.headers is not None:
                try:
                    url = tracker.exists(fp)
                except (urllib.error.URLError, OSError):
                    url = None
                if url:
                    print("  skip %s: already tracked at %s" % (it["id"], url))
                    continue
            if not args.create:
                print("  would open: %s" % title)
                continue
            try:
                url = tracker.create(it, title, body_jira(it, args), args.label, args.jira_priority)
                print("  opened %s: %s" % (it["id"], url))
            except (RuntimeError, urllib.error.URLError, OSError) as exc:
                failures += 1
                eprint("  failed %s: %s" % (it["id"], exc))
    if not args.create:
        print("Dry run only. Add --create to open these tickets.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
