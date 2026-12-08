#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tech-debt-radar scanner
=======================

Finds forgotten-work markers (TODO, FIXME, HACK, XXX, TEMP, WORKAROUND, ...)
in source comments of any repository, enriches each one with git context
(blame age, file churn, hotspot percentile, nearby bug-fix commits) and
scores it with the rubric documented in references/scoring-rubric.md.

* Language agnostic: works on Node.js, TypeScript, .NET/C#, Python, Go,
  Java, Kotlin, Rust, PHP, Ruby, SQL, shell, YAML, HTML and more.
* Standard library only. Python 3.8+. Works on Linux, macOS and Windows.
* Read-only: it never modifies the repository.

Usage examples
--------------
    python3 radar_scan.py                      # scan current directory, JSON to stdout
    python3 radar_scan.py path/to/repo --format md --top 40
    python3 radar_scan.py . --format json --output /tmp/radar.json
    python3 radar_scan.py . --since-days 365 --min-priority high
    python3 radar_scan.py . --no-git           # text scan only (no history)

Exit codes: 0 = success, 1 = --fail-on threshold reached, 2 = invalid arguments / path.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import fnmatch
import io
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone

VERSION = "1.2.0"
CONFIG_FILE_NAME = ".tech-debt-radar.json"

# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------

DEFAULT_TAGS = [
    "TODO", "FIXME", "HACK", "XXX", "TEMP", "WORKAROUND",
    "BUG", "KLUDGE", "OPTIMIZE", "REFACTOR", "DEPRECATED",
]

TAG_WEIGHTS = {
    "BUG": 22,
    "FIXME": 20,
    "HACK": 20,
    "KLUDGE": 20,
    "XXX": 18,
    "WORKAROUND": 15,
    "TEMP": 15,
    "DEPRECATED": 12,
    "TODO": 10,
    "REFACTOR": 8,
    "OPTIMIZE": 6,
    "NOTE": 0,
}
DEFAULT_TAG_WEIGHT = 10

SEVERE_TAGS = {"BUG", "FIXME", "HACK", "KLUDGE", "XXX", "WORKAROUND", "TEMP"}

# Tags that are also ordinary English words / abbreviations. They are only
# accepted when they are the first word of a comment or are followed by a
# note delimiter such as ":", "(", "-" or "!".
AMBIGUOUS_TAGS = {"TEMP", "BUG", "XXX", "NOTE", "DEPRECATED", "REFACTOR", "OPTIMIZE"}

# ---------------------------------------------------------------------------
# Exclusions
# ---------------------------------------------------------------------------

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "jspm_packages",
    "dist", "build", "out", "bin", "obj", "target", "vendor", "third_party",
    "third-party", "external", "deps", "_build", ".next", ".nuxt", ".svelte-kit",
    ".angular", ".turbo", ".parcel-cache", ".cache", "coverage", ".nyc_output",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".nox",
    ".venv", "venv", ".eggs", "site-packages", ".gradle", ".idea", ".vs",
    "Pods", "Carthage", "DerivedData", ".dart_tool", ".terraform", ".serverless",
    "TestResults", ".tech-debt-radar",
}

EXCLUDED_FILE_GLOBS = [
    "*.min.js", "*.min.css", "*.map", "*.bundle.js", "*.chunk.js",
    "*.lock", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock",
    "pnpm-lock.yaml", "poetry.lock", "Pipfile.lock", "Cargo.lock",
    "composer.lock", "Gemfile.lock", "go.sum", "packages.lock.json",
    "*.g.cs", "*.g.i.cs", "*.designer.cs", "*.Designer.cs", "*.AssemblyInfo.cs",
    "*_pb2.py", "*_pb2_grpc.py", "*.pb.go", "*.pb.cc", "*.pb.h", "*.pb.swift",
    "*.generated.*", "*.gen.*", "*.snap",
    # Secret-bearing files are never read, so their lines can never leak
    # into a report.
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keystore",
    "*.jks", "id_rsa*", "*.secret", "*.secrets",
]

BINARY_EXTS = {
    "png", "jpg", "jpeg", "gif", "bmp", "ico", "webp", "tif", "tiff", "psd",
    "ai", "sketch", "fig", "pdf", "zip", "gz", "tgz", "bz2", "xz", "7z", "rar",
    "jar", "war", "ear", "class", "dll", "exe", "so", "dylib", "a", "o", "obj",
    "lib", "pdb", "wasm", "woff", "woff2", "ttf", "otf", "eot", "mp3", "mp4",
    "wav", "ogg", "flac", "mov", "avi", "mkv", "webm", "db", "sqlite",
    "sqlite3", "bin", "dat", "iso", "dmg", "pkg", "deb", "rpm", "nupkg",
    "pyc", "pyo", "svg", "parquet", "avro", "onnx", "pt", "h5", "npy", "npz",
}

MAX_FILE_BYTES = 1_000_000
MAX_LINE_CHARS = 600

# ---------------------------------------------------------------------------
# Comment markers per language
# ---------------------------------------------------------------------------

EXT_MARKERS: dict = {}


def _register(exts, markers):
    for ext in exts.split():
        current = set(EXT_MARKERS.get(ext, ()))
        current.update(markers)
        EXT_MARKERS[ext] = tuple(sorted(current, key=len, reverse=True))


_register(
    "js jsx ts tsx mjs cjs mts cts java kt kts scala sc groovy gradle cs c h "
    "cpp cc cxx hpp hh hxx ino m mm swift go rs dart php css scss sass less "
    "styl sol proto json5 jsonc fs fsi fsx zig v vala hx as d nim cu cuh glsl "
    "hlsl shader tf hcl cshtml razor vue svelte astro jenkinsfile",
    ["//", "/*"],
)
_register(
    "py pyi pyx rb sh bash zsh fish ps1 psm1 psd1 pl pm t r yaml yml toml ini "
    "cfg conf dockerfile containerfile makefile mk cmake tf hcl nix ex exs cr "
    "jl coffee properties php gemfile rakefile podfile vagrantfile build "
    "bazel bzl workspace star gitignore dockerignore editorconfig tcl awk sed "
    "nginx pp rake gemspec cmakelists",
    ["#"],
)
_register("ps1 psm1", ["<#"])
_register("sql psql plsql pgsql lua hs lhs elm ada adb ads vhd vhdl purs", ["--"])
_register("hs elm purs", ["{-"])
_register("ml mli fs fsx sml pas pp", ["(*"])
_register("pas pp dpr", ["//", "{"])
_register(
    "html htm xhtml xml xaml csproj vbproj fsproj sqlproj props targets "
    "config resx nuspec plist vue svelte astro cshtml razor jsp aspx ascx "
    "master hbs handlebars mustache ejs njk liquid jinja jinja2 j2 twig",
    ["<!--"],
)
_register("cshtml razor", ["@*"])
_register("hbs handlebars mustache", ["{{!"])
_register("jinja jinja2 j2 njk twig liquid", ["{#"])
_register("ini asm s clj cljs cljc edn el lisp scm rkt ss", [";"])
_register("tex sty cls erl hrl m matlab", ["%"])
_register("vb vbs bas cls frm", ["'", "REM "])
_register("bat cmd", ["REM ", "rem ", "::"])
_register("f f90 f95 f03 for", ["!"])

DOC_EXTS = {"md", "markdown", "mdx", "rst", "txt", "adoc", "asciidoc", "org", "textile"}
DEFAULT_MARKERS = ("<!--", "//", "/*", "--", "#", ";")

SPECIAL_FILENAMES = {
    "dockerfile": "dockerfile", "containerfile": "containerfile",
    "makefile": "makefile", "gnumakefile": "makefile", "jenkinsfile": "jenkinsfile",
    "vagrantfile": "vagrantfile", "gemfile": "gemfile", "rakefile": "rakefile",
    "podfile": "podfile", "build": "build", "workspace": "workspace",
    "cmakelists.txt": "cmakelists", ".gitignore": "gitignore",
    ".dockerignore": "dockerignore", ".editorconfig": "editorconfig",
}

# ---------------------------------------------------------------------------
# Domain / risk dictionaries (English + Turkish keywords)
# ---------------------------------------------------------------------------

_B = r"(?<![a-z0-9])"   # leading word boundary for lower-cased text
_E = r"(?![a-z0-9])"    # trailing word boundary

DOMAINS = {
    "security": (20, _B + r"(auth\w*|oauth\w*|jwt|tokens?|sessions?|passw\w*|credential\w*|secrets?|"
                 r"crypt\w*|encrypt\w*|decrypt\w*|hash(ing|ed)?|salt(ed)?|csrf|xss|sqli|injection|"
                 r"sanitiz\w*|permissions?|rbac|acl|roles?|login|logout|signin|sign-in|sso|saml|oidc|"
                 r"certificates?|tls|ssl|cors|vulnerab\w*|security|insecure|privileges?|2fa|mfa|otp|"
                 r"api[ _-]?keys?|access[ _-]?control|g\u00fcvenlik|yetki\w*|\u015fifre\w*|parola\w*|"
                 r"kimlik do\u011frulama)" + _E),
    "payment": (20, _B + r"(payments?|billing|invoic\w*|checkout|charg(e|es|ed|ing)|refunds?|refund\w*|"
                r"pric(e|es|ing)|currenc\w*|money|monetary|amounts?|tax(es)?|vat|ledgers?|wallets?|"
                r"stripe|paypal|iyzico|adyen|braintree|subscriptions?|payouts?|financ\w*|accounting|"
                r"\u00f6deme\w*|fatura\w*|tahsilat\w*|iade|fiyat\w*|vergi\w*|kdv)" + _E),
    "data": (18, _B + r"(migrat\w*|schemas?|databases?|db|sql|quer(y|ies)|transactions?|rollbacks?|"
             r"delet\w*|purg\w*|truncat\w*|drop table|backups?|restor\w*|consisten\w*|integrity|"
             r"race conditions?|concurren\w*|deadlocks?|locks?|locking|mutex\w*|atomic\w*|idempoten\w*|"
             r"duplicat\w*|corrupt\w*|data loss|persist\w*|repositor(y|ies)|orm|gdpr|pii|kvkk|"
             r"personal data|veritaban\w*|veri kayb\w*|yedek\w*)" + _E),
    "api": (12, _B + r"(apis?|endpoints?|routes?|routing|controllers?|handlers?|contracts?|dtos?|graphql|"
            r"grpc|webhooks?|openapi|swagger|backwards?[ -]compat\w*|breaking changes?|serializ\w*|"
            r"deserializ\w*|sdk|public interface|status codes?)" + _E),
    "reliability": (10, _B + r"(errors?|exceptions?|retr(y|ies)|timeouts?|fallbacks?|crash\w*|panic\w*|"
                    r"null|nil|undefined|leak\w*|overflow\w*|catch|swallow\w*|unhandled|"
                    r"circuit breakers?|resilien\w*|edge cases?|thread[ -]?safe\w*|hata\w*|istisna\w*|"
                    r"zaman a\u015f\u0131m\u0131)" + _E),
    "performance": (8, _B + r"(perf|performance|slow\w*|n\+1|optimi[sz]\w*|cach(e|es|ed|ing)|latenc\w*|"
                    r"bottlenecks?|quadratic|throughput|memory usage|batch\w*|paginat\w*|"
                    r"yava\u015f\w*|performans)" + _E),
    "ui": (3, _B + r"(css|scss|styles?|styling|themes?|icons?|assets|colou?rs?|fonts?|layout|"
           r"tooltip\w*|animation\w*)" + _E),
}
F2_DOMAINS = {"security", "payment", "data", "critical-path"}
DEFAULT_DOMAIN_SCORE = 5  # plain business logic with no specific domain

RISK_RE = re.compile(
    _B + r"(security|vulnerab\w*|exploit\w*|injection|xss|csrf|leak\w*|race conditions?|data loss|"
    r"corrupt\w*|crash\w*|deadlocks?|hard-?coded|plain ?text|insecure|unsafe|bypass\w*|"
    r"disabl\w* (ssl|tls|verification|validation|auth\w*|checks?|csrf|cert\w*)|"
    r"skip\w* (validation|checks?|auth\w*|verification)|do not (ship|deploy|merge)|"
    r"before (release|prod\w*|launch|go-live)|in production|urgent|asap|critical|dangerous|"
    r"broken|incorrect|wrong|not thread[- ]?safe|silently|swallow\w*|"
    r"g\u00fcvenlik a\u00e7\u0131\u011f\u0131|acil|kritik|hatal\u0131|yanl\u0131\u015f|tehlikeli|"
    r"veri kayb\u0131)" + _E
)
COSMETIC_RE = re.compile(
    _B + r"(typos?|renam\w*|naming|cleanup|clean up|tidy|formatting|reformat\w*|lint\w*|cosmetic|"
    r"nit|nitpick|wording|indent\w*|whitespace|spelling|docs?|documentation|comments?|"
    r"copy ?text|isimlendir\w*|yaz\u0131m hatas\u0131|temizlik)" + _E
)
TEMPORARY_RE = re.compile(
    _B + r"(temporar\w*|for now|quick fix|stop-?gap|band-?aid|remove (this|me|it|once|when|after)|"
    r"delete (this|me|once|when|after)|until|once .{0,40}(is|are) (released|merged|deployed|fixed|"
    r"done|available|supported)|ge\u00e7ici\w*|\u015fimdilik|kald\u0131r\u0131lacak)" + _E
)
DEADLINE_WORD_RE = re.compile(
    _B + r"(until|till|by|before|after|remove|delete|drop|expires?|expiry|deadline|due|kadar|"
    r"sonra|\u00f6nce|kald\u0131r\w*|sil\w*|son tarih)" + _E
)
DATE_ISO_RE = re.compile(r"(?<!\d)(20\d{2})[-/.](0?[1-9]|1[0-2])(?:[-/.](0?[1-9]|[12]\d|3[01]))?(?!\d)")
DATE_EU_RE = re.compile(r"(?<!\d)(0?[1-9]|[12]\d|3[01])[./](0?[1-9]|1[0-2])[./](20\d{2})(?!\d)")

TICKET_RE = re.compile(
    r"(?:(?<![\w&/])#\d{2,7}\b|\b[A-Z][A-Z0-9]{1,9}-\d{1,6}\b|"
    r"https?://\S*(?:/issues/|/pull/|/browse/|/tickets?/|/work_?items?/|/_workitems/)\S*)"
)
TICKET_FALSE_PREFIXES = {
    "UTF", "SHA", "ISO", "RFC", "MD", "AES", "RSA", "HTTP", "TLS", "ES", "ECMA",
    "IEEE", "PEP", "CWE", "X", "IPV", "TCP", "UDP", "EN", "GPL", "LGPL", "BSD",
}

FIX_COMMIT_RE = re.compile(
    r"(?i)(?<![a-z0-9])(fix(es|ed)?|bug(fix)?|hotfix|regression|revert|crash|incident|patch(ed)?|"
    r"d\u00fczelt\w*|hata\w*|onar\w*)(?![a-z0-9])"
)

TEST_PATH_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs|testing|e2e|integration-tests|fixtures?|mocks?|__mocks__|"
    r"testdata|test-data|stubs?)(/|$)|(\.|_|-)(test|spec|tests|stories)\.[a-z0-9]+$|"
    r"(^|/)test_[^/]+\.py$|_test\.(go|py|rb|exs?)$|tests?\.cs$|tests?\.(java|kt)$|IT\.java$",
    re.IGNORECASE,
)
DOCS_PATH_RE = re.compile(r"(^|/)(docs?|documentation|examples?|samples?|demos?|sandbox)(/|$)", re.IGNORECASE)
CONFIG_EXTS = {"yaml", "yml", "toml", "ini", "cfg", "conf", "json5", "jsonc", "properties",
               "xml", "config", "props", "targets", "csproj", "vbproj", "fsproj", "tf", "hcl"}

PRIORITY_ORDER = ["critical", "high", "medium", "low"]
PRIORITY_BANDS = {"critical": (70, 100), "high": (50, 69), "medium": (30, 49), "low": (0, 29)}

BUCKET_LABELS = {
    "fix_now": "Fix now",
    "schedule": "Schedule (sprint / maintenance)",
    "remove_candidate": "Obsolete / removal candidates",
    "monitor": "Monitor (low)",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def eprint(*args):
    print(*args, file=sys.stderr)


def run_git(args, cwd, timeout=120, check=False):
    """Run git and return (returncode, stdout). Never raises on git errors."""
    try:
        proc = subprocess.run(
            ["git"] + list(args),
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return 127, ""
    out = proc.stdout.decode("utf-8", errors="replace")
    if check and proc.returncode != 0:
        return proc.returncode, ""
    return proc.returncode, out


def split_camel(text):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)


def norm_for_match(text):
    return split_camel(text).lower().replace("_", " ")


def file_ext_key(path):
    base = os.path.basename(path)
    low = base.lower()
    if low in SPECIAL_FILENAMES:
        return SPECIAL_FILENAMES[low]
    if low.startswith("dockerfile"):
        return "dockerfile"
    if "." in low:
        return low.rsplit(".", 1)[1]
    return ""


def matches_any(path, globs):
    base = os.path.basename(path)
    for g in globs:
        if fnmatch.fnmatch(path, g) or fnmatch.fnmatch(base, g):
            return True
    return False


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def priority_from_score(score):
    if score >= 70:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 30:
        return "medium"
    return "low"


def iso_from_ts(ts):
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def load_config(root, explicit_path):
    path = explicit_path or os.path.join(root, CONFIG_FILE_NAME)
    if not os.path.isfile(path):
        if explicit_path:
            eprint("warning: config file not found: %s" % explicit_path)
        return {}, None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError("top-level JSON value must be an object")
        return data, path
    except (OSError, ValueError) as exc:
        eprint("warning: could not read config %s: %s" % (path, exc))
        return {}, None


# ---------------------------------------------------------------------------
# File discovery
# ---------------------------------------------------------------------------


def path_is_excluded(rel, excluded_dirs, exclude_globs, include_globs):
    parts = rel.split("/")
    for part in parts[:-1]:
        if part in excluded_dirs:
            return True
    if matches_any(rel, EXCLUDED_FILE_GLOBS) or matches_any(rel, exclude_globs):
        return True
    if include_globs and not matches_any(rel, include_globs):
        return True
    ext = parts[-1].rsplit(".", 1)[-1].lower() if "." in parts[-1] else ""
    if ext in BINARY_EXTS:
        return True
    return False


def discover_files(scan_root, base_root, git_ok, pathspec, excluded_dirs, exclude_globs, include_globs):
    """Return a sorted list of paths relative to base_root, using '/' separators."""
    files = []
    if git_ok:
        args = ["ls-files", "-z", "--cached", "--others", "--exclude-standard"]
        if pathspec and pathspec != ".":
            args += ["--", pathspec]
        code, out = run_git(args, base_root, timeout=300)
        if code == 0:
            for rel in out.split("\0"):
                if not rel:
                    continue
                rel = rel.replace("\\", "/")
                if path_is_excluded(rel, excluded_dirs, exclude_globs, include_globs):
                    continue
                full = os.path.join(base_root, rel)
                if os.path.isfile(full) and not os.path.islink(full):
                    files.append(rel)
            return sorted(set(files))
    for dirpath, dirnames, filenames in os.walk(scan_root):
        dirnames[:] = [d for d in dirnames if d not in excluded_dirs and not os.path.islink(os.path.join(dirpath, d))]
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                continue
            rel = os.path.relpath(full, base_root).replace("\\", "/")
            if path_is_excluded(rel, excluded_dirs, exclude_globs, include_globs):
                continue
            files.append(rel)
    return sorted(set(files))


def read_text_lines(full_path):
    try:
        if os.path.getsize(full_path) > MAX_FILE_BYTES:
            return None
        with open(full_path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return None
    if b"\0" in raw[:8192]:
        return None
    text = raw.decode("utf-8", errors="replace")
    return text.splitlines()


# ---------------------------------------------------------------------------
# Marker detection
# ---------------------------------------------------------------------------

DELIM_AFTER_RE = re.compile(r"^\s*(\(|\[|:|-|!|=>|\u2014|\u2013|$)")
FIRST_WORD_FILLER_RE = re.compile(r"^[\s*/#!<>\-;%'\"{}()\[\]:@=|]*$")
DOC_FIRST_WORD_RE = re.compile(r"^\s*(?:[-*+>]|\d+[.)])?\s*(?:\[[ xX]\])?\s*(?:\*\*|__)?\s*$")
OWNER_PAREN_RE = re.compile(r"^\s*[(\[]\s*([^)\]]{1,80})[)\]]")
OWNER_AT_RE = re.compile(r"^\s*@([\w][\w.\-]{0,38})")
TRAILING_CLOSERS_RE = re.compile(r"\s*(\*/|-->|--%>|\*\}|#>|%>|\*@|-\}|\*\)|#\}|\}\})\s*$")
LEADING_JUNK_RE = re.compile(r"^[\s:\-!\u2014\u2013=>]+")


def build_tag_regex(tags, ignore_case):
    alternation = "|".join(sorted((re.escape(t) for t in tags), key=len, reverse=True))
    flags = re.IGNORECASE if ignore_case else 0
    return re.compile(r"(?<![A-Za-z0-9_$.])@?(" + alternation + r")(?![A-Za-z0-9_])", flags)


def detect_markers(line, tag_re, markers, is_doc):
    """Return list of (tag, match) accepted as real comment markers on this line."""
    found = []
    for m in tag_re.finditer(line):
        tag = m.group(1).upper()
        prefix = line[: m.start()]
        after = line[m.end():]
        has_delim = bool(DELIM_AFTER_RE.match(after))
        in_comment = False
        first_word = False
        if is_doc:
            in_comment = True
            first_word = bool(DOC_FIRST_WORD_RE.match(prefix))
        else:
            pos, mlen = -1, 0
            for mk in markers:
                idx = prefix.rfind(mk)
                if idx > pos:
                    pos, mlen = idx, len(mk)
            stripped = prefix.strip()
            if pos >= 0:
                in_comment = True
                first_word = bool(FIRST_WORD_FILLER_RE.match(prefix[pos + mlen:]))
            elif stripped.startswith("*"):
                in_comment = True  # block comment continuation ( * <tag> ...)
                first_word = bool(FIRST_WORD_FILLER_RE.match(stripped))
            elif stripped == "" and has_delim and after.strip() != "":
                in_comment = True  # docstring / block-comment body line like "<tag>: ..."
                first_word = True
        if not in_comment:
            continue
        if tag in AMBIGUOUS_TAGS and not (first_word or (has_delim and after.strip() != "")):
            continue
        if tag == "XXX" and re.search(r"XXX[-.]X|X-XXX|XXXX|\dXXX|XXX\d", line):
            continue  # placeholder patterns such as "XXX-XXX" or "0XXX"
        if tag == "XXX" and (line[m.start() - 1:m.start()] == "-" or re.match(r"-[A-Za-z0-9]", after)):
            continue  # placeholder inside a name such as "--color-XXX-soft" or "XXX-config"
        found.append((tag, m))
    return found


def extract_note(line, match):
    rest = line[match.end():]
    owner = None
    om = OWNER_PAREN_RE.match(rest)
    if om:
        owner = om.group(1).strip()
        rest = rest[om.end():]
    else:
        om = OWNER_AT_RE.match(rest)
        if om:
            owner = om.group(1)
            rest = rest[om.end():]
    rest = LEADING_JUNK_RE.sub("", rest)
    rest = TRAILING_CLOSERS_RE.sub("", rest).strip()
    if len(rest) > 300:
        rest = rest[:297] + "..."
    return rest, owner


def extract_tickets(text):
    tickets = []
    for t in TICKET_RE.findall(text):
        prefix = t.split("-", 1)[0] if re.match(r"^[A-Z]", t) else ""
        if prefix and prefix in TICKET_FALSE_PREFIXES:
            continue
        if t not in tickets:
            tickets.append(t)
    return tickets


def parse_dates(text):
    out = []
    for y, mo, d in DATE_ISO_RE.findall(text):
        try:
            out.append(date(int(y), int(mo), int(d) if d else 28))
        except ValueError:
            pass
    for d, mo, y in DATE_EU_RE.findall(text):
        try:
            out.append(date(int(y), int(mo), int(d)))
        except ValueError:
            pass
    return out


# ---------------------------------------------------------------------------
# Git analysis
# ---------------------------------------------------------------------------


class GitInfo(object):
    def __init__(self):
        self.available = False
        self.has_commits = False
        self.toplevel = None
        self.shallow = False
        self.head = None
        self.branch = None
        self.commit_count = None
        self.oldest_commit_ts = None
        self.history_days = None
        self.window_commits = 0
        self.file_commits = Counter()
        self.file_fix_commits = Counter()
        self.dir_fix_commits = Counter()
        self.file_last_change = {}
        self.churn_percentile = {}
        self.modified_files = set()
        self.active_authors = set()
        self.file_authors = defaultdict(Counter)
        self.notes = []


def git_probe(scan_root):
    gi = GitInfo()
    code, out = run_git(["rev-parse", "--show-toplevel"], scan_root, timeout=30)
    if code != 0 or not out.strip():
        if code == 127:
            gi.notes.append("git executable not found on PATH")
        else:
            gi.notes.append("not a git repository")
        return gi
    gi.available = True
    # realpath: macOS temp dirs (/var -> /private/var) and Windows short
    # names (RUNNER~1) would otherwise make paths relative to the wrong root.
    gi.toplevel = os.path.realpath(os.path.normpath(out.strip()))
    code, out = run_git(["rev-parse", "--verify", "-q", "HEAD"], gi.toplevel, timeout=30)
    if code != 0 or not out.strip():
        gi.notes.append("repository has no commits yet")
        return gi
    gi.has_commits = True
    gi.head = out.strip()[:12]
    code, out = run_git(["rev-parse", "--abbrev-ref", "HEAD"], gi.toplevel, timeout=30)
    gi.branch = out.strip() if code == 0 else None
    code, out = run_git(["rev-parse", "--is-shallow-repository"], gi.toplevel, timeout=30)
    gi.shallow = code == 0 and out.strip() == "true"
    if gi.shallow:
        gi.notes.append("shallow clone: ages are lower bounds and churn may be under-counted")
    code, out = run_git(["rev-list", "--count", "HEAD"], gi.toplevel, timeout=120)
    if code == 0 and out.strip().isdigit():
        gi.commit_count = int(out.strip())
    code, out = run_git(["log", "--max-parents=0", "--format=%at", "HEAD"], gi.toplevel, timeout=120)
    stamps = [int(s) for s in out.split() if s.strip().isdigit()] if code == 0 else []
    if stamps:
        gi.oldest_commit_ts = min(stamps)
    return gi


def git_churn(gi, since_days, now_ts):
    since_ts = int(now_ts - since_days * 86400)
    code, out = run_git(
        ["log", "--no-merges", "--since=@%d" % since_ts, "--format=%x1e%H%x1f%at%x1f%an%x1f%ae%x1f%s", "--name-only", "HEAD"],
        gi.toplevel, timeout=600,
    )
    if code != 0:
        gi.notes.append("git log failed; churn data unavailable")
        return
    boundary = set()
    if gi.shallow:
        # In a shallow clone the boundary commit looks as if it added every
        # file, which would inflate churn. Skip it.
        c2, shallow_path = run_git(["rev-parse", "--git-path", "shallow"], gi.toplevel, timeout=30)
        if c2 == 0 and shallow_path.strip():
            sp = shallow_path.strip()
            if not os.path.isabs(sp):
                sp = os.path.join(gi.toplevel, sp)
            try:
                with open(sp, "r", encoding="utf-8") as fh:
                    boundary = set(line.strip() for line in fh if line.strip())
            except OSError:
                pass
    for record in out.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        lines = record.split("\n")
        header = lines[0].split("\x1f")
        if len(header) < 5:
            continue
        if header[0] in boundary:
            continue
        try:
            ts = int(header[1])
        except ValueError:
            continue
        is_fix = bool(FIX_COMMIT_RE.search(header[4]))
        gi.window_commits += 1
        for who in (header[2], header[3]):
            if who.strip():
                gi.active_authors.add(who.strip().lower())
        dirs_touched = set()
        for path in lines[1:]:
            path = path.strip().replace("\\", "/")
            if not path:
                continue
            gi.file_commits[path] += 1
            if header[2].strip():
                gi.file_authors[path][header[2].strip()] += 1
            if path not in gi.file_last_change or ts > gi.file_last_change[path]:
                gi.file_last_change[path] = ts
            if is_fix:
                gi.file_fix_commits[path] += 1
                dirs_touched.add(os.path.dirname(path))
        for d in dirs_touched:
            gi.dir_fix_commits[d] += 1
    counts = sorted(gi.file_commits.values())
    total = len(counts)
    if total:
        import bisect
        for path, c in gi.file_commits.items():
            below = bisect.bisect_left(counts, c)
            gi.churn_percentile[path] = int(round(100.0 * below / total))


def git_modified_files(gi):
    code, out = run_git(["status", "--porcelain", "-z", "--untracked-files=no"], gi.toplevel, timeout=120)
    if code != 0:
        return
    for entry in out.split("\0"):
        if len(entry) > 3:
            gi.modified_files.add(entry[3:].replace("\\", "/"))


BLAME_HEADER_RE = re.compile(r"^([0-9a-f]{40,64}) (\d+) (\d+)(?: \d+)?$")


def parse_line_porcelain(out):
    result = {}
    lines = out.split("\n")
    i = 0
    n = len(lines)
    while i < n:
        m = BLAME_HEADER_RE.match(lines[i])
        if not m:
            i += 1
            continue
        info = {"sha": m.group(1)}
        final_line = int(m.group(3))
        i += 1
        while i < n and not lines[i].startswith("\t"):
            key, _, value = lines[i].partition(" ")
            info[key] = value
            i += 1
        i += 1
        result[final_line] = info
    return result


def git_blame_file(toplevel, rel_path, line_numbers):
    results = {}
    ordered = sorted(set(line_numbers))
    for start in range(0, len(ordered), 150):
        chunk = ordered[start:start + 150]
        args = ["blame", "--line-porcelain", "-w", "-M"]
        for ln in chunk:
            args += ["-L", "%d,%d" % (ln, ln)]
        args += ["--", rel_path]
        code, out = run_git(args, toplevel, timeout=180)
        if code != 0:
            return None
        results.update(parse_line_porcelain(out))
    return results


def git_line_history(toplevel, rel_path, line_no, since_ts):
    code, out = run_git(
        ["log", "--no-merges", "--since=@%d" % since_ts, "--format=%x01%H", "-L", "%d,%d:%s" % (line_no, line_no, rel_path)],
        toplevel, timeout=20,
    )
    if code != 0:
        return None
    return out.count("\x01")


# ---------------------------------------------------------------------------
# Scoring (see references/scoring-rubric.md)
# ---------------------------------------------------------------------------


def age_points(age_days):
    if age_days is None:
        return 8
    if age_days < 30:
        return 0
    if age_days < 90:
        return 6
    if age_days < 180:
        return 12
    if age_days < 365:
        return 17
    if age_days < 730:
        return 21
    return 25


def churn_points(commits, hotspot):
    if commits <= 0:
        pts = 0
    elif commits <= 2:
        pts = 4
    elif commits <= 5:
        pts = 9
    elif commits <= 10:
        pts = 14
    else:
        pts = 18
    if hotspot:
        pts += 2
    return min(pts, 20)


def fix_points(file_fix, dir_fix):
    if file_fix >= 3:
        return 10
    if file_fix >= 1:
        return 6
    if dir_fix >= 2:
        return 4
    if dir_fix == 1:
        return 2
    return 0


def detect_domains(path, text, context, custom_domains, critical_globs):
    """Return dict domain -> (weight, source)."""
    hits = {}
    path_n = norm_for_match(path)
    text_n = norm_for_match(text)
    ctx_n = norm_for_match(" ".join(context))
    for name, (weight, pattern) in custom_domains.items():
        rx = pattern
        if rx.search(text_n):
            hits[name] = (weight, "note")
        elif rx.search(path_n):
            hits[name] = (weight, "path")
        elif rx.search(ctx_n):
            hits[name] = (max(1, weight // 2), "context")
    if critical_globs and matches_any(path, critical_globs):
        hits["critical-path"] = (20, "config")
    return hits


def score_item(item, gi, git_used, today, history_covers_window):
    reasons = []
    tag = item["tag"]
    text = item["text"]
    kind = item["kind"]

    tag_pts = TAG_WEIGHTS.get(tag, DEFAULT_TAG_WEIGHT)
    reasons.append("%s tag (+%d)" % (tag, tag_pts))

    g = item["git"]
    age = g.get("age_days")
    a_pts = age_points(age)
    if age is None:
        reasons.append("age unknown (+%d neutral)" % a_pts)
    else:
        lb = " (lower bound, shallow clone)" if g.get("age_is_lower_bound") else ""
        reasons.append("age %dd%s (+%d)" % (age, lb, a_pts))

    commits = g.get("file_commits_window") or 0
    hotspot = bool(g.get("hotspot"))
    c_pts = churn_points(commits, hotspot) if git_used else 0
    if git_used and commits:
        reasons.append("file churn %d commits/%dd, p%s%s (+%d)" % (
            commits, item["_window"], g.get("churn_percentile"), ", hotspot" if hotspot else "", c_pts))

    f_pts = fix_points(g.get("file_fix_commits_window") or 0, g.get("dir_fix_commits_window") or 0) if git_used else 0
    if f_pts:
        reasons.append("recent fix commits: file %d, module %d (+%d)" % (
            g.get("file_fix_commits_window") or 0, g.get("dir_fix_commits_window") or 0, f_pts))

    domains = item["domains"]
    if domains:
        best_name = max(domains, key=lambda k: domains[k][0])
        d_pts = min(20, domains[best_name][0])
        reasons.append("domain %s via %s (+%d)" % (best_name, domains[best_name][1], d_pts))
    else:
        d_pts = DEFAULT_DOMAIN_SCORE if kind == "source" else 0
        if d_pts:
            reasons.append("general logic (+%d)" % d_pts)

    risk_hits = item["risk_hits"]
    r_pts = min(10, 4 * len(risk_hits))
    if r_pts:
        reasons.append("risk words: %s (+%d)" % (", ".join(risk_hits), r_pts))

    penalty = 0
    if item["cosmetic"] and not risk_hits:
        penalty += 5
        reasons.append("cosmetic wording (-5)")
    if kind == "test":
        penalty += 10
        reasons.append("test/fixture code (-10)")
    elif kind == "docs":
        penalty += 8
        reasons.append("docs/examples (-8)")
    if item["tickets"]:
        penalty += 3
        reasons.append("tracked by ticket %s (-3)" % item["tickets"][0])

    raw = tag_pts + a_pts + c_pts + f_pts + d_pts + r_pts - penalty
    score = clamp(raw, 0, 100)
    level = priority_from_score(score)

    # ---- floors (raise) ----
    domain_names = set(domains.keys())
    high_impact = bool(domain_names & F2_DOMAINS)
    max_domain_w = max([w for w, _ in domains.values()] or [0])
    floor_reason = None
    if tag in SEVERE_TAGS and age is not None and age >= 90 and (hotspot or commits >= 6):
        floor = "critical"
        floor_reason = "floor F1: old %s in a frequently changing file" % tag
    elif high_impact and kind == "source" and (tag in SEVERE_TAGS or risk_hits):
        floor = "critical"
        floor_reason = "floor F2: %s marker in %s-sensitive code" % (
            "risky" if risk_hits else tag, "/".join(sorted(domain_names & F2_DOMAINS)))
    elif kind == "source" and ((age is not None and age >= 90 and max_domain_w >= 10) or high_impact):
        floor = "high"
        floor_reason = "floor F3: long-standing or high-impact note in business-relevant code"
    else:
        floor = None
    if floor and PRIORITY_ORDER.index(floor) < PRIORITY_ORDER.index(level):
        level = floor
        score = max(score, PRIORITY_BANDS[floor][0])
        reasons.append(floor_reason)

    # ---- caps (lower) ----
    sec_risk = bool(risk_hits) and ("security" in domain_names or "critical-path" in domain_names)
    if kind in ("test", "docs") and not sec_risk and PRIORITY_ORDER.index(level) < PRIORITY_ORDER.index("high"):
        level = "high"
        score = min(score, PRIORITY_BANDS["high"][1])
        reasons.append("cap C1: test/docs code capped at high")
    if item["cosmetic"] and not risk_hits and PRIORITY_ORDER.index(level) < PRIORITY_ORDER.index("medium"):
        level = "medium"
        score = min(score, PRIORITY_BANDS["medium"][1])
        reasons.append("cap C2: cosmetic note capped at medium")
    if (age is not None and age < 14 and not risk_hits and not high_impact
            and PRIORITY_ORDER.index(level) < PRIORITY_ORDER.index("medium")):
        level = "medium"
        score = min(score, PRIORITY_BANDS["medium"][1])
        reasons.append("cap C3: note younger than 14 days capped at medium")

    # ---- obsolescence signals ----
    signals = item["signals"]
    for d in parse_dates(text):
        if d < today and DEADLINE_WORD_RE.search(text.lower()):
            signals.append("deadline_passed:%s" % d.isoformat())
            break
    temporary = tag in ("TEMP", "WORKAROUND") or bool(TEMPORARY_RE.search(text.lower()))
    if temporary:
        if age is not None and age >= 180:
            signals.append("stale_temporary")
        else:
            signals.append("temporary")
    if (git_used and history_covers_window and age is not None and age >= 365 and commits == 0):
        signals.append("dormant_file")
    if item["tickets"]:
        signals.append("verify_ticket_status")
    if len(text.strip()) < 4:
        signals.append("no_description")

    has_deadline = any(s.startswith("deadline_passed") for s in signals)
    if level == "critical":
        bucket = "fix_now"
    elif has_deadline:
        bucket = "remove_candidate"
    elif ("stale_temporary" in signals or "dormant_file" in signals) and level in ("medium", "low"):
        bucket = "remove_candidate"
    elif level in ("high", "medium"):
        bucket = "schedule"
    else:
        bucket = "monitor"

    item["score"] = int(score)
    item["priority"] = level
    item["bucket"] = bucket
    item["reasons"] = reasons


def classify_kind(rel_path, ext_key):
    if TEST_PATH_RE.search(rel_path):
        return "test"
    if ext_key in DOC_EXTS or DOCS_PATH_RE.search(rel_path):
        return "docs"
    if ext_key in CONFIG_EXTS:
        return "config"
    return "source"


# ---------------------------------------------------------------------------
# Main scan
# ---------------------------------------------------------------------------


def scan(args):
    started = time.time()
    scan_root = os.path.realpath(os.path.abspath(args.path))
    if not os.path.isdir(scan_root):
        eprint("error: path is not a directory: %s" % scan_root)
        sys.exit(2)

    if args.today:
        try:
            today = datetime.strptime(args.today, "%Y-%m-%d").date()
        except ValueError:
            eprint("error: --today must be YYYY-MM-DD")
            sys.exit(2)
        now_ts = datetime(today.year, today.month, today.day, 12, tzinfo=timezone.utc).timestamp()
    else:
        now_ts = time.time()
        today = datetime.fromtimestamp(now_ts, tz=timezone.utc).date()

    gi = GitInfo()
    if not args.no_git:
        gi = git_probe(scan_root)
    else:
        gi.notes.append("git analysis disabled by --no-git")
    git_ok = gi.available
    base_root = gi.toplevel if git_ok else scan_root
    pathspec = os.path.relpath(scan_root, base_root).replace("\\", "/") if git_ok else "."
    if pathspec.startswith(".."):
        pathspec = "."

    config, config_path = load_config(base_root, args.config)
    if not config and scan_root != base_root and not args.config:
        config, config_path = load_config(scan_root, None)

    tags = list(DEFAULT_TAGS)
    if config.get("tags"):
        tags = [str(t).upper() for t in config["tags"]]
    for t in config.get("extra_tags", []) or []:
        if str(t).upper() not in tags:
            tags.append(str(t).upper())
    if args.tags:
        tags = [t.strip().upper() for t in args.tags.split(",") if t.strip()]
    if args.include_notes and "NOTE" not in tags:
        tags.append("NOTE")

    excluded_dirs = set(EXCLUDED_DIRS)
    for d in (config.get("allow_dirs", []) or []) + (args.allow_dir or []):
        excluded_dirs.discard(d)
    for d in config.get("exclude_dirs", []) or []:
        excluded_dirs.add(d)
    exclude_globs = list(config.get("exclude", []) or []) + (args.exclude or [])
    include_globs = list(config.get("include", []) or []) + (args.include or [])
    critical_globs = list(config.get("critical_paths", []) or [])
    since_days = args.since_days or int(config.get("since_days", 180) or 180)

    custom_domains = {k: (w, re.compile(p)) for k, (w, p) in DOMAINS.items()}
    for name, spec in (config.get("domains", {}) or {}).items():
        try:
            weight = int(spec.get("weight", 12))
            kws = [re.escape(str(k).lower()) for k in spec.get("keywords", []) if str(k).strip()]
            if kws:
                custom_domains[name] = (clamp(weight, 1, 20), re.compile(_B + "(" + "|".join(kws) + r")\w*" + _E))
                if weight >= 18:
                    F2_DOMAINS.add(name)
        except (AttributeError, ValueError, TypeError):
            eprint("warning: ignoring malformed domain config for %r" % name)

    tag_re = build_tag_regex(tags, args.ignore_case)

    files = discover_files(scan_root, base_root, git_ok, pathspec, excluded_dirs, exclude_globs, include_globs)
    if args.max_files and len(files) > args.max_files:
        gi.notes.append("file limit reached: scanned first %d of %d files" % (args.max_files, len(files)))
        files = files[: args.max_files]

    items = []
    files_with_hits = defaultdict(list)
    scanned_files = 0
    for rel in files:
        full = os.path.join(base_root, rel)
        lines = read_text_lines(full)
        if lines is None:
            continue
        scanned_files += 1
        ext_key = file_ext_key(rel)
        is_doc = ext_key in DOC_EXTS
        markers = EXT_MARKERS.get(ext_key, DEFAULT_MARKERS)
        kind = classify_kind(rel, ext_key)
        for idx, line in enumerate(lines):
            if len(line) > MAX_LINE_CHARS:
                continue
            hits = detect_markers(line, tag_re, markers, is_doc)
            if not hits:
                continue
            best_tag = max((h[0] for h in hits), key=lambda t: TAG_WEIGHTS.get(t, DEFAULT_TAG_WEIGHT))
            text, owner = extract_note(line, hits[0][1])
            before = [l.strip()[:160] for l in lines[max(0, idx - 2):idx]]
            after = [l.strip()[:160] for l in lines[idx + 1:idx + 3]]
            item = {
                "file": rel,
                "line": idx + 1,
                "tag": best_tag,
                "tags_on_line": sorted(set(h[0] for h in hits)),
                "text": text,
                "owner": owner,
                "tickets": extract_tickets(line),
                "kind": kind,
                "context_before": before,
                "context_after": after,
                "git": {},
                "signals": [],
            }
            items.append(item)
            files_with_hits[rel].append(item)

    # ---- git enrichment ----
    git_used = git_ok and gi.has_commits
    history_covers_window = False
    if git_used:
        git_churn(gi, since_days, now_ts)
        git_modified_files(gi)
        if gi.oldest_commit_ts:
            gi.history_days = int((now_ts - gi.oldest_commit_ts) // 86400)
            history_covers_window = gi.history_days >= since_days and not gi.shallow
            if gi.history_days < since_days:
                gi.notes.append("history (%d days) is shorter than the churn window (%d days)" % (gi.history_days, since_days))

        def blame_job(rel):
            return rel, git_blame_file(gi.toplevel, rel, [it["line"] for it in files_with_hits[rel]])

        jobs = max(1, args.jobs)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            blame_results = dict(pool.map(blame_job, list(files_with_hits.keys())))

        for rel, file_items in files_with_hits.items():
            blame = blame_results.get(rel)
            commits = gi.file_commits.get(rel, 0)
            pct = gi.churn_percentile.get(rel, 0) if commits else 0
            hotspot = commits >= 10 or (commits >= 3 and pct >= 80)
            dir_fix = gi.dir_fix_commits.get(os.path.dirname(rel), 0)
            last = gi.file_last_change.get(rel)
            for it in file_items:
                g = {
                    "tracked": blame is not None,
                    "committed": False,
                    "author": None,
                    "date": None,
                    "age_days": None,
                    "age_is_lower_bound": False,
                    "commit": None,
                    "commit_summary": None,
                    "file_commits_window": commits,
                    "file_fix_commits_window": gi.file_fix_commits.get(rel, 0),
                    "dir_fix_commits_window": dir_fix,
                    "churn_percentile": pct,
                    "hotspot": hotspot,
                    "file_last_change_days": int((now_ts - last) // 86400) if last else None,
                    "line_commits_window": None,
                }
                info = blame.get(it["line"]) if blame else None
                if blame is None:
                    g["age_days"] = 0
                    it["signals"].append("untracked_file")
                elif info:
                    sha = info.get("sha", "")
                    if set(sha) == {"0"}:
                        g["age_days"] = 0
                        it["signals"].append("uncommitted")
                    else:
                        try:
                            ts = int(info.get("author-time", "0"))
                        except ValueError:
                            ts = 0
                        if ts:
                            g["committed"] = True
                            g["date"] = iso_from_ts(ts)
                            g["age_days"] = max(0, int((now_ts - ts) // 86400))
                            g["author"] = info.get("author")
                            # used only to tell whether the author is still active; never written to reports
                            it["_author_email"] = (info.get("author-mail") or "").strip("<>").lower() or None
                            g["commit"] = sha[:10]
                            g["commit_summary"] = (info.get("summary") or "")[:120]
                            if "boundary" in info and gi.shallow:
                                g["age_is_lower_bound"] = True
                it["git"] = g
    else:
        for it in items:
            it["git"] = {"tracked": None, "committed": None, "age_days": None, "hotspot": False,
                         "file_commits_window": 0, "file_fix_commits_window": 0, "dir_fix_commits_window": 0,
                         "churn_percentile": None, "line_commits_window": None}
            it["signals"].append("age_unknown")

    # ---- duplicates ----
    norm_counts = Counter(re.sub(r"\W+", " ", it["text"].lower()).strip() for it in items if it["text"])
    for it in items:
        key = re.sub(r"\W+", " ", it["text"].lower()).strip()
        if key and norm_counts[key] >= 3:
            it["signals"].append("duplicate_note:x%d" % norm_counts[key])

    # ---- domains, risk, scoring ----
    for it in items:
        it["_window"] = since_days
        it["domains"] = detect_domains(it["file"], (it["owner"] or "") + " " + it["text"],
                                       it["context_before"] + it["context_after"], custom_domains, critical_globs)
        lowered = norm_for_match(it["text"])
        it["risk_hits"] = sorted(set(m.group(0) for m in RISK_RE.finditer(lowered)))[:5]
        it["cosmetic"] = bool(COSMETIC_RE.search(lowered))
        score_item(it, gi, git_used, today, history_covers_window)

    items.sort(key=lambda x: (-x["score"], -(x["git"].get("age_days") or 0), x["file"], x["line"]))

    # ---- line-level history for the top items ----
    if git_used and args.line_history > 0:
        since_ts = int(now_ts - since_days * 86400)
        candidates = [it for it in items if it["git"].get("committed") and it["file"] not in gi.modified_files]
        candidates = candidates[: args.line_history]

        def lh_job(it):
            return it, git_line_history(gi.toplevel, it["file"], it["line"], since_ts)

        with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
            for it, count in pool.map(lh_job, candidates):
                it["git"]["line_commits_window"] = count
                if count is not None and count >= 3:
                    it["signals"].append("line_hotspot")

    for i, it in enumerate(items, 1):
        it["id"] = "TDR-%03d" % i
        it["domains"] = sorted(it["domains"].keys())
        it.pop("_window", None)

    # ---- ownership, fingerprints and PR diff ----
    codeowners_rules, codeowners_path = load_codeowners(base_root)
    for it in items:
        it["fingerprint"] = fingerprint(it)
        it["ownership"] = assign_owner(it, codeowners_rules, gi, git_used)
        it.pop("_author_email", None)
    diff_info = None
    if args.diff_base:
        if not git_used:
            eprint("error: --diff-base needs a git repository with commits")
            sys.exit(2)
        diff_info = apply_diff(gi, args.diff_base, items, tag_re, pathspec)
        if diff_info is None:
            eprint("error: cannot diff against %r (is the ref fetched? use actions/checkout with fetch-depth: 0)"
                   % args.diff_base)
            sys.exit(2)

    all_items = items
    if args.only_new:
        if diff_info is None:
            eprint("error: --only-new needs --diff-base")
            sys.exit(2)
        items = [it for it in items if it.get("new_in_diff")]
    if args.min_priority:
        limit = PRIORITY_ORDER.index(args.min_priority)
        items = [it for it in items if PRIORITY_ORDER.index(it["priority"]) <= limit]
    if args.bucket:
        items = [it for it in items if it["bucket"] in args.bucket]

    summary = {
        "total_markers": len(all_items),
        "by_priority": {p: sum(1 for it in all_items if it["priority"] == p) for p in PRIORITY_ORDER},
        "by_bucket": {b: sum(1 for it in all_items if it["bucket"] == b) for b in BUCKET_LABELS},
        "by_tag": dict(Counter(it["tag"] for it in all_items).most_common()),
        "by_kind": dict(Counter(it["kind"] for it in all_items).most_common()),
        "top_files": [
            {"file": f, "markers": c, "max_score": max(it["score"] for it in all_items if it["file"] == f)}
            for f, c in Counter(it["file"] for it in all_items).most_common(10)
        ],
        "oldest": None,
        "by_owner": dict(Counter(it["ownership"]["suggested"] or "(unassigned)" for it in all_items).most_common(10)),
        "diff": diff_info,
    }
    aged = [it for it in all_items if it["git"].get("age_days") is not None and it["git"].get("committed")]
    if aged:
        o = max(aged, key=lambda x: x["git"]["age_days"])
        summary["oldest"] = {"id": o["id"], "file": o["file"], "line": o["line"], "age_days": o["git"]["age_days"]}

    meta = {
        "tool": "tech-debt-radar",
        "version": VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "today": today.isoformat(),
        "scan_root": scan_root,
        "repo_root": base_root,
        "config_file": config_path,
        "codeowners_file": codeowners_path,
        "files_considered": len(files),
        "files_scanned": scanned_files,
        "tags": tags,
        "churn_window_days": since_days,
        "elapsed_seconds": round(time.time() - started, 2),
        "git": {
            "available": gi.available,
            "has_commits": gi.has_commits,
            "used": git_used,
            "shallow": gi.shallow,
            "head": gi.head,
            "branch": gi.branch,
            "commit_count": gi.commit_count,
            "history_days": gi.history_days,
            "commits_in_window": gi.window_commits,
        },
        "limitations": gi.notes,
    }

    total_listed = len(items)
    fail_on = None
    if args.fail_on:
        limit = PRIORITY_ORDER.index(args.fail_on)
        hits = [it["id"] for it in items if PRIORITY_ORDER.index(it["priority"]) <= limit]
        fail_on = {"threshold": args.fail_on, "count": len(hits), "ids": hits[:50]}
    meta["link_base"] = args.link_base
    if args.top and args.top > 0:
        items = items[: args.top]

    if not args.with_context:
        for it in items:
            it.pop("context_before", None)
            it.pop("context_after", None)

    report = {"meta": meta, "summary": summary, "items_listed": len(items),
              "items_matching_filter": total_listed, "items": items}
    if fail_on is not None:
        report["fail_on"] = fail_on
    return report


# ---------------------------------------------------------------------------
# Ownership (CODEOWNERS + git blame)
# ---------------------------------------------------------------------------

CODEOWNERS_LOCATIONS = (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS")


def codeowners_regex(pattern):
    """Translate a CODEOWNERS (gitignore-style) pattern into a regex."""
    dir_only = pattern.endswith("/")
    core = pattern.strip("/")
    anchored = pattern.startswith("/") or "/" in core
    out = []
    i = 0
    while i < len(core):
        if core.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif core.startswith("**", i):
            out.append(".*")
            i += 2
        elif core[i] == "*":
            out.append("[^/]*")
            i += 1
        elif core[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(core[i]))
            i += 1
    body = "".join(out)
    prefix = "^" if anchored else "^(?:.*/)?"
    last = core.rsplit("/", 1)[-1]
    if dir_only or last == "**":
        suffix = "/.*$" if dir_only else "$"
    elif "*" in last or "?" in last:
        suffix = "$"  # GitHub: "docs/*" owns docs/a.md but not docs/sub/a.md
    else:
        suffix = "(?:/.*)?$"
    if core in ("*", "**", ""):
        return re.compile("^.*$")
    return re.compile(prefix + body + suffix)


def load_codeowners(root):
    for rel in CODEOWNERS_LOCATIONS:
        path = os.path.join(root, *rel.split("/"))
        if not os.path.isfile(path):
            continue
        rules = []
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for raw in fh:
                    line = raw.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split()
                    owners = []
                    for p in parts[1:]:
                        if p.startswith("#"):
                            break
                        owners.append(p)
                    try:
                        rules.append((codeowners_regex(parts[0]), parts[0], owners))
                    except re.error:
                        continue
        except OSError:
            continue
        return rules, rel
    return [], None


def codeowners_for(rules, rel_path):
    owners = None
    for rx, _pattern, rule_owners in rules:
        if rx.match(rel_path):
            owners = rule_owners  # last matching rule wins
    return owners or []


def assign_owner(it, rules, gi, git_used):
    co = codeowners_for(rules, it["file"])
    g = it.get("git") or {}
    blame = g.get("author")
    email = it.get("_author_email")
    active = None
    if git_used and blame:
        active = blame.lower() in gi.active_authors or bool(email and email.lower() in gi.active_authors)
    if it.get("owner"):
        suggested, source = it["owner"], "note"
    elif co:
        suggested, source = co[0], "codeowners"
    elif blame and active is False and gi.file_authors.get(it["file"]):
        # the author of the line is no longer committing: hand it to whoever works on the file now
        suggested, source = gi.file_authors[it["file"]].most_common(1)[0][0], "recent_committer"
    elif blame and blame != "Not Committed Yet":
        suggested, source = blame, "blame"
    else:
        suggested, source = None, None
    return {
        "suggested": suggested,
        "source": source,
        "note_owner": it.get("owner"),
        "codeowners": co,
        "blame_author": blame,
        "blame_author_active": active,
        "recent_committers": [a for a, _ in gi.file_authors[it["file"]].most_common(3)] if git_used else [],
    }


def fingerprint(it):
    text = re.sub(r"\s+", " ", (it.get("text") or "").lower()).strip()
    key = "%s|%s|%s" % (it["file"], it["tag"], text or "line:%d" % it["line"])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Pull-request diff
# ---------------------------------------------------------------------------

HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def _diff_path(raw):
    raw = raw.rstrip("\t").strip()
    if raw == "/dev/null":
        return None
    if raw.startswith('"') and raw.endswith('"'):
        raw = raw[1:-1]
    if raw[:2] in ("a/", "b/"):
        raw = raw[2:]
    return raw


def parse_unified_diff(out):
    """Return ({new_path: set(added line numbers)}, [(old_path, removed text)])."""
    added = defaultdict(set)
    removed = []
    old = new = None
    in_header = False
    new_ln = 0
    for line in out.split("\n"):
        if line.startswith("diff --git "):
            old = new = None
            in_header = True
            continue
        if in_header:
            if line.startswith("--- "):
                old = _diff_path(line[4:])
            elif line.startswith("+++ "):
                new = _diff_path(line[4:])
            elif line.startswith("@@"):
                in_header = False
            else:
                continue
        if line.startswith("@@"):
            m = HUNK_RE.match(line)
            new_ln = int(m.group(3)) if m else 0
            continue
        if line.startswith("+") and new:
            added[new].add(new_ln)
            new_ln += 1
        elif line.startswith("-") and old:
            removed.append((old, line[1:]))
    return added, removed


def apply_diff(gi, base, items, tag_re, pathspec):
    code, out = run_git(["rev-parse", "--verify", "-q", base + "^{commit}"], gi.toplevel, timeout=30)
    if code != 0 or not out.strip():
        return None
    base_sha = out.strip()
    code, out = run_git(["merge-base", base_sha, "HEAD"], gi.toplevel, timeout=120)
    merge_base = out.strip() if code == 0 and out.strip() else base_sha
    code, out = run_git(["-c", "core.quotePath=false", "diff", "-U0", "--no-color", "--no-ext-diff", "-M",
                         merge_base, "--", pathspec], gi.toplevel, timeout=600)
    if code != 0:
        return None
    added, removed_lines = parse_unified_diff(out)

    def key(tag, text):
        return tag, re.sub(r"\W+", " ", (text or "").lower()).strip()

    removed_all = []
    for old_path, text in removed_lines:
        ext_key = file_ext_key(old_path)
        hits = detect_markers(text, tag_re, EXT_MARKERS.get(ext_key, DEFAULT_MARKERS), ext_key in DOC_EXTS)
        if not hits:
            continue
        tag = max((h[0] for h in hits), key=lambda t: TAG_WEIGHTS.get(t, DEFAULT_TAG_WEIGHT))
        note, _owner = extract_note(text, hits[0][1])
        removed_all.append({"file": old_path, "tag": tag, "text": note})
    pool = Counter(key(r["tag"], r["text"]) for r in removed_all)
    new_items = []
    moved = 0
    for it in items:
        it["new_in_diff"] = False
        if it["line"] in added.get(it["file"], ()) or "untracked_file" in it["signals"]:
            k = key(it["tag"], it["text"])
            if pool[k] > 0:
                pool[k] -= 1  # same note deleted elsewhere: the marker moved or the line was edited
                moved += 1
                it["signals"].append("moved_in_diff")
                continue
            it["new_in_diff"] = True
            it["signals"].append("new_in_diff")
            new_items.append(it)
    removed = []
    for r in removed_all:
        k = key(r["tag"], r["text"])
        if pool[k] > 0:
            pool[k] -= 1
            removed.append(r)
    return {
        "base": base,
        "base_commit": base_sha[:12],
        "merge_base": merge_base[:12],
        "files_changed": len(added),
        "added": len(new_items),
        "removed": len(removed),
        "net": len(new_items) - len(removed),
        "moved": moved,
        "added_by_priority": {p: sum(1 for it in new_items if it["priority"] == p) for p in PRIORITY_ORDER},
        "removed_items": removed[:50],
    }


# ---------------------------------------------------------------------------
# Trend history
# ---------------------------------------------------------------------------


def write_history(path, report):
    data = {"tool": "tech-debt-radar", "snapshots": []}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict) and isinstance(loaded.get("snapshots"), list):
                data = loaded
        except (OSError, ValueError):
            eprint("warning: %s is not a valid history file; starting a new one" % path)
    meta, summary = report["meta"], report["summary"]
    snap = {
        "date": meta["today"],
        "generated_at": meta["generated_at"],
        "head": meta["git"]["head"],
        "branch": meta["git"]["branch"],
        "version": meta["version"],
        "total": summary["total_markers"],
        "by_priority": summary["by_priority"],
        "by_bucket": summary["by_bucket"],
        "by_tag": summary["by_tag"],
    }
    snaps = data["snapshots"]
    if snaps and ((snap["head"] and snaps[-1].get("head") == snap["head"]) or snaps[-1].get("date") == snap["date"]):
        snaps[-1] = snap  # same commit or same day: replace, keep one point per day
    else:
        snaps.append(snap)
    data["snapshots"] = snaps[-1000:]
    out_dir = os.path.dirname(os.path.abspath(path))
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return len(data["snapshots"])


# ---------------------------------------------------------------------------
# Renderers
# ---------------------------------------------------------------------------


def md_escape(text):
    return (text or "").replace("|", "\\|").replace("\n", " ")


def render_md(report):
    meta, summary, items = report["meta"], report["summary"], report["items"]
    g = meta["git"]
    out = []
    out.append("# tech-debt-radar scan")
    out.append("")
    out.append("- Repository: `%s`" % meta["repo_root"])
    out.append("- Date: %s | Files scanned: %d | Markers: %d | Churn window: %d days" % (
        meta["today"], meta["files_scanned"], summary["total_markers"], meta["churn_window_days"]))
    if g["used"]:
        out.append("- Git: HEAD `%s` on `%s`, %s commits, history %s days%s" % (
            g["head"], g["branch"], g["commit_count"], g["history_days"], ", SHALLOW CLONE" if g["shallow"] else ""))
    else:
        out.append("- Git: not used (ages and churn unknown)")
    for note in meta["limitations"]:
        out.append("- Limitation: %s" % note)
    out.append("")
    bp = summary["by_priority"]
    out.append("| Critical | High | Medium | Low |")
    out.append("|---|---|---|---|")
    out.append("| %d | %d | %d | %d |" % (bp["critical"], bp["high"], bp["medium"], bp["low"]))
    out.append("")
    out.append("Tags: " + ", ".join("%s %d" % (k, v) for k, v in summary["by_tag"].items()))
    out.append("")
    for bucket, label in BUCKET_LABELS.items():
        rows = [it for it in items if it["bucket"] == bucket]
        if not rows:
            continue
        out.append("## %s (%d)" % (label, len(rows)))
        out.append("")
        out.append("| ID | Prio | Score | Tag | Location | Age | Churn | Note | Signals |")
        out.append("|---|---|---|---|---|---|---|---|---|")
        for it in rows:
            gg = it["git"]
            age = "%sd" % gg["age_days"] if gg.get("age_days") is not None else "?"
            if gg.get("age_is_lower_bound"):
                age = ">=" + age
            churn = str(gg.get("file_commits_window") or 0)
            if gg.get("hotspot"):
                churn += " (hot)"
            out.append("| %s | %s | %d | %s | `%s:%d` | %s | %s | %s | %s |" % (
                it["id"], it["priority"], it["score"], it["tag"], it["file"], it["line"], age, churn,
                md_escape(it["text"][:120]), md_escape(", ".join(it["signals"]))))
        out.append("")
    if report["items_listed"] < report["items_matching_filter"]:
        out.append("_Showing %d of %d markers (use --top 0 for all)._" % (
            report["items_listed"], report["items_matching_filter"]))
    return "\n".join(out) + "\n"


def render_csv(report):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "priority", "score", "bucket", "tag", "file", "line", "text", "owner", "tickets",
                "kind", "age_days", "author", "date", "file_commits_window", "fix_commits_window",
                "hotspot", "domains", "signals", "reasons"])
    for it in report["items"]:
        g = it["git"]
        w.writerow([it["id"], it["priority"], it["score"], it["bucket"], it["tag"], it["file"], it["line"],
                    it["text"], it.get("owner") or "", " ".join(it["tickets"]), it["kind"],
                    g.get("age_days") if g.get("age_days") is not None else "", g.get("author") or "",
                    g.get("date") or "", g.get("file_commits_window") or 0, g.get("file_fix_commits_window") or 0,
                    "yes" if g.get("hotspot") else "no", " ".join(it["domains"]), " ".join(it["signals"]),
                    "; ".join(it["reasons"])])
    return buf.getvalue()


HOMEPAGE = "https://github.com/ozkurtomer/tech-debt-radar"
PR_COMMENT_MARKER = "<!-- tech-debt-radar:pr-comment -->"
PRIORITY_ICONS = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "⚪"}


def location_link(report, it):
    base = report["meta"].get("link_base")
    if not base:
        return None
    return "%s/%s#L%d" % (base.rstrip("/"), it["file"], it["line"])


def age_label(g):
    days = g.get("age_days")
    if days is None:
        return "?"
    prefix = ">=" if g.get("age_is_lower_bound") else ""
    if days < 60:
        return "%s%dd" % (prefix, days)
    if days < 730:
        return "%s%d mo" % (prefix, days // 30)
    return "%s%.1f yr" % (prefix, days / 365.0)


def render_sarif(report):
    items = report["items"]
    tags = []
    for it in items:
        if it["tag"] not in tags:
            tags.append(it["tag"])
    rules, index = [], {}
    for tag in tags:
        index[tag] = len(rules)
        severe = tag in SEVERE_TAGS
        rules.append({
            "id": "tech-debt/%s" % tag.lower(),
            "name": "%sMarker" % tag.capitalize(),
            "shortDescription": {"text": "%s marker (forgotten work)" % tag},
            "fullDescription": {"text": "A %s comment left in the code. tech-debt-radar scores it 0-100 from the "
                                        "tag, its age, file churn, nearby bug fixes and the code it touches." % tag},
            "helpUri": HOMEPAGE + "/blob/main/references/scoring-rubric.md",
            "help": {
                "text": "Fix it, schedule it as a ticket, or delete the note if it is obsolete. "
                        "See the scoring rubric for how the score is built.",
                "markdown": "Fix it, schedule it as a ticket, or delete the note if it is obsolete. "
                            "See the [scoring rubric](%s/blob/main/references/scoring-rubric.md)." % HOMEPAGE,
            },
            "defaultConfiguration": {"level": "warning" if severe else "note"},
            "properties": {"tags": ["maintainability", "technical-debt"], "precision": "high"},
        })
    level = {"critical": "error", "high": "warning", "medium": "note", "low": "note"}
    results = []
    for it in items:
        g = it["git"]
        why = "; ".join(it.get("reasons", [])[:4])
        msg = "%s: %s (score %d, %s, %s)." % (it["tag"], it["text"] or "(empty note)", it["score"], it["priority"],
                                             BUCKET_LABELS.get(it["bucket"], it["bucket"]).lower())
        if why:
            msg += " Why: %s." % why
        owner = (it.get("ownership") or {}).get("suggested")
        results.append({
            "ruleId": "tech-debt/%s" % it["tag"].lower(),
            "ruleIndex": index[it["tag"]],
            "level": level[it["priority"]],
            "rank": float(it["score"]),
            "message": {"text": msg},
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": it["file"]},
                "region": {"startLine": it["line"]},
            }}],
            "partialFingerprints": {"techDebtRadar/v1": it.get("fingerprint") or fingerprint(it)},
            "properties": {
                "id": it["id"], "score": it["score"], "priority": it["priority"], "bucket": it["bucket"],
                "domains": it["domains"], "signals": it["signals"], "age_days": g.get("age_days"),
                "suggested_owner": owner, "tags": ["technical-debt", it["priority"]],
            },
        })
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "tech-debt-radar", "version": VERSION, "semanticVersion": VERSION,
                "informationUri": HOMEPAGE, "rules": rules,
            }},
            "automationDetails": {"id": "tech-debt-radar/"},
            "columnKind": "unicodeCodePoints",
            "results": results,
        }],
    }
    return json.dumps(sarif, ensure_ascii=False, indent=2) + "\n"


def render_pr(report, max_rows=25):
    meta, summary = report["meta"], report["summary"]
    diff = summary.get("diff")
    out = [PR_COMMENT_MARKER, "### 📡 Tech debt radar", ""]
    bp = summary["by_priority"]
    totals = "Repository total: **%d** markers (🔴 %d critical · 🟠 %d high · 🟡 %d medium · ⚪ %d low)" % (
        summary["total_markers"], bp["critical"], bp["high"], bp["medium"], bp["low"])
    if diff is None:
        out.append(totals)
        out.append("")
        rows = report["items"][:max_rows]
        title = "Top items"
    else:
        rows = [it for it in report["items"] if it.get("new_in_diff")][:max_rows]
        if diff["added"] == 0 and diff["removed"] == 0:
            out.append("✅ **This PR adds no new tech-debt markers.**")
        else:
            parts = []
            if diff["added"]:
                ap = diff["added_by_priority"]
                detail = ", ".join("%s %d %s" % (PRIORITY_ICONS[p], ap[p], p) for p in PRIORITY_ORDER if ap[p])
                parts.append("adds **%d** marker%s (%s)" % (diff["added"], "" if diff["added"] == 1 else "s", detail))
            if diff["removed"]:
                parts.append("resolves **%d**" % diff["removed"])
            net = diff["net"]
            out.append("This PR %s. Net change: **%s%d**%s" % (
                " and ".join(parts), "+" if net > 0 else "", net, " 🎉" if net < 0 else ""))
        out.append("")
        title = "New in this PR"
    if rows:
        out.append("**%s**" % title)
        out.append("")
        out.append("| | Score | Tag | Location | Note | Owner |")
        out.append("|---|---|---|---|---|---|")
        for it in rows:
            link = location_link(report, it)
            loc = "`%s:%d`" % (it["file"], it["line"])
            if link:
                loc = "[%s](%s)" % (loc, link)
            owner = (it.get("ownership") or {}).get("suggested") or ""
            out.append("| %s %s | %d | %s | %s | %s | %s |" % (
                PRIORITY_ICONS[it["priority"]], it["priority"], it["score"], it["tag"], loc,
                md_escape(it["text"][:100]) or "_(empty)_", md_escape(owner)))
        out.append("")
    if diff and diff["removed_items"]:
        out.append("<details><summary>Resolved markers (%d)</summary>" % diff["removed"])
        out.append("")
        for r in diff["removed_items"][:max_rows]:
            out.append("- ~~%s~~ `%s`: %s" % (r["tag"], r["file"], md_escape(r["text"][:100]) or "_(empty)_"))
        out.append("")
        out.append("</details>")
        out.append("")
    if diff is not None:
        out.append(totals)
        out.append("")
    out.append("<sub>[tech-debt-radar](%s) v%s · scores 0-100 from tag, age, churn, bug fixes and impact · "
               "[how scoring works](%s/blob/main/references/scoring-rubric.md)</sub>" % (HOMEPAGE, VERSION, HOMEPAGE))
    return "\n".join(out) + "\n"


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tech debt radar: __TITLE__</title>
<style>
:root{color-scheme:light;--bg:#f6f6f4;--surface:#ffffff;--text:#191919;--muted:#666666;--grid:#e7e7e7;--axis:#c2c2c2;
--border:rgba(11,11,11,.10);--crit:#dc3c3d;--high:#f18a59;--med:#fbb315;--low:#9c9c9c;--accent:#257de0}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#111111;--surface:#191919;--text:#efefef;--muted:#9c9c9c;
--grid:#303030;--axis:#474747;--border:rgba(255,255,255,.10);--low:#7a7a7a;--accent:#338ced}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:17px;margin:0 0 12px}.muted{color:var(--muted)}
.card{background:var(--surface);border:1px solid var(--border);border-radius:12px;padding:18px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px;margin:20px 0}
.tile .v{font-size:28px;font-weight:650;font-variant-numeric:tabular-nums}.tile .k{color:var(--muted);font-size:13px}
.grid2{display:grid;grid-template-columns:minmax(0,460px) minmax(0,1fr);gap:16px;margin-bottom:16px}
@media (max-width:860px){.grid2{grid-template-columns:1fr}}
.pill{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}.dot{width:10px;height:10px;border-radius:50%;display:inline-block}
.p-critical{background:var(--crit)}.p-high{background:var(--high)}.p-medium{background:var(--med)}.p-low{background:var(--low)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:13px;margin-top:8px}
svg text{fill:var(--muted);font-size:11px}
.filters{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
input,select{font:inherit;color:var(--text);background:var(--surface);border:1px solid var(--axis);border-radius:8px;padding:6px 10px}
input[type=search]{flex:1;min-width:200px}
table{width:100%;border-collapse:collapse;font-size:13px}th,td{text-align:left;padding:8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--muted);font-weight:600;cursor:pointer;user-select:none;white-space:nowrap}th:hover{color:var(--text)}
td.num{font-variant-numeric:tabular-nums;text-align:right}code{font:12px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
tr.hl{outline:2px solid var(--accent);outline-offset:-2px}
.why{color:var(--muted);font-size:12px}
#tip{position:fixed;pointer-events:none;background:var(--surface);color:var(--text);border:1px solid var(--border);border-radius:8px;
padding:8px 10px;font-size:12px;max-width:320px;box-shadow:0 4px 16px rgba(0,0,0,.18);display:none;z-index:5}
.owners td{padding:5px 8px}.bar{height:8px;border-radius:4px;background:var(--accent);display:inline-block;vertical-align:middle}
footer{margin-top:24px;color:var(--muted);font-size:12px}
</style>
</head>
<body>
<main>
<h1>📡 Tech debt radar</h1>
<div class="muted">__SUBTITLE__</div>
<div class="tiles">__TILES__</div>
<div class="grid2">
<div class="card"><h2>Radar</h2><div class="muted" style="font-size:12px;margin-bottom:6px">Each dot is a marker. Closer to the centre means a higher score. Quadrants are action buckets.</div>
__RADAR__
<div class="legend">__LEGEND__</div></div>
<div class="card"><h2>Where the debt lives</h2><table class="owners">__OWNERS__</table>
<h2 style="margin-top:18px">Hottest files</h2><table class="owners">__FILES__</table></div>
</div>
<div class="card">
<div class="filters">
<input type="search" id="q" placeholder="Filter by file, note, owner, tag...">
<select id="fp"><option value="">All priorities</option><option>critical</option><option>high</option><option>medium</option><option>low</option></select>
<select id="fb"><option value="">All buckets</option>__BUCKET_OPTS__</select>
__NEW_FILTER__
</div>
<table id="t"><thead><tr><th data-k="id">ID</th><th data-k="score">Priority</th><th data-k="score">Score</th><th data-k="tag">Tag</th>
<th data-k="loc">Location</th><th data-k="age">Age</th><th data-k="owner">Owner</th><th data-k="note">Note and why</th></tr></thead>
<tbody>__ROWS__</tbody></table>
<div class="muted" id="count" style="margin-top:8px"></div>
</div>
<footer>Generated by <a href="__HOME__">tech-debt-radar</a> v__VERSION__ on __DATE__. Scores are 0-100; see the scoring rubric for how they are built.</footer>
</main>
<div id="tip"></div>
<script>
(function(){
var rows=[].slice.call(document.querySelectorAll('#t tbody tr'));var q=document.getElementById('q'),fp=document.getElementById('fp'),fb=document.getElementById('fb'),fn=document.getElementById('fn');
function apply(){var s=q.value.toLowerCase(),p=fp.value,b=fb.value,n=fn&&fn.checked,c=0;rows.forEach(function(r){var ok=(!s||r.textContent.toLowerCase().indexOf(s)>=0)&&(!p||r.dataset.prio===p)&&(!b||r.dataset.bucket===b)&&(!n||r.dataset.new==='1');r.style.display=ok?'':'none';if(ok)c++});document.getElementById('count').textContent=c+' of '+rows.length+' markers shown'}
[q,fp,fb,fn].forEach(function(e){if(e)e.addEventListener('input',apply)});apply();
var dir={};document.querySelectorAll('#t th').forEach(function(th){th.addEventListener('click',function(){var k=th.dataset.k;dir[k]=!dir[k];var tb=document.querySelector('#t tbody');
rows.sort(function(a,b){var x=a.dataset[k],y=b.dataset[k];var nx=parseFloat(x),ny=parseFloat(y);var r=(!isNaN(nx)&&!isNaN(ny))?nx-ny:String(x).localeCompare(String(y));return dir[k]?r:-r});rows.forEach(function(r){tb.appendChild(r)})})});
var tip=document.getElementById('tip');document.querySelectorAll('circle[data-id]').forEach(function(c){
c.addEventListener('mousemove',function(e){tip.innerHTML=c.dataset.tip;tip.style.display='block';tip.style.left=Math.min(e.clientX+14,window.innerWidth-330)+'px';tip.style.top=(e.clientY+14)+'px'});
c.addEventListener('mouseleave',function(){tip.style.display='none'});
c.addEventListener('click',function(){var r=document.getElementById('row-'+c.dataset.id);if(r){rows.forEach(function(x){x.classList.remove('hl')});r.style.display='';r.classList.add('hl');r.scrollIntoView({behavior:'smooth',block:'center'})}})});
})();
</script>
</body>
</html>
"""


def _radar_svg(items):
    esc = html.escape
    size, cx, cy, rmax = 440, 220, 220, 196
    buckets = ["fix_now", "schedule", "remove_candidate", "monitor"]
    out = ['<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Radar of debt markers by bucket and score">' % (size, size)]
    for score, label in ((0, ""), (30, "medium"), (50, "high"), (70, "critical")):
        r = rmax * (1 - score / 100.0)
        out.append('<circle cx="%d" cy="%d" r="%.1f" fill="none" stroke="var(--grid)" stroke-width="1"/>' % (cx, cy, r))
        if label:
            out.append('<text x="%d" y="%.1f" text-anchor="middle">%s %d+</text>' % (cx + 0, cy - r + 12, label, score))
    out.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="var(--axis)"/>' % (cx - rmax, cy, cx + rmax, cy))
    out.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="var(--axis)"/>' % (cx, cy - rmax, cx, cy + rmax))
    labels = [("Fix now", 8, 16, "start"), ("Schedule", size - 8, 16, "end"),
              ("Remove", size - 8, size - 8, "end"), ("Monitor", 8, size - 8, "start")]
    for text, x, y, anchor in labels:
        out.append('<text x="%d" y="%d" text-anchor="%s" style="font-weight:600;fill:var(--text)">%s</text>' % (x, y, anchor, text))
    import math
    # quadrant angle ranges (radians, SVG y grows downwards): top-left, top-right, bottom-right, bottom-left
    ranges = {"fix_now": (math.pi, 1.5 * math.pi), "schedule": (1.5 * math.pi, 2 * math.pi),
              "remove_candidate": (0, 0.5 * math.pi), "monitor": (0.5 * math.pi, math.pi)}
    for it in sorted(items, key=lambda x: x["score"]):
        lo, hi = ranges.get(it["bucket"], ranges["monitor"])
        h = int((it.get("fingerprint") or fingerprint(it))[:8], 16) / float(0xFFFFFFFF)
        ang = lo + (hi - lo) * (0.08 + 0.84 * h)
        r = 10 + (rmax - 16) * (1 - it["score"] / 100.0)
        x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
        tip = "<b>%s · %s %d</b><br>%s <code>%s:%d</code><br>%s" % (
            esc(it["id"]), esc(it["priority"]), it["score"], esc(it["tag"]), esc(it["file"]), it["line"],
            esc((it["text"] or "")[:140]))
        out.append('<circle data-id="%s" data-tip="%s" cx="%.1f" cy="%.1f" r="5.5" class="p-%s" '
                   'style="fill:var(--%s);stroke:var(--surface);stroke-width:2;cursor:pointer"/>' % (
                       esc(it["id"]), esc(tip, quote=True), x, y, it["priority"],
                       {"critical": "crit", "high": "high", "medium": "med", "low": "low"}[it["priority"]]))
    out.append("</svg>")
    return "".join(out)


def render_html(report):
    esc = html.escape
    meta, summary, items = report["meta"], report["summary"], report["items"]
    g = meta["git"]
    name = os.path.basename(meta["repo_root"].rstrip("/\\")) or meta["repo_root"]
    sub = "%s · %s files scanned · %d markers" % (meta["today"], meta["files_scanned"], summary["total_markers"])
    if g["used"]:
        sub += " · %s @ %s" % (g["branch"], g["head"])
    diff = summary.get("diff")
    if diff:
        sub += " · diff vs %s: +%d / -%d" % (diff["base"], diff["added"], diff["removed"])
    bp = summary["by_priority"]
    tiles = [("Markers", summary["total_markers"], None), ("Critical", bp["critical"], "critical"),
             ("High", bp["high"], "high"), ("Medium", bp["medium"], "medium"), ("Low", bp["low"], "low")]
    tile_html = []
    for label, value, prio in tiles:
        dot = '<span class="dot p-%s"></span> ' % prio if prio else ""
        tile_html.append('<div class="card tile"><div class="k">%s%s</div><div class="v">%d</div></div>' % (dot, label, value))
    if summary.get("oldest"):
        o = summary["oldest"]
        tile_html.append('<div class="card tile"><div class="k">Oldest</div><div class="v">%s</div></div>'
                         % esc(age_label({"age_days": o["age_days"]})))
    legend = "".join('<span class="pill"><span class="dot p-%s"></span>%s</span>' % (p, p.capitalize()) for p in PRIORITY_ORDER)
    dirs = Counter(os.path.dirname(it["file"]) or "." for it in items)
    owners = dict(dirs.most_common(8))
    mx = max(owners.values()) if owners else 1
    owner_rows = "".join('<tr><td>%s</td><td class="num">%d</td><td style="width:45%%"><span class="bar" style="width:%d%%"></span></td></tr>'
                         % ("<code>%s/</code>" % esc(k), v, max(4, int(100 * v / mx))) for k, v in owners.items()) or '<tr><td class="muted">No markers</td></tr>'
    files = summary.get("top_files") or []
    file_rows = "".join('<tr><td><code>%s</code></td><td class="num">%d</td><td class="num muted">max %d</td></tr>'
                        % (esc(f["file"]), f["markers"], f["max_score"]) for f in files[:8]) or '<tr><td class="muted">None</td></tr>'
    rows = []
    for it in items:
        gg = it["git"]
        link = location_link(report, it)
        loc = "<code>%s:%d</code>" % (esc(it["file"]), it["line"])
        if link:
            loc = '<a href="%s">%s</a>' % (esc(link, quote=True), loc)
        owner = (it.get("ownership") or {}).get("suggested") or ""
        why = "; ".join(it.get("reasons", [])[:3])
        rows.append(
            '<tr id="row-%s" data-id="%s" data-prio="%s" data-bucket="%s" data-score="%d" data-tag="%s" data-loc="%s" '
            'data-age="%s" data-owner="%s" data-note="%s" data-new="%s">'
            '<td>%s</td><td><span class="pill"><span class="dot p-%s"></span>%s</span></td><td class="num">%d</td><td>%s</td>'
            '<td>%s</td><td class="num">%s</td><td>%s</td><td>%s<div class="why">%s</div></td></tr>' % (
                esc(it["id"]), esc(it["id"]), it["priority"], it["bucket"], it["score"], esc(it["tag"]),
                esc("%s:%06d" % (it["file"], it["line"]), quote=True), gg.get("age_days") if gg.get("age_days") is not None else -1,
                esc(owner, quote=True), esc(it["text"] or "", quote=True), "1" if it.get("new_in_diff") else "0",
                esc(it["id"]), it["priority"], it["priority"], it["score"], esc(it["tag"]), loc, esc(age_label(gg)),
                esc(owner), esc(it["text"] or "(empty note)"), esc(why)))
    bucket_opts = "".join('<option value="%s">%s</option>' % (k, esc(v)) for k, v in BUCKET_LABELS.items())
    new_filter = ('<label class="pill"><input type="checkbox" id="fn"> New in this diff only</label>' if diff else "")
    page = HTML_TEMPLATE
    for key, value in (("__TITLE__", esc(name)), ("__SUBTITLE__", esc(sub)), ("__TILES__", "".join(tile_html)),
                       ("__RADAR__", _radar_svg(items)), ("__LEGEND__", legend), ("__OWNERS__", owner_rows),
                       ("__FILES__", file_rows), ("__BUCKET_OPTS__", bucket_opts), ("__NEW_FILTER__", new_filter),
                       ("__ROWS__", "".join(rows)), ("__HOME__", HOMEPAGE), ("__VERSION__", VERSION),
                       ("__DATE__", esc(meta["today"]))):
        page = page.replace(key, value)
    return page


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser():
    p = argparse.ArgumentParser(
        prog="radar_scan.py",
        description="tech-debt-radar: find and prioritise TODO/FIXME/HACK markers using git history.",
    )
    p.add_argument("path", nargs="?", default=".", help="directory to scan (default: current directory)")
    p.add_argument("--format", choices=["json", "md", "csv", "sarif", "html", "pr"], default="json",
                   help="output format: json (default), md, csv, sarif (GitHub code scanning), "
                        "html (self-contained report) or pr (pull-request comment)")
    p.add_argument("--output", "-o", help="write the report to this file instead of stdout")
    p.add_argument("--top", type=int, default=0, help="list only the N highest-scored items (0 = all)")
    p.add_argument("--min-priority", choices=PRIORITY_ORDER, help="list only items at or above this priority")
    p.add_argument("--bucket", action="append", choices=list(BUCKET_LABELS),
                   help="list only items in this action bucket (repeatable)")
    p.add_argument("--since-days", type=int, default=0, help="churn / fix-commit window in days (default 180)")
    p.add_argument("--tags", help="comma-separated tag list replacing the defaults")
    p.add_argument("--include-notes", action="store_true", help="also report NOTE markers")
    p.add_argument("--ignore-case", action="store_true", help="also match lower-case tags such as 'todo'")
    p.add_argument("--exclude", action="append", help="extra glob to exclude (repeatable), e.g. 'legacy/*'")
    p.add_argument("--include", action="append", help="only scan paths matching this glob (repeatable)")
    p.add_argument("--allow-dir", action="append", help="stop excluding this directory name (e.g. bin)")
    p.add_argument("--config", help="path to a %s config file" % CONFIG_FILE_NAME)
    p.add_argument("--no-git", action="store_true", help="skip all git analysis")
    p.add_argument("--line-history", type=int, default=15,
                   help="run line-level 'git log -L' for the N top items (default 15, 0 disables)")
    p.add_argument("--with-context", action="store_true", help="include 2 lines of code before/after each marker")
    p.add_argument("--max-files", type=int, default=0, help="stop after N files (0 = no limit)")
    p.add_argument("--jobs", type=int, default=min(8, (os.cpu_count() or 2)), help="parallel git processes")
    p.add_argument("--today", help="override today's date (YYYY-MM-DD) for reproducible runs")
    p.add_argument("--diff-base", metavar="REF",
                   help="mark markers added since the merge base with REF (e.g. origin/main) and count resolved ones")
    p.add_argument("--only-new", action="store_true", help="with --diff-base: list only markers added in the diff")
    p.add_argument("--fail-on", choices=PRIORITY_ORDER,
                   help="exit with code 1 if any listed marker is at or above this priority")
    p.add_argument("--history", metavar="FILE",
                   help="append a trend snapshot to this JSON file (render it with radar_trend.py)")
    p.add_argument("--link-base", metavar="URL",
                   help="link locations in md/pr/html output, e.g. https://github.com/OWNER/REPO/blob/SHA")
    p.add_argument("--from-report", metavar="JSON",
                   help="render an existing JSON report instead of scanning (with --format, --history, --link-base)")
    p.add_argument("--version", action="version", version="tech-debt-radar " + VERSION)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.from_report:
        try:
            with open(args.from_report, "r", encoding="utf-8") as fh:
                report = json.load(fh)
            report["meta"], report["summary"], report["items"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            eprint("error: cannot read report %s: %s" % (args.from_report, exc))
            return 2
        if args.link_base:
            report["meta"]["link_base"] = args.link_base
    else:
        report = scan(args)
    if args.history:
        count = write_history(args.history, report)
        eprint("tech-debt-radar: trend history %s now has %d snapshot(s)" % (args.history, count))
    renderers = {"md": render_md, "csv": render_csv, "sarif": render_sarif, "html": render_html, "pr": render_pr}
    if args.format in renderers:
        text = renderers[args.format](report)
    else:
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        out_dir = os.path.dirname(os.path.abspath(args.output))
        if out_dir and not os.path.isdir(out_dir):
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        eprint("tech-debt-radar: wrote %d of %d markers to %s" % (
            report["items_listed"], report["summary"]["total_markers"], args.output))
    else:
        try:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
        sys.stdout.write(text)
    fail = report.get("fail_on")
    if fail and fail["count"]:
        eprint("tech-debt-radar: %d marker(s) at or above '%s' (--fail-on)" % (fail["count"], fail["threshold"]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
