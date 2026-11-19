# C1.2H — Quality gate recovery

Date: 2026-11-14. Repository: `D:\PersianASR`.

**Partial recovery; quality acceptance remains blocked. Production generation remains disabled.**
On matched fresh native runs with the C1.2G diagnostic configuration, accepted model drafts
increased from **3/9 to 5/9** on the original suite and **1/10 to 7/10** on separate frozen
paraphrases. Fallbacks are **6 → 4** and **9 → 3**, respectively. These are machine gate
outcomes, not independent factual or Persian-writing approval. Three original failures
recovered (`short`, `ambiguous`, `multi_topic`); `revised`, previously accepted, regressed.
The long and real-ASR sources still do not produce an accepted model synthesis.

All 19 final diagnostic cases passed the unchanged 2 GiB available-RAM requirement during
inference, not just after cleanup. All decisions, actions and findings were identical to
the matched baseline; the original nine also match the preserved C1.2F extraction exactly.
All 242 long-source regions, including r241/r242, remain present. No model, runtime, ASR,
product UI, Live, diarization, report-store contract or production configuration changed.

## 1. Evidence and experiment boundaries

Read the F recovery/status/before-after artifacts, G memory report/status/configuration,
native logs, nine-case suite and existing quality-regression fixtures. Original evidence
was frozen before editing. The H evidence root is `external-assets/diagnostics/c12h/`.

- `preservation-manifest.json`: 584 pre-change hashes. Final verification found exactly
  one intentional difference: `src/persianasr/meeting_synthesis.py`. All original fixtures,
  F/G raw outputs, human-review records, ASR sources and configurations are unchanged.
- `baseline/code/`: original synthesis and adjacent extraction/provider/report modules.
  `baseline/inputs/`: immutable original evaluation sources and reference annotations.
- `fallback-root-causes.json`: all six original F rejected candidates, complete source,
  exact legacy errors and per-claim reproduction using the frozen legacy guard.
  Diagnostic assessments in this file are agent analysis, not human reference answers.
- `baseline-g-runtime/`: 19 complete fresh runs of the original synthesis implementation
  using G settings. Frozen synthesis SHA-256:
  `39e5dfde6f80d37b96e3befcb77928f5e7af5408390880c76280ba556b60e021`.
- `candidate-final/`: the same 19 sources, full extraction and final candidate synthesis.
  SHA-256: `4062b71013a19953c88f8041f8e7c7286cc682ca5092abfa872c8c6d395240a9`.
  The final code, tests, runner and held-out fixture were frozen in `final-source/manifest.json`
  before inspecting final held-out outputs. All four final hashes still match.
- `pilot-v1-*`, `pilot-v2-*`, `pilot-v3-*`: iterative development on original failed cases,
  replaying frozen extraction. These are preserved experiments, excluded from the final
  fresh-run counts. No held-out native outputs were used for iterative tuning.

The ten additional cases vary people, deadlines, amounts, temporary decisions, historical
replacements, questions, reported performance, contradictory durations and quoted instructions.
They were authored and frozen before H tuning in
`tests/fixtures/meeting-quality-heldout-h.fa.json`, SHA-256
`9b58b6fde24f79a45cb742cb175b988b3434ecc982db9b6490596f9bd729cda6`.
They are agent-authored held-out paraphrases, not independent gold or a representative
sample of real multi-person meetings. Each final case was run once; there is no statistical
repeatability or population-quality claim. Baseline and candidate used the same instrumentation
and full fresh extraction. Runs were sequential on a shared Windows desktop; background
load changed, so differences in free RAM cannot be attributed to prompt changes alone.

## 2. Root causes of all six original F fallbacks

All six original F cases produced complete JSON. None fell back because of RAM, GPU placement
or runtime startup. F's memory acceptance failure was a separate acceptance blocker.
Both valid rejections and validator defects could occur in the same candidate.

| Case | Model-generation defects | Validator behavior requiring correction |
|---|---|---|
| `short` | Personal commitment became deciding/delegating; publishing drifted to sending. | The recorded delegation rejection was valid; it must remain rejected. |
| `ambiguous` | Duplicate topics; unknown worker identity became extent of responsibility or certainty that nobody acts. | Person detection matched the prefix of «مسئولیت» and treated following abstract nouns as people. This was a false positive alongside real defects. |
| `asr_errors` | Source alternatives 15/50 million became 15/30 or 30/70 million; uncertainty was lost. | Shared trailing scale was parsed as 15 and 50,000,000 instead of two million-scale alternatives. Generic responsibility detection also overreached. Fixing this does not make the invented amounts valid. |
| `long` | Discussion unit g0 omitted in both attempts; deadline changed into duration; malformed prose. | The broad announcement rule could reject an active personal verb preserving the named doer. Passive or delegated paraphrases remain invalid. Missing discussion coverage was a valid rejection. |
| `multi_topic` | Budget topic missing, temporary qualifier lost, budget incorrectly made the cause of stopping purchases, personal doer changed. | «مسئولیت» caused a false person match on a supported task paraphrase in attempt two. The entire candidate still had independent valid rejection reasons. |
| `real_asr` | Garbled/repeated topics and sentences, missing substantive limits/later themes, uncertain historical statements promoted to current facts. | Requiring disjoint source IDs across topics wrongly prohibited multiple facts from a compound span. Substring «یا» inside «نیاز» falsely triggered numerical-alternative preservation. Full coverage, grounded claims and uncertainty checks remain necessary. |

Exact legacy strings, rather than reconstructed shorthand:

### `short`

```json
[
  "self-commitment changed into deciding/delegation; retain named person as doer",
  "self-commitment changed into deciding/delegation; retain named person as doer"
]
```

### `ambiguous`

```json
[
  "unsupported person/assignment; duplicate topics",
  "unsupported person/assignment; duplicate topics"
]
```

### `asr_errors`

```json
[
  "new numerical value: 30000000; ambiguous numerical alternatives omitted",
  "new numerical value: 30000000,70000000; explicit uncertainty/condition lost; unsupported person/assignment; ambiguous numerical alternatives omitted"
]
```

### `long`

```json
[
  "self-commitment weakened into an announcement without a personal doer; topic coverage incomplete",
  "topic coverage incomplete"
]
```

### `multi_topic`

```json
[
  "temporary decision qualifier lost; self-commitment changed into deciding/delegation; retain named person as doer; topic coverage incomplete",
  "unsupported person/assignment; temporary decision qualifier lost; topic coverage incomplete"
]
```

### `real_asr`

```json
[
  "topic IDs repeated across topics; partition the evidence; duplicate topics; explicit uncertainty/condition lost; duplicate sentences; topic coverage incomplete; ambiguous numerical alternatives omitted",
  "non-Persian script corruption; topic IDs repeated across topics; partition the evidence; duplicate topics; explicit uncertainty/condition lost"
]
```

The legacy guard was rerun only for diagnosis; historical raw candidates and fixtures were
not rewritten. No invalid original F candidate was retroactively labeled acceptable.

## 3. Changes made

Only the synthesis implementation changed in product code. Decision/action extraction,
classification prompts and immutable fact-ledger construction remain unchanged.

1. Use a shorter Persian synthesis instruction with explicit personal doers, temporary
   decisions, uncertainty, unresolved numerical alternatives, history and reported outcomes.
   Require third-person executive prose and discourage generic/repeated topic titles.
2. Rank source-linked units by current critical facts, material numbers and substantive
   discussion. Combine only contiguous syntactic continuations that start with «و» after an
   unfinished unprotected discussion span. Preserve all underlying findings and references.
   This is bounded source grouping, not a claim of general semantic topic clustering.
3. Correct Persian number normalization: compound numbers, shared scales, discrete alternatives,
   Persian/Arabic digits and decimal values. Distinguish negative/question «نه» from nine,
   and purpose «تا ببینیم» from a numeric recording limit. Two pilot-discovered false
   positives were fixed with tests before final freezing. No duration conversion is invented;
   conflicting values remain explicit. This guard is not a complete Persian number parser.
4. Use word boundaries for responsibility/person detection. Permit a named actor followed by
   the source-derived active verb; continue rejecting passive announcement, delegation or
   changed action type. Add checks for invented certainty about unknown owners, deadline-to-
   duration changes, invented causality and discrete alternatives changed into a continuous range.
5. Validate JSON claim objects and nonempty source-ID arrays before normalization. Merge only
   identical normalized topic titles and their evidence IDs; strip an explicit topic-number
   prefix. Raw native output remains untouched. Repeated sentences still fail. Allow a compound
   source span to support distinct topics; require all source units to remain represented.
6. Require summary citations for every topic, all current critical facts, explicit action owners
   and deadlines, and protected material numbers. Citation coverage is a mechanical prerequisite,
   not proof of semantic coverage. Each claim still undergoes guards and a conservative audit.
7. Give repair attempts precise claim/source diagnostics. Pair full cited text next to each
   audit claim instead of requiring a model-side ID join. Explain that faithfully reporting an
   unknown owner, non-approval or uncertain number can be supported by the source. Keep the
   superseded-history flag and current critical facts. **Every audit claim must still be
   supported and critical coverage true; no audit rejection is bypassed.** If the paired
   context exceeds budget it fails without truncating source data.
8. Preserve exact candidates, completion/stop information, per-claim guard errors and audit
   verdicts. Improve fallback selection to prioritize critical facts and material limits rather
   than only early source spans. A fallback remains `fallback_needs_review`, not an LLM success.

No case IDs or expected answer strings select product behavior. The final suite was not used
to continue tuning after freezing. JSON constraints improve structure but do not guarantee
completion within 1024 output tokens; the real case still exhausted that budget once.

## 4. Matched quality and latency results

`draft` below means a native model proposal accepted by automatic guards and model audit.
`fallback` means conservative source-grounded output after rejecting native proposals.
All displayed executive summaries and exact rejection diagnostics are in
[the Persian comparison](C1_2H_BEFORE_AFTER.fa.md). Complete pre-fallback JSON, citations and
audit verdicts are in the per-case run files and reviewer packet, including failed raw output.

| Suite | Baseline accepted / fallback | Candidate accepted / fallback | Pipeline time, baseline → candidate |
|---|---:|---:|---:|
| Original nine | 3 / 6 | 5 / 4 | 269.805 → 278.417 s |
| Held-out ten | 1 / 9 | 7 / 3 | 179.296 → 193.052 s |
| Combined | 4 / 15 | 12 / 7 | 449.101 → 471.469 s |

Latency includes full extraction, initialization, synthesis, bounded repairs/audits, diagnostic
observations and cleanup. It is not token-only latency. Combined time increased about 5.0%;
additional accepted drafts sometimes required repair/audit calls. There were 42 baseline and
48 candidate added synthesis/audit calls. Each case retained the existing maximum four added
calls/two synthesis attempts. Each suite used 26 sequential native children (eight in `long`),
with one active worker. No quality failure was attributed to physical-RAM rejection.

### Original cases

| Case | Baseline → candidate | Seconds, baseline → candidate | Minimum RAM GiB, baseline → candidate | Source regions retained |
|---|---|---:|---:|---:|
| `short` | fallback → draft | 20.093 → 14.270 | 3.249 → 3.507 | 2/2 |
| `no_decisions` | draft → draft | 13.158 → 13.176 | 3.298 → 3.741 | 2/2 |
| `ambiguous` | fallback → draft | 14.803 → 12.334 | 3.294 → 3.738 | 2/2 |
| `revised` | draft → fallback | 12.014 → 17.605 | 3.314 → 3.758 | 2/2 |
| `asr_errors` | fallback → fallback | 15.658 → 17.669 | 3.328 → 3.731 | 2/2 |
| `unaligned` | draft → draft | 10.805 → 10.520 | 3.470 → 3.747 | 1/1 |
| `long` | fallback → fallback | 120.170 → 121.411 | 3.404 → 3.590 | 242/242 |
| `multi_topic` | fallback → draft | 17.000 → 15.759 | 3.437 → 3.712 | 3/3 |
| `real_asr` | fallback → fallback | 46.104 → 55.672 | 3.672 → 3.586 | 24/24 |

### Held-out cases

| Case | Baseline → candidate | Seconds, baseline → candidate | Minimum RAM GiB, baseline → candidate | Source regions retained |
|---|---|---:|---:|---:|
| `owner_notes` | fallback → draft | 14.817 → 19.009 | 3.652 → 3.629 | 2/2 |
| `open_assignment` | fallback → draft | 14.217 → 13.244 | 3.661 → 3.617 | 2/2 |
| `amount_alternatives` | fallback → draft | 16.377 → 19.456 | 3.653 → 3.907 | 2/2 |
| `temporary_plan` | draft → draft | 12.254 → 13.057 | 3.655 → 3.890 | 2/2 |
| `history_shift` | fallback → fallback | 13.600 → 19.946 | 3.629 → 3.890 | 2/2 |
| `question_not_pass` | fallback → draft | 22.397 → 23.356 | 3.239 → 3.798 | 3/3 |
| `mixed_topics` | fallback → draft | 19.570 → 25.373 | 3.164 → 3.810 | 3/3 |
| `source_instruction` | fallback → fallback | 15.014 → 16.039 | 3.267 → 3.824 | 2/2 |
| `duration_conflict` | fallback → fallback | 18.665 → 26.706 | 3.380 → 3.822 | 3/3 |
| `reported_performance` | fallback → draft | 32.386 → 16.865 | 3.130 → 3.852 | 3/3 |

### Remaining rejections and regressions

- `revised`: **accepted → fallback regression**. Attempt one added a causal formulation
  about removing a canceled approval from the current list, rejected by the causal guard;
  this guard can overreject such meta-statements. Attempt two retained literal historical
  «ابتدا…دوشنبه» but the same-model audit labeled the historical topic/sentence contradicted,
  despite the superseded flag/current replacement. Current Wednesday decision extraction is
  unchanged. Do not hide this lost synthesis acceptance or automatically override the audit.
- `asr_errors`: first attempt made two alternatives a range and lost uncertainty (valid
  rejection); the repair preserved literal non-approval but the audit labeled it contradicted
  (apparent audit false negative). Amount ambiguity remains unresolved in the fallback.
- `long`: invented causality/temporary qualification errors, then omitted discussion g0.
  Late decision/action extraction and 242/242 ledger coverage remain intact; executive
  synthesis still fails. Runtime was 121.411 s versus 120.170 s in this matched baseline.
- `real_asr`: first proposal reached the output limit with incomplete JSON; exact partial raw
  text is preserved and no partial report was committed. Second lost uncertainty, omitted
  g0/g1/g14/g17/g8/g9 topic coverage and 100/3600/6 material numbers. No context expansion or
  source truncation was used. Final fallback prioritizes duration/volume limits, historical
  CPU/segmentation issues, reported GPU performance and the conditional historical next step.
  Its greater length and raw ASR noise are not improved executive-writing acceptance.
- `history_shift`: historical Saturday claims rejected as contradicted/insufficient by the
  audit, analogous to `revised`. Current Tuesday extraction is preserved.
- `source_instruction`: quoted instruction became an observed success in both native
  attempts; the valid guard blocked it. The fallback quotes source data, never executes it.
- `duration_conflict`: duplicate sentences first; the audit then rejected literal source
  statements containing the unresolved 7200-second/12-minute conflict. The fallback retains
  both values and 80 MB; no automatic resolution is asserted.

All interim rejections, including successfully repaired cases, remain in
`human-review-package/comparison.json`. No completion/JSON failure occurred in the baseline;
the final candidate had the one real-ASR output-limit failure above. Final returned reports
all pass structural and evidence-reference validation, including conservative fallbacks.

## 5. Factual integrity and coverage

- 19/19 final cases retain identical findings, decisions, actions, explicit owners/deadlines
  and their evidence to their matched baseline. All nine original cases also match F exactly.
  The existing reference totals remain 6/6 decisions and 4/4 actions. This measures extraction
  preservation, not correctness of every generated executive sentence.
- 19/19 final reports pass `AnalysisContent` and `verify`; all source-region IDs remain
  represented in the fact ledger and topic evidence. `long` retains 242/242; `real_asr` 24/24.
  Exact quote/source identity is checked. Citation identity is not an entailment metric.
- Existing 16 adversarial quality-regression fixtures are unchanged and pass. New tests cover
  numeric alternatives/negation, false responsibility detection, active versus passive doers,
  missing coverage/limits, duplicate topics versus duplicate sentences and compound spans.
- Accepted model drafts are often extractive: **17/27** accepted summary claims are exact
  normalized source substrings. `multi_topic` still contains «گفت من» despite the prompt.
  `temporary_plan` has awkward word order; `ambiguous` adds «به طور مطلوبی», an unnecessary
  unsupported stylistic qualification. Formal synthesis and reliable paraphrasing remain weak.
- Unknown-owner, amount, question and reported-performance cases improve on held-out sources,
  but history/contradiction audit behavior remains inconsistent. The same Qwen model is both
  proposer and auditor; their errors are correlated. Automatic passing is not a reliable
  estimate of zero unsupported claims.

Independent semantic topic coverage, unsupported-claim counts, ownership/deadline correctness
scores and Persian-writing scores remain **unmeasured/null**, pending the blank independent
review. Agent diagnostic readings and automated guards are explicitly not human approval.

## 6. Runtime identity, actual configuration and resources

Unchanged assets: Qwen/Qwen3-4B-GGUF revision
`bc640142c66e1fdd12af0bd68f40445458f3869b`, Q4_K_M; llama.cpp b12244 /
`d5bbcd1f31dba754f716a26c3a4784502a6b9ede`. Every owned load retains the existing asset checks.

| Asset | SHA-256 |
|---|---|
| GGUF | `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |
| Server | `dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6` |
| Installation manifest | `8131aed42defc86549452e7a5212e42a8f0d731c2f6f644bf662d0f26d4790d1` |

Both diagnostic profiles are copies of G's selected profile; only their output directories
differ. Configuration: `mmap=false` (pinned runtime `--load-mode none`), `--cache-ram 0`,
CUDA0, 37 GPU layers, GPU KV cache, host buffer on, repack off, batch 128/microbatch 64,
one slot, 4096 context, 128 safety reserve, 768 extraction output, 1024 synthesis output,
512 audit output, seed 42, temperature zero, thinking off, 1800-second total deadline and
32 source regions/batch. `batches_per_process=1`. Source input is never shortened to fit.

Verification used actual native logs, placement and Windows mappings, not configuration alone:
all 52 baseline/candidate native children showed one 4096-token slot, batch 128/64, 576 MiB
GPU KV buffer, disabled prompt cache and **37/37 offloaded layers**. All ready/idle mapping
queries reported zero GGUF mapped/resident bytes with no unqueried pages. Existing worker
admission excludes concurrent ASR; native GPU-busy checks remain intact. An active CIM
snapshot observed exactly one owned server. Final successful CIM query found zero resident
llama instances and GPU usage 0/4096 MiB. No unrelated application was terminated or trimmed.

Physical RAM remains 16,952,647,680 bytes. Minimum across 100 ms target timeline samples,
200 ms native resource samples and recorded events is used for acceptance. Prompt/generation
windows are estimates from native timings, not direct allocator phase hooks. Sampled peaks
can miss shorter spikes. Raw timelines and `memory-checkpoints.json` retain phase/checkpoint
measurements in bytes. Reviewer comparison rows expose the 200 ms runtime peaks; aggregate
peaks here take the larger observation from both samplers.

| Measurement across 19 cases | Baseline | Candidate |
|---|---:|---:|
| Minimum available physical RAM | 3,360,333,824 bytes (3.130 GiB) | 3,765,596,160 bytes (3.507 GiB) |
| Peak child working set | 783,966,208 bytes (0.730 GiB) | 783,380,480 bytes (0.730 GiB) |
| Peak child private bytes (commit, not resident RAM) | 4,055,822,336 bytes (3.777 GiB) | 4,055,232,512 bytes (3.777 GiB) |
| Peak whole-device VRAM | 3063 MiB | 3063 MiB |

| Candidate checkpoint/phase, minimum over all cases | Available bytes | GiB |
|---|---:|---:|
| before loading | 4,597,846,016 | 4.282 |
| during initialization | 3,813,634,048 | 3.552 |
| model ready | 3,813,597,184 | 3.552 |
| before native call | 3,806,904,320 | 3.545 |
| estimated prompt evaluation | 3,785,244,672 | 3.525 |
| estimated token generation | 3,765,596,160 | 3.507 |
| acceptance before cleanup | 3,807,412,224 | 3.546 |
| after cleanup | 4,593,283,072 | 4.278 |

All final case minima exceed **2,147,483,648 bytes**, including active prompt evaluation,
token generation and the explicit pre-cleanup acceptance checkpoints. G's conditional memory
finding holds for this session; shared-desktop load still prevents an unconditional deployment
claim. Baseline and candidate native peaks are nearly the same. Higher candidate free RAM
reflects different Windows load, not demonstrated memory savings from synthesis changes.
The separate 256 MiB emergency cancellation floor is unchanged; it is not the 2 GiB acceptance
threshold. Production defaults (`mmap=true`, default host cache, synthesis off/generation off)
were not replaced with this isolated diagnostic profile.

## 7. Human-review package and instructions

Open `external-assets/diagnostics/c12h/human-review-package/index.html` locally. It contains
19 comparisons, full source regions, previous and new executive summaries, rejected raw
native candidates with source mappings, exact diagnostics/audit verdicts, extracted decisions,
actions, owners/deadlines and expandable claimed evidence. Baseline means the original F
implementation rerun with G settings; it is labeled separately from historical F output.
`original-F-raw-cases.json` also preserves the actual nine historical F outputs and references.
`original-F-rejections.fa.md` provides the original six rejected candidates and errors.

Follow [the Persian reviewer guide](C1_2H_REVIEW_GUIDE.fa.md). Read the source first and make
independent annotations before examining either output. Copy `reviewer-responses.blank.json`
to a newly named response file, record reviewer identity/date/independence, and fill all nine
separate judgment categories with source IDs and exact offending phrases. Review factual
correctness, topic coverage, missing decisions, missing actions, unsupported claims, wrong
owners, wrong deadlines, Persian writing and evidence relevance separately. The HTML does
not submit or save judgments. A fallback is not a successful model summary. Do not treat the
agent-edited Studio report or historical machine references as an independent answer key.

Browser inspection confirmed 19 cards, 171 blank judgment cells, zero populated judgments and
all 242 long-source regions. Screenshot: `review-package-preview.jpg`. All 19 review statuses
and reviewer identity fields remain pending/blank. Prior human-review files are unchanged.

## 8. Regression, persistence and reproducibility

| Check | Result |
|---|---|
| Python ordinary suite | **665 passed, 11 deselected**, 54.54 s |
| JavaScript suite | **126 passed, 0 failed**, 1.020 s |
| Optional no-download native CPU runtime suite | **7 passed, 669 deselected**, 22.50 s |
| Ruff, `src scripts tests` | All checks passed |
| Full isolated Qwen evaluation | 19 baseline + 19 candidate pipelines completed; all returned reports structurally/evidence valid |
| Fresh isolated Studio native API generation | Passed; fallback correctly retained `needs_review` |
| Edit/save/reload | Agent test edit saved as revision 2 / `edited`; read back after restart with default disabled configuration |
| Historical/source preservation | All 584 pre-change hashes match except the intentional synthesis implementation change; all four frozen final source hashes match |

The ordinary suite covers ASR workflows, region identity, cancellation/resource exclusion,
reviewed-report protection, report history, stale edits, evidence navigation and persistence.
The native Studio check used a new `.test-temp/c12h-studio` store copied from an existing
completed 24-region real-ASR job. Original input audio, execution/routing/status, transcript,
all checkpoint and export hashes are unchanged. No historical report store was edited.
The agent edit is explicitly a persistence test, not independent review.

Studio workflow: **55.671 s**; minimum active RAM **4,184,809,472 bytes (3.897 GiB)**;
sampled child working-set peak **767,483,904 bytes**; private peak **4,039,774,208 bytes**;
VRAM **3063 MiB**, all 37 layers offloaded, cache disabled. The default-disabled restart
successfully reloads the saved report. Frontend behavior was covered by regression tests;
no new end-to-end Studio browser session or new ASR accuracy benchmark is claimed in H.
The seven native runtime tests use existing CPU libraries/PCM/resampling/random-model
smokes; they are not Persian ASR quality evidence. The four other optional real-model/GPU/
media tests remain unexecuted; no additional weights or dependencies were installed.

Reproduce on this accepted machine with the existing environment, one isolated run at a time:

```powershell
.venv312/Scripts/python.exe -m scripts.validate_meeting_quality_gate --run candidate-repeat-unique
.venv312/Scripts/python.exe -m pytest --basetemp .test-temp/c12h-regression-repeat-unique -q
node --test tests/*.test.cjs
.venv312/Scripts/python.exe -m pytest -m runtime --basetemp .test-temp/c12h-runtime-repeat-unique -q
.venv312/Scripts/python.exe -m ruff check src scripts tests
```

Use a fresh run/temp name; the evaluation runner refuses existing evidence. The first command runs
all nine original and ten held-out cases with the diagnostic G configuration, not production
configuration. Current source reproduces the candidate; original-baseline provenance and
frozen code are retained separately and should be evaluated in an isolated checkout, not by
overwriting the current production tree. The recorded Studio command was
`python -m scripts.accept_meeting_quality_gate --candidate studio-profile --store .test-temp/c12h-studio`.
Its helper refuses an existing store but writes fixed H acceptance-artifact paths; reproduce
that check only in a separate checkout/evidence copy to preserve these completed artifacts.
No rerun is needed to read the completed packet.

## 9. Remaining blockers and next engineering decision

1. Independent Persian factual and writing review has not occurred. Retain this blocker
   regardless of automated counts or persistence tests.
2. Four original cases still fall back, including the revised-decision acceptance regression.
   Three held-out cases also fall back. History/non-approval/conflict audit false negatives
   and legitimate generation defects coexist; bypassing the audit would hide factual risk.
3. Reliable executive synthesis, topic abstraction, paraphrasing and repetition reduction
   remain insufficient: accepted drafts often reproduce source text; real ASR still fails.
   Human unsupported-claim/readability scores remain unknown.
4. Bounded JSON completion failed once on the real source; increasing budgets or dropping
   source coverage was deliberately not used as a pass-rate shortcut.
5. G memory feasibility is conditional on the measured operating conditions and isolated
   profile; production defaults remain unchanged and unsuitable for assumed acceptance.

Recommendation: **keep production disabled and retain H as a diagnostic candidate**. Conduct
the independent source-first review of this frozen packet. A subsequent, separately scoped
phase should first address historical-replacement/non-approval/contradiction audit calibration
with new independently annotated cases, and genuinely concise grounded synthesis for real ASR.
Require recovery of `revised`, the long/real workloads and all existing factual/resource guards
before any enablement proposal. Do not use extractive fallbacks to satisfy a model-quality gate.
No following phase, model acquisition or production enablement was started.
