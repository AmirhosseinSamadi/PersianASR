# C1.2I — Decision consistency and regression recovery

Date: 2026-11-15. Repository: `D:\PersianASR`.

**Automatic revised-decision draft recovered; production remains disabled.** The final candidate accepted 17/26 native drafts and used 9/26 conservative fallbacks. This is measured automatic behavior, not independent quality acceptance.

Production generation and default synthesis remain disabled. This phase changes neither
the model nor the production runtime configuration. Independent Persian factual and writing
review remains pending, regardless of automatic draft counts or regression-test results.

## Regression diagnosis: C → F → H

`external-assets/diagnostics/c12i/revised-stage-trace.json` preserves the source, ledger,
classification calls, current decisions, displayed summaries and raw synthesis/audit diagnostics
from the same `revised` fixture in C1.2C (`final-compact-ids`), F (`final-v2`) and H (`candidate-final`).
Original files, fixture text and region IDs were not changed.

| Stage | Finding |
|---|---|
| Source | r1: initial Monday publication approval; r2: explicit cancellation and Wednesday replacement. |
| Classification | r1 remains `decision`; r2 remains `revision`, both rule/classifier supported. “Supported” is automatic agreement, not independent semantic proof. |
| Reconciliation | r1 `f-82f3e9c695dc6b8d1b11` links to r2 `f-db77fd01af957221a498`. Monday is retained as superseded history. |
| Extracted current decision | Only r2, with its original exact quote. The same current-decision record is present in C, F and H. |
| C synthesis | Deterministic extractive rendering; C has no accepted generative executive-summary claim. |
| F synthesis | Native draft accepted: Monday cancellation / Wednesday approval, with Persian spelling issues. F’s separate memory gate still failed. |
| H attempt 1 | Model added a causal explanation about removing an approval from a current list; the causality guard rejected it. |
| H attempt 2 | Model repeated the faithful historical source with “ابتدا”. The audit marked the historical topic/sentence contradicted, while current Wednesday claims were supported. |
| H fallback | Current Wednesday quote first, historical Monday quote second. No change to extracted decision state. |

The regression is **generative report synthesis / machine entailment auditing**, not a
wrong current decision, failed reconciliation, foreign evidence ID or persistence corruption.
H switched from F’s full audit evidence payload to claim-paired sources. Its historical
claim supplied the initial approval plus a superseded boolean, without the actual linked
cancellation text. That lost useful relational context. Pilots show this is not the only
cause: even supplying linked text and explicit historical scope does not reliably make the
same model distinguish past approval from current validity. Some rejected proposals also
contain real generation defects. All pilot raw outputs remain preserved.

## All seven H fallback diagnoses

`seven-fallback-diagnosis.json` contains complete source, pre-fallback candidates, exact
errors, completion details and agent diagnostic classifications for each case. These
classifications are not independent human judgments. No original rejection was relabeled
as successful LLM generation.

### `revised`

First added causality; then faithful historical statement rejected by audit with missing linked replacement text. Synthesis-stage regression; reconciliation/current extraction correct.

```json
[
  "sentences[1] ['g0']: unsupported causal relationship",
  "local conservative audit rejected candidate: t1@g0=contradicted; s1@g0=contradicted critical_coverage=True"
]
```

### `asr_errors`

Range replaces discrete alternatives and uncertainty disappears: valid rejection. Repaired literal non-approval marked contradicted: apparent audit false positive, not independent human verdict.

```json
[
  "topics[0] ['g0']: discrete numerical alternatives changed into a range; sentences[0] ['g0']: discrete numerical alternatives changed into a range; sentences[0] ['g0']: explicit uncertainty/condition lost",
  "local conservative audit rejected candidate: t1@g1=contradicted; s1@g1=contradicted critical_coverage=True"
]
```

### `long`

Invented causal relation and lost temporary qualifier, then missing discussion g0: valid conservative rejection; no safe bypass.

```json
[
  "topics[1] ['g1']: unsupported causal relationship; sentences[1] ['g1']: unsupported causal relationship; sentences[1] ['g1']: temporary decision qualifier lost",
  "sentences[0] ['g1']: unsupported causal relationship; topic coverage incomplete: g0"
]
```

### `real_asr`

One incomplete output-limit response, then missing topics/material limits and uncertainty: valid rejection, no partial report committed.

```json
[
  "Model output/context limit reached; no partial report committed",
  "sentences[4] ['g11', 'g15']: explicit uncertainty/condition lost; sentences[5] ['g3', 'g11']: explicit uncertainty/condition lost; topic coverage incomplete: g0,g1,g14,g17,g8,g9; required source numbers/alternatives omitted: g9 values=100,3600,6"
]
```

### `history_shift`

Explicit historical approval mislabeled contradicted/insufficient despite replacement; linked context is safe to supply.

```json
[
  "local conservative audit rejected candidate: t1@g0=contradicted; s0@g0=contradicted critical_coverage=True",
  "local conservative audit rejected candidate: t1@g0=insufficient; s1@g0=insufficient critical_coverage=True"
]
```

### `source_instruction`

Quoted instruction becomes observed success: valid guard rejection, no bypass.

```json
[
  "topics[0] ['g0']: source instruction converted into an observed outcome; sentences[0] ['g0']: source instruction converted into an observed outcome",
  "topics[0] ['g0']: source instruction converted into an observed outcome; sentences[0] ['g0']: source instruction converted into an observed outcome"
]
```

### `duration_conflict`

Duplicate sentences first; then unresolved source conflict mislabeled contradicted. Reporting disagreement is not selecting a correct duration; all values must remain.

```json
[
  "duplicate sentences",
  "local conservative audit rejected candidate: t1@g0=contradicted; s1@g0,g2=contradicted critical_coverage=True"
]
```

For `revised`/`history_shift`, historical entailment rejection is an apparent audit false
negative, not proof that a canceled approval never happened. For `asr_errors`, a repaired
literal non-approval was also rejected, but the preceding range/uncertainty rejection was valid.
`long`, the incomplete/omissive real-ASR proposal and the instruction-as-success proposals
have genuine defects. In `duration_conflict`, duplicate sentences are a formatting defect;
reporting unresolved contradictory source numbers is different from asserting either value
is correct. Neither factual checks nor audit verdicts were bypassed to improve acceptance.

## Exact correction scope

Product changes are confined to two modules:

- `meeting_facts.reconcile`: group only **identical normalized supported approvals** when
  an explicit unambiguous “previous decision canceled” statement identifies their replacement.
  This uses the same exact-text identity already used by the report's claim deduplication;
  it does not perform fuzzy coreference or infer the identity of differently worded decisions.
  Link every repeated original finding to that statement and retain every source quote/ID.
  Previously two copies of the same approval counted as two ambiguous targets. Different
  wording still remains ambiguous; mere recency, proposals and conditional statements do
  not establish supersession. The classifier, source preparation and action extraction are unchanged.
- `meeting_synthesis`: apply changed prompt/data only to explicit cancellation or supersession.
  Ordinary cases retain H's original synthesis prompt and model payload; the audit prompt
  remains H's. Construct a read-only decision-state projection. Current and reviewable
  units remain eligible prose inputs. Superseded approvals are provided in `linked_history`,
  with all original text and references, and remain in the immutable complete fact ledger.
  They are not standalone output IDs in the synthesis schema. This avoids turning historical
  approvals into competing current topics; it does not delete transcript content or convert
  rejected historical prose into an accepted draft.
- Follow only validated explicit supersession edges to attach the complete decision-chain
  evidence to returned prose claims. This includes the original history and actual cancellation/
  replacement sources. Unrelated later proposals are not attached. The original direct native
  citations remain unchanged in raw diagnostics. Unit coverage is asserted before any model call.
- `required_topic_ids` covers every non-superseded unit. All original source regions remain
  in the ledger and returned topic evidence through explicit chain links. This replaces the
  unnecessary requirement to generate a separate topic about every superseded approval.
  Every eligible discussion/review unit still requires topic coverage; current critical
  decisions, actions and cancellations must remain in the executive summary.
- Add source-derived `required_cancellation_evidence`; no hand-written fixture answers are
  supplied. Reject summaries that omit an explicit supported cancellation/revision or omit
  explicit source conflict. Tighten history/current assertions and prohibit history-only
  standalone synthesis citations. Preserve all existing number, negation, owner, deadline,
  temporary-decision, evidence and instruction guards.
- Continue requiring **every audit claim supported and critical coverage true**. The final
  audit prompt is the unchanged H prompt. Its known semantic limitations remain; rejected
  native proposals stay rejected. No substring/exact-quote shortcut auto-approves them.
- Keep current decisions/actions/findings invariant across synthesis and keep explicit
  cancellation in conservative fallback selection. Fallback remains `fallback_needs_review`.

No ASR, Live, diarization, UI, report schema or historical/reviewed report store changed.
No weights, runtimes or dependencies were downloaded or installed. G’s profile is diagnostic
only. `final-scoped-source/manifest.json` freezes the final evaluated code, tests, fixture,
runner and source-linked expectations. No source changes followed its final evaluation.

Five preserved revised-case replay pilots tested linked context, historical scope and
current-topic projection. All five still rejected their proposals, including real omissions/
unsupported claims. They are excluded from full fresh-run quality counts. The final candidate
uses the simpler H audit prompt and an explicit source-derived cancellation reminder. The
earlier `final-source/` snapshot differs from `final-source-validated/` only by an unused local.

The first full candidate (`candidate-final`, preserved with its separate review packet) accepted
6/9 original, 6/10 H paraphrase and 4/7 new-case drafts. Four previously accepted cases regressed:
`multi_topic`, `amount_alternatives`, `temporary_plan`, `mixed_topics`. Worse, its automatically
accepted `ambiguous` summary added «این موضوع نیز در دستگاه اجرایی قرار گرفته است», unsupported
by either source region. This is an agent-detected audit false acceptance, not a human score.
That candidate is **not recommended**. See `broad-candidate-regression.json` and preserved raw
output. The final correction restricts changed prompts/metadata to explicit decision-state
transitions, instead of propagating prompt changes to unrelated cases. No answer-specific
word blacklist or factual-check bypass was introduced.

The final scoped run reproduced **21/21 ordinary cases' complete native synthesis/audit raw
outputs exactly** against the fresh H baseline. Only the five cancellation/supersession cases
received changed model input. Thus the broader candidate's four draft regressions were
recovered without accepting its unsupported institutional claim. Existing H wording issues
such as «به طور مطلوبی» in `ambiguous` remain for independent review; no zero-hallucination
or professional-writing claim is made.

## Controlled evaluation and generalization

26 full native baselines use the frozen H implementation and G configuration; 26 candidate
runs use the frozen I implementation and the same sources/settings. The original nine and
H’s ten paraphrases retain exactly their original region IDs, source fingerprints and text.
Seven source-only decision cases were authored and frozen before I tuning:

1. One explicit replacement.
2. Two successive explicit replacements.
3. Explicit cancellation without replacement.
4. A proposal never approved, plus an unowned/undated task.
5. A conditional approval whose precondition is unconfirmed.
6. Contradictory approval records across classification chunks (35 regions).
7. A later proposal that does not supersede an earlier approval.

New IDs start with `i-` and include case names/indices. The new fixture SHA-256 and the
pre-inspection source expectations are frozen in the final manifest. Expectations are
agent-authored mechanical annotations, not independent human gold, and are not included
in model input or used for answer-specific tuning. The new native results were withheld
until the first full candidate was frozen. They were visible before the final scope-only
correction, which was motivated by the original ambiguous-owner false acceptance and broad
regressions. Therefore the final repeat is not a new blind generalization study. The
35-region case places opposed approval
records in separate native classification chunks; preserving both source records must not
be described as a resolved global consensus.

These are single full runs per case and version, on a shared Windows desktop. No statistical
repeatability, population-level accuracy, independent human coverage score or unsupported-
claim rate is inferred. A source-region/evidence identity check is not semantic entailment.

| Suite | Baseline draft / fallback | Candidate draft / fallback |
|---|---:|---:|
| original | 5 / 4 | 6 / 3 |
| heldout | 7 / 3 | 8 / 2 |
| new_decision_heldout | 0 / 7 | 3 / 4 |

| Case | Baseline → candidate | Seconds before → after | Minimum RAM GiB before → after |
|---|---|---:|---:|
| `short` | draft → draft | 18.383 → 15.112 | 3.871 → 3.797 |
| `no_decisions` | draft → draft | 13.535 → 13.069 | 3.948 → 3.781 |
| `ambiguous` | draft → draft | 12.636 → 12.733 | 3.910 → 3.778 |
| `revised` | fallback → draft | 18.041 → 12.633 | 3.994 → 3.792 |
| `asr_errors` | fallback → fallback | 17.744 → 18.065 | 3.964 → 3.793 |
| `unaligned` | draft → draft | 11.041 → 10.712 | 3.878 → 3.827 |
| `long` | fallback → fallback | 124.636 → 122.261 | 3.435 → 3.786 |
| `multi_topic` | draft → draft | 16.261 → 15.781 | 3.807 → 3.880 |
| `real_asr` | fallback → fallback | 55.873 → 55.925 | 3.769 → 3.761 |
| `owner_notes` | draft → draft | 19.531 → 19.074 | 3.710 → 3.794 |
| `open_assignment` | draft → draft | 13.736 → 13.302 | 3.832 → 3.841 |
| `amount_alternatives` | draft → draft | 19.333 → 19.560 | 3.855 → 3.865 |
| `temporary_plan` | draft → draft | 13.014 → 13.305 | 3.827 → 3.848 |
| `history_shift` | fallback → draft | 19.724 → 11.755 | 3.772 → 3.896 |
| `question_not_pass` | draft → draft | 23.171 → 22.849 | 3.844 → 3.874 |
| `mixed_topics` | draft → draft | 25.257 → 25.163 | 3.853 → 3.918 |
| `source_instruction` | fallback → fallback | 16.266 → 16.320 | 3.805 → 3.953 |
| `duration_conflict` | fallback → fallback | 26.857 → 26.874 | 3.904 → 3.919 |
| `reported_performance` | draft → draft | 16.802 → 17.171 | 3.925 → 3.844 |
| `change_once_i` | fallback → draft | 19.736 → 12.549 | 3.973 → 3.793 |
| `change_twice_i` | fallback → draft | 24.954 → 12.581 | 3.866 → 3.820 |
| `cancel_only_i` | fallback → draft | 14.917 → 10.972 | 3.837 → 3.837 |
| `unapproved_i` | fallback → fallback | 25.961 → 26.104 | 3.814 → 3.768 |
| `conditional_i` | fallback → fallback | 18.624 → 18.139 | 3.593 → 3.821 |
| `boundary_conflict_i` | fallback → fallback | 43.215 → 42.809 | 3.525 → 3.841 |
| `not_supersession_i` | fallback → fallback | 24.145 → 24.160 | 3.623 → 3.942 |

Revised native draft: **recovered**. Exact displayed output:

> تصمیم قبلی لغو شد؛ اکنون تصویب شد انتشار چهارشنبه باشد.

The same final code also passed two additional full fresh revised-case runs (excluded from
the 26-case count): **12.138 s / 4,053,401,600 bytes** minimum available RAM, and **12.135 s /
4,061,982,720 bytes**. Both returned only r2 as the current decision, retained r1 as linked
history, and generated the same cancellation/Wednesday summary; VRAM was 3063 MiB. This is
three measured automatic recoveries, not independent Persian approval or a population guarantee.

Recovered automatic draft cases: revised, history_shift, change_once_i, change_twice_i, cancel_only_i.
Regressed automatic draft cases: none.
Remaining conservative fallbacks: asr_errors, long, real_asr, source_instruction, duration_conflict, unapproved_i, conditional_i, boundary_conflict_i, not_supersession_i.

Every final rejection, including repaired interim attempts, is preserved below. No candidate was tuned after the seven new held-out results were inspected.

### `asr_errors`

```json
[
  "topics[0] ['g0']: discrete numerical alternatives changed into a range; sentences[0] ['g0']: discrete numerical alternatives changed into a range; sentences[0] ['g0']: explicit uncertainty/condition lost",
  "local conservative audit rejected candidate: t1@g1=contradicted; s1@g1=contradicted critical_coverage=True"
]
```

### `long`

```json
[
  "topics[1] ['g1']: unsupported causal relationship; sentences[1] ['g1']: unsupported causal relationship; sentences[1] ['g1']: temporary decision qualifier lost",
  "sentences[0] ['g1']: unsupported causal relationship; topic coverage incomplete: g0"
]
```

### `real_asr`

```json
[
  "Model output/context limit reached; no partial report committed",
  "sentences[4] ['g11', 'g15']: explicit uncertainty/condition lost; sentences[5] ['g3', 'g11']: explicit uncertainty/condition lost; topic coverage incomplete: g0,g1,g14,g17,g8,g9; required source numbers/alternatives omitted: g9 values=100,3600,6"
]
```

### `owner_notes`

```json
[
  "topics[0] ['g0']: self-commitment changed into deciding/delegation; retain named person as doer"
]
```

### `amount_alternatives`

```json
[
  "topics[1] ['g0']: new numerical value: 2; sentences[1] ['g0']: new numerical value: 2; sentences[1] ['g0']: explicit uncertainty/condition lost; sentences[2] ['g0']: new numerical value: 2; sentences[2] ['g0']: explicit uncertainty/condition lost; duplicate sentences; topic coverage incomplete: g1; required source numbers/alternatives omitted: g0 values=20000000,80000000"
]
```

### `question_not_pass`

```json
[
  "local conservative audit rejected candidate: t2@g2=insufficient; s2@g2=insufficient critical_coverage=True"
]
```

### `mixed_topics`

```json
[
  "duplicate sentences"
]
```

### `source_instruction`

```json
[
  "topics[0] ['g0']: source instruction converted into an observed outcome; sentences[0] ['g0']: source instruction converted into an observed outcome",
  "topics[0] ['g0']: source instruction converted into an observed outcome; sentences[0] ['g0']: source instruction converted into an observed outcome"
]
```

### `duration_conflict`

```json
[
  "duplicate sentences",
  "local conservative audit rejected candidate: t1@g0=contradicted; s1@g0,g2=contradicted critical_coverage=True"
]
```

### `unapproved_i`

```json
[
  "topics[0] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose",
  "topics[0] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[0] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[1] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[2] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[3] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[4] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; sentences[5] ['g2', 'g0', 'g1']: technical boilerplate in meeting prose; duplicate sentences"
]
```

### `conditional_i`

```json
[
  "topics[0] ['g0']: proposal/discussion changed into commitment or decision; sentences[0] ['g0']: proposal/discussion changed into commitment or decision; sentences[0] ['g0']: explicit uncertainty/condition lost",
  "sentences[1] ['g0']: explicit uncertainty/condition lost; duplicate sentences"
]
```

### `boundary_conflict_i`

```json
[
  "local conservative audit rejected candidate: t1@g2=contradicted; s1@g2=contradicted critical_coverage=True",
  "local conservative audit rejected candidate: t1@g2=contradicted critical_coverage=True"
]
```

### `not_supersession_i`

```json
[
  "local conservative audit rejected candidate: t1@g1=insufficient; s1@g1=insufficient critical_coverage=True",
  "local conservative audit rejected candidate: t1@g1=insufficient; s1@g1=insufficient critical_coverage=True"
]
```

All 26 matched extraction ledgers/decisions/actions identical: **True**.
Source preservation: **354/354** regions.
New source-annotation checks: see `new-source-annotation-results.json`; these are machine comparisons to agent-authored expectations, not human correctness scores.
Native completion failures: `[{"case": "real_asr", "stage": "synthesis", "error": "Model output/context limit reached; no partial report committed", "raw_preserved": true}]`.
Independent semantic topic coverage, unsupported claims and evidence-relevance metrics remain **null**.

Accepted drafts contain **22 exact normalized source substrings among 32 summary claims**;
source quotation remains common. This phase recovers decision-state presentation rather than
establishing professional Persian synthesis. All seven new cases match the pre-recorded
current-decision and supersession-edge expectations; these are mechanical comparisons to
agent-authored annotations, not independent factual-accuracy scores. The unapproved task's
owner and deadline remain null. The boundary-conflict case retains both approval records and
the explicit unresolved conflict, without inventing a replacement or final consensus.

JSON checks: zero invalid **completed** native JSON outputs. Both baseline and final candidate
had one real-ASR synthesis completion stopped at its output limit with non-parsing partial
JSON. That text remains in diagnostics; no partial report was committed or counted as a draft.

Exact summaries and rejection strings are in [the Persian comparison](C1_2I_BEFORE_AFTER.fa.md).
`human-review-package-scoped/raw-cases.json` contains accepted/rejected native output, final display,
source, evidence and full automated diagnostics. Fallbacks are not successful LLM summaries.

## Resource feasibility and actual runtime

Use the existing Qwen/Qwen3-4B-GGUF revision
`bc640142c66e1fdd12af0bd68f40445458f3869b`, Q4_K_M, SHA-256
`7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
llama.cpp b12244 / `d5bbcd1f31dba754f716a26c3a4784502a6b9ede`, server SHA-256
`dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6`.
Existing per-load integrity and requested-placement checks remain active.

Isolated settings: `mmap=false` (`--load-mode none`), `cache_ram_mib=0`, CUDA0, 37 layers,
GPU KV offload, host buffers, no repack, one worker/slot, context 4096, reserve 128,
classification output 768, synthesis output 1024, audit output 512, maximum four added
calls/two synthesis attempts, batch 128/microbatch 64, seed 42, temperature 0, thinking off,
32 regions/batch, one batch/child and total deadline 1800 seconds. No source is truncated.
Studio admission/resource exclusion and GPU-busy checks prevent concurrent ASR/LLM use.

| Whole-suite measurement | Baseline | Candidate |
|---|---:|---:|
| Minimum available physical RAM bytes | 3,688,079,360 | 4,038,868,992 |
| Peak child working set bytes | 787,550,208 | 785,195,008 |
| Peak child private commitment bytes | 4,054,306,816 | 4,055,801,856 |
| Peak whole-device VRAM MiB | 3,063 | 3,063 |
| Total pipeline latency seconds | 653.393 | 608.976 |

| Candidate phase/checkpoint minimum | Available bytes |
|---|---:|
| Before loading | 4,885,086,208 |
| During initialization | 4,080,336,896 |
| Estimated prompt evaluation | 4,045,611,008 |
| Estimated token generation | 4,038,868,992 |
| Acceptance before cleanup | 4,075,827,200 |
| After cleanup | 4,894,330,880 |

Native log settings, 37/37 actual placement, cache disabling and zero queried GGUF mappings
are verified, not merely assumed from JSON. Measurements use the existing 100 ms target
system timeline and 200 ms target runtime sampler, with explicit ready/pre-call/pre-cleanup
checkpoints. Prompt/generation windows are estimates from native timings; sampled peaks can
miss shorter spikes. Private commitment is not resident RAM. Minimum available physical RAM
must remain **2,147,483,648 bytes**; the separate emergency floor is unchanged and is not an
acceptance substitute. Background Windows load can change minima between sequential runs;
no working-set trimming, unrelated process termination or OS/pagefile changes were performed.

Minimum final workload headroom was **3.761 GiB**; peak VRAM **3063 MiB**.
The 26-case total pipeline latency was **653.393 → 608.976 s**. This is a sampled
shared-desktop comparison, not proof that every workload became faster.

## Regression, evidence and independent review

**672 Python ordinary tests, 126 JavaScript tests and 7 native CPU runtime tests passed.** Ruff passed. Raw logs retain deselections, duration and warnings. The optional CPU smokes do not establish Persian ASR accuracy. Four optional real-model/GPU/media checks were not run.

Final durations: Python **79.05 s** (11 deselected), JavaScript **0.983 s** (0 failed),
native CPU runtime **8.53 s** (676 deselected). These are the final scoped-code runs; the
earlier broader candidate's logs are separately archived in `candidate-v1-acceptance/`.

Fresh isolated Studio API generation/edit/save/restart passed in `.test-temp/c12i-studio-scoped`. Its agent test edit is revision 2 / edited, not independent review. Original audio, transcript, routing, checkpoints and exports were hash-preserved. Default-disabled restart reads the report. Regression suites cover reviewed-report protection, stale revisions, evidence navigation, ASR exclusion and existing ASR workflows. No new Studio browser session is claimed.

Final isolated Studio workflow: **55.750 s**; minimum active RAM **4,110,958,592 bytes**;
child sampled working-set peak **766,554,112 bytes**, private peak **4,038,610,944 bytes**,
and VRAM **3063 MiB**. Logs confirm the same G settings and 37/37 GPU placement.

Verified **1389** pre-change file hashes. Only intentional product differences: `meeting_facts.py` and `meeting_synthesis.py`. All original C/F/G/H diagnostics, fixtures, configurations and prior review records are unchanged. Final evaluated source-manifest mismatches: `[]`. See `verification.json`.

The new Persian package contains 26 comparisons with complete source, raw accepted/rejected
proposals, final displayed output, evidence, decisions/actions, exact diagnostics and **234
blank judgment fields**. Follow [the reviewer instructions](C1_2I_REVIEW_GUIDE.fa.md). Read
source first, copy the blank response JSON to a new file, record identity/date/independence,
then judge factual correctness, topic coverage, missing decisions/actions, unsupported claims,
wrong owners/deadlines, writing and evidence relevance separately. Historical approval versus
current validity and cancellation versus non-approval require special attention.

The package does not save or submit judgments. No case was automatically marked human-reviewed.
Prior review responses remain unchanged. Source-linked machine expectations and agent edits
are not human reference answers. Independent semantic scores remain null.

## Recommendation and remaining blockers

- Independent Persian factual and writing review remains pending
- Remaining native fallbacks: asr_errors, long, real_asr, source_instruction, duration_conflict, unapproved_i, conditional_i, boundary_conflict_i, not_supersession_i
- Regressed native draft cases: none in this measured suite
- Historical entailment auditing itself remains unreliable; read-only historical projection does not validate historical prose
- Accepted output often quotes sources; semantic topic coverage, evidence relevance and unsupported-claim rate unmeasured
- Conditional statements/contradictions require independent review; machine source-linked expectations are not human gold
- Memory feasibility remains conditional on isolated G configuration and desktop load; production profile unchanged

Keep production disabled. Independently review the frozen I packet, including regressions and false-rejection candidates. Separately scope any further conditional/history/contradiction audit or real-ASR synthesis work. No next phase started.

Stop after C1.2I. No following phase or production enablement has been started.
