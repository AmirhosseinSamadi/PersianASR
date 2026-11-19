# C1.2F — Persian meeting-summary quality recovery

Production generation remains disabled. Independent human acceptance remains pending.

## Pre-change root-cause analysis

The immutable nine-case baseline is recorded in
`external-assets/diagnostics/c12f/baseline/manifest.json`. Original fixtures, native outputs,
historical reports and agent edits are unchanged. Diagnostic observations are not human gold.

1. The classifier prompt explicitly forbids new factual wording. Its native output consists
   of labels/topic IDs, not a Persian executive paragraph.
2. `build_report` constructs the entire summary deterministically from quotations. Repeated
   prefixes, machine-review messages, raw ASR spelling and overlapping spans enter the
   user-facing summary by design. This is the primary cause, not an observed model refusal.
3. Optional `topic_ids` determine topic presence. Empty selection in `no_decisions` and
   `unaligned` yields missing topics even though source findings exist. Topic extraction
   is therefore coupled to classifier selection rather than independently complete.
4. Only exact normalized wording deduplicates. Structural section numbers and overlapping
   ASR context prevent consolidation. The first six selected topics are used in source
   order; there is no global synthesis or topic ranking. Decisions/actions are repeated.
5. A bounded 4096-token context requires hierarchical handling, but does not itself explain
   the quotation templates. The 768-token classification budget is not a prose-generation
   budget. The old response schema never asks for natural summary sentences.
6. C1.2C/D preserved every region and explicit decisions/actions. Those safeguards and
   supersession/null attribution must remain intact. A new prose stage must never edit
   that extraction ledger or silently normalize inconsistent numbers.

## Minimal implementation plan

Keep classification/extraction unchanged. Consolidate topics from the complete ledger,
independent of optional topic picks, preserving original evidence IDs. Add bounded local
Persian synthesis with sentence-level citations, numerical/modality/attribution checks,
and a conservative review-marked fallback. Keep technical warnings outside executive
prose. Use the installed pinned model/runtime only. Measure the additional native calls,
memory and latency; do not treat guard/model agreement as independent semantic proof.

## Implementation and scope

`meeting_synthesis.py` adds an opt-in synthesis stage over the immutable extraction ledger.
It consolidates exact repeats after removing structural section-number prefixes, and
contained overlapping context only when evidence overlaps. Every original citation remains.
Different amounts and unrelated evidence are not deduplicated by fuzzy text similarity.
Topics are drawn from all findings, independently of optional classifier topic picks.

The installed local Qwen model proposes short topics and summary claims with compact source
IDs. Local checks reject new numerical values/weekdays, selected attribution errors, lost
temporary/conditional/negative meanings, invented outcomes from questions/instructions,
internal IDs, duplicate topics/sentences, missing critical citations and missing explicit
owners/deadlines. A separate local model call audits source consistency. **These checks are
incomplete heuristics, and the same model's audit is not semantic proof.** No draft is marked
human-verified. Rejected output remains in diagnostics, and a conservative extractive
fallback is marked `fallback_needs_review`. Technical messages stay outside summary prose.

The extraction prompt, classification labels, decision/action rules, reconciliation,
supersession and unknown-owner/deadline behavior are unchanged. `meeting_facts.py` invokes
synthesis only after extraction, reusing the final owned runtime process. No extra model
is loaded. Historical input/output/reference artifacts are preserved.

Additive report fields are `summary_evidence` and `synthesis_status`. Old reports load with
defaults. Three report JSON schemas were regenerated. Editing synthesized summary prose
invalidates its old sentence citations and marks `edited_needs_review`; report history,
fingerprints, staleness checks and reviewed-report protection remain enforced.

The existing `meeting.js` component shows sentence evidence, folds large citation lists
after eight buttons, separates current and superseded decisions, and folds diagnostics
outside executive prose. It keeps null attribution visible and uses text rendering.
There is no general UI rewrite. Untimed/overflow evidence navigation has dedicated JS
coverage; actual real-ASR timed navigation was verified in the browser.

The default provider keeps `synthesis=false`; only isolated diagnostic profiles opt in.
`AppConfig.meeting_generation_enabled` remains false by default, and production profiles
were not changed. No ASR/Live/diarization/model/dependency changes or downloads were made
in this phase. The repository's pre-existing unrelated dirty work remains untouched.

## Exact native configuration and provenance

- Model: `Qwen/Qwen3-4B-GGUF@bc640142c66e1fdd12af0bd68f40445458f3869b:Q4_K_M`.
- GGUF SHA-256: `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
- llama.cpp b12244 / `d5bbcd1f31dba754f716a26c3a4784502a6b9ede`.
- CUDA server SHA-256: `dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6`.
- Runtime/DLL manifest SHA-256: `8131aed42defc86549452e7a5212e42a8f0d731c2f6f644bf662d0f26d4790d1`.
- 4096 context tokens, 128 safety tokens, 768 classification-output tokens, 1024
  synthesis-output tokens and 512 audit-output tokens; temperature 0, seed 42.
- At most two synthesis attempts and four added native calls total, including failed
  completions. Prompts are counted by the runtime tokenizer before completion. Oversize
  synthesis fails to a marked fallback without truncating the source ledger. Arbitrarily
  large unique ledgers do not yet have a complete hierarchical prose-synthesis solution.
- 37 requested GPU layers on CUDA0; mmap on, repack off, KV offload on, host buffer on,
  runtime cache setting unchanged. At most 32 source regions per extraction batch and one
  batch per owned process. The last child performs the added synthesis/audit requests.
- All model/runtime/dependency hashes are checked by the existing adapter. GPU admission
  rejects a busy device; Studio retains ASR/meeting mutual exclusion. No unexpected CPU
  fallback occurred. Logs confirm actual 37/37 offload; peak whole-device GPU was 3063 MiB.

`external-assets/diagnostics/c12f/final-source/manifest.json` freezes final source and new
regression fixtures. `baseline/manifest.json` pins all nine original source/report files.
`final-v2/` contains fresh full extraction plus synthesis on identical inputs, including
all raw proposals/audits/rejection reasons and native RAM/GPU samples. Earlier pilots,
`final-v1/` and the first adversarial run are retained, including their failures.

## Before/after quality and extraction results

[C1_2F_BEFORE_AFTER.fa.md](C1_2F_BEFORE_AFTER.fa.md) contains the complete Persian summaries
and topic lists for all nine cases. Machine-readable comparisons and full sources are in
`external-assets/diagnostics/c12f/final-v2-human-review/`. Reference annotations are
provisional test annotations, not independently approved labels.

All nine final native runs completed with structurally valid reports and verified source
IDs/quotes. **All nine finding lists, decision lists and action lists are exactly identical
to the frozen baseline**, including ownership, deadlines, nulls, uncertainty, supersession
and evidence. The existing six reference decisions and four reference actions are retained;
this is an automated regression result, not independently measured semantic precision/recall.
All prepared source regions were classified. In `long`, r241's temporary stop and r242's
Sara task with null deadline remain in the ledger, structured report and fallback summary.

Only **3/9** cases retain a model draft: `no_decisions`, `revised`, `unaligned`. The other
six reject synthesis and retain conservative fallbacks. Missing topics recover from 0 to
2 in `no_decisions` and 0 to 1 in `unaligned`. Long-case structural duplicates consolidate
from six displayed topics to three, with all 240 repeated-source citations in one group
and both late critical regions retained. This demonstrates reference-preserving exact
consolidation, not general semantic clustering accuracy.

All final summaries are shorter by character count, partly because classifier messages
and duplicated quotations were removed. That is not proof of professional writing quality.
The revised-case draft still produces the malformed word «تصویع», no-decision prose still
has first-person/style defects, and the untimed draft is more elaborate than necessary.
Human readability, factual consistency, topic coverage, citation relevance and unsupported
claim rates remain **unscored**.

### Unsupported-claim investigation and separate regressions

Initial short-case synthesis changed a self-commitment into determining/delegating a task;
the same model's audit nevertheless called it supported. An early no-decision pilot
inserted commitment verbs. Revised/real-ASR attempts produced internal IDs, repetition,
incomplete coverage, new quantities or corrupted script. None is treated as approved gold.

Six separate native cases were run beyond the nine visible cases. They exposed an invented
success claim from a source instruction and loss of the named personal doer. Both raw
outputs remain in `held-out/`. Two additional guards were implemented, followed by a full
nine-case rerun, seven final separate native cases and fresh Studio acceptance. The final
instruction and weakened-owner drafts are rejected to fallbacks; the negative-outcome
case retains its negation. Four of seven final separate cases retain drafts, three fall
back. This is regression evidence, not a guarantee against other paraphrases/injections.

`tests/fixtures/meeting-quality-regressions.fa.json` has 16 separate authored paraphrase/
adversarial checks (not independent summary references). Tests cover number scripts and
spelling, new amounts/dates/names, conditional/temporary decisions, reversed negation,
assignment changes, unsafe model-name repair, source instructions, call bounds,
context overflow without truncation, cancellation, runtime failure and RAM rejection.

### Real-ASR result: still a quality failure

The final real-ASR model proposals are rejected. The conservative summary quotes early
source material and still fails to cover the later GPU observation, recording limits and
conditional historical next step in its executive prose. Those excerpts remain in the
18 structured source groups and complete 24-region ledger, so source data is not lost.
This increases displayed topic count from 5 to 18 and does **not** solve semantic topic
consolidation. Structural overlap is reduced, but filler and related subjects remain split.

The 3600-second/about-six-minute contradiction remains unresolved in the source/topic
evidence. The unclear ASR model name is not silently repaired to Turbo. Speaker-reported
GPU speed is not independently verified performance, questions are not successful tests,
and the conditional historical Live plan is not a current development request. No Live
work was started. Representative multi-person meeting quality is still unvalidated.

## Native latency and memory measurements

The final matched-input table follows below. Baseline timings are historical C1.2C/D
measurements, not a contemporaneous randomized A/B experiment. `final-v1` and `final-v2`
are two complete current-suite passes with intermediate safeguards changed; both had
3/9 drafts and 0/9 RAM acceptance passes. They are not identical-code repetitions.

System memory was sampled at a 100 ms target before loading, throughout the request and
after owned-process cleanup. Native child working-set/private and whole-device VRAM were
sampled at a 200 ms target. Reported peaks/minima are sampled observations, not allocator
high-water marks. Working set and private commitment overlap and must not be added.
Complete per-case values and native timings are retained in the comparison JSON.

Every final nine-case run is below the unchanged **2 GiB available-RAM minimum**. Preload
availability is about 4.3–4.6 GiB, but loading/inference leaves substantially less than
2 GiB. Cleanup restores approximately the pre-load availability. The real-ASR synthesis
run increases sampled host footprint over the old single-request pipeline; whether the
increment comes from prompt-cache, grammar or other retained native buffers has not been
isolated. Do not claim that extra GPU offload removes host residency or that one unrelated
background process is the sole culprit. C1.2D's broader OS-load diagnosis still applies.

The existing emergency RAM stop, GPU limit, deadlines, cancellation and child cleanup stay
intact. Diagnostic inference is permitted below the acceptance threshold under the existing
critical stop; every such acceptance failure is recorded and warned. **Completing an
isolated diagnostic run does not pass the 2 GiB gate.** No resource threshold was weakened.

## Studio and regression validation

A fresh real-ASR copy in `.test-temp/c12f-studio-v2` exercised actual pinned-model
generation through Studio, `needs_review`, API edit/save, revision history, reload and
restart under the default-disabled configuration. ASR source/audio/checkpoint/export hashes
remain identical to the original job; prior C1.2B/C/D reports and edits were not overwritten.
The isolated native run still fails memory acceptance and uses a marked quality fallback.

Browser verification on port 18795 confirmed real Qwen identity, disabled generation,
separate collapsed diagnostics, evidence navigation focusing `segment-edit-0`, a clearly
labeled agent test edit saved as revision 3, reload persistence and `edited_needs_review`.
It did not mark anything human-reviewed. Screenshots and `studio-browser-qa.json` are in
the C1.2F diagnostics folder. Unit/JS tests also cover reviewed-report protection, stale
source conflicts, sentence-citation invalidation, untimed evidence and folded overflow.

The offline Persian review package was checked in the browser: RTL rendering, nine cases,
81 blank judgment cells and all 242 long-source excerpts. Large evidence lists are folded;
claims, owners/deadlines and quotes are readable without decoding JSON. Raw proposals,
audits and provisional annotations are separate disclosures. This is package QA, not
independent Persian review.

Final checks:

- Python ordinary suite: **643 passed, 11 deselected, 44.85 s**.
- JavaScript: **126 passed, 0 failed**.
- Installed no-download native runtime smoke: **7 passed, 647 deselected, 9.05 s**;
  PCM/resampling, random-weight CPU loader/inference and bundled Silero silence only.
  This does not claim new Persian ASR accuracy or CUDA ASR acceptance.
- Existing CPU-only environment: **96 passed, 2.46 s**, focused schema/audio/meeting checks.
- Ruff lint and `git diff --check`: passed. No commit or push.

An initial restricted full test run was interrupted after stalling; the unrestricted
local-test-server run completed. An initial CPU command named a nonexistent test file and
collected no tests; the corrected valid-file command passed. Neither initial attempt is
counted as a successful validation. Native measurement and runtime-smoke tests were kept
sequential to avoid simultaneous ASR/LLM GPU occupancy.

## Independent review and acceptance disposition

Follow [C1_2F_REVIEW_GUIDE.fa.md](C1_2F_REVIEW_GUIDE.fa.md). Reviewers must read source first,
write their own annotations, then compare raw outputs and only afterwards inspect
provisional references. The packet supplies nine separate factual/style/evidence fields,
blank reviewer identity/date/independence, and all nine statuses remain pending. No agent
edit is a reference answer. Human quality scores and semantic precision/recall remain null.

| Acceptance requirement | Disposition |
|---|---|
| Concise, coherent professional summaries | Partial; shorter, but six fallbacks and observed writing defects |
| Recover missing topics | Demonstrated for the two original zero-topic cases |
| Consolidate repeated topics correctly | Exact/overlap improvement; real-ASR semantic consolidation unresolved |
| Preserve decision/action extraction | Passed exact nine-case baseline comparison and existing tests |
| No new unsupported semantic claims | Not established; model-audit misses observed, human review pending |
| Valid evidence and all source regions | Passed reference/quote checks; semantic relevance still pending |
| Long critical findings | Passed r241/r242 and all 242 regions |
| Nine-case reproducibility | Frozen inputs, two complete native passes, pinned assets/config/source |
| Resource/latency measured | Measured; RAM acceptance fails 9/9 final cases |
| Relevant regressions | Final suites pass; they do not certify prose quality |

**C1.2F is implemented and evaluated, but technical quality acceptance is not achieved.
Production generation remains disabled.** Unresolved blockers are reliable Persian
attribution/semantic grounding, six fallback cases including real-ASR coverage, professional
writing and general topic consolidation, stable 2 GiB headroom, independent human review
and a representative authorized meeting sample. No claim of zero unsupported statements
or independent human acceptance is made.

Recommended next phase: a separately authorized targeted reliability/resource recovery
and independent reviewer calibration, using the preserved counterexamples and held-out
sources. Investigate native buffer/cache retention with matched repeated requests and
improve bounded synthesis without weakening gates or changing models. Do not expand product
features or activate production. This is a recommendation only; no next phase was started.

Reproduce using existing installed assets, fresh identifiers and isolated stores:

```powershell
Set-Location D:\PersianASR
.venv312/Scripts/python.exe -m scripts.validate_meeting_quality --run fresh-c12f
.venv312/Scripts/python.exe -m scripts.validate_meeting_quality --run fresh-held-out --regressions
.venv312/Scripts/python.exe -m scripts.report_meeting_quality --run fresh-c12f
.venv312/Scripts/python.exe -m scripts.accept_meeting_quality --candidate fresh-c12f --store .test-temp/fresh-c12f
```

The native evaluator returns failure for failed case execution; a completed report may
still fail quality/resource acceptance. Check individual status, rejection reasons and RAM
measurements. Diagnostic directories contain private transcript data, remain outside Git,
and are not sent to external services. Stop after C1.2F.

## Final matched-input measurements

Seconds include owned-runtime initialization/cleanup in the provider total. RAM is GiB (2^30 bytes); VRAM is MiB. All rows use the same pinned model/runtime and preserve the source fingerprint.

| Case | Status | Topics before → after | Characters before → after | Baseline s | Final s |
|---|---|---:|---:|---:|---:|
| short | fallback_needs_review | 2 → 2 | 309 → 90 | 8.51 | 16.59 |
| no_decisions | draft | 0 → 2 | 215 → 109 | 7.76 | 13.92 |
| ambiguous | fallback_needs_review | 2 → 2 | 368 → 72 | 7.91 | 14.95 |
| revised | draft | 2 → 1 | 264 → 80 | 7.81 | 12.59 |
| asr_errors | fallback_needs_review | 2 → 2 | 333 → 81 | 7.83 | 15.59 |
| unaligned | draft | 0 → 1 | 116 → 68 | 7.64 | 11.05 |
| long | fallback_needs_review | 6 → 3 | 623 → 144 | 110.80 | 119.67 |
| multi_topic | fallback_needs_review | 3 → 3 | 376 → 132 | 8.11 | 16.64 |
| real_asr | fallback_needs_review | 5 → 18 | 1161 → 647 | 13.84 | 47.17 |

| Case | RAM before load | Minimum available | RAM after cleanup | Peak child working set | Peak child private |
|---|---:|---:|---:|---:|---:|
| short | 4.429 | 1.563 | 4.328 | 2.794 | 3.520 |
| no_decisions | 4.338 | 1.523 | 4.412 | 2.895 | 3.613 |
| ambiguous | 4.397 | 1.620 | 4.429 | 2.786 | 3.519 |
| revised | 4.426 | 1.388 | 4.459 | 2.891 | 3.609 |
| asr_errors | 4.456 | 1.711 | 4.527 | 2.788 | 3.519 |
| unaligned | 4.527 | 1.635 | 4.516 | 2.869 | 3.588 |
| long | 4.515 | 1.574 | 4.538 | 2.939 | 3.656 |
| multi_topic | 4.537 | 1.705 | 4.558 | 2.805 | 3.540 |
| real_asr | 4.561 | 1.107 | 4.569 | 3.437 | 4.159 |

Every row observed 3063 MiB whole-device VRAM and 37/37 layer placement. Final native suite: 34 completions; seven separate native cases: 21; final Studio generation: 3. Earlier pilots/runs are additional preserved diagnostics, not pooled into these counts.

Final Studio: 47.609 s provider time; 0.688 GiB minimum available RAM, 3.433 GiB working-set peak, 4.153 GiB private peak. RAM acceptance failed.
