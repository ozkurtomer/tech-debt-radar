#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Helpers for the tech-debt-radar GitHub Action (action.yml). Standard library only.

    radar_action.py comment BODY_FILE     create or update the radar comment on the current pull request
    radar_action.py outputs REPORT_JSON   write step outputs (total, new, critical, ...) to $GITHUB_OUTPUT
    radar_action.py gate REPORT_JSON PRIO fail if markers at or above PRIO exist (only new ones on a PR diff)

The comment is found again by a hidden marker, so each PR has one radar comment
that is edited on every push instead of a new comment each time.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

MARKER = "<!-- tech-debt-radar:pr-comment -->"


def warn(msg):
    print("::warning title=tech-debt-radar::%s" % msg)


def api(method, url, token, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "tech-debt-radar-action")
    req.add_header("Authorization", "Bearer " + token)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw.strip() else None


def pr_number():
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        event = json.load(fh)
    pr = event.get("pull_request") or {}
    return pr.get("number")


def comment(body_file):
    token = os.environ.get("TDR_TOKEN") or os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    base = os.environ.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    number = pr_number()
    if not (token and repo and number):
        warn("not a pull_request event or no token; skipping the PR comment")
        return 0
    with open(body_file, "r", encoding="utf-8") as fh:
        body = fh.read()
    if MARKER not in body:
        body = MARKER + "\n" + body
    try:
        existing = None
        for page in range(1, 11):
            data = api("GET", "%s/repos/%s/issues/%d/comments?per_page=100&page=%d" % (base, repo, number, page), token)
            for c in data or []:
                if MARKER in (c.get("body") or ""):
                    existing = c
            if not data or len(data) < 100:
                break
        if existing:
            api("PATCH", "%s/repos/%s/issues/comments/%d" % (base, repo, existing["id"]), token, {"body": body})
            print("Updated radar comment %s" % existing.get("html_url"))
        else:
            c = api("POST", "%s/repos/%s/issues/%d/comments" % (base, repo, number), token, {"body": body})
            print("Posted radar comment %s" % (c or {}).get("html_url"))
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            warn("cannot comment (HTTP %d). Give the job 'pull-requests: write'; PRs from forks get a read-only "
                 "token, so the radar result is in the job summary instead." % exc.code)
            return 0
        warn("commenting failed: HTTP %d" % exc.code)
        return 0
    except (urllib.error.URLError, OSError) as exc:
        warn("commenting failed: %s" % exc)
    return 0


def outputs(report_file):
    with open(report_file, "r", encoding="utf-8") as fh:
        report = json.load(fh)
    s = report["summary"]
    diff = s.get("diff") or {}
    values = {
        "total": s["total_markers"],
        "critical": s["by_priority"]["critical"],
        "high": s["by_priority"]["high"],
        "medium": s["by_priority"]["medium"],
        "low": s["by_priority"]["low"],
        "new": diff.get("added", 0),
        "resolved": diff.get("removed", 0),
        "new-critical": (diff.get("added_by_priority") or {}).get("critical", 0),
        "new-high": (diff.get("added_by_priority") or {}).get("high", 0),
    }
    out = os.environ.get("GITHUB_OUTPUT")
    lines = "".join("%s=%s\n" % (k, v) for k, v in values.items())
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(lines)
    else:
        sys.stdout.write(lines)
    return 0


PRIORITY_ORDER = ["critical", "high", "medium", "low"]


def gate(report_file, threshold):
    if threshold not in PRIORITY_ORDER:
        print("::error title=tech-debt-radar::fail-on must be one of %s" % ", ".join(PRIORITY_ORDER))
        return 2
    with open(report_file, "r", encoding="utf-8") as fh:
        report = json.load(fh)
    limit = PRIORITY_ORDER.index(threshold)
    diff = report["summary"].get("diff")
    items = [it for it in report["items"] if not diff or it.get("new_in_diff")]
    bad = [it for it in items if PRIORITY_ORDER.index(it["priority"]) <= limit]
    scope = "new in this pull request" if diff else "in the repository"
    for it in bad[:50]:
        print("::error file=%s,line=%d,title=%s debt (score %d)::%s %s" % (
            it["file"], it["line"], it["priority"].capitalize(), it["score"], it["tag"], it.get("text") or ""))
    if bad:
        print("::error title=tech-debt-radar::%d marker(s) at or above '%s' %s" % (len(bad), threshold, scope))
        return 1
    print("tech-debt-radar: no markers at or above '%s' %s" % (threshold, scope))
    return 0


def main(argv):
    if len(argv) == 3 and argv[0] == "gate":
        return gate(argv[1], argv[2])
    if len(argv) != 2 or argv[0] not in ("comment", "outputs"):
        sys.stderr.write(__doc__)
        return 2
    return comment(argv[1]) if argv[0] == "comment" else outputs(argv[1])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
