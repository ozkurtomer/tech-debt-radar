# Sample output

This page shows what a full tech-debt-radar session looks like on a small example repository (`shop-api`). The numbers come from a real scanner run with `--today 2026-12-08`; the "Why it matters" and "Evidence" cells are what Claude writes after reading the code.

- [1. Report](#1-report)
- [2. Issue draft for TDR-002](#2-issue-draft-for-tdr-002)
- [3. Refactor steps for TDR-001](#3-refactor-steps-for-tdr-001)

---

## 1. Report

> **Prompt:** Run the tech debt radar on this repo.

# Tech Debt Radar: shop-api

**9 markers in 6 files. 3 need action now, 2 should be scheduled, 2 can probably be removed.**
Most important: **TDR-002** `src/auth/LoginService.cs:2`: token expiry validation is skipped for "legacy clients", so expired tokens can still log in.

| Critical | High | Medium | Low |
|---|---|---|---|
| 2 | 3 | 2 | 2 |

Scope: whole repository · branch `main` @ `189d417cbb2e` · churn window 180 days · 2026-12-08

### 1. Fix now

| ID | Priority | Location | Tag | Age | Why it matters | Action | Effort |
|---|---|---|---|---|---|---|---|
| TDR-002 | critical | `src/auth/LoginService.cs:2` | FIXME | 2.9 yr | Token expiry is not checked for "legacy clients"; any client can claim to be legacy. | Re-enable the expiry check; move real legacy clients to a time-boxed allow-list. | M |
| TDR-001 | critical | `src/payments/checkout.ts:3` | HACK | 2.9 yr | Payment calls are retried blindly; the file had 2 bug-fix commits this quarter, so double charges are a real risk. | Bounded retry with an idempotency key and a timeout budget. | M |

#### Quick wins

| ID | Location | Note | Action | Effort |
|---|---|---|---|---|
| TDR-007 | `src/ui/button.py:2` | "rename this variable" | Rename `temp` to `click_count` and delete the note. | S |

### 2. Schedule for sprint / maintenance

| ID | Priority | Location | Tag | Age | Why it matters | Suggested action | Effort |
|---|---|---|---|---|---|---|---|
| TDR-003 | high | `src/payments/checkout.ts:2` | TODO | 2.9 yr | Amounts are plain numbers with no rounding; ticket JIRA-123 is closed but the code never changed. | Switch to integer minor units or a decimal type; add rounding tests per currency. | M |
| TDR-005 | high | `tests/test_login.py:1` | FIXME | 2.9 yr | A flaky login test is easy to ignore and can hide real auth regressions. | Freeze time and stub the network in the test. | S |

### 3. Obsolete / can be removed

| ID | Location | Note | Evidence it is obsolete | Action |
|---|---|---|---|---|
| TDR-004 | `src/ui/temp.go:2` | "remove after 2025-01-01 once v2 API is released" | The date passed 11 months ago and the v2 client is the only one still called. | Delete the temporary code path and the note. |
| TDR-006 | `docs/guide.md:1` | "document the API" | `docs/api.md` now documents every endpoint. | Delete the note. |

### 4. Debt hotspots

| File | Markers | Highest priority | Commits in window | Fix commits |
|---|---|---|---|---|
| `src/payments/checkout.ts` | 2 | critical | 2 | 2 |
| `src/ui/temp.go` | 2 | high | 1 | 0 |
| `src/ui/button.py` | 2 | medium | 0 | 0 |

### 5. Monitor

2 low-priority or recent notes, both added in the last 7 days (one not committed yet).

### 6. Method and limitations

- Tags: TODO, FIXME, HACK, XXX, TEMP, WORKAROUND, BUG, KLUDGE, OPTIMIZE, REFACTOR, DEPRECATED. Excluded: build output, dependencies, generated and minified files.
- Score = tag + age + churn + recent fix commits + impact domain + risk words − penalties; floors and caps from the scoring rubric.
- 7 items were checked by reading the code; 1 priority was adjusted (TDR-007 promoted as a quick win).
- Full history available (1063 days, not shallow).

### 7. Next steps

I can write issue drafts or step-by-step refactor plans for any of these. Tell me the IDs, for example "TDR-002 and TDR-001".

---

## 2. Issue draft for TDR-002

> **Prompt:** Write an issue draft for TDR-002.

**Title:** [Critical] Enforce token expiry for all clients in LoginService (auth)

**Labels:** tech-debt, fixme, security, priority:critical
**Estimate:** M · **Source:** tech-debt-radar TDR-002

### Problem
`LoginService.Login()` skips token-expiry validation for clients that identify as "legacy". The client type comes from a request header, so any caller can set it and log in with an expired token. The note says this was a temporary bypass.

### Where
- `src/auth/LoginService.cs:2` (FIXME, added 2024-01-10 in `a1b2c3d4e5`, 2.9 years ago)
- Original note: "skip validation of token expiry, bypass for legacy clients"
- Related code: `LoginService.Login()`

### Why now
- Security-sensitive code with an explicit bypass (risk words: "bypass", "skip validation").
- The note has been in place for almost three years; no commit since then mentions legacy clients.

### Impact if left alone
Stolen or leaked tokens never really expire for anyone who sends the legacy header, which defeats token rotation and session revocation.

### Proposed solution
1. Measure how many requests still use the legacy header (log it for one week).
2. Enforce expiry for everyone; allow named legacy client IDs only through a configuration allow-list with an end date.
3. Remove the allow-list after the end date.

### Acceptance criteria
- [ ] An expired token is rejected for any client that is not on the allow-list
- [ ] Tests cover expired, valid and allow-listed tokens
- [ ] The `FIXME` comment at `src/auth/LoginService.cs:2` is removed
- [ ] Allow-list usage is logged so its end date can be enforced

### Open questions
- Which client IDs really need the legacy path? (to confirm with the API consumers list)

---

## 3. Refactor steps for TDR-001

> **Prompt:** Give me refactor steps for TDR-001.

## Refactor steps: TDR-001, make checkout retries idempotent and bounded

**Location:** `src/payments/checkout.ts:3` · **Tag:** HACK · **Priority:** critical · **Effort:** M
**Goal:** a payment request is sent at most once per order attempt, with retries that cannot double-charge.

### Current state
`charge()` calls the payment provider and, on timeout, retries twice with no idempotency key. If the first call actually succeeded, the retry charges the customer again.

### Risks
- Callers may rely on `charge()` never throwing on timeouts.
- The provider's idempotency window may be shorter than the retry window.

### Safety net (before changing code)
1. Add tests: timeout then success, timeout then timeout, provider error, duplicate idempotency key.
2. Add a log line with order ID and attempt number around each provider call.

### Steps
1. Generate an idempotency key per order attempt and pass it on every provider call.
2. Replace the fixed double retry with an exponential backoff limited by a total timeout budget.
3. Surface a typed `PaymentTimeoutError` when the budget is exhausted; update callers to show a "payment pending" state.
4. Remove the `HACK` comment at `src/payments/checkout.ts:3`.
5. Run `npm test` and `npm run lint`.

### Rollout and rollback
- Rollout: behind a `payments.idempotentRetry` feature flag, enabled for 10% of traffic first.
- Rollback: turn the flag off; the old code path stays until the flag is removed.

### Definition of done
- [ ] No duplicate charges in the new tests or in a week of production logs
- [ ] Tests pass, including the new ones
- [ ] Marker comment removed and no new TODO added in its place
- [ ] Feature flag removed after a full rollout
