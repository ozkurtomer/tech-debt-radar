# Contributing to tech-debt-radar

Thanks for helping! This project is small on purpose: one skill definition, two reference documents and one dependency-free scanner. Contributions that keep it that way are the easiest to merge.

## Ways to help

- **Report a false positive or a missed marker.** Use the "False positive / missed marker" issue form and include a minimal code sample and the file extension.
- **Add comment syntax for a language.** See `EXT_MARKERS` in `scripts/radar_scan.py`.
- **Improve keywords.** Impact-domain and risk keywords live in `DOMAINS`, `RISK_RE`, `COSMETIC_RE` and `TEMPORARY_RE`. Keywords in more natural languages are very welcome.
- **Improve the skill instructions.** `SKILL.md` and the files in `references/` are what Claude reads. Clear, testable rules beat long prose.
- **Docs and examples.** Better explanations, translations, sample reports.

## Development setup

You only need Python 3.8+ and git.

```bash
git clone https://github.com/ozkurtomer/tech-debt-radar.git
cd tech-debt-radar
python3 -m unittest discover -s tests -v
python3 scripts/radar_scan.py . --format md
```

To try the skill end to end, link your working copy into Claude Code's personal skills folder:

```bash
ln -s "$(pwd)" ~/.claude/skills/tech-debt-radar          # macOS / Linux
```

```powershell
New-Item -ItemType Junction -Path "$env:USERPROFILE\.claude\skills\tech-debt-radar" -Target (Get-Location)   # Windows
```

Then start a new Claude Code session in any repository and ask "run the tech debt radar".

## Rules for code changes

1. **Standard library only.** No third-party imports in `scripts/radar_scan.py`.
2. **Python 3.8 compatible.** No `match`, no `X | Y` type unions at runtime, no 3.9+ only APIs. CI runs 3.8.
3. **Cross-platform.** Use `os.path`, pass git arguments as lists, never rely on a POSIX shell.
4. **Read-only.** The scanner must never write inside the scanned repository.
5. **Never read secrets.** Do not weaken the secret-file exclusions.
6. **Scoring changes need docs.** If you change weights, floors, caps or buckets, update `references/scoring-rubric.md` (including the worked examples, which must match real output) and add or update a test.
7. **Tests.** Add a case to `tests/test_radar_scan.py` for every bug fix or new detection rule.

## Rules for skill-text changes

- Keep `SKILL.md` focused on what Claude must do; move long reference material into `references/`.
- Keep the frontmatter `description` under 1024 characters and keep both English and Turkish trigger phrases.
- Write instructions as checkable rules ("at most 10 items", "read the code for every critical item") rather than vague advice.

## Pull requests

- One topic per pull request.
- Fill in the pull request template, including what you tested.
- Add a line to `CHANGELOG.md` under **Unreleased**.
- Be kind in reviews. See the [Code of Conduct](CODE_OF_CONDUCT.md).

## Releasing (maintainers)

1. Move the **Unreleased** entries in `CHANGELOG.md` under a new version heading.
2. Update `VERSION` in `scripts/radar_scan.py`.
3. Tag `vX.Y.Z` and create a GitHub release with the changelog section.
