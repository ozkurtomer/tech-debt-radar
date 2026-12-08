# tech-debt-radar output templates

Fill these templates with evidence from the scan and from reading the code. Values in `{{double braces}}` are fields to fill; remove any optional block (marked "optional") that has no content. Write the report in the user's language and use the matching section titles from section 1.

## 1. Section titles (English / Turkish)

| Key | English | Türkçe |
|---|---|---|
| title | Tech Debt Radar | Teknik Borç Radarı |
| summary | Summary | Özet |
| top_risk | Most important item | En kritik madde |
| fix_now | Fix now | Şimdi temizlenecekler |
| quick_wins | Quick wins | Hızlı kazanımlar |
| schedule | Schedule for sprint / maintenance | Sprint/bakım planına alınacaklar |
| remove | Obsolete / can be removed | Artık geçerliliğini yitirmiş / kaldırılabilecekler |
| monitor | Monitor | İzlemede kalanlar |
| hotspots | Debt hotspots | Borç yoğunluğu olan dosyalar |
| method | Method and limitations | Yöntem ve sınırlamalar |
| next | Next steps | Sonraki adımlar |
| issue | Issue draft | Issue taslağı |
| refactor | Refactor steps | Refactor adımları |

Priority labels: critical / high / medium / low = Kritik / Yüksek / Orta / Düşük.
Effort labels: S / M / L = Küçük / Orta / Büyük (keep the letters S, M, L in tables).
Age format: under 60 days as `N days` / `N gün`; otherwise months (`7 mo` / `7 ay`) or years with one decimal (`2.9 yr` / `2,9 yıl`). Prefix lower-bound ages with `≥`.

## 2. Full report

Use when the scan found 8 or more markers. Keep the whole report readable in one screen per section: respect the list limits in SKILL.md (Fix now 10, Schedule 15, Removal 10).

```markdown
# {{title}}: {{repo_name}}

**{{total}} markers in {{files_with_markers}} files. {{fix_now_count}} need action now, {{schedule_count}} should be scheduled, {{remove_count}} can probably be removed.**
Most important: **{{top_id}}** `{{top_file}}:{{top_line}}`: {{one_sentence_why}}.

| Critical | High | Medium | Low |
|---|---|---|---|
| {{n_critical}} | {{n_high}} | {{n_medium}} | {{n_low}} |

Scope: `{{scope}}` · branch `{{branch}}` @ `{{head}}` · churn window {{window}} days · {{date}}
{{limitations_line}}  <!-- optional, e.g. "Shallow clone: ages are lower bounds." -->

## 1. {{fix_now}}

| ID | Priority | Location | Tag | Age | Why it matters | Action | Effort |
|---|---|---|---|---|---|---|---|
| {{id}} | {{priority}} | `{{file}}:{{line}}` | {{tag}} | {{age}} | {{reason}} | {{action}} | {{effort}} |

### {{quick_wins}}  <!-- optional -->

| ID | Location | Note | Action | Effort |
|---|---|---|---|---|
| {{id}} | `{{file}}:{{line}}` | {{note}} | {{action}} | S |

## 2. {{schedule}}

| ID | Priority | Location | Tag | Age | Why it matters | Suggested action | Effort |
|---|---|---|---|---|---|---|---|
| {{id}} | {{priority}} | `{{file}}:{{line}}` | {{tag}} | {{age}} | {{reason}} | {{action}} | {{effort}} |

{{overflow_line}}  <!-- optional, e.g. "Plus 23 more medium items, mostly in src/legacy/." -->

## 3. {{remove}}

| ID | Location | Note | Evidence it is obsolete | Action |
|---|---|---|---|---|
| {{id}} | `{{file}}:{{line}}` | {{note}} | {{evidence}} | {{remove_or_update}} |

## 4. {{hotspots}}

| File | Markers | Highest priority | Commits in window | Fix commits |
|---|---|---|---|---|
| `{{file}}` | {{count}} | {{priority}} | {{commits}} | {{fix_commits}} |

## 5. {{monitor}}

{{n_monitor}} low-priority or recent notes. Oldest: {{oldest_list}}.

## 6. {{method}}

- Tags: {{tags}}. Excluded: build output, dependencies, generated and minified files.
- Score = tag + age + churn + recent fix commits + impact domain + risk words − penalties; floors and caps from the scoring rubric.
- {{verified_count}} items were checked by reading the code; {{adjusted_count}} priorities were adjusted (see notes in the tables).
- {{limitations}}

## 7. {{next}}

I can write issue drafts or step-by-step refactor plans for any of these. Tell me the IDs, for example `{{example_ids}}`.
```

### Writing the cells

- **Why it matters:** one plain sentence, built from the strongest 1 or 2 reasons. Good: "2.9-year-old HACK in checkout; the file had 2 bug fixes this quarter." Bad: "HACK tag (+20), age 1063d (+25)…".
- **Action:** a verb and an object. Good: "Replace blind retry with idempotent retry + timeout." Bad: "Look into it."
- **Evidence it is obsolete:** a fact the user can check. Good: "Deadline 2025-01-01 passed; v2 API shipped in commit `a1b2c3d`." Bad: "Very old."
- If you adjusted a priority, append `(adjusted: {{reason}})` to the Why cell.

## 3. Compact report

Use when there are fewer than 8 markers or the user asked for a quick look.

```markdown
## {{title}}: {{repo_name}}

**{{total}} markers, {{n_critical}} critical, {{n_high}} high.** {{limitations_line}}

**{{fix_now}}**
1. **{{id}}** `{{file}}:{{line}}` ({{tag}}, {{age}}): {{reason}} → {{action}} [{{effort}}]

**{{schedule}}**
1. **{{id}}** `{{file}}:{{line}}` ({{tag}}, {{age}}): {{reason}} → {{action}} [{{effort}}]

**{{remove}}**
1. **{{id}}** `{{file}}:{{line}}`: {{evidence}} → {{remove_or_update}}

{{next_steps_sentence}}
```

Omit any group with no items and write "None" only when the user would otherwise wonder (for example "Fix now: none, nothing critical found").

## 4. Zero-result report

```markdown
## {{title}}: {{repo_name}}

No TODO, FIXME, HACK, XXX, TEMP or WORKAROUND markers found in `{{scope}}` ({{files_scanned}} files scanned, build output and dependencies excluded).

{{optional_hint}}  <!-- e.g. "The team may use lower-case 'todo' or 'TBD'. Want me to re-run with those?" -->
```

## 5. Issue draft

Tracker-neutral Markdown that pastes into GitHub, GitLab, Jira, Azure DevOps or Linear. One draft per item unless the user asks to merge related items; merged drafts list every ID and location in the Context section.

```markdown
**Title:** [{{priority_label}}] {{imperative_summary}} ({{short_location}})

**Labels:** tech-debt, {{tag_lowercase}}, {{domain}}, priority:{{priority}}
**Estimate:** {{effort}} · **Source:** tech-debt-radar {{id}}

### Problem
{{what_is_wrong_or_unfinished_in_2_to_4_sentences}}

### Where
- `{{file}}:{{line}}` ({{tag}}, added {{date}} in `{{commit}}`, {{age}} ago)
- Original note: "{{note_text}}"
- Related code: `{{symbol_or_function}}`{{, more locations}}

### Why now
- {{evidence_1}}  <!-- e.g. "File changed 14 times in 180 days (top 5% of the repo)." -->
- {{evidence_2}}  <!-- e.g. "3 bug-fix commits in this module since June." -->
- {{evidence_3}}  <!-- optional -->

### Impact if left alone
{{user_or_business_impact}}

### Proposed solution
1. {{step_1}}
2. {{step_2}}
3. {{step_3}}

### Acceptance criteria
- [ ] {{behavioral_criterion}}
- [ ] Tests cover {{case}}
- [ ] The `{{tag}}` comment at `{{file}}:{{line}}` is removed
- [ ] {{rollout_or_monitoring_criterion}}  <!-- optional -->

### Open questions
- {{question_or_"None"}}
```

Rules:

- The title starts with an imperative verb ("Make checkout retry idempotent"), not with the tag.
- Every claim in "Why now" comes from the scan or from code you read. Unknowns go to Open questions as "to confirm".
- Never include secrets, personal data or customer data from the code or commit messages.
- Do not mention authors by name unless the user asks; refer to commits by hash.

## 6. Refactor steps

Use when the user asks how to fix an item. Read the code, its callers and its tests first.

```markdown
## {{refactor}}: {{id}}, {{imperative_summary}}

**Location:** `{{file}}:{{line}}` · **Tag:** {{tag}} · **Priority:** {{priority}} · **Effort:** {{effort}}
**Goal:** {{one_sentence_end_state}}

### Current state
{{how_the_code_works_today_and_why_the_note_exists}}

### Risks
- {{risk_1}}  <!-- e.g. "Callers rely on the retry swallowing timeouts." -->
- {{risk_2}}

### Safety net (before changing code)
1. Add or confirm tests: {{tests_to_add}}
2. {{characterization_test_or_logging}}  <!-- optional -->

### Steps
1. {{small_reversible_step_1}}
2. {{small_reversible_step_2}}
3. {{small_reversible_step_3}}
4. Remove the `{{tag}}` comment at `{{file}}:{{line}}`.
5. Run {{test_command}} and {{lint_or_build_command}}.

### Rollout and rollback
- Rollout: {{feature_flag_or_direct}}
- Rollback: {{how_to_revert_safely}}

### Definition of done
- [ ] {{behavioral_check}}
- [ ] Tests pass, including the new ones
- [ ] Marker comment removed and no new TODO added in its place
- [ ] {{docs_or_changelog_update}}  <!-- optional -->
```

Rules:

- Each step leaves the code compiling and tests passing.
- Prefer the project's existing patterns (find a similar, already-correct implementation in the repo and point to it).
- If effort is L, split the plan into milestones that can ship separately, and say which milestone removes the marker.

## 7. Filled example (Turkish report, compact)

```markdown
## Teknik Borç Radarı: shop-api

**9 not, 2 kritik, 3 yüksek.** Kapsam: tüm repo, son 180 gün.

**Şimdi temizlenecekler**
1. **TDR-001** `src/payments/checkout.ts:3` (HACK, 2,9 yıl): Ödeme sağlayıcısına körlemesine iki kez yeniden deneme yapılıyor; dosyada bu çeyrekte 2 bug fix commit'i var. → Idempotency key ile sınırlı yeniden deneme ve zaman aşımı bütçesi ekle. [M]
2. **TDR-002** `src/auth/LoginService.cs:2` (FIXME, 2,9 yıl): Eski istemciler için token süresi doğrulaması atlanıyor; süresi dolmuş token ile giriş mümkün. → Doğrulamayı geri aç, eski istemcileri ayrı ve süreli bir izin listesine al. [M]
3. **TDR-007** `src/ui/button.py:2` (TODO, hızlı kazanım): Değişken adı düzeltmesi. → Yeniden adlandır ve notu sil. [S]

**Sprint/bakım planına alınacaklar**
1. **TDR-003** `src/payments/checkout.ts:2` (TODO, 2,9 yıl): Para birimi yuvarlaması yapılmıyor; JIRA-123 kapalı görünüyor ama kod değişmemiş. → Kuruş hassasiyetinde decimal tipe geç, yuvarlama testleri ekle. [M]
2. **TDR-005** `tests/test_login.py:1` (FIXME, 2,9 yıl): Login testi kararsız; gerçek auth regresyonlarını gizleyebilir. → Zaman ve ağ bağımlılığını sabitle. [S]

**Artık geçerliliğini yitirmiş / kaldırılabilecekler**
1. **TDR-004** `src/ui/temp.go:2`: "2025-01-01'den sonra kaldır" tarihi geçti ve v2 API yayında. → Geçici kod yolunu ve notu kaldır.
2. **TDR-006** `docs/guide.md:1`: API dokümantasyonu `docs/api.md` içinde artık mevcut. → Notu sil.

Seçtiğin maddeler için issue taslağı veya refactor adımları hazırlayabilirim, örneğin "TDR-001 ve TDR-003".
```
