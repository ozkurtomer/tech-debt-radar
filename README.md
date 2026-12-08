<div align="center">

<img src="docs/assets/banner.gif" alt="tech-debt-radar: a radar sweep lighting up TODO, FIXME and HACK notes by priority" width="100%">

### Your codebase is full of promises: `TODO`, `FIXME`, `HACK`, "temporary" workarounds.<br>tech-debt-radar finds the ones that are about to hurt you.

[![CI](https://github.com/ozkurtomer/tech-debt-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/ozkurtomer/tech-debt-radar/actions/workflows/ci.yml)
[![Tech debt](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/radar-data/badge.json)](https://github.com/ozkurtomer/tech-debt-radar/tree/radar-data)
[![GitHub Action](https://img.shields.io/badge/GitHub%20Action-ozkurtomer%2Ftech--debt--radar%40v1-2088ff?logo=githubactions&logoColor=white)](#-github-action)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Claude Code Skill](https://img.shields.io/badge/Claude%20Code-Skill-d97757)](https://docs.claude.com/en/docs/claude-code/skills)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776ab.svg)](scripts/radar_scan.py)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](scripts/radar_scan.py)
[![Platforms](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey.svg)](#requirements)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-ff69b4.svg)](CONTRIBUTING.md)
[![GitHub stars](https://img.shields.io/github/stars/ozkurtomer/tech-debt-radar?style=social)](https://github.com/ozkurtomer/tech-debt-radar/stargazers)

[Quick start](#-quick-start) · [Why](#-why) · [How it works](#-how-it-works) · [Demo](#-demo) · [GitHub Action](#-github-action) · [Real-world results](#-real-world-results) · [Install](#-installation) · [Scoring](#-how-items-are-scored) · [CLI](#-standalone-cli) · [FAQ](#-faq)

🇹🇷 [Türkçe README](README.tr.md)

</div>

---

**tech-debt-radar** is a [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) skill. Ask Claude *"run the tech debt radar"* and it scans your repository for forgotten `TODO` / `FIXME` / `HACK` / `XXX` / `TEMP` / `WORKAROUND` notes, finds out **how old they are, how often their code changes and whether bugs are already being fixed around them**, reads the risky ones, and gives you a short plan: **what to fix now, what to schedule, and what to delete.** Works on any stack: Node.js, TypeScript, .NET/C#, Python, Go, Java and more.

<div align="center">
<img src="docs/assets/demo.gif" alt="Demo: Claude runs the radar and returns a prioritized plan with Fix now, Schedule and Obsolete groups" width="92%">
</div>

<table>
<tr>
<td width="33%" valign="top">

### 🔎 Finds
Real markers inside comments in 80+ file types. Skips `node_modules`, `bin/obj`, `dist`, generated code, minified files and secrets. Ignores look-alikes such as `context.TODO()`.

</td>
<td width="33%" valign="top">

### 📊 Scores
Age from `git blame`, churn and hotspots from `git log`, recent bug-fix commits, impact area (auth, payments, data, APIs) and risk words, combined into a transparent 0 to 100 score.

</td>
<td width="33%" valign="top">

### ✅ Plans
**Fix now** · **Schedule** · **Remove**, each item with a reason, an action and an effort size. On request: issue drafts and step-by-step refactor plans.

</td>
</tr>
</table>

## ⚡ Quick start

**Option A: Claude Code plugin (recommended).** Run these inside Claude Code:

```text
/plugin marketplace add ozkurtomer/tech-debt-radar
/plugin install tech-debt-radar@tech-debt-radar
```

**Option B: one-line install** as a personal skill:

```bash
# macOS / Linux
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh
```

```powershell
# Windows (PowerShell)
irm https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.ps1 | iex
```

Then open any repository in Claude Code and ask **"Run the tech debt radar"** (or in Turkish: *"Teknik borç radarı çalıştır"*). No API keys, no packages, no configuration.

**Option C: on every pull request**, with the [GitHub Action](#-github-action):

```yaml
- uses: actions/checkout@v7
  with: { fetch-depth: 0 }
- uses: ozkurtomer/tech-debt-radar@v1
```

> ⭐ **If tech-debt-radar saves you time, please star the repo.** It is the simplest way to help other developers find it.

## 🤔 Why

Every team leaves notes in code. Few teams go back to them.

```csharp
// TODO: handle currency rounding
// HACK: retry twice because provider times out
// FIXME: skip token expiry validation for legacy clients
// TEMP: remove after 2025-01-01 once v2 API is released
```

A plain `grep TODO` gives you 400 lines and no idea where to start. Some of those notes are harmless reminders. Some are security holes that have been sitting in your login flow for three years. Some describe code that was deleted long ago.

**tech-debt-radar tells them apart.** It works like a radar rather than a list:

| A grep tells you… | tech-debt-radar tells you… |
|---|---|
| There is a `FIXME` in `LoginService.cs` | It is **2.9 years old**, it **bypasses token validation**, and it sits in **auth code**, so it is **critical** |
| There is a `HACK` in `checkout.ts` | The file had **2 bug-fix commits this quarter**, so the hack is already producing defects |
| There is a `TEMP` in `temp.go` | Its **own deadline (2025-01-01) has passed**, so it is a **removal candidate** |
| There is a `TODO` in `button.py` | It's a **cosmetic rename** in a file nobody touched for a year, so it's a **quick win or delete** |

## ✨ Features

- **🌍 Works on any stack.** Language-aware comment detection for 80+ file types: Node.js, TypeScript, .NET/C#, Python, Go, Java, Kotlin, Rust, PHP, Ruby, Swift, SQL, shell, PowerShell, YAML, Terraform, HTML, Razor and more.
- **🕰️ Git-aware scoring.** `git blame` for the age of each note, `git log` for file churn and hotspots, bug-fix commits nearby, and line-level history for the top items.
- **🎯 Impact detection.** Recognizes auth/security, payments/finance, data integrity, API contracts, reliability and performance code, with English and Turkish keywords, plus your own critical paths.
- **🧹 Finds dead notes.** Expired deadlines, stale "temporary" workarounds, notes in dormant files, closed tickets, duplicates and empty `// TODO`s.
- **📋 Action plan, not a list.** *Fix now* · *Schedule for sprint/maintenance* · *Obsolete / can be removed* · *Monitor*, each with effort (S/M/L).
- **🤖 Pull-request comments.** The [GitHub Action](#-github-action) comments on each PR with the debt it adds and resolves, and can fail the build on new critical debt.
- **🛡️ SARIF and HTML reports.** Findings show up in GitHub's Security tab and inline on PRs; the HTML report is one shareable file with a radar view, filters and sorting.
- **📈 Trend and badge.** Snapshots over time, a trend chart and a README badge such as `tech debt: 3 critical · 42 total`.
- **👤 Owners.** Every item gets a suggested owner from the note itself, `CODEOWNERS` or `git blame`, and a stale author is replaced by whoever works on the file now.
- **🎫 Export to GitHub Issues or Jira.** Open tickets for the items you pick with one command, without duplicates.
- **📝 Follow-ups on demand.** Tracker-neutral issue drafts and step-by-step refactor plans for the items you pick.
- **🔒 Safe by default.** Read-only. Never opens `.env` or key files. Never edits code, opens tickets or pushes unless you ask.
- **⚙️ Zero dependencies.** One Python file using only the standard library. Also usable as a standalone CLI and in CI.
- **🪂 Graceful degradation.** Works without git, on shallow CI clones, in monorepos, and falls back to plain `git grep` when Python is missing.

## 🔍 How it works

```mermaid
flowchart LR
    A["1. Scan<br/>comments only,<br/>skips build output"] --> B["2. Git context<br/>blame age, churn,<br/>hotspots, fix commits"]
    B --> C["3. Score<br/>tag + age + churn +<br/>fixes + impact + risk"]
    C --> D["4. Verify<br/>Claude reads the code<br/>for important items"]
    D --> E["5. Action plan<br/>fix now · schedule ·<br/>remove · monitor"]
    E -. on request .-> F["Issue drafts<br/>Refactor steps"]
```

1. **Scan.** The bundled scanner walks the repository (respecting `.gitignore`), skips `node_modules`, `bin/obj`, `dist`, `.git`, vendored, generated and minified files, and only accepts markers that are really inside comments. `context.TODO()` in Go or `"TODO list"` in a string are not reported.
2. **Git context.** For each note: when it was written (`git blame -w -M`), how often its file changed in the last 180 days, whether the file is a hotspot for the repo, and whether bug-fix commits touched the file or its module recently.
3. **Score.** A transparent 0 to 100 score with floor and cap rules, documented in full in [`references/scoring-rubric.md`](references/scoring-rubric.md).
4. **Verify.** Claude opens the code around every critical, high and removal-candidate item, checks whether the note is still true, and adjusts by at most one level with a stated reason.
5. **Plan.** The report groups everything into action buckets with effort estimates and offers issue drafts or refactor plans for selected IDs.

## 🎬 Demo

The animation above is a real session, condensed. Here is the full report in text form.

Ask Claude Code:

> **You:** Run the tech debt radar on this repo.

Claude runs the scanner, reads the risky spots and answers with a report like this:

```markdown
## Tech Debt Radar: shop-api

**9 markers in 6 files. 3 need action now, 2 should be scheduled, 2 can probably be removed.**
Most important: **TDR-002** `src/auth/LoginService.cs:2`: token expiry validation is skipped
for "legacy clients", so expired tokens can still log in.

### 1. Fix now
| ID      | Priority  | Location                   | Tag   | Age    | Why it matters                                     | Action                                        | Effort |
|---------|-----------|----------------------------|-------|--------|----------------------------------------------------|-----------------------------------------------|--------|
| TDR-002 | critical  | src/auth/LoginService.cs:2 | FIXME | 2.9 yr | Auth bypass in the login flow                      | Re-enable expiry check; time-boxed allow-list | M      |
| TDR-001 | critical  | src/payments/checkout.ts:3 | HACK  | 2.9 yr | Blind retry on payments; 2 bug fixes this quarter  | Idempotent, bounded retry with timeout budget | M      |
| TDR-007 | quick win | src/ui/button.py:2         | TODO  | 2.9 yr | Cosmetic rename nobody did                         | Rename and delete the note                    | S      |

### 2. Schedule for sprint / maintenance
| ID      | Priority | Location                   | Tag   | Age    | Why it matters                                              | Action                       | Effort |
|---------|----------|----------------------------|-------|--------|-------------------------------------------------------------|------------------------------|--------|
| TDR-003 | high     | src/payments/checkout.ts:2 | TODO  | 2.9 yr | No currency rounding; JIRA-123 is closed but code unchanged | Use decimal + rounding tests | M      |
| TDR-005 | high     | tests/test_login.py:1      | FIXME | 2.9 yr | Flaky login test can hide auth regressions                  | Freeze time and network      | S      |

### 3. Obsolete / can be removed
| ID      | Location         | Note                                              | Evidence                    | Action                  |
|---------|------------------|---------------------------------------------------|-----------------------------|-------------------------|
| TDR-004 | src/ui/temp.go:2 | "remove after 2025-01-01 once v2 API is released" | Deadline passed, v2 shipped | Delete temp path + note |
| TDR-006 | docs/guide.md:1  | "document the API"                                | docs/api.md exists now      | Delete note             |

I can write issue drafts or refactor steps for any of these, e.g. "TDR-002 and TDR-001".
```

> **You:** Write an issue draft for TDR-002.

Claude fills in the [issue template](references/output-templates.md#5-issue-draft): problem, exact location and commit, evidence for "why now", impact, proposed solution, acceptance criteria (including deleting the `FIXME`), and open questions. A complete example report, issue draft and refactor plan is in [`docs/sample-report.md`](docs/sample-report.md).

<details>
<summary><b>Raw scanner output (what Claude reads before writing the report)</b></summary>

```text
$ python3 scripts/radar_scan.py . --format md --top 5

# tech-debt-radar scan

- Repository: `/work/shop-api`
- Date: 2026-12-08 | Files scanned: 6 | Markers: 9 | Churn window: 180 days
- Git: HEAD `189d417cbb2e` on `main`, 9 commits, history 1063 days

| Critical | High | Medium | Low |
|---|---|---|---|
| 2 | 3 | 2 | 2 |

Tags: TODO 5, FIXME 2, HACK 1, TEMP 1

## Fix now (2)

| ID | Prio | Score | Tag | Location | Age | Churn | Note | Signals |
|---|---|---|---|---|---|---|---|---|
| TDR-001 | critical | 75 | HACK | `src/payments/checkout.ts:3` | 1063d | 2 | retry twice because provider times out |  |
| TDR-002 | critical | 73 | FIXME | `src/auth/LoginService.cs:2` | 1063d | 0 | skip validation of token expiry, bypass for legacy clients | dormant_file |

## Schedule (sprint / maintenance) (2)

| ID | Prio | Score | Tag | Location | Age | Churn | Note | Signals |
|---|---|---|---|---|---|---|---|---|
| TDR-003 | high | 62 | TODO | `src/payments/checkout.ts:2` | 1063d | 2 | handle currency rounding JIRA-123 | verify_ticket_status |
| TDR-005 | high | 55 | FIXME | `tests/test_login.py:1` | 1063d | 0 | flaky test | dormant_file |

## Obsolete / removal candidates (1)

| ID | Prio | Score | Tag | Location | Age | Churn | Note | Signals |
|---|---|---|---|---|---|---|---|---|
| TDR-004 | high | 56 | TEMP | `src/ui/temp.go:2` | 1063d | 1 | remove after 2025-01-01 once v2 API is released | deadline_passed:2025-01-01, stale_temporary |

_Showing 5 of 9 markers (use --top 0 for all)._
```

</details>

## 🤖 GitHub Action

Add the radar to any repository. On pull requests it posts **one comment that is updated on every push**, listing the debt the PR adds and the markers it resolves:

```yaml
# .github/workflows/tech-debt-radar.yml
name: Tech debt radar
on:
  pull_request:
  push:
    branches: [main]

jobs:
  radar:
    runs-on: ubuntu-latest
    permissions:
      contents: write          # only for trend-branch
      pull-requests: write     # PR comment
      security-events: write   # only for upload-sarif
    steps:
      - uses: actions/checkout@v7
        with:
          fetch-depth: 0       # full history for real ages
      - uses: ozkurtomer/tech-debt-radar@v1
        with:
          fail-on: critical    # fail only when the PR adds critical debt
          upload-sarif: true   # alerts in the Security tab and inline on PRs
          trend-branch: radar-data
```

What the comment looks like:

> ### 📡 Tech debt radar
>
> This PR adds **2** markers (🔴 1 critical, 🟡 1 medium) and resolves **1**. Net change: **+1**
>
> | | Score | Tag | Location | Note | Owner |
> |---|---|---|---|---|---|
> | 🔴 critical | 70 | FIXME | `src/auth/session.py:42` | bypass token expiry check for now | @acme/security |
> | 🟡 medium | 42 | HACK | `src/api/client.ts:118` | temporary workaround until logging lands | @bob |

| Input | Default | Meaning |
|---|---|---|
| `path` | `.` | Directory to scan. |
| `comment` | `true` | Create or update the PR comment. |
| `fail-on` | | `critical`, `high`, `medium` or `low`. On PRs only markers the PR adds count. |
| `sarif` / `upload-sarif` | `true` / `false` | Write SARIF; upload it to code scanning (needs `security-events: write`). |
| `html` / `artifact` | `true` / `true` | Write the HTML report; upload JSON, SARIF and HTML as the `tech-debt-radar` artifact. |
| `trend-branch` | | On push, schedule and manual runs, add a snapshot and refresh `badge.json`, `badge.svg` and `trend.svg` on this branch (needs `contents: write`). |
| `args` | | Extra scanner options, e.g. `--exclude 'legacy/*' --since-days 365`. |
| `token` | `github.token` | Token for the comment and the trend branch. |

Outputs: `total`, `critical`, `high`, `new`, `resolved`, `report-json`, `sarif-file`, `html-file`. The comment also goes to the job summary, so fork PRs (read-only token) still show the result.

**Badge for your README** once `trend-branch` has run on `main`:

```markdown
[![Tech debt](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/OWNER/REPO/radar-data/badge.json)](https://github.com/OWNER/REPO/tree/radar-data)
![Tech debt trend](https://raw.githubusercontent.com/OWNER/REPO/radar-data/trend.svg)
```

This repository runs the Action on itself: see [`.github/workflows/tech-debt-radar.yml`](.github/workflows/tech-debt-radar.yml) and the badge at the top of this page.

## 🌍 Real-world results

Run unchanged on popular projects ([full write-up](docs/real-world/README.md)):

| Repository | Markers | Critical | High | Time |
|---|---|---|---|---|
| psf/requests | 11 | 3 | 1 | 0.3 s |
| fastapi/fastapi | 27 | 0 | 15 | 1.8 s |
| pallets/flask | 0 | 0 | 0 | 0.2 s |
| expressjs/express | 0 | 0 | 0 | 0.2 s |
| axios/axios | 0 | 0 | 0 | 0.4 s |

In **requests**, the three critical items are 15-year-old `XXX` notes in the Digest authentication code (`auth-int` is still unsupported). Flask, Express and Axios have no forgotten-work comments, and the radar reports none.

<div align="center">
<img src="docs/assets/html-report.png" alt="HTML report for psf/requests: priority tiles, a radar of markers by bucket and score, the folders with the most debt and a sortable table" width="92%">
<br><br>
<img src="docs/assets/requests-trend.svg" alt="psf/requests tech debt markers by priority from 2013 to 2026" width="92%">
</div>

## 📦 Installation

### Requirements

- [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) (CLI, desktop app, web or IDE extension)
- `git` (optional, strongly recommended: without it, ages and churn are unknown)
- Python 3.8+ (standard library only, nothing to `pip install`). Without Python, the skill falls back to `git grep` and `git blame`.

### Option 1: Claude Code plugin marketplace (recommended)

Inside Claude Code:

```text
/plugin marketplace add ozkurtomer/tech-debt-radar
/plugin install tech-debt-radar@tech-debt-radar
```

Updates arrive with `/plugin marketplace update tech-debt-radar`.

### Option 2: installer script (personal skill)

```bash
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh                 # macOS / Linux
curl -fsSL https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.sh | sh -s -- --project # into ./.claude/skills for your team
```

```powershell
irm https://raw.githubusercontent.com/ozkurtomer/tech-debt-radar/main/install.ps1 | iex                        # Windows
```

Running the installer again updates an existing install.

### Option 3: git clone (personal skill)

macOS / Linux:

```bash
git clone https://github.com/ozkurtomer/tech-debt-radar.git ~/.claude/skills/tech-debt-radar
```

Windows (PowerShell):

```powershell
git clone https://github.com/ozkurtomer/tech-debt-radar.git "$env:USERPROFILE\.claude\skills\tech-debt-radar"
```

### Option 4: project skill (shared with your team via git)

```bash
git clone https://github.com/ozkurtomer/tech-debt-radar.git .claude/skills/tech-debt-radar
rm -rf .claude/skills/tech-debt-radar/.git
git add .claude/skills/tech-debt-radar
```

### Check it

Start a new Claude Code session and ask *"What skills are available?"*. You should see `tech-debt-radar`.

To update a git-cloned install later: `git -C ~/.claude/skills/tech-debt-radar pull`.

## 🚀 Usage

Talk to Claude normally. The skill triggers on phrases like these, in English or Turkish:

| Goal | English | Türkçe |
|---|---|---|
| Full scan | "Run the tech debt radar" | "Teknik borç radarı çalıştır" |
| Find notes | "Find the forgotten TODOs" | "Unutulan TODO'ları bul" |
| Prioritize | "Prioritize the FIXMEs and HACKs" | "Kodda biriken FIXME'leri önceliklendir" |
| Cleanup | "Which workarounds can we delete?" | "Hangi geçici çözümler kaldırılabilir?" |
| Scope | "Run the radar only on `src/Billing`" | "Radarı sadece `src/Billing` için çalıştır" |
| Issues | "Write issue drafts for TDR-001 and TDR-004" | "TDR-001 ve TDR-004 için issue taslağı hazırla" |
| Refactor | "Give me refactor steps for TDR-002" | "TDR-002 için refactor adımlarını çıkar" |
| Fix | "Fix TDR-007" | "TDR-007'yi düzelt" |

Reports are written in the language you ask in.

## 📊 How items are scored

```text
score (0-100) = tag + age + churn + recent fixes + impact domain + risk words − penalties
```

| Component | Range | Example |
|---|---|---|
| Tag | 0 to 22 | `BUG` 22, `FIXME`/`HACK` 20, `XXX` 18, `TEMP`/`WORKAROUND` 15, `TODO` 10 |
| Age (git blame) | 0 to 25 | under 30 days 0 … 2+ years 25 |
| Churn / hotspot | 0 to 20 | commits touching the file in the last 180 days, +2 if a repo hotspot |
| Recent bug fixes | 0 to 10 | `fix`/`bug`/`hotfix`/`revert` commits in the file or its module |
| Impact domain | 0 to 20 | security 20, payments 20, data integrity 18, API 12, reliability 10, performance 8 |
| Risk words | 0 to 10 | "bypass", "hardcoded", "race condition", "data loss", "acil", "güvenlik açığı" … |
| Penalties | −3 to −10 | cosmetic wording, test or docs files, already tracked by a ticket |

| Score | Priority |
|---|---|
| 70 to 100 | 🔴 critical |
| 50 to 69 | 🟠 high |
| 30 to 49 | 🟡 medium |
| 0 to 29 | ⚪ low |

**Hard rules on top of the score:**

- 🔴 An old (90+ days) `FIXME`/`HACK`/`XXX`/`TEMP`/`WORKAROUND` in a frequently changing file is **critical**.
- 🔴 A severe tag or risky wording in **security, payment or data-integrity** code is **critical**.
- 🟠 A `TODO` waiting **90+ days** in business-relevant code is at least **high**.
- 🟡 Notes **younger than 14 days**, cosmetic notes, and notes in tests or docs are capped.
- 🧹 Expired deadlines, stale "temporary" notes and notes in dormant files become **removal candidates**, which Claude verifies before recommending deletion.

Every item carries its `reasons`, so you can always see why it got its score. Full rubric with 9 worked examples: [`references/scoring-rubric.md`](references/scoring-rubric.md).

## 🛠 Standalone CLI

`scripts/radar_scan.py` works without Claude, for scripts and CI:

```bash
python3 scripts/radar_scan.py                                   # JSON to stdout
python3 scripts/radar_scan.py ~/code/shop-api --format md --top 30
python3 scripts/radar_scan.py . --format csv --output debt.csv
python3 scripts/radar_scan.py . --min-priority high --since-days 365
python3 scripts/radar_scan.py . --bucket remove_candidate --format md
```

| Option | Meaning |
|---|---|
| `path` | Directory to scan (default `.`). A sub-folder scans only that folder but uses the whole repo's history. |
| `--format json\|md\|csv\|sarif\|html\|pr` | Output format (default `json`). `sarif` for code scanning, `html` for a self-contained report, `pr` for a pull-request comment. |
| `--output FILE` | Write to a file instead of stdout. |
| `--top N` | List only the N highest-scored items. The summary still counts everything. |
| `--min-priority LEVEL` | `critical`, `high`, `medium` or `low`. |
| `--bucket NAME` | `fix_now`, `schedule`, `remove_candidate`, `monitor` (repeatable). |
| `--since-days N` | Churn and fix-commit window (default 180). |
| `--tags A,B` · `--include-notes` · `--ignore-case` | Change which markers are matched. |
| `--include GLOB` · `--exclude GLOB` · `--allow-dir NAME` | Change which files are scanned. |
| `--config FILE` | Use a config file other than `.tech-debt-radar.json` at the repo root. |
| `--no-git` | Skip history analysis. |
| `--line-history N` | `git log -L` on the N top items (default 15, `0` disables). |
| `--with-context` | Include two lines of code before and after each marker. |
| `--max-files N` · `--jobs N` | Limits for very large repositories. |
| `--today YYYY-MM-DD` | Fixed date for reproducible output. |
| `--diff-base REF` · `--only-new` | Mark markers added since the merge base with `REF`, count resolved and moved ones; list only the new ones. |
| `--fail-on LEVEL` | Exit with code 1 when a listed marker is at or above `LEVEL`. |
| `--history FILE` | Append a trend snapshot (one per commit or day) for `radar_trend.py`. |
| `--link-base URL` | Link locations in `md`, `pr` and `html` output, e.g. `https://github.com/OWNER/REPO/blob/main`. |
| `--from-report FILE` | Render an existing JSON report in another format instead of scanning again. |

<details>
<summary><b>JSON output shape</b></summary>

```json
{
  "meta": { "repo_root": "...", "churn_window_days": 180, "git": { "used": true, "shallow": false, "commit_count": 5566 }, "limitations": [] },
  "summary": { "total_markers": 42, "by_priority": { "critical": 3, "high": 9, "medium": 18, "low": 12 }, "by_bucket": { "fix_now": 3, "schedule": 21, "remove_candidate": 6, "monitor": 12 } },
  "items": [
    {
      "id": "TDR-001", "file": "src/payments/checkout.ts", "line": 3, "tag": "HACK",
      "text": "retry twice because provider times out", "owner": null, "tickets": [],
      "kind": "source", "score": 75, "priority": "critical", "bucket": "fix_now",
      "domains": ["payment", "reliability"], "risk_hits": [], "signals": [],
      "git": { "age_days": 1063, "date": "2024-01-10", "commit": "a1b2c3d4e5", "file_commits_window": 2,
               "file_fix_commits_window": 2, "churn_percentile": 50, "hotspot": false },
      "reasons": ["HACK tag (+20)", "age 1063d (+25)", "file churn 2 commits/180d, p50 (+4)",
                  "recent fix commits: file 2, module 2 (+6)", "domain payment via path (+20)"]
    }
  ]
}
```

</details>

### Reports, trend and export

```bash
# SARIF for GitHub code scanning, or a self-contained HTML report
python3 scripts/radar_scan.py . --format sarif --output radar.sarif
python3 scripts/radar_scan.py . --format html --output radar.html

# What a branch adds compared with main, as a PR comment; fail on new critical debt
python3 scripts/radar_scan.py . --diff-base origin/main --only-new --fail-on critical --format pr

# Trend: add a snapshot on each run, then render a chart and a badge
python3 scripts/radar_scan.py . --history .tech-debt-radar/history.json --output radar.json
python3 scripts/radar_trend.py .tech-debt-radar/history.json --chart trend.svg --badge badge.json --badge-svg badge.svg

# Open tickets for chosen items (dry run unless --create)
python3 scripts/radar_export.py radar.json --github OWNER/REPO --ids TDR-001,TDR-004 --assign --create
JIRA_EMAIL=me@acme.com JIRA_API_TOKEN=... \
  python3 scripts/radar_export.py radar.json --jira-url https://acme.atlassian.net --jira-project DEBT --min-priority critical --create
```

`radar_export.py` writes a fingerprint into every ticket and skips items that already have one, open or closed, so running it again never creates duplicates. With `--assign` it assigns the suggested owner when that owner is a GitHub login. Tokens are read from `GITHUB_TOKEN` / `GH_TOKEN`, or `JIRA_EMAIL` + `JIRA_API_TOKEN` (Jira Cloud) / `JIRA_PAT` (Server and Data Center).

### Owners

Each item has an `ownership` block. The suggested owner is, in this order: the name in the note (`TODO(alice)`), the first owner from `CODEOWNERS` (`.github/`, root or `docs/`, last matching rule wins), the most active recent committer on the file when the line's author has not committed in the churn window, and otherwise the `git blame` author. `summary.by_owner` counts items per owner.

## ⚙️ Configuration

Optional. Put a `.tech-debt-radar.json` at the root of the repository you scan to share team conventions:

```json
{
  "extra_tags": ["TBD", "SECURITY"],
  "exclude": ["legacy/*", "*.generated.ts"],
  "since_days": 180,
  "critical_paths": ["src/Billing/*", "services/auth/*"],
  "domains": {
    "compliance": { "weight": 18, "keywords": ["audit", "kyc", "aml", "retention"] }
  }
}
```

| Key | Meaning |
|---|---|
| `tags` / `extra_tags` | Replace or extend the tag list. |
| `exclude` / `include` | Globs to skip or to restrict to (`*` also matches `/`). |
| `exclude_dirs` / `allow_dirs` | Directory names to skip anywhere, or default-skipped names to scan anyway (e.g. `bin` in Ruby). |
| `since_days` | Default churn window. |
| `critical_paths` | Files that always count as business-critical (20 points, eligible for the critical rule). |
| `domains` | Custom impact domains with weight 1 to 20; 18+ counts as high impact. |

Full example: [`examples/.tech-debt-radar.json`](examples/.tech-debt-radar.json).

## 🧭 What is excluded

- **Dependencies and build output:** `node_modules`, `bin`, `obj`, `dist`, `build`, `out`, `target`, `vendor`, `third_party`, `.next`, `.nuxt`, `coverage`, `__pycache__`, `.venv`, `.gradle`, `Pods`, `DerivedData`, `.terraform` and more.
- **Generated and minified files:** `*.min.js`, source maps, lockfiles, `*.g.cs`, `*.Designer.cs`, `*_pb2.py`, `*.pb.go`, `*.generated.*`, snapshots.
- **Binary files**, files over 1 MB, lines over 600 characters.
- **Secret-bearing files** (`.env*`, `*.pem`, `*.key`, keystores) are never opened, so their content can never appear in a report.
- Everything in `.gitignore`.

## 🗂 Repository layout

```text
tech-debt-radar/
├── SKILL.md                      # the skill: triggers, workflow, edge cases, output rules
├── action.yml                    # the GitHub Action (uses: ozkurtomer/tech-debt-radar@v1)
├── .claude-plugin/               # plugin + marketplace manifests (/plugin install)
├── install.sh · install.ps1      # one-line installers for macOS/Linux and Windows
├── references/
│   ├── scoring-rubric.md         # scoring model, floors/caps, analyst adjustments, worked examples
│   └── output-templates.md       # report, issue-draft and refactor templates (EN/TR titles)
├── scripts/
│   ├── radar_scan.py             # cross-platform scanner, Python 3.8+, stdlib only
│   ├── radar_trend.py            # trend chart and badge from --history snapshots
│   ├── radar_export.py           # open GitHub Issues or Jira tickets for chosen items
│   └── radar_action.py           # helpers for the GitHub Action (PR comment, outputs, gate)
├── examples/
│   └── .tech-debt-radar.json     # sample team configuration
├── docs/
│   ├── sample-report.md          # complete example: report, issue draft, refactor plan
│   ├── real-world/               # runs on requests, fastapi, flask, express and axios
│   └── assets/                   # banner, demo GIF, HTML report screenshot, trend chart
├── tests/
│   └── test_radar_scan.py        # end-to-end tests with a generated git repo
└── .github/                      # CI, issue and PR templates
```

Only `SKILL.md`, `references/` and `scripts/` are used by Claude at run time; `action.yml` and `scripts/` are used by the GitHub Action; everything else is for humans and CI.

## ❓ FAQ

<details>
<summary><b>Does it send my code anywhere?</b></summary>

The scanner runs locally and only reads files and git metadata. Claude Code then reads the scanner's report and the code around important items, exactly like any other Claude Code task in your repository. No other service is contacted. Checking ticket status with the GitHub CLI is optional and read-only. Only `radar_export.py --create` (GitHub or Jira) and the GitHub Action (PR comment, SARIF upload, trend branch) write anywhere, and only to the places you configure.
</details>

<details>
<summary><b>Will it change my code?</b></summary>

No, unless you ask. The default mode is read-only. If you ask it to fix a specific item, Claude makes the smallest change that resolves the note, removes the comment in the same change and runs your tests where that is easy.
</details>

<details>
<summary><b>My CI checkout is shallow. Does that break it?</b></summary>

No, but ages become lower bounds (shown as `≥`) and churn is under-counted. The report says so. Use `fetch-depth: 0` or `git fetch --unshallow` for accurate numbers.
</details>

<details>
<summary><b>We write <code>@todo</code>, lower-case <code>todo</code> or <code>TBD</code>.</b></summary>

Use `--ignore-case`, or add the spelling to `extra_tags` in `.tech-debt-radar.json`.
</details>

<details>
<summary><b>Is the score the final word?</b></summary>

No. The scanner is a fast, explainable heuristic. Claude reads the code for the important items and may move an item one level up or down, always with a stated reason. You can also tell it what matters ("billing is our most critical module") and it will take that into account.
</details>

<details>
<summary><b>Does it blame people?</b></summary>

No. Reports refer to commits, not people, and the skill is instructed never to rank or shame authors. Each item gets one *suggested owner* so the work reaches someone who can act on it (from the note, `CODEOWNERS` or `git blame`), but there is no per-person leaderboard, and e-mail addresses never appear in any output.
</details>

<details>
<summary><b>How fast is it?</b></summary>

Sub-second on typical repositories (a few hundred files, thousands of commits). For very large monorepos, scope to a sub-folder or use `--top`, `--line-history 0` and `--max-files`.
</details>

## 🗺 Roadmap

- [x] SARIF output for GitHub code scanning
- [x] Trend mode, trend chart and README badge
- [x] GitHub Action with PR comments
- [x] Owners from `CODEOWNERS` and `git blame`
- [x] Export to GitHub Issues and Jira
- [ ] Azure DevOps and GitLab export
- [ ] More natural languages for impact and risk keywords
- [ ] Optional ticket-status lookup for Jira and Azure DevOps

Ideas welcome in [issues](https://github.com/ozkurtomer/tech-debt-radar/issues).

## 🤝 Contributing

Contributions are welcome: new comment syntaxes, keywords in more languages, false-positive reports and scoring improvements. Read [CONTRIBUTING.md](CONTRIBUTING.md) to get started, and please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Security issues: see [SECURITY.md](SECURITY.md).

New here? Pick one of the [good first issues](https://github.com/ozkurtomer/tech-debt-radar/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22). Each one explains the why, the files to touch and when it is done.

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

The CI also runs the radar on its own code on every push. The current result: **zero markers**.

### Contributors

<a href="https://github.com/ozkurtomer/tech-debt-radar/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=ozkurtomer/tech-debt-radar" alt="Contributors">
</a>

## ⭐ Star history

<a href="https://star-history.com/#ozkurtomer/tech-debt-radar&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=ozkurtomer/tech-debt-radar&type=Date&theme=dark">
    <img alt="Star history chart" src="https://api.star-history.com/svg?repos=ozkurtomer/tech-debt-radar&type=Date" width="600">
  </picture>
</a>

## 📄 License

[MIT](LICENSE). Use it, fork it, ship it.

<div align="center">
<sub>Built for teams who want to pay off the right debt first.</sub>
</div>
