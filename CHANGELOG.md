# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.2.0] - 2026-12-08

### Added

- **GitHub Action** (`uses: ozkurtomer/tech-debt-radar@v1`): one pull-request comment, updated on every push, with the debt the PR adds and resolves; job summary; JSON, SARIF and HTML artifact; optional SARIF upload to code scanning; `fail-on` gate that counts only new markers on PRs; outputs such as `new`, `resolved` and `critical`.
- **SARIF 2.1.0 output** (`--format sarif`): one rule per tag, stable fingerprints, score as `rank`, critical as `error` and high as `warning`.
- **HTML report** (`--format html`): one self-contained file with priority tiles, a radar view (quadrant = action bucket, distance from centre = score), the folders with the most debt, filters and sorting; light and dark mode.
- **Pull-request mode**: `--diff-base REF` marks markers added since the merge base, counts resolved ones, and treats a note deleted in one place and added in another as moved, not new; `--only-new`; `--format pr` renders the comment.
- **Trend tracking**: `--history FILE` appends a snapshot (one per commit or day); new `scripts/radar_trend.py` renders a stacked trend chart (SVG), a shields.io endpoint badge and a self-contained SVG badge. The Action keeps them on a `trend-branch`.
- **Owners**: every item has an `ownership` block with a suggested owner from the note (`TODO(alice)`), `CODEOWNERS` (GitHub rules, last match wins), the most active recent committer when the line's author is inactive, or `git blame`. `summary.by_owner` counts items per owner. E-mail addresses are never written to reports.
- **Export to GitHub Issues or Jira**: new `scripts/radar_export.py`. Dry run by default, `--create` to open tickets, fingerprints prevent duplicates (closed tickets included), labels per priority, optional assignment of `@login` owners, Jira Cloud and Server/Data Center.
- `--fail-on LEVEL` (exit code 1), `--link-base URL` for clickable locations, `--from-report FILE` to render an existing JSON report without scanning again.
- `fingerprint` on every item, stable across runs and line moves within a file.
- Real-world runs on psf/requests, fastapi/fastapi, pallets/flask, expressjs/express and axios/axios in `docs/real-world/`, with a 13-year trend chart for requests.
- This repository runs its own Action: PR comments, code scanning alerts and the README tech-debt badge.

### Fixed

- `XXX` inside a name, such as the CSS placeholder `--vp-c-XXX-soft`, is no longer reported (6 false positives in axios/axios).

## [1.1.0] - 2026-12-08

### Added

- Install as a Claude Code plugin: `/plugin marketplace add ozkurtomer/tech-debt-radar` then `/plugin install tech-debt-radar@tech-debt-radar`.
- One-line installers: `install.sh` (macOS/Linux, `--project` for team installs) and `install.ps1` (Windows).
- CI dogfooding: the radar scans its own code on every push and posts the result to the job summary.
- Plugin and marketplace manifest validation and installer syntax check in CI.
- Dependabot for GitHub Actions, `.editorconfig`, `CODEOWNERS`.
- README: plugin install, star call-to-action, contributors and star history sections.
- Animated banner, demo GIF and social preview image; README hero rewritten in English and Turkish.

### Fixed

- Paths were reported relative to the wrong root (and history was lost) when the scanned folder was reached through a symlink, such as macOS temp folders (`/var` → `/private/var`) or Windows short path names.

## [1.0.0] - 2026-12-08

### Added

- `SKILL.md`: Claude Code skill with English and Turkish triggers, a six-step workflow (preflight, scan, verify, group, report, follow-ups), a manual fallback without Python, and an edge-case playbook (no git, shallow clones, monorepos, submodules, Windows, secrets).
- `scripts/radar_scan.py`: dependency-free, cross-platform scanner (Python 3.8+).
  - Language-aware comment detection for 80+ file types; skips identifiers such as `context.TODO()` and strings.
  - Git context: `git blame -w -M` age, 180-day churn, hotspot percentile, nearby fix commits, line-level history for top items.
  - Transparent 0–100 scoring with floor (F1–F3) and cap (C1–C3) rules and per-item `reasons`.
  - Impact domains (security, payment, data, API, reliability, performance, UI) with English and Turkish keywords.
  - Obsolescence signals: expired deadlines, stale temporary notes, dormant files, ticket references, duplicates, empty notes.
  - Action buckets: `fix_now`, `schedule`, `remove_candidate`, `monitor`.
  - JSON, Markdown and CSV output; filters by priority and bucket; `.tech-debt-radar.json` team config.
  - Never reads `.env`, key or keystore files.
- `references/scoring-rubric.md`: full scoring model, analyst adjustments, stack-specific hints and nine worked examples.
- `references/output-templates.md`: full, compact and zero-result reports, issue draft and refactor-steps templates, English/Turkish section titles.
- End-to-end test suite, CI on Linux, macOS and Windows (Python 3.12 and 3.13) plus a Python 3.8 job, issue and PR templates.

[Unreleased]: https://github.com/ozkurtomer/tech-debt-radar/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/ozkurtomer/tech-debt-radar/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/ozkurtomer/tech-debt-radar/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ozkurtomer/tech-debt-radar/releases/tag/v1.0.0
