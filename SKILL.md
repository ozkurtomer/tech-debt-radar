---
name: tech-debt-radar
description: Finds forgotten TODO, FIXME, HACK, XXX, TEMP and WORKAROUND notes in any repository (Node.js, TypeScript, .NET/C#, Python, Go, Java and more), dates them with git blame, weighs them by file churn, recent bug fixes and impact (auth, payments, data, APIs), and turns them into a prioritized action plan with owners, issue drafts, refactor steps, SARIF/HTML reports, trend badges and GitHub Issues or Jira tickets. Use when the user asks to find forgotten TODOs, run a tech debt radar, prioritize FIXMEs, audit leftover hacks or check what debt a branch adds, or says "unutulan TODO'ları bul", "teknik borç radarı çalıştır", "kodda biriken FIXME'leri önceliklendir", "teknik borç analizi yap" or "geçici çözümleri listele".
license: MIT
---

# tech-debt-radar

Turn the forgotten notes developers leave in code (`TODO`, `FIXME`, `HACK`, `XXX`, `TEMP`, `WORKAROUND`, `BUG`, `KLUDGE`, `OPTIMIZE`, `REFACTOR`, `DEPRECATED`) into a short, defensible action plan. The skill does not hand the user a raw grep dump. It scores every note by **real risk and urgency** using git history and impact, verifies the important ones by reading the code, and groups them into three action groups:

1. **Fix now**: critical items and cheap quick wins.
2. **Schedule**: items for the next sprint or maintenance window.
3. **Obsolete / removal candidates**: notes that have expired or no longer match the code.

On request it also writes issue drafts and step-by-step refactor plans for selected items.

## When to use

Use this skill when the user wants to:

- find, list, audit or prioritize TODO / FIXME / HACK / XXX / TEMP / WORKAROUND notes;
- measure or map technical debt that lives in code comments;
- prepare a cleanup sprint, a maintenance backlog or a release-readiness check;
- turn selected notes into issues or refactor plans, or open them as GitHub Issues or Jira tickets;
- see what debt a branch or pull request adds or pays off;
- get a SARIF file for code scanning, a shareable HTML report, or a trend chart and README badge;
- set up the GitHub Action that comments on pull requests.

Typical phrasings (English and Turkish):

- "Find the forgotten TODOs", "run the tech debt radar", "prioritize the FIXMEs in this repo", "which hacks should we fix first?", "list temporary workarounds", "make a cleanup plan from the TODOs"
- "Unutulan TODO'ları bul", "teknik borç radarı çalıştır", "kodda biriken FIXME'leri önceliklendir", "teknik borç analizi yap", "HACK ve geçici çözümleri listele", "TODO'lardan temizlik planı çıkar", "şu maddeler için issue taslağı hazırla"

Do not use it for general code review, dependency/CVE audits, or linter warnings. Those are different jobs. If the user asks for both, run this skill for the comment-level debt and say the rest is out of its scope.

## Files in this skill

| File | Purpose | When to read |
|---|---|---|
| `scripts/radar_scan.py` | Read-only scanner: finds markers, runs `git blame` / `git log`, scores and buckets them. Python 3.8+, standard library only. | Run it in step 2. Read its source only if a result looks wrong. |
| `references/scoring-rubric.md` | The scoring model, floors, caps, analyst adjustments and worked examples. | Before adjusting any priority in step 3, and whenever the user asks "why is this critical?". |
| `references/output-templates.md` | Report, issue draft and refactor-steps templates, plus English/Turkish section titles. | Before writing the report (step 5) and any follow-up draft (step 6). |
| `scripts/radar_export.py` | Opens GitHub Issues or Jira tickets for chosen items of a JSON report; dry run unless `--create`; never duplicates. | Only in step 6, when the user asks to open tickets. |
| `scripts/radar_trend.py` | Renders `--history` snapshots as a trend chart (SVG) and a badge (shields.io JSON or SVG). | When the user asks for a trend, chart or badge. |
| `action.yml` (repository root, not needed at run time) | The GitHub Action `ozkurtomer/tech-debt-radar@v1`. | When the user wants the radar on every pull request; copy the workflow from `README.md`. |

All paths are relative to this skill's base directory (the folder that contains this `SKILL.md`). Use the absolute base directory shown when the skill is loaded; written below as `<skill-dir>`.

## Defaults (do not ask the user for these)

Start working immediately with these defaults. Mention them in one line in the report so the user can change them next time.

- **Scope:** the current repository root (`git rev-parse --show-toplevel`), or the current directory if it is not a git repository. If the user names a folder, package or service, scan only that path.
- **Tags:** the eleven listed above. `NOTE` is excluded unless asked. Lower-case `todo` is ignored unless the user asks (use `--ignore-case`).
- **Churn window:** 180 days. Use 365 for slow-moving repositories (fewer than ~20 commits in 180 days).
- **Report language:** the language the user wrote in. Turkish request means Turkish report, using the Turkish section titles in `references/output-templates.md`.
- **Mode:** read-only. Never edit code, delete comments, create issues, commit or push unless the user explicitly asks for that specific action.

Ask a question only when the answer changes the result and cannot be guessed, for example the user says "scan the payment service" and there are three candidates.

## Workflow

### Step 1: Preflight

Run these from the target directory (all are read-only and work in bash, zsh and PowerShell):

```bash
git rev-parse --show-toplevel
git rev-parse --is-shallow-repository
git rev-list --count HEAD
git log -1 --format=%cd --date=short
```

Record: repository root, whether git is available, shallow or not, commit count, last commit date. Branch to the matching edge case below if any command fails.

Find a Python interpreter, in this order: `python3`, `python`, `py -3` (Windows launcher). Check with `<cmd> --version`; it must be 3.8 or newer. If none exists, use the **Manual fallback** section instead of the script.

### Step 2: Scan

Write the full JSON report to a temporary file **outside the repository** so the working tree stays clean.

macOS / Linux:

```bash
python3 "<skill-dir>/scripts/radar_scan.py" "<repo-or-subdir>" --format json --with-context --output "${TMPDIR:-/tmp}/tech-debt-radar.json"
```

Windows PowerShell:

```powershell
py -3 "<skill-dir>\scripts\radar_scan.py" "<repo-or-subdir>" --format json --with-context --output "$env:TEMP\tech-debt-radar.json"
```

Then read the report. For large results, read in this order and stop when you have enough:

1. `meta` and `summary` (always small): totals, priority and bucket counts, top files, limitations.
2. The top items: run again with `--top 40 --format md` for a compact table, or read the JSON items for full detail.
3. Removal candidates, which can have low scores and sit below the top items: `--bucket remove_candidate --format md`.

Useful options (all documented in `--help`):

| Need | Option |
|---|---|
| Only one area | pass the sub-path as the positional argument, or `--include "src/billing/*"` |
| Skip legacy or generated folders | `--exclude "legacy/*"` (repeatable) |
| Only serious items | `--min-priority high` |
| Longer history window | `--since-days 365` |
| No git (or git too slow) | `--no-git` |
| Very large repo | `--top 100`, `--line-history 0`, `--max-files 20000` |
| Re-include a default-excluded folder (e.g. Ruby `bin/`) | `--allow-dir bin` |
| Team conventions | a `.tech-debt-radar.json` file at the repository root (see `README.md` in this skill) |
| What this branch adds | `--diff-base origin/main` (marks `new_in_diff`, counts resolved and moved notes in `summary.diff`); add `--only-new` to list only new ones |
| A file for people or tools | `--format html` (self-contained page), `--format sarif` (code scanning), `--format pr` (PR comment) |
| Render the same scan differently | `--from-report <json> --format md\|html\|sarif\|pr` (no second scan) |

### Step 3: Verify and adjust (this is where judgment matters)

The script is a heuristic. Before you present anything as critical or removable, check it:

1. **Read the code** around every `critical` and `high` item and every `remove_candidate` (use the Read tool with an offset near the line; 20 to 40 lines is usually enough). Do this for at most ~30 items; for the rest rely on the score and say so.
2. **Is the note still true?** Look for evidence that the described problem is already solved: the function it mentions no longer exists, the workaround's condition is gone, the referenced version has shipped, a later commit message says it was fixed (`git log -S "<distinctive text>" --oneline -- <file>` helps). If so, move it to **Obsolete / removal candidates**.
3. **Ticket references** (`JIRA-123`, `#456`, issue URLs): if the GitHub CLI (`gh`) is available and authenticated, you may check status with a read-only call such as `gh issue view 456 --json state,title`. A closed ticket with the note still in code is a removal candidate, or a sign the fix was incomplete. Never comment on or change tickets.
4. **Adjust priority** only with a stated reason, and by at most one level from the script's result, following the "Analyst adjustments" section of `references/scoring-rubric.md`. Typical reasons: the code path is unreachable or behind a disabled feature flag (down), the note sits on a security or data-integrity path the keywords missed (up), the file is a hot path in production according to the user (up).
5. **Estimate effort** for each item you keep: `S` (under an hour, local change), `M` (up to a day, a few files), `L` (multi-day, cross-module, needs design or migration).
6. **Quick wins**: medium or low items with effort `S` that remove real noise (for example an empty `// TODO`, a fixed typo note, a stale `TEMP` guard) go into **Fix now** as quick wins, at most five.

### Step 4: Group into the action plan

| Group | What goes in | Limit in the main report |
|---|---|---|
| Fix now | All verified `critical` items, plus up to 5 quick wins | 10 items |
| Schedule (sprint / maintenance) | Verified `high` items first, then `medium` items with real impact; ordered by score | 15 items |
| Obsolete / removal candidates | Expired deadlines, stale temporary notes, notes contradicted by the current code, closed tickets, duplicates, empty notes | 10 items |
| Monitor | Everything else (`low`, cosmetic, young notes) | Counts only, plus the 5 oldest |

When a list exceeds its limit, show the top entries and one summary line for the rest ("plus 23 more medium items, mostly in `src/legacy/`"). Offer the full CSV with `--format csv --output <path>` if the user wants everything.

### Step 5: Write the report

Use the **Full report** template in `references/output-templates.md` (or the **Compact report** template when there are fewer than 8 markers or the user asked for a quick look). Rules:

- Lead with the outcome: totals, how many need action now, and the single most important item.
- Every item shows: ID, `file:line`, tag, age, why it scored as it did (one short reason in plain words, not the raw reason list), and the recommended action. Add effort for Fix now and Schedule items.
- State limitations from `meta.limitations` (shallow clone, no git, short history, file limit) in one line under the summary. Never present lower-bound ages as exact.
- Do not rank or shame people. Show a note's author only where it helps route the work ("ask the author of commit `abc1234`"), never as a leaderboard.
- Each item has `ownership.suggested` (from the note, `CODEOWNERS`, a recent committer when the author is inactive, or `git blame`) and `ownership.source`. Use it as a routing hint in the Action column ("route to @acme/payments"), not as blame. Reports never contain e-mail addresses.
- For a branch or PR review (`--diff-base`), lead with what the branch adds and resolves (`summary.diff`), then the new items, then one line on the repository totals.
- If a note's text contains something that looks like a secret (token, password, key), do not print it: show `[redacted]` and add a Fix now item to rotate and remove it.
- Do not write the report into the repository unless the user asks. If they ask for a file, suggest `docs/tech-debt/tech-debt-radar-YYYY-MM-DD.md` and write it there.

### Step 6: Follow-ups on request

After the report, offer in one sentence: issue drafts or refactor steps for chosen IDs (for example "TDR-001, TDR-004"). When the user picks items:

- **Issue draft:** use the Issue draft template. Fill every section from evidence you gathered; mark unknowns as "to confirm". Create the issue in a tracker only if the user explicitly asks, and show the final text first.
- **Refactor steps:** use the Refactor steps template. Read the surrounding code, related callers (`grep` for the symbol) and tests first. Include a safety net (tests to add before the change), a rollback note, and a definition of done that includes deleting the marker comment.
- **Open tickets** only when the user explicitly asks to create them in GitHub Issues or Jira. Run `radar_export.py` on the JSON report **without** `--create` first, show the user the list it would open, and add `--create` only after they confirm. GitHub: `--github OWNER/REPO` with `GITHUB_TOKEN`/`GH_TOKEN` (or `gh auth token`); `--assign` assigns `@login` owners. Jira: `--jira-url`, `--jira-project`, and `JIRA_EMAIL` + `JIRA_API_TOKEN` or `JIRA_PAT` from the user's environment. Never ask the user to paste a token into the chat.
- **Shareable report:** `--format html --output <path>` writes one self-contained page; suggest a path outside the repository unless the user wants it committed.
- **Trend and badge:** add `--history .tech-debt-radar/history.json` to each scan, then `radar_trend.py <history> --chart trend.svg --badge badge.json`. For automatic snapshots and a README badge, recommend the GitHub Action with `trend-branch`.
- **Apply a fix** only when the user asks for that item. Make the smallest change that resolves the note, remove the note in the same change, and run the project's existing tests if they are easy to run.

## Manual fallback (no Python available)

Use git and ripgrep directly. Same exclusions apply.

1. Find markers (prefer `git grep`, which respects `.gitignore`):

   ```bash
   git grep -n -I -E "(//|#|/\*|\*|--|<!--|;)\s*@?(TODO|FIXME|HACK|XXX|TEMP|WORKAROUND|BUG|KLUDGE)\b" -- . ":(glob,exclude)**/*.min.js" ":(glob,exclude)**/node_modules/**" ":(glob,exclude)**/dist/**" ":(glob,exclude)**/bin/**" ":(glob,exclude)**/obj/**" ":(glob,exclude)**/vendor/**"
   ```

   Without git: `rg -n --no-heading -e "(//|#|/\*|--|<!--)\s*@?(TODO|FIXME|HACK|XXX|TEMP|WORKAROUND)\b" -g "!node_modules" -g "!dist" -g "!build" -g "!bin" -g "!obj" -g "!*.min.js"`.

   PowerShell without git or rg: `Get-ChildItem -Recurse -File | Where-Object { $_.FullName -notmatch '\\(node_modules|bin|obj|dist|build|\.git)\\' } | Select-String -Pattern '(//|#|/\*|--)\s*(TODO|FIXME|HACK|XXX|TEMP|WORKAROUND)\b' -CaseSensitive`.

2. Age of a marker line: `git blame -w -M --line-porcelain -L <line>,<line> -- <file>` and read `author-time` (Unix seconds).
3. File churn in the window: `git log --since="180 days ago" --no-merges --format=%h -- <file>` and count lines.
4. Recent fix commits near the file: `git log --since="180 days ago" --no-merges -i -E --grep="fix|bug|hotfix|regression|revert" --format="%h %s" -- <dir>`.
5. Score each item by hand with `references/scoring-rubric.md`. Limit manual blame to the 40 most severe-looking markers (FIXME/HACK/XXX first, then TODOs in high-impact paths) and say that the rest were not dated.

## Edge cases

| Situation | What to do |
|---|---|
| Not a git repository, or git is not installed | Run with `--no-git` (the script does this automatically). Ages and churn are unknown: say so, rank by tag, impact and risk words only, and never claim an item is "old". |
| Repository has no commits yet | Same as above; every note is effectively new. |
| Shallow clone (`--is-shallow-repository` is `true`, common in CI) | Ages are lower bounds (shown as `>=`) and churn is under-counted. Report it. Suggest `git fetch --unshallow` (or `--deepen=500`) and let the user run it; do not run it yourself, since it downloads data and changes the clone. |
| History shorter than the churn window | Churn is still valid for the history that exists; mention the shorter window. Dormant-file signals are disabled automatically. |
| Huge repository or monorepo (thousands of markers) | Scope to the package or service the user cares about, use `--top 100 --line-history 0`, and report per-package totals from `summary.top_files`. |
| Zero markers found | Say so plainly. Check whether the team uses other spellings (lower-case `todo`, `@todo`, `TBD`, `FIX ME`): retry with `--ignore-case` or `--tags TODO,FIXME,TBD`. Do not invent findings. |
| Thousands of identical notes (`duplicate_note` signal) | Treat them as one item with a count; usually they come from a template or code generator and belong in removal candidates or the generator's backlog. |
| Generated, vendored or third-party code | Excluded by default (`node_modules`, `bin`, `obj`, `dist`, `build`, `target`, `vendor`, `*.g.cs`, `*.Designer.cs`, `*_pb2.py`, lockfiles, minified files). If a vendored note matters, mention it as "upstream", never as the team's debt. |
| Git submodules | Not scanned (they are separate repositories). Mention them and offer to scan one separately. |
| Uncommitted or untracked files | Their notes show age 0 with an `uncommitted` or `untracked_file` signal. Keep them out of removal candidates. |
| Renamed or moved files | Blame uses `-M`, so moved lines keep their original age. Churn follows the current path only; mention this if a hotspot looks too quiet after a big rename. |
| Notes inside strings or test fixtures | The scanner only accepts markers in comments and skips identifiers such as `context.TODO()`. If something still looks like a false positive when you read it, drop it and say how many you dropped. |
| Non-UTF-8 files, binary files, files over 1 MB, lines over 600 characters | Skipped by the scanner on purpose (minified or generated). |
| Secret-bearing files (`.env`, `*.pem`, `*.key`) | Never read. Do not open them manually for this task either. |
| Windows paths and shells | Use PowerShell commands as shown; the script accepts both `\` and `/`. If `python3` opens the Microsoft Store stub, use `py -3`. |
| Script error or very slow git | Re-run with `--line-history 0`, then with `--no-git`. If it still fails, use the Manual fallback and report what failed. |

## Quality bar

Before you send the report, check:

- [ ] Every critical item was read in context and has a concrete reason the user can verify.
- [ ] Removal candidates have evidence (expired date, closed ticket, missing symbol, commit that fixed it), not just "old".
- [ ] Ages are labeled as lower bounds when the clone is shallow; unknown ages are never guessed.
- [ ] Lists respect the limits; the rest is summarized, not dumped.
- [ ] No secrets, no personal rankings, no edits to the repository unless requested.
- [ ] The last line offers the follow-up (issue drafts or refactor steps for chosen IDs).
