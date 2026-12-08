# Real-world runs

The radar was run, unchanged and with default settings, on five popular open-source repositories (full clones, 2026-12-08). Nothing was tuned per repository.

| Repository | Commit | Files scanned | Markers | Critical | High | Medium | Low | Time |
|---|---|---|---|---|---|---|---|---|
| [psf/requests](https://github.com/psf/requests) | `76dfda3dbbe3` | 114 | 11 | 3 | 1 | 6 | 1 | 0.3 s |
| [fastapi/fastapi](https://github.com/fastapi/fastapi) | `0124309edd2a` | 3,043 | 27 | 0 | 15 | 12 | 0 | 1.8 s |
| [pallets/flask](https://github.com/pallets/flask) | `49943b5a9441` | 226 | 0 | 0 | 0 | 0 | 0 | 0.2 s |
| [expressjs/express](https://github.com/expressjs/express) | `43fca52d28a4` | 216 | 0 | 0 | 0 | 0 | 0 | 0.2 s |
| [axios/axios](https://github.com/axios/axios) | `26fd9fd43a0c` | 506 | 0 | 0 | 0 | 0 | 0 | 0.4 s |

Two things stand out:

- **Clean repositories stay clean.** Flask and Express have no forgotten-work comments, and the radar reports none: it skips `TODO` in identifiers, strings and placeholder names. Axios first showed 6 "XXX" hits that were really CSS variable placeholders such as `--vp-c-XXX-soft`; that false positive was fixed in v1.2.0, and the table shows the fixed result.
- **Age plus impact finds the notes worth reading.** In requests, three of eleven notes are critical, and all three sit in the Digest authentication code.

## psf/requests in detail

```bash
git clone https://github.com/psf/requests && cd requests
python3 path/to/radar_scan.py . --format html --output radar.html
```

![HTML report for psf/requests](../assets/html-report.png)

### Fix now

| ID | Score | Location | Age | Note | Why |
|---|---|---|---|---|---|
| TDR-001 | 70 critical | [`src/requests/auth.py:213`](https://github.com/psf/requests/blob/76dfda3dbbe33933fa68700320ad889a3b97aa6a/src/requests/auth.py#L213) | 15.1 yr | XXX not implemented yet | XXX marker in authentication code, written in 2011 with the first Digest auth support |
| TDR-002 | 70 critical | [`src/requests/auth.py:247`](https://github.com/psf/requests/blob/76dfda3dbbe33933fa68700320ad889a3b97aa6a/src/requests/auth.py#L247) | 15.1 yr | XXX handle auth-int. | `qop=auth-int` (integrity protection) is still unsupported |
| TDR-003 | 70 critical | [`src/requests/auth.py:252`](https://github.com/psf/requests/blob/76dfda3dbbe33933fa68700320ad889a3b97aa6a/src/requests/auth.py#L252) | 15.1 yr | XXX should the partial digests be encoded too? | an open question about digest encoding, never answered |

### Schedule and remove

- **TDR-004** (`models.py:687`, high): a 7-month-old TODO next to request preparation code.
- **TDR-006** (`adapters.py:715`): "Remove this in 3.0.0: see #2811", 11 years old. A removal candidate that only needs the ticket checked.
- **TDR-005, TDR-007, TDR-011**: decade-old notes in files nobody has touched recently (`dormant_file`); most can be deleted or turned into issues.

### Ownership

requests has no `CODEOWNERS` file, so owners come from `git blame`. The Digest auth notes were written by the project's original author, who no longer commits. The radar records that as `blame_author_active: false`, and when someone else has committed to the file recently, it suggests that person instead (`source: recent_committer`).

### Trend over 13 years

One snapshot per year (`radar_scan.py --history`, at the last commit before each 1 December), rendered with `radar_trend.py`:

![requests tech debt trend](../assets/requests-trend.svg)

Markers peaked at 16 in 2015 and 2016, dropped to 7 after a cleanup, then rose to 11 in 2026 when typing work added four new TODOs. The three critical Digest auth notes are present at every point.

### The same commit range as a pull request

`--diff-base` shows what a PR comment would say. Against a commit 300 commits back:

```bash
python3 radar_scan.py . --diff-base HEAD~300 --format pr
```

> This PR adds **4** markers (🟠 1 high, 🟡 3 medium). Net change: **+4**

The XXX notes in `auth.py` are not counted as new, although that file moved from `requests/` to `src/requests/` in the same range: a note that was deleted in one place and added in another is reported as moved, not new.

## fastapi/fastapi in brief

27 markers, none critical, 15 high. The top items are "remove this once the lifespan interface is…" notes repeated three times in `fastapi/routing.py` (`duplicate_note:x3`, `stale_temporary`), and a five-year-old TODO in `fastapi/openapi/utils.py`. Both files are hotspots (9 and 29 commits in the last 180 days), which is what pushes them to high.

## Reproduce

```bash
git clone https://github.com/psf/requests
git -C requests checkout 76dfda3dbbe33933fa68700320ad889a3b97aa6a
python3 scripts/radar_scan.py requests --today 2026-12-08 --format md
```

Ages are measured against `--today`, so a later run shows older ages and may cross a scoring threshold.
