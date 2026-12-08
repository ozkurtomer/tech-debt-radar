## Summary

<!-- What does this change and why? Link the issue it fixes, e.g. "Fixes #12". -->

## Type of change

- [ ] Bug fix
- [ ] Detection (new language, comment syntax or keywords)
- [ ] Scoring change
- [ ] Skill instructions or templates
- [ ] Documentation
- [ ] CI / tooling

## How I tested it

<!-- Commands you ran and what you checked. For skill-text changes, describe a Claude Code session you ran with the change. -->

- [ ] `python3 -m unittest discover -s tests -v` passes
- [ ] `python3 scripts/radar_scan.py . --format md` runs without errors

## Checklist

- [ ] No third-party dependencies added; still Python 3.8 compatible
- [ ] The scanner stays read-only and still never opens secret-bearing files
- [ ] Scoring changes are reflected in `references/scoring-rubric.md` (worked examples match real output)
- [ ] Tests added or updated for new behavior
- [ ] `CHANGELOG.md` updated under **Unreleased**
