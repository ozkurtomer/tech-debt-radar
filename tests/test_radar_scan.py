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


if __name__ == "__main__":
    unittest.main()
