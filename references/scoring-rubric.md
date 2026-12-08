# tech-debt-radar scoring rubric

This file defines how every marker comment is scored, how the score becomes a priority, which rules can raise or lower that priority, and how items are routed into action groups. `scripts/radar_scan.py` implements sections 1 to 5 exactly. Section 6 is the analyst's (Claude's) judgment layer on top of it. Section 8 has worked examples whose numbers come from real runs of the script.

## 1. Inputs per marker

| Input | Source | Notes |
|---|---|---|
| Tag | The comment itself | The most severe tag on the line wins (`// TODO/FIXME:` counts as FIXME). |
| Age (days) | `git blame -w -M --line-porcelain` → `author-time` | Author time, so rebases and cherry-picks keep the original date. `-M` follows lines moved within a file. In a shallow clone, lines blamed to the boundary commit get an age that is only a lower bound. |
| File churn | `git log --no-merges --since=<window> --name-only` | Commits touching the file in the window (default 180 days). |
| Churn percentile | Same data | Rank of the file among all files changed in the window (0 to 100). |
| Hotspot | Derived | `commits >= 10`, or `commits >= 3` and percentile `>= 80`. |
| Fix commits (file / module) | Commit subjects in the window matching `fix`, `fixes`, `fixed`, `bug`, `bugfix`, `hotfix`, `regression`, `revert`, `crash`, `incident`, `patch`, `düzelt…`, `hata…`, `onar…` | "Module" is the file's directory. |
| Line history | `git log -L <n>,<n>:<file>` for the top items only | Informational (`line_hotspot` signal when 3+ commits); not part of the score. |
| Impact domain | Keywords in the note text, the file path (camelCase split) and two lines of code around it | See section 2.5. Path and note matches count fully, surrounding-code matches count half. |
| Risk words | The note text | See section 2.6. |
| Kind | File path and extension | `source`, `test`, `docs` (including examples and samples) or `config`. |
| Ticket reference | The comment line | `ABC-123`, `#123`, or an issue/work-item URL. |

## 2. Score components (0 to 100)

`score = tag + age + churn + fix + domain + risk − penalties`, clamped to 0..100.

### 2.1 Tag weight (0 to 22)

| Tag | Points | Why |
|---|---|---|
| BUG | 22 | Someone knowingly left a defect. |
| FIXME, HACK, KLUDGE | 20 | Known wrong or fragile code. |
| XXX | 18 | Danger sign; meaning varies by team. |
| WORKAROUND, TEMP | 15 | Meant to be temporary; often outlives its reason. |
| DEPRECATED | 12 | Something should be removed or migrated. |
| TODO | 10 | Unfinished work; impact varies widely. |
| REFACTOR | 8 | Design debt, rarely urgent alone. |
| OPTIMIZE | 6 | Performance wish, rarely urgent alone. |
| NOTE (opt-in) | 0 | Information, not debt. |
| Custom tags | 10 | Default for tags added via config. |

"Severe tags" for the floor rules are: BUG, FIXME, HACK, KLUDGE, XXX, WORKAROUND, TEMP.

### 2.2 Age (0 to 25)

| Age | Points |
|---|---|
| under 30 days | 0 |
| 30 to 89 days | 6 |
| 90 to 179 days | 12 |
| 180 to 364 days | 17 |
| 365 to 729 days | 21 |
| 730 days or more | 25 |
| unknown (no git) | 8, a neutral value so unknown age neither hides nor inflates an item |

Uncommitted lines and untracked files have age 0.

### 2.3 Churn / hotspot (0 to 20)

| Commits touching the file in the window | Points |
|---|---|
| 0 | 0 |
| 1 to 2 | 4 |
| 3 to 5 | 9 |
| 6 to 10 | 14 |
| 11 or more | 18 |
| Hotspot bonus | +2 (total capped at 20) |

Rationale: a note in a file that changes all the time is read, copied and built upon constantly, so the debt compounds. A note in a file nobody touches costs little until someone has to.

### 2.4 Recent bug-fix proximity (0 to 10)

| Condition (in the window) | Points |
|---|---|
| 3 or more fix commits touched the file | 10 |
| 1 or 2 fix commits touched the file | 6 |
| 2 or more fix commits touched the file's directory (module) | 4 |
| 1 fix commit touched the directory | 2 |
| none | 0 |

Rationale: recent fixes near a FIXME or HACK are the strongest signal that the known weakness is already producing defects.

### 2.5 Impact domain (0 to 20)

The highest matching domain counts; others are listed for context.

| Domain | Points | Example keywords (English and Turkish, matched as whole words or word stems) |
|---|---|---|
| security | 20 | auth, oauth, jwt, token, session, password, credential, secret, crypt, csrf, xss, injection, sanitize, permission, rbac, acl, role, login, sso, saml, oidc, certificate, tls, ssl, cors, privilege, mfa, otp, api key, güvenlik, yetki, şifre, parola |
| payment / finance | 20 | payment, billing, invoice, checkout, charge, refund, price, currency, money, amount, tax, vat, ledger, wallet, stripe, paypal, iyzico, subscription, payout, ödeme, fatura, tahsilat, iade, fiyat, vergi, kdv |
| data integrity | 18 | migration, schema, database, db, sql, query, transaction, rollback, delete, purge, truncate, backup, restore, consistency, integrity, race condition, concurrency, deadlock, lock, mutex, atomic, idempotent, duplicate, corrupt, data loss, persist, repository, orm, gdpr, pii, kvkk, veritabanı, yedek |
| critical path (config) | 20 | Any file matching `critical_paths` globs in `.tech-debt-radar.json` |
| custom (config) | 1 to 20 | Team-defined keywords, e.g. `compliance`, `audit`, `kyc` |
| API / contracts | 12 | api, endpoint, route, controller, handler, contract, dto, graphql, grpc, webhook, openapi, swagger, backward compatibility, breaking change, serialize, sdk, status code |
| reliability | 10 | error, exception, retry, timeout, fallback, crash, panic, null, nil, undefined, leak, overflow, catch, swallow, unhandled, circuit breaker, edge case, thread-safe, hata, istisna, zaman aşımı |
| performance | 8 | perf, performance, slow, n+1, optimize, cache, latency, bottleneck, quadratic, throughput, batch, paginate, yavaş, performans |
| UI / styling | 3 | css, scss, style, theme, icon, assets, color, font, layout, tooltip, animation |
| none (source code) | 5 | General business logic with no specific domain |
| none (test, docs, config) | 0 | |

Domains marked as high impact for floor rule F2 are: security, payment, data, critical path, and any custom domain with weight 18 or more.

### 2.6 Risk words (0 to 10)

+4 per distinct match in the note text, capped at 10.

`security`, `vulnerab…`, `exploit`, `injection`, `xss`, `csrf`, `leak`, `race condition`, `data loss`, `corrupt…`, `crash…`, `deadlock`, `hardcoded` / `hard-coded`, `plaintext`, `insecure`, `unsafe`, `bypass`, `disable(d) ssl/tls/verification/validation/auth/checks/csrf/cert`, `skip(ped) validation/checks/auth/verification`, `do not ship/deploy/merge`, `before release/prod/launch/go-live`, `in production`, `urgent`, `asap`, `critical`, `dangerous`, `broken`, `incorrect`, `wrong`, `not thread-safe`, `silently`, `swallow…`, `güvenlik açığı`, `acil`, `kritik`, `hatalı`, `yanlış`, `tehlikeli`, `veri kaybı`.

### 2.7 Penalties

| Condition | Points |
|---|---|
| Cosmetic wording and no risk words (`typo`, `rename`, `naming`, `cleanup`, `formatting`, `lint`, `nit`, `wording`, `docs`, `comment`, `isimlendirme`, `temizlik` …) | −5 |
| Test, fixture, mock or spec file | −10 |
| Docs, examples, samples, demos, sandbox | −8 |
| Note references a ticket (already tracked elsewhere) | −3 |

## 3. Score to priority

| Score | Priority |
|---|---|
| 70 to 100 | critical |
| 50 to 69 | high |
| 30 to 49 | medium |
| 0 to 29 | low |

## 4. Floors and caps

Floors are applied first (they only raise), then caps (they only lower). When a rule changes the priority, the score is moved to the edge of the new band so score and priority never disagree, and the rule is added to the item's `reasons`.

### Floors

| Rule | Condition | Result |
|---|---|---|
| F1 | Severe tag, age 90 days or more, and the file is a hotspot or had 6+ commits in the window | at least **critical** |
| F2 | Source file, high-impact domain (security, payment, data, critical path), and a severe tag **or** at least one risk word | at least **critical** |
| F3 | Source file and either (age 90+ days and a domain worth 10+ points) or any high-impact domain | at least **high** |

F1 and F2 encode the requirement "an old FIXME/HACK in a frequently changing file, or a note related to a critical flow, security or data integrity, is critical". F3 encodes "TODOs waiting 90+ days that affect business logic are high".

### Caps

| Rule | Condition | Result |
|---|---|---|
| C1 | Test or docs file, unless a risk word appears together with the security or critical-path domain | at most **high** |
| C2 | Cosmetic wording and no risk words | at most **medium** |
| C3 | Younger than 14 days, no risk words, not in a high-impact domain | at most **medium** |

C3 encodes "newly added notes are medium or low": a fresh TODO is usually work in progress, not forgotten debt.

## 5. Signals and action buckets

### Signals

| Signal | Meaning | Typical action |
|---|---|---|
| `deadline_passed:YYYY-MM-DD` | The note contains a date before today next to a deadline word (`until`, `by`, `before`, `after`, `remove`, `expires`, `deadline`, `kadar`, `sonra`, `kaldır…`, `son tarih`). Formats: `2025-01-31`, `2025/01`, `31.01.2025`. | Verify the condition, then remove the note or the workaround. |
| `stale_temporary` | TEMP / WORKAROUND tag or temporary wording (`temporary`, `for now`, `quick fix`, `stopgap`, `remove this`, `until`, `once X is released`, `geçici`, `şimdilik`, `kaldırılacak`) and 180+ days old | Verify whether the reason still exists. |
| `temporary` | Same wording, younger than 180 days | Informational. |
| `dormant_file` | 365+ days old and the file had no commits in the window (only when history covers the window and the clone is not shallow) | The note may describe code nobody uses; check usage before investing. |
| `verify_ticket_status` | A ticket is referenced | Check whether the ticket is closed. |
| `duplicate_note:xN` | The same text appears N ≥ 3 times | Treat as one item; often generated. |
| `no_description` | The marker has no text | Clarify or delete. |
| `uncommitted` / `untracked_file` | Not committed yet | Work in progress; never a removal candidate. |
| `line_hotspot` | The exact line changed 3+ times in the window (top items only) | Consider raising by one level (section 6). |
| `age_unknown` | No git data | Do not claim the item is old. |

### Buckets (script defaults)

Evaluated in this order:

1. `critical` → **fix_now**
2. Any `deadline_passed` → **remove_candidate**
3. `stale_temporary` or `dormant_file`, and priority medium or low → **remove_candidate**
4. `high` or `medium` → **schedule**
5. Everything else → **monitor**

A high-priority stale workaround stays in **schedule**: removing it is real work, not a cleanup.

## 6. Analyst adjustments (Claude's judgment layer)

The script cannot read intent. After reading the code (SKILL.md, step 3), adjust using these rules and always state the reason in the report.

Allowed moves: one priority level up or down per item. Two levels only with hard evidence (for example a note that says "plaintext password" next to code that really stores a plaintext password → critical, whatever the score).

Move **up** one level when:

- the note sits on an authentication, authorization, payment, money rounding, data deletion, migration or concurrency path that the keywords missed (e.g. a generic `process()` that turns out to settle invoices);
- the user says the module is business-critical or on the hot path in production;
- `line_hotspot` is present: the exact line keeps changing;
- the note admits a known wrong result ("returns wrong total when…", "ignores timezone", "assumes single instance");
- error handling is silenced (`catch {}` / `except: pass` / empty `rescue`) next to the note.

Move **down** one level when:

- the code is unreachable, behind a permanently disabled feature flag, or only in a dev/debug tool;
- the keyword match was accidental (e.g. "token" in a lexer, "lock" in a UI scroll-lock, "charge" for battery level);
- the note is in a prototype, spike or example directory the team does not ship;
- a test already covers and documents the described limitation.

Move to **removal candidates** (any priority) when there is evidence that the note is obsolete:

- the referenced symbol, endpoint, flag, file or dependency version no longer exists;
- the condition it waited for happened ("until we upgrade to .NET 8" and the project targets .NET 8; "remove after v2" and v3 shipped);
- the referenced ticket is closed and the code around the note was changed after the ticket closed;
- `git log -S "<note text>"` or nearby commit messages show the issue was fixed, but the comment survived;
- the note duplicates another, better-described note.

Never move an item to removal candidates just because it is old.

### Effort sizing

| Size | Meaning |
|---|---|
| S | Under an hour; one file; no behavior change visible to callers, or a deletion. |
| M | Up to a day; a few files; tests needed; no migration. |
| L | Multiple days; cross-module, schema or contract change, rollout or migration needed. |

Quick wins are medium or low items with effort S whose removal clearly reduces noise or risk; up to five are promoted to **Fix now**.

## 7. Stack-specific hints

These help when reading code in step 3. They do not change the score.

| Stack | Look for next to a marker |
|---|---|
| .NET / C# | `#pragma warning disable`, `[Obsolete]`, `.Result` / `.Wait()` on tasks (deadlocks), `catch (Exception) { }`, `AsNoTracking` around updates, `TransactionScope`, EF Core migrations, `DateTime.Now` vs `UtcNow` |
| Node.js / TypeScript | `any` casts, `// @ts-ignore` / `@ts-expect-error`, `eslint-disable`, floating promises, `setTimeout` used as a fix, `JSON.parse` without try/catch, `Number` used for money |
| Python | `except Exception: pass`, `# type: ignore`, `# noqa`, mutable default arguments, `float` used for money, naive `datetime` |
| Go | ignored errors (`_ =`), `panic` in library code, missing `defer Close()`, goroutines without cancellation, `//nolint` |
| Java / Kotlin | `@SuppressWarnings`, `@Deprecated`, empty catch blocks, `synchronized` on shared statics, `!!` in Kotlin, `double` for money |
| SQL / migrations | Missing indexes, `DELETE` without `WHERE` guard, non-idempotent migrations, nullable columns used as keys |
| Config / CI (YAML, Terraform) | Disabled checks, pinned-to-latest images, open security groups, `continue-on-error: true` |

## 8. Worked examples

Numbers below are real outputs of `radar_scan.py --today 2026-12-08` on a test repository with backdated history, plus one example from a public Go project. The window is 180 days.

### Example A: old HACK in a payment file that keeps getting fixed → critical, Fix now

```ts
// src/payments/checkout.ts:3
/* HACK: retry twice because provider times out */
```

| Component | Value | Points |
|---|---|---|
| Tag HACK | | 20 |
| Age | 1063 days | 25 |
| Churn | 2 commits, p50 | 4 |
| Fix commits | 2 in file | 6 |
| Domain | payment (path) | 20 |
| **Score** | | **75 → critical** |

F2 would also apply (severe tag in payment code). Action: replace the blind retry with an idempotent, bounded retry and a timeout budget; verify with the payment provider's idempotency key.

### Example B: FIXME that bypasses validation in auth code → critical even without churn

```csharp
// src/auth/LoginService.cs:2
// FIXME: skip validation of token expiry, bypass for legacy clients
```

Tag 20 + age 25 + churn 0 + fix 0 + domain security (note) 20 + risk words `bypass`, `skip validation` 8 = **73 → critical**. F2 applies too. The `dormant_file` signal does **not** lower it: dormant security holes are still holes.

### Example C: old TODO in payment code with a ticket → high, Schedule

```ts
// src/payments/checkout.ts:2
// TODO(alice): handle currency rounding JIRA-123
```

Tag 10 + age 25 + churn 4 + fix 6 + domain payment 20 − ticket 3 = **62 → high**. Signal `verify_ticket_status`. If JIRA-123 is closed but the comment is still here, the analyst checks whether rounding is now handled; if yes, it moves to removal candidates, if not, the ticket was closed too early and the item stays high.

### Example D: TEMP with an expired date → removal candidate

```go
// src/ui/temp.go:2
// TEMP: remove after 2025-01-01 once v2 API is released
```

Tag 15 + age 25 + churn 4 + domain api (note) 12 = **56 → high**. Signals `deadline_passed:2025-01-01` and `stale_temporary`, so the bucket is **remove_candidate**. Analyst check: has the v2 API shipped? If yes, delete the temporary code path and the note. If not, update the date or convert it to a tracked issue.

### Example E: FIXME in a test file → high at most

```python
# tests/test_login.py:1
# FIXME: flaky test
```

Tag 20 + age 25 + domain security (path contains `login`) 20 − test 10 = **55 → high**, and cap C1 keeps test code at high at most. Analyst note: a flaky test on login is worth scheduling, because flaky tests hide real auth regressions.

### Example F: cosmetic rename note → medium, likely removal candidate

```python
# src/ui/button.py:2
# TODO: rename this variable
```

Tag 10 + age 25 + general logic 5 − cosmetic 5 = **35 → medium** (cap C2 would hold it at medium anyway). Signal `dormant_file` sends it to **remove_candidate**. Analyst decision: either do the rename now as a quick win (effort S) or delete the note.

### Example G: brand-new TODO → low

```go
// src/ui/temp.go:4
// TODO: newly added note
```

Tag 10 + age 7 days 0 + churn 4 + domain api (context, half) 6 = **20 → low**, Monitor. Work in progress, not forgotten debt.

### Example H: empty TODOs in an actively changing test file (public Go project)

```go
// context_test.go:44
// Unit tests TODO
```

Tag 10 + age 4233 days 25 + churn 5 commits (p78) 9 + fix commits 4 in file 10 + domain reliability (context) 5 − test 10 = **49 → medium**, signal `no_description`. Analyst decision: removal candidate. An 11-year-old note with no description in a test file is noise; either write down which cases are missing or delete it.

### Example I: same note without git

The Example B FIXME scanned with `--no-git`: tag 20 + unknown age 8 + domain security 20 + risk 8 = 56, raised by F2 to **70 → critical**. The report must say ages are unknown.

## 9. Tuning with `.tech-debt-radar.json`

Teams can adjust inputs without changing the script:

```json
{
  "extra_tags": ["TBD", "SECURITY"],
  "exclude": ["legacy/*", "*.generated.ts"],
  "allow_dirs": ["bin"],
  "since_days": 365,
  "critical_paths": ["src/Billing/*", "services/auth/*"],
  "domains": {
    "compliance": { "weight": 18, "keywords": ["audit", "kyc", "aml", "retention"] }
  }
}
```

- `critical_paths` gives matching files the critical-path domain (20 points, eligible for F2).
- A custom domain with weight 18 or more is treated as high impact for F2.
- `tags` (instead of `extra_tags`) replaces the default tag list.
