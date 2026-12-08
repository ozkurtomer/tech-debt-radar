#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tech-debt-radar trend renderer
==============================

Turns the history file written by ``radar_scan.py --history FILE`` into:

* a trend chart (SVG, light and dark mode) of markers by priority over time,
* a README badge, either as a shields.io endpoint JSON or a self-contained SVG,
* a short Markdown summary with the change since the previous snapshot.

Standard library only. Python 3.8+.

    python3 radar_scan.py . --history .tech-debt-radar/history.json --format json -o /dev/null
    python3 radar_trend.py .tech-debt-radar/history.json --chart trend.svg --badge badge.json --badge-svg badge.svg
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys

PRIORITIES = ["critical", "high", "medium", "low"]
# Status colours: priority is severity, so it uses a status palette, never a
# categorical one. Every colour is paired with a text label in the chart.
COLORS = {"critical": "#dc3c3d", "high": "#f18a59", "medium": "#fbb315", "low": "#9c9c9c"}
DARK_LOW = "#7a7a7a"


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    snaps = data.get("snapshots") if isinstance(data, dict) else None
    if not isinstance(snaps, list):
        raise ValueError("%s is not a tech-debt-radar history file" % path)
    return snaps


def badge_message(snap, style):
    bp = snap.get("by_priority", {})
    crit, high, total = bp.get("critical", 0), bp.get("high", 0), snap.get("total", 0)
    if style == "total":
        msg = "%d markers" % total
    elif style == "high":
        msg = "%d critical · %d high" % (crit, high)
    else:
        msg = "%d critical · %d total" % (crit, total) if crit else "%d markers · 0 critical" % total
    if crit:
        color = "e05d44"
    elif high:
        color = "fe7d37"
    elif total:
        color = "dfb317"
    else:
        color = "4c1"
    return msg, color


def badge_json(snap, label, style):
    msg, color = badge_message(snap, style)
    return {"schemaVersion": 1, "label": label, "message": msg, "color": color, "cacheSeconds": 3600}


def _text_width(text):
    # Approximation of Verdana 11px widths, good enough for a flat badge.
    w = 0.0
    for ch in text:
        if ch in "il.,:;|!'· ":
            w += 3.6
        elif ch in "mwMW":
            w += 10.0
        elif ch.isupper() or ch.isdigit():
            w += 7.4
        else:
            w += 6.4
    return int(w + 10)


def badge_svg(snap, label, style):
    msg, color = badge_message(snap, style)
    lw, mw = _text_width(label), _text_width(msg)
    total = lw + mw
    e = html.escape
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="{t}" height="20" role="img" aria-label="{l}: {m}">'
        '<title>{l}: {m}</title><linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        '<stop offset="1" stop-opacity=".1"/></linearGradient><clipPath id="r"><rect width="{t}" height="20" rx="3" fill="#fff"/></clipPath>'
        '<g clip-path="url(#r)"><rect width="{lw}" height="20" fill="#555"/><rect x="{lw}" width="{mw}" height="20" fill="#{c}"/>'
        '<rect width="{t}" height="20" fill="url(#s)"/></g>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">'
        '<text x="{lx}" y="15" fill="#010101" fill-opacity=".3">{l}</text><text x="{lx}" y="14">{l}</text>'
        '<text x="{mx}" y="15" fill="#010101" fill-opacity=".3">{m}</text><text x="{mx}" y="14">{m}</text></g></svg>\n'
    ).format(t=total, lw=lw, mw=mw, c=color, l=e(label), m=e(msg), lx=lw / 2.0, mx=lw + mw / 2.0)


def chart_svg(snaps, title="Tech debt over time"):
    """Stacked area chart of markers by priority, one point per snapshot."""
    e = html.escape
    W, H = 760, 280
    left, right, top, bottom = 44, 96, 40, 34
    pw, ph = W - left - right, H - top - bottom
    snaps = snaps[-180:]
    n = len(snaps)
    totals = [sum(s.get("by_priority", {}).get(p, 0) for p in PRIORITIES) for s in snaps]
    ymax = max(totals + [1])
    step = 1
    for cand in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000):
        if ymax / cand <= 5:
            step = cand
            break
    ymax = ((ymax + step - 1) // step) * step

    def x(i):
        return left + (pw * i / float(n - 1) if n > 1 else pw / 2.0)

    def y(v):
        return top + ph - ph * v / float(ymax)

    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
           'aria-label="%s">' % (W, H, W, H, e(title))]
    out.append(
        "<style>.bg{fill:#ffffff}.t{fill:#191919;font:600 14px system-ui,-apple-system,Segoe UI,sans-serif}"
        ".m{fill:#666666;font:11px system-ui,-apple-system,Segoe UI,sans-serif}.g{stroke:#e7e7e7}.a{stroke:#c2c2c2}"
        ".gap{stroke:#ffffff}.low{fill:%s}"
        "@media (prefers-color-scheme:dark){.bg{fill:#191919}.t{fill:#efefef}.m{fill:#9c9c9c}.g{stroke:#303030}"
        ".a{stroke:#474747}.gap{stroke:#191919}.low{fill:%s}}</style>" % (COLORS["low"], DARK_LOW))
    out.append('<rect class="bg" width="%d" height="%d" rx="10"/>' % (W, H))
    out.append('<text class="t" x="%d" y="24">%s</text>' % (left, e(title)))
    v = 0
    while v <= ymax:
        out.append('<line class="%s" x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke-width="1"/>' % (
            "a" if v == 0 else "g", left, left + pw, y(v), y(v)))
        out.append('<text class="m" x="%d" y="%.1f" text-anchor="end">%d</text>' % (left - 6, y(v) + 4, v))
        v += step
    if n == 0:
        out.append('<text class="m" x="%d" y="%d">No snapshots yet</text>' % (left + 10, top + ph // 2))
        out.append("</svg>\n")
        return "".join(out)
    # stacked bands, bottom-up: critical at the base so it is always readable
    base = [0] * n
    ends = []
    for p in PRIORITIES:
        vals = [s.get("by_priority", {}).get(p, 0) for s in snaps]
        upper = [b + v for b, v in zip(base, vals)]
        if n == 1:
            pts_u = ["%.1f,%.1f" % (x(0) - 6, y(upper[0])), "%.1f,%.1f" % (x(0) + 6, y(upper[0]))]
            pts_l = ["%.1f,%.1f" % (x(0) + 6, y(base[0])), "%.1f,%.1f" % (x(0) - 6, y(base[0]))]
        else:
            pts_u = ["%.1f,%.1f" % (x(i), y(upper[i])) for i in range(n)]
            pts_l = ["%.1f,%.1f" % (x(i), y(base[i])) for i in reversed(range(n))]
        if any(vals):
            cls = ' class="low"' if p == "low" else ' fill="%s"' % COLORS[p]
            out.append('<polygon%s points="%s"><title>%s: %d now</title></polygon>' % (
                cls, " ".join(pts_u + pts_l), p, vals[-1]))
            # 2px surface gap between bands
            out.append('<polyline class="gap" fill="none" stroke-width="2" points="%s"/>' % " ".join(pts_u))
            if vals[-1]:
                ends.append([p, vals[-1], (y(base[-1]) + y(upper[-1])) / 2.0])
        base = upper
    # direct labels at the right end, nudged apart so they never overlap
    ends.sort(key=lambda t: t[2])
    for i in range(1, len(ends)):
        if ends[i][2] - ends[i - 1][2] < 14:
            ends[i][2] = ends[i - 1][2] + 14
    for p, val, ly in ends:
        out.append('<circle cx="%d" cy="%.1f" r="4" %s/>' % (
            left + pw + 12, ly - 4, 'class="low"' if p == "low" else 'fill="%s"' % COLORS[p]))
        out.append('<text class="m" x="%d" y="%.1f">%s %d</text>' % (left + pw + 20, ly, p, val))
    out.append('<text class="m" x="%d" y="%d">%s</text>' % (left, H - 10, e(snaps[0].get("date", ""))))
    if n > 1:
        out.append('<text class="m" x="%d" y="%d" text-anchor="end">%s</text>' % (
            left + pw, H - 10, e(snaps[-1].get("date", ""))))
    out.append('<text class="m" x="%d" y="24" text-anchor="end">total %d</text>' % (left + pw, totals[-1]))
    out.append("</svg>\n")
    return "".join(out)


def markdown(snaps):
    if not snaps:
        return "No tech-debt-radar snapshots yet.\n"
    cur = snaps[-1]
    prev = snaps[-2] if len(snaps) > 1 else None
    lines = ["### Tech debt trend", ""]

    def delta(a, b):
        d = a - b
        return "" if d == 0 else (" (+%d)" % d if d > 0 else " (%d)" % d)

    lines.append("| Date | Total | Critical | High | Medium | Low |")
    lines.append("|---|---|---|---|---|---|")
    for s in snaps[-8:]:
        bp = s.get("by_priority", {})
        lines.append("| %s | %d | %d | %d | %d | %d |" % (s.get("date"), s.get("total", 0), bp.get("critical", 0),
                                                       bp.get("high", 0), bp.get("medium", 0), bp.get("low", 0)))
    lines.append("")
    if prev:
        lines.append("Since %s: total %d%s, critical %d%s." % (
            prev.get("date"), cur.get("total", 0), delta(cur.get("total", 0), prev.get("total", 0)),
            cur["by_priority"].get("critical", 0),
            delta(cur["by_priority"].get("critical", 0), prev.get("by_priority", {}).get("critical", 0))))
    return "\n".join(lines) + "\n"


def write(path, text):
    d = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(argv=None):
    p = argparse.ArgumentParser(prog="radar_trend.py", description="Render tech-debt-radar history as a chart and badge.")
    p.add_argument("history", help="history JSON written by radar_scan.py --history")
    p.add_argument("--chart", metavar="SVG", help="write a stacked trend chart (SVG)")
    p.add_argument("--badge", metavar="JSON", help="write a shields.io endpoint badge (JSON)")
    p.add_argument("--badge-svg", metavar="SVG", help="write a self-contained badge (SVG)")
    p.add_argument("--badge-label", default="tech debt", help="badge label (default 'tech debt')")
    p.add_argument("--badge-style", choices=["critical", "high", "total"], default="critical",
                   help="what the badge shows (default: critical count and total)")
    p.add_argument("--markdown", metavar="MD", help="write a Markdown trend table ('-' for stdout)")
    p.add_argument("--title", default="Tech debt over time", help="chart title")
    args = p.parse_args(argv)
    try:
        snaps = load(args.history)
    except (OSError, ValueError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    if not (args.chart or args.badge or args.badge_svg or args.markdown):
        args.markdown = "-"
    last = snaps[-1] if snaps else {"total": 0, "by_priority": {}}
    if args.chart:
        write(args.chart, chart_svg(snaps, args.title))
    if args.badge:
        write(args.badge, json.dumps(badge_json(last, args.badge_label, args.badge_style), ensure_ascii=False) + "\n")
    if args.badge_svg:
        write(args.badge_svg, badge_svg(last, args.badge_label, args.badge_style))
    if args.markdown:
        text = markdown(snaps)
        if args.markdown == "-":
            try:
                sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
            except (AttributeError, ValueError):
                pass
            sys.stdout.write(text)
        else:
            write(args.markdown, text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
