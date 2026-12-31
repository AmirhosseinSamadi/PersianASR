# C1.3C — Report-generation blocker investigation

Date: 2026-11-17. Repository: `D:\PersianASR`.

**The tested synthesis retry did not resolve the prose blocker and was reverted.** A
separate positive-task substring defect found in fresh cases received a narrow correction.
Production generation remains disabled. No independent Persian quality approval is claimed.

Machine-readable results: [C1_3C_STATUS.json](D:/PersianASR/docs/C1_3C_STATUS.json).

## Trace and exact mechanism

Read the A/B reports, B machine-readable status, original native diagnostics and report
histories, I's final scoped evaluation/source manifest, and the current extraction,
synthesis, validation, runtime and Studio implementations. A's priorities—independent
review, consented real-meeting evaluation and operational reliability—remain relevant;
none is satisfied merely by an automatically accepted draft.

The native A/B demonstration has 24 original transcript regions, 24 preserved findings,
13 synthesis units, zero extracted decisions and zero actions. Extraction/source preparation
retains complete evidence. Unit IDs are an internal projection of original region quotes;
they are not the transcript region IDs. Original data is not silently shortened to fit.
The request includes source text, kinds, uncertainty, numbers, required numbers and explicit
owners/deadlines when present. Current critical decisions/actions are separately identified.
Historical supersession is projected by the existing I logic and is preserved in findings
and linked context. This sample has no superseded decision.

The first synthesis input uses 2114 tokens. The configured 1024 output tokens plus 128
safety tokens fit within context 4096: there is **no measured input-context overflow**.
The JSON schema permits up to six topics and six sentences, with allowed evidence-unit
IDs. The model repeatedly emits broad ID lists, repeated titles and causal sentences,
uses all 1024 output tokens and stops mid-array. `stop_type=limit` causes rejection before
partial JSON is parsed or displayed. A complete JSON object is not salvaged from its prefix.

The second baseline attempt receives the full source and a generic completion-limit
message. It completes valid JSON in 900 output tokens, but loses modality, leaves six
required units uncovered and omits the source values 100, 3600 and 6. Deterministic checks
reject it **before** the native entailment audit. The fallback's quotes/evidence remain
valid and its `needs_review` status persists. Save/reload does not cause this failure.

| Failure | Classification / evidence |
|---|---|
| First response stops inside `ids` | Structural/formatting failure caused by incomplete generation at the output-token cap; not an invalid completed response or an input-context overflow. |
| First partial response repeatedly asserts causal relationships | Potential unsupported factual claims in raw unfinished text, assessed by the agent only. Its claim guards/audit were not reached; no independent truth verdict is invented. |
| Second `s4` cites `g11,g15`; `s5` cites `g3,g11` | Lost uncertainty/condition, blending earlier processing observations and an unfinished conditional future test. Exact guard errors are `explicit uncertainty/condition lost`. |
| Second topics omit `g0,g1,g14,g17,g8,g9` | Missing mandatory unit coverage, including the goal and duration/volume limits. Some omitted units are fragments/closing text rather than important meeting facts; the unchanged coverage policy still requires them. |
| Second summary omits `g9` values `100,3600,6` | Missing important quantitative information. No source duration conversion/correction is permitted: the noisy source's inconsistent values must remain unresolved. |
| Evidence IDs | No foreign-ID or quote-identity failure. Legal IDs alone do not prove that each associated sentence is supported. Mixed associations help explain the modality failure, but there was no independent evidence-relevance score. |
| Decisions/actions | No inconsistency demonstrated in this sample; none was extracted. Positive/revised/cancelled cases must be evaluated separately. |
| Contradiction | No entailment audit was reached on either baseline candidate. Do not report a nonexistent machine/human contradiction verdict. |

The observed blocker is an unsatisfied global synthesis contract on noisy, multi-topic
source text: repetitive output consumes the bounded response, while the completed retry
omits coverage and changes source qualification. The integration and evidence paths work;
strict validation correctly prevents the bad prose from being accepted. Generic retry
feedback and one bounded global synthesis request do not reliably recover it. This does
not prove that every possible prompt is infeasible or that a larger budget would fix it.

The software's conservative granularity also matters: the modality guard searches the
union of entire cited units, not a clause-level entailment alignment. A read-only probe of
`s4` returns the uncertainty error with `g11,g15`, but not with `g11` alone. That does not
approve the sentence or justify silently removing `g15`: it mixes earlier observations and
the future conditional unit, and the report still omits required coverage/numbers. It shows
why broad evidence associations and a coarse lexical guard interact. Some guard failures
could be conservative false positives on otherwise faithful subclaims; no independent
entailment judgment exists here. Validators/citations were not edited to force acceptance.
The probe is retained in `citation-scope-probe.json`.

## Controlled repair experiment and disposition

A small candidate changed **only the retry after a native `stop_type=limit` failure**.
It added a source-derived checklist of required topic IDs, required numbers and uncertain
unit IDs, plus Persian instructions for shorter titles and minimal relevant citations.
It did not reuse partial output, change the first prompt, add a third attempt, increase
budgets, alter validation/auditing, or modify extraction and decision history.

The real-ASR pilot's unchanged first request failed as before. The retry input grew from
2187 to 2456 tokens, still within the 4096 context with the same output/safety budgets.
It again generated repeated titles/ID lists and repeated summary sentences until the
1024-token output limit. Both attempts were rejected; the fallback remained. The pilot
completed in 58.5 seconds, sampled minimum available RAM 3.620 GiB, peak VRAM 3063 MiB.
This is an unsuccessful experiment, not an accepted summary or a demonstrated improvement.

The synthesis candidate was **reverted byte-for-byte**. Model, synthesis prompts,
validators, runtime configuration, Studio UI, history and production defaults are unchanged.
An unproven retry is not left in the integrated application. Original raw candidates and
historical reports remain intact. Preserved experiment files are under
`D:\PersianASR\external-assets\diagnostics\c13c`:

- `meeting_synthesis.py.before`: original implementation.
- `meeting_synthesis.py.pilot`: exact rejected candidate code.
- `test_meeting_synthesis.py.pilot`: its pilot contract tests.
- `pilot-limit-retry/`: raw native results, actual request payloads and native resource logs.

### Retained task-cue correction from the fresh cases

The first complete 30-case native run exposed a separate, actual software defect. In
`archive_revision_c`, «نباید مناسب بودن آن را قطعی دانست» was an automatically supported
action; in `orchard_measurements_c`, «نباید هیچ‌یک از این دو زمان را نتیجهٔ قطعی معرفی کنیم»
was another. These do not match the source-only mechanical work expectations, authored
before results. The cause is inspectable: `TASK` includes `باید`, and `source_kind` used
substring matching, so it also matched `نباید`. Native classification independently chose
`task`, and the agreement was wrongly treated as sufficient rule support.

[meeting_facts.py](D:/PersianASR/src/persianasr/meeting_facts.py) now requires a Unicode
word boundary around this **positive** cue. Other work cues and extraction rules are unchanged.
A prohibition without another explicit work cue is retained in the ledger/source topics;
if the model calls it a task, the existing disagreement path marks it `insufficient_evidence`,
requiring review rather than creating a current supported action. This does not declare that
all prohibitions are unimportant or never actionable. Explicit positive work in a mixed
sentence and other explicit commitments remain eligible. No owner/deadline is invented.
Six parameterized regression checks cover negative cautions, a real prohibition retained
for review, ordinary positive work, mixed negative/positive wording and unknown fields.

This correction improves extraction conservatism; it does **not** remove source material,
lower synthesis coverage requirements or guarantee good prose. Both before- and after-fix
native evaluations are kept; the four fresh sources/expectations were not edited after results.

Retained evaluation changes:

- [validate_report_blocker.py](D:/PersianASR/scripts/validate_report_blocker.py) invokes the
  existing provider/analysis/validation with isolated diagnostics and records actual system
  prompts/payloads. It can run the original synthesis snapshot, preserved synthesis pilot or current code; the fact cue uses current source. It
  introduces no product processing path or external service.
- [meeting-report-blocker-c.fa.json](D:/PersianASR/tests/fixtures/meeting-report-blocker-c.fa.json)
  adds four fresh source-only Persian cases: museum options and uncertain amounts; conflicting
  orchard measurements; multiple archive decision revisions followed by cancellation; and
  unresolved library discussions/tasks. There are 36 new region IDs. Sources were frozen
  before pilot results; they are agent-authored cases, not independent human reference answers.
- Two tests in [test_meeting_synthesis.py](D:/PersianASR/tests/unit/test_meeting_synthesis.py)
  cover discarded partial JSON, the existing bounded retry and rejection of a semantically
  invalid retry. Source-linked mechanical expectations for new cases are explicitly separate
  from human judgments. No human review record was generated or prefilled.

## Regression results

Two complete native evaluations were performed with the same existing model/runtime:
before the task-cue fix (`final-native`, 30 cases), and after it (`postfix-native`, 30 cases).
The earlier retry pilot is separate and excluded from these acceptance counts.

| Suite | Before fix: draft / fallback | Final: draft / fallback |
|---|---:|---:|
| Original nine | 6 / 3 | 6 / 3 |
| Previous held-out ten | 8 / 2 | 8 / 2 |
| Decision-consistency seven | 3 / 4 | 3 / 4 |
| Four fresh C cases | 0 / 4 | 0 / 4 |

No previously accepted case regressed. All 26 older cases retain identical findings,
decisions, actions and histories; their complete synthesis/audit raw outputs also match I
exactly. All 390 source regions (354 older + 36 new) and evidence identity checks pass.
The new archive and orchard cases each drop one incorrectly supported caution-as-action:
archive actions 2 → 1, orchard actions 2 → 1. Both cautions remain quoted in the ledger as
`task / insufficient_evidence`, with unknown owner/deadline still null. Museum retains two
work items and its approval; library retains one unowned/undated work item. All four final
cases match the pre-recorded source-linked mechanical decision/action region expectations,
versus two of four before. Those expectations are agent-authored, not human precision/recall.
Archive's cancellation still leaves zero current approvals with its supersession history intact.

The final native run has one output-limit response (real-ASR first attempt), zero other
failed JSON calls and no structural/evidence-invalid committed reports. There are 11
candidate-attempt topic-coverage rejections and 10 candidate-attempt factual-guard rejections
(e.g. unsupported causal/assignment/self-commitment changes). Native audit calls across all
attempts return 95 supported, seven contradicted and six insufficient claim verdicts. These
are machine labels, including rejected attempts, not independently established truth counts.
The 17 accepted drafts pass the existing mandatory-unit coverage and audit gates. Fallback
source coverage is preserved, but fallback is never counted as an accepted prose draft.
Independent topic quality, evidence relevance and unsupported-claim frequency remain unscored.

| Native resource measurement | Before cue fix | Final after cue fix |
|---|---:|---:|
| Completed cases | 30 | 30 |
| Total case wall seconds | 779.109 | 748.625 |
| Minimum sampled available RAM, bytes | 2,887,020,544 | 5,524,959,232 |
| Minimum sampled RAM, GiB | 2.689 | 5.146 |
| Peak whole-device VRAM, MiB | 3063 | 3063 |

All cases pass the unchanged 2 GiB/3584 MiB gates with 37/37 offloaded layers. Context 4096,
extraction output 768, synthesis output 1024, safety 128, no mmap, cache RAM zero, one slot,
one owned LLM at a time, KV offload and the 1800-second per-case deadline remain unchanged.
The desktop's available RAM changed over the long session; this is not a demonstrated
memory or speed improvement caused by the cue correction. Resources are sampled during
native execution, not only after cleanup.

Final ordinary tests: **710 passed, 11 deselected**, 88.35 seconds. JavaScript: **130 passed**,
zero failures, 1198.164 ms. Ruff and formatting pass; dependency consistency passes. The
new retry contract test initially used an ordinary volume number where the existing policy
requires only specific alternatives/financial/limit values; its fixture was corrected to a
financial amount. No validator was changed to satisfy that test. Full final reruns passed.
Optional native-marker tests were not rerun; actual ASR/LLM inference is measured separately.

Detailed case results and exact rejection messages are in `native-regression-summary.json`;
`native-before-cue-fix-summary.json` retains the earlier 30-case run. The four new case source
files and their source-only mechanical expectations were not edited after results.


## Fresh isolated native demonstration

The final demo used the existing isolated launcher with a fresh store at
`D:\PersianASR\outputs\c13c-demo-final-20261117`, job
`4f5d1815-deb5-4c70-b11b-d611a05ed784`. It performed new ASR on the previously authorized
122.021333-second single-speaker software-test WAV. This is not representative meeting
quality evidence. A preliminary empty demo server was stopped before the repeated native
suite; no ASR and LLM ran simultaneously.

| Check | Final measured result |
|---|---|
| ASR | Strict Turbo GPU, cuda/int8_float16, no CPU fallback; 8.485135 core processing seconds; seven durable chunks |
| Transcript | All 24 regions retained; original uploaded WAV bytes match source; all 18 pre-report ASR files unchanged |
| Native analysis | 55.281 seconds; source coverage 24/24; actual 37/37 GPU layers |
| Prose accepted? | **No** — one incomplete attempt, then lost uncertainty, missing six topic IDs and omitted source numbers |
| Displayed result | `fallback_needs_review`, initially `needs_review`; rejected prose never counted as success |
| Available RAM minimum | 4,463,550,464 bytes = 4.157 GiB during native execution |
| Peak whole-device VRAM | 3148 MiB, below 3584 MiB |
| Evidence navigation | Actual citation focused `segment-edit-0` with matching source text |
| Manual editor | Invalid JSON visibly rejected; agent storage-test note saved as `edited`, revision 2 |
| Reload/restart | Revision 2 and fallback origin retained; generation disabled under normal defaults; generation POST returned 503 |

Exact final rejection messages:

```text
Model output/context limit reached; no partial report committed
sentences[4] ['g11', 'g15']: explicit uncertainty/condition lost;
sentences[5] ['g3', 'g11']: explicit uncertainty/condition lost;
topic coverage incomplete: g0,g1,g14,g17,g8,g9;
required source numbers/alternatives omitted: g9 values=100,3600,6
```

The cue correction has no matching trigger in this transcript, so it does not resolve its
prose failure. Both report revisions validate; the original report and its findings/actions/
decisions are unchanged by the storage-test edit. That edit is not human review or a
reference answer. The observer confirms one native LLM instance and unloaded registered ASR
models during observed LLM stages. Production defaults and resource thresholds are unchanged.
The phase servers were stopped after verification; new data and diagnostics were retained.

![Final fallback recovered with generation disabled](D:/PersianASR/external-assets/diagnostics/c13c/studio-recovered-fallback.jpg)


## Reproduction and evidence

Use the existing installed `.venv312`, Qwen/runtime and ASR assets from the repository root.
Missing assets, a busy GPU, integrity errors and resource-gate failures must stop acceptance;
do not download substitutes, switch models/devices silently, or lower thresholds.

```powershell
Set-Location D:\PersianASR
& .\.venv312\Scripts\python.exe -m scripts.validate_report_blocker --run another-final-native --variant current
& .\.venv312\Scripts\python.exe -m pytest -q --basetemp=.test-temp/c13c-another-python
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs tests/studio_meeting.test.cjs tests/studio_workspace.test.cjs
& .\.venv312\Scripts\python.exe -m ruff check src tests scripts
& .\.venv312\Scripts\python.exe -m ruff format --check src tests scripts
& .\.venv312\Scripts\python.exe -m pip check
```

Choose a fresh run directory; the runner refuses overwrite. The optional `--case real_asr`
selects one case. `--variant pilot` replays the **rejected experimental snapshot** in this
diagnostic process only; it is never the normal Studio pipeline. Do not run evaluations and
ASR/Studio generation simultaneously.

```powershell
$demoDirectory = 'outputs/c13c-demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
& .\.venv312\Scripts\python.exe -m scripts.demo_meeting_mvp --directory $demoDirectory --port 18765 --serve
```

Open `http://127.0.0.1:18765`, upload authorized PCM WAV, transcribe, review source regions,
save region edits if any, and wait for saved state before generating. Inspect the generation
outcome and review labels; a completed task can contain a rejected-prose fallback. Follow
evidence links. Test editing with `review_status="edited"`, retain the original source and
revision fields, save and reload. An agent storage edit is not independent human review.
Stop when idle, then reopen the **same isolated data** with generation disabled:

```powershell
& .\.venv312\Scripts\python.exe -m persianasr studio --config configs/whisper-long-cpu.json --output "$demoDirectory/data" --port 18765
```

Confirm report revision, edit, fallback provenance and source survive and generation is
disabled. Do not use historical/reviewed stores as demo output locations.

The machine-readable status and phase evidence distinguish fresh native evaluations from
historical comparisons, mechanical reference checks and pending independent human review.
Actual request payloads are in each native case's `*-native/payloads.json`; completion and
validation diagnostics remain in the case JSON and native fact logs. The before/after
comparison retains rejections rather than counting a fallback as successful LLM prose.

## Remaining blocker and recommended next step

The current implementation can produce safe review-only reports, but reliable accepted
prose on the integrated noisy source remains unresolved. Increasing acceptance by ignoring
missing coverage, numbers or uncertainty is not justified. Independent Persian factual
review, representative consented real-meeting evaluation and repeated resource reliability
also remain open gates. User-recorded reviewed state is not independent attestation.

The next implementation step should be a separately evaluated, bounded source-unit
synthesis prototype **inside the existing provider**, with deterministic evidence assembly
and the same final factual/coverage/audit gates. Test whether reducing each generation
request's semantic/citation workload preserves all source information without exceeding
the existing context, resource or call limits. Do not replace the current pipeline until
full regressions and human review support it. This larger change was not implemented here.

Stop after C1.3C. The investigation is complete only when the reported tests and fresh demo
are recorded; resolution of the prose blocker is not claimed. Historical reports, review records,
configs and frozen fixtures were verified unchanged; the only intended product-file change
is `meeting_facts.py`. Detailed byte hashes and test logs are in the phase evidence directory.
