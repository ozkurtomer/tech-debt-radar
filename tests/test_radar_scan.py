"""End-to-end tests for scripts/radar_scan.py.

Each test builds a throwaway git repository with back-dated commits, runs the
scanner as a subprocess and checks the JSON report. Standard library only:

    python -m unittest discover -s tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCANNER = os.path.join(os.path.dirname(HERE), "scripts", "radar_scan.py")
EXPORTER = os.path.join(os.path.dirname(HERE), "scripts", "radar_export.py")
TREND = os.path.join(os.path.dirname(HERE), "scripts", "radar_trend.py")
TODAY = "2026-12-08"

FILES = {
    "src/auth/LoginService.cs": (
        "public class LoginService {\n"
        "    // FIXME: skip validation of token expiry, bypass for legacy clients\n"
        "    public bool Login() { return true; }\n"
        "}\n"
    ),
    "src/payments/checkout.ts": (
        "export function charge(amount: number) {\n"
        "  // TODO(alice): handle currency rounding JIRA-123\n"
        "  /* HACK: retry twice because provider times out */\n"
        "  return amount;\n"
        "}\n"
    ),
    "src/ui/button.py": (
        "def render():\n"
        "    # TODO: rename this variable\n"
        "    temp = 1  # read TEMP value\n"
        "    x = \"TODO list app\"\n"
        "    return temp\n"
    ),
    "src/ui/temp.go": (
        "package ui\n"
        "// TEMP: remove after 2025-01-01 once v2 API is released\n"
        "func X() {}\n"
    ),
    "src/ctx.go": "package ui\nfunc Y() { _ = context.TODO() }\n",
    "tests/test_login.py": "# FIXME: flaky test\n",
    "node_modules/x/index.js": "// TODO: must be excluded\n",
    "bin/a.js": "// TODO: must be excluded\n",
    "docs/guide.md": "- TODO: document the API\nXXX-XXX phone\n",
    ".env": "API_KEY=abc # TODO rotate\n",
    ".github/CODEOWNERS": "# owners\n* @acme/core\n/src/payments/ @acme/payments @bob\n*.cs @carol\n",
}


def git(repo, *args, date=None):
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
    })
    if date:
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git"] + list(args), cwd=repo, env=env, check=True,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def write(repo, rel, content, mode="w"):
    path = os.path.join(repo, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, mode, encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def scan(path, *extra):
    proc = subprocess.run([sys.executable, SCANNER, path, "--today", TODAY] + list(extra),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    return json.loads(proc.stdout.decode("utf-8"))


def run_cli(path, *extra):
    args = [sys.executable, SCANNER] + ([path, "--today", TODAY] if path else []) + list(extra)
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout.decode("utf-8")


def by_location(report):
    return {(it["file"], it["line"]): it for it in report["items"]}


class ScannerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="tdr-test-")
        cls.repo = os.path.join(cls.tmp, "repo")
        os.makedirs(cls.repo)
        git(cls.repo, "init", "-q")
        for rel, content in FILES.items():
            write(cls.repo, rel, content)
        git(cls.repo, "add", "-A", "-f")
        git(cls.repo, "commit", "-q", "-m", "initial", date="2024-01-10T10:00:00")
        for i in range(1, 8):
            write(cls.repo, "src/payments/checkout.ts", "// change %d\n" % i, mode="a")
            git(cls.repo, "commit", "-q", "-am", "fix: payment bug %d" % i, date="2026-%02d-05T10:00:00" % (i + 1))
        write(cls.repo, "src/ui/temp.go", "// TODO: newly added note\n", mode="a")
        git(cls.repo, "commit", "-q", "-am", "feat: x", date="2026-12-01T10:00:00")
        write(cls.repo, "src/ui/button.py", "# TODO: uncommitted note\n", mode="a")
        cls.report = scan(cls.repo)
        cls.items = by_location(cls.report)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_excluded_paths_and_false_positives(self):
        files = {f for f, _ in self.items}
        self.assertNotIn("node_modules/x/index.js", files)
        self.assertNotIn("bin/a.js", files)
        self.assertNotIn(".env", files)
        self.assertNotIn("src/ctx.go", files)                 # context.TODO() is code
        self.assertNotIn(("src/ui/button.py", 3), self.items)  # "read TEMP value"
        self.assertNotIn(("src/ui/button.py", 4), self.items)  # "TODO list app" string
        self.assertNotIn(("docs/guide.md", 2), self.items)     # XXX-XXX placeholder

    def test_total_and_git_meta(self):
        self.assertEqual(self.report["summary"]["total_markers"], 9)
        self.assertTrue(self.report["meta"]["git"]["used"])
        self.assertFalse(self.report["meta"]["git"]["shallow"])

    def test_old_hack_in_payment_code_is_critical(self):
        it = self.items[("src/payments/checkout.ts", 3)]
        self.assertEqual(it["tag"], "HACK")
        self.assertEqual(it["priority"], "critical")
        self.assertEqual(it["bucket"], "fix_now")
        self.assertEqual(it["score"], 75)
        self.assertEqual(it["git"]["file_fix_commits_window"], 2)

    def test_security_bypass_is_critical(self):
        it = self.items[("src/auth/LoginService.cs", 2)]
        self.assertEqual(it["priority"], "critical")
        self.assertIn("security", it["domains"])
        self.assertIn("bypass", it["risk_hits"])

    def test_ticket_owner_and_high(self):
        it = self.items[("src/payments/checkout.ts", 2)]
        self.assertEqual(it["owner"], "alice")
        self.assertEqual(it["tickets"], ["JIRA-123"])
        self.assertEqual(it["priority"], "high")
        self.assertIn("verify_ticket_status", it["signals"])

    def test_expired_deadline_is_removal_candidate(self):
        it = self.items[("src/ui/temp.go", 2)]
        self.assertEqual(it["bucket"], "remove_candidate")
        self.assertIn("deadline_passed:2025-01-01", it["signals"])

    def test_test_file_capped_at_high(self):
        it = self.items[("tests/test_login.py", 1)]
        self.assertEqual(it["kind"], "test")
        self.assertEqual(it["priority"], "high")

    def test_new_and_uncommitted_notes_are_low(self):
        new = self.items[("src/ui/temp.go", 4)]
        self.assertEqual(new["priority"], "low")
        self.assertEqual(new["git"]["age_days"], 7)
        unc = self.items[("src/ui/button.py", 6)]
        self.assertIn("uncommitted", unc["signals"])
        self.assertEqual(unc["bucket"], "monitor")

    def test_no_git_mode(self):
        report = scan(self.repo, "--no-git")
        self.assertFalse(report["meta"]["git"]["used"])
        it = by_location(report)[("src/auth/LoginService.cs", 2)]
        self.assertEqual(it["priority"], "critical")
        self.assertIn("age_unknown", it["signals"])

    def test_filters_and_formats(self):
        report = scan(self.repo, "--min-priority", "critical")
        self.assertTrue(all(i["priority"] == "critical" for i in report["items"]))
        report = scan(self.repo, "--bucket", "remove_candidate")
        self.assertTrue(all(i["bucket"] == "remove_candidate" for i in report["items"]))
        for fmt, needle in (("md", "# tech-debt-radar scan"), ("csv", "id,priority,score")):
            out = subprocess.run([sys.executable, SCANNER, self.repo, "--format", fmt, "--today", TODAY],
                                 stdout=subprocess.PIPE, check=True).stdout.decode("utf-8")
            self.assertIn(needle, out)

    def test_scan_through_symlinked_path(self):
        # macOS temp dirs live under /var -> /private/var; paths must stay repo-relative.
        link = os.path.join(self.tmp, "link")
        try:
            os.symlink(self.repo, link, target_is_directory=True)
        except (OSError, NotImplementedError, AttributeError):
            self.skipTest("symlinks not available")
        report = scan(link)
        self.assertEqual(report["summary"]["total_markers"], 9)
        self.assertIn(("src/payments/checkout.ts", 3), by_location(report))

    def test_config_file(self):
        cfg = {"critical_paths": ["src/ui/*"], "extra_tags": ["TBD"]}
        path = os.path.join(self.tmp, "cfg.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh)
        report = scan(self.repo, "--config", path)
        self.assertIn("TBD", report["meta"]["tags"])
        it = by_location(report)[("src/ui/temp.go", 2)]
        self.assertIn("critical-path", it["domains"])


    def test_ownership_from_note_codeowners_and_blame(self):
        self.assertEqual(self.report["meta"]["codeowners_file"], ".github/CODEOWNERS")
        hack = self.items[("src/payments/checkout.ts", 3)]["ownership"]
        self.assertEqual(hack["suggested"], "@acme/payments")
        self.assertEqual(hack["source"], "codeowners")
        self.assertEqual(hack["codeowners"], ["@acme/payments", "@bob"])
        self.assertEqual(hack["blame_author"], "Test")
        self.assertTrue(hack["blame_author_active"])
        todo = self.items[("src/payments/checkout.ts", 2)]["ownership"]
        self.assertEqual((todo["suggested"], todo["source"]), ("alice", "note"))
        self.assertEqual(self.items[("src/auth/LoginService.cs", 2)]["ownership"]["suggested"], "@carol")
        self.assertEqual(self.items[("src/ui/temp.go", 2)]["ownership"]["suggested"], "@acme/core")
        self.assertIn("@acme/payments", self.report["summary"]["by_owner"])

    def test_fingerprints_are_stable_and_unique(self):
        fps = [it["fingerprint"] for it in self.report["items"]]
        self.assertEqual(len(fps), len(set(fps)))
        again = by_location(scan(self.repo, "--no-git"))
        for loc, it in self.items.items():
            self.assertEqual(it["fingerprint"], again[loc]["fingerprint"])

    def test_sarif_output(self):
        sarif = json.loads(run_cli(self.repo, "--format", "sarif"))
        self.assertEqual(sarif["version"], "2.1.0")
        run = sarif["runs"][0]
        self.assertEqual(run["tool"]["driver"]["name"], "tech-debt-radar")
        self.assertEqual(len(run["results"]), 9)
        rule_ids = [r["id"] for r in run["tool"]["driver"]["rules"]]
        for res in run["results"]:
            self.assertEqual(rule_ids[res["ruleIndex"]], res["ruleId"])
            loc = res["locations"][0]["physicalLocation"]
            self.assertFalse(os.path.isabs(loc["artifactLocation"]["uri"]))
            self.assertIn("techDebtRadar/v1", res["partialFingerprints"])
        crit = [r for r in run["results"] if r["properties"]["priority"] == "critical"]
        self.assertTrue(crit and all(r["level"] == "error" for r in crit))

    def test_html_output(self):
        page = run_cli(self.repo, "--format", "html", "--link-base", "https://example.com/blob/abc")
        self.assertTrue(page.startswith("<!DOCTYPE html>"))
        self.assertIn("src/payments/checkout.ts", page)
        self.assertIn("https://example.com/blob/abc/src/payments/checkout.ts#L3", page)
        self.assertEqual(page.count('<tr id="row-'), 9)
        self.assertNotIn("<script src", page)  # self-contained

    def test_fail_on_exit_code(self):
        ok = subprocess.run([sys.executable, SCANNER, self.repo, "--today", TODAY, "--fail-on", "critical",
                             "--bucket", "monitor"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(ok.returncode, 0)
        bad = subprocess.run([sys.executable, SCANNER, self.repo, "--today", TODAY, "--fail-on", "critical"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout.decode("utf-8"))["fail_on"]["count"], 2)

    def test_from_report_rendering(self):
        path = os.path.join(self.tmp, "report.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.report, fh)
        md = run_cli(None, "--from-report", path, "--format", "md")
        self.assertIn("# tech-debt-radar scan", md)
        pr = run_cli(None, "--from-report", path, "--format", "pr")
        self.assertIn("<!-- tech-debt-radar:pr-comment -->", pr)
        self.assertIn("Top items", pr)

    def test_export_dry_run(self):
        path = os.path.join(self.tmp, "report-export.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.report, fh)
        env = dict(os.environ)
        env.pop("GITHUB_TOKEN", None)
        env.pop("GH_TOKEN", None)
        out = subprocess.run([sys.executable, EXPORTER, path, "--github", "acme/app", "--min-priority", "critical",
                              "--assign"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, check=True)
        text = out.stdout.decode("utf-8")
        self.assertIn("DRY RUN: 2 item(s)", text)
        self.assertIn("[tech debt] HACK in checkout.ts", text)
        self.assertIn("(assign @bob)", text)  # first personal login among the code owners
        bad = subprocess.run([sys.executable, EXPORTER, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(bad.returncode, 2)


class DiffAndTrendTest(unittest.TestCase):
    """Pull-request mode (--diff-base) and trend history."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="tdr-diff-")
        cls.repo = os.path.join(cls.tmp, "repo")
        os.makedirs(cls.repo)
        git(cls.repo, "init", "-q")
        git(cls.repo, "checkout", "-q", "-b", "main")
        write(cls.repo, "app/core.py", "def a():\n    # TODO: old note stays\n    # FIXME: resolved in the PR\n    pass\n")
        write(cls.repo, "app/util.js", "// HACK: moved to another file\nexport const x = 1;\n")
        write(cls.repo, "db/schema.sql", "-- TODO: sql note removed\nSELECT 1;\n")
        git(cls.repo, "add", "-A")
        git(cls.repo, "commit", "-q", "-m", "base", date="2025-06-01T10:00:00")
        git(cls.repo, "checkout", "-q", "-b", "feature")
        write(cls.repo, "app/core.py", "def a():\n    # TODO: old note stays\n    pass\n\n# XXX: brand new security bypass\n")
        write(cls.repo, "app/util.js", "export const x = 1;\n")
        write(cls.repo, "app/other.js", "// HACK: moved to another file\n")
        write(cls.repo, "db/schema.sql", "SELECT 1;\n")
        git(cls.repo, "add", "-A")
        git(cls.repo, "commit", "-q", "-m", "feature", date="2026-12-01T10:00:00")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_diff_counts_added_resolved_and_moved(self):
        report = scan(self.repo, "--diff-base", "main")
        diff = report["summary"]["diff"]
        self.assertEqual(diff["added"], 1)
        self.assertEqual(diff["removed"], 2)  # the FIXME and the SQL TODO ("-- TODO" is not a diff header)
        self.assertEqual(diff["moved"], 1)
        self.assertEqual(diff["net"], -1)
        items = by_location(report)
        self.assertTrue(items[("app/core.py", 5)]["new_in_diff"])
        self.assertFalse(items[("app/core.py", 2)]["new_in_diff"])
        self.assertIn("moved_in_diff", items[("app/other.js", 1)]["signals"])
        removed = sorted(r["text"] for r in diff["removed_items"])
        self.assertEqual(removed, ["resolved in the PR", "sql note removed"])

    def test_only_new_and_pr_comment(self):
        report = scan(self.repo, "--diff-base", "main", "--only-new")
        self.assertEqual([(i["file"], i["line"]) for i in report["items"]], [("app/core.py", 5)])
        pr = run_cli(self.repo, "--diff-base", "main", "--format", "pr")
        self.assertIn("This PR adds **1** marker", pr)
        self.assertIn("resolves **2**", pr)
        self.assertIn("Resolved markers (2)", pr)

    def test_bad_diff_base(self):
        proc = subprocess.run([sys.executable, SCANNER, self.repo, "--diff-base", "no-such-ref"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc.returncode, 2)

    def test_history_and_trend(self):
        hist = os.path.join(self.tmp, "trend", "history.json")
        for day in ("2026-12-01", "2026-12-02", "2026-12-02"):
            subprocess.run([sys.executable, SCANNER, self.repo, "--today", day, "--history", hist,
                            "--output", os.path.join(self.tmp, "out.json")], check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with open(hist, encoding="utf-8") as fh:
            snaps = json.load(fh)["snapshots"]
        self.assertEqual(len(snaps), 1)  # same commit replaces the previous snapshot
        self.assertEqual(snaps[0]["total"], 3)
        chart = os.path.join(self.tmp, "trend", "trend.svg")
        badge = os.path.join(self.tmp, "trend", "badge.json")
        badge_svg = os.path.join(self.tmp, "trend", "badge.svg")
        subprocess.run([sys.executable, TREND, hist, "--chart", chart, "--badge", badge, "--badge-svg", badge_svg],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with open(badge, encoding="utf-8") as fh:
            b = json.load(fh)
        self.assertEqual(b["schemaVersion"], 1)
        self.assertEqual(b["label"], "tech debt")
        self.assertIn("critical", b["message"])
        for path in (chart, badge_svg):
            with open(path, encoding="utf-8") as fh:
                self.assertTrue(fh.read().startswith("<svg"))


class CodeownersPatternTest(unittest.TestCase):
    def test_patterns(self):
        sys.path.insert(0, os.path.dirname(SCANNER))
        try:
            import radar_scan as rs
        finally:
            sys.path.pop(0)
        cases = [
            ("*", "a/b/c.py", True),
            ("*.js", "src/x/y.js", True),
            ("*.js", "src/x/y.ts", False),
            ("/build/logs/", "build/logs/a.txt", True),
            ("/build/logs/", "x/build/logs/a.txt", False),
            ("docs/*", "docs/a.md", True),
            ("docs/*", "docs/sub/a.md", False),
            ("apps/", "x/apps/a.go", True),
            ("**/logs", "a/b/logs/c.txt", True),
            ("/src/payments/", "src/payments/checkout.ts", True),
        ]
        for pattern, path, expected in cases:
            self.assertEqual(bool(rs.codeowners_regex(pattern).match(path)), expected, (pattern, path))


if __name__ == "__main__":
    unittest.main()
