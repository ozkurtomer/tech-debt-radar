# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/ozkurtomer/tech-debt-radar/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/ozkurtomer/tech-debt-radar/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/ozkurtomer/tech-debt-radar/releases/tag/v1.0.0
