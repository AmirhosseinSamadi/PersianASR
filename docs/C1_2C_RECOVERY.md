# C1.2C — Factual reliability and performance recovery

Date: 2026-11-12. Repository: `D:\PersianASR`.

**Production generation remains disabled.** This phase improves extraction and preserves
reviewable evidence, without claiming independent human semantic acceptance. It uses
only the installed pinned Qwen3-4B Q4_K_M and llama.cpp b12244; no downloads, dependency
installation, Live activation, diarization, ASR-data rewrite, or default profile changes.
Only isolated validation configurations opt into `pipeline=evidence_first`.

## 1. Root causes

The C1.2B schema constrained quotation IDs and text but let the model invent claim wording
independently. Thus a release/purchase statement could be paired with a real report/training
quotation. Literal owner/date presence then passed for the wrong task. Missing structured
decisions/actions originated in raw model extraction, rather than input truncation or the
final reducer. Free-form prose could still reverse questions or overstate confirmation.

The old reducer kept differing claims but lacked explicit supersession. In `revised`, a
revoked Monday decision remained in an unqualified decision list. The old 4-topic-per-map
selection was not an exhaustive source ledger. Empty action arrays made null-owner checks
pass vacuously. Those are pipeline limitations, distinct from model classification errors.

The 684-second long run generated 19,837 tokens and reloaded the model 31 times. Repeated
summaries/quotes dominated decoding; repeated loads were the memory-safe workaround for
the observed continuous-process growth. GPU VRAM fit did not establish host RAM headroom.

## 2. Frozen inputs and complete failure matrix

`external-assets/diagnostics/c12c/baseline/freeze.json` pins 19 original artifacts by size
and SHA-256: the unchanged eight fixtures, C1.2B results, raw/agent-edited real reports,
provider config, installation manifest, original contracts and adapter source. All native
candidate runs verify these frozen hashes before inference. Original fixtures are untouched.

[C1_2C_FAILURE_MATRIX.md](C1_2C_FAILURE_MATRIX.md) summarizes all eight exact case IDs.
`external-assets/diagnostics/c12c/failure-matrix.json` includes original region text and
all requested error categories: topics, decisions/actions, false assignments/deadlines,
semantic citation mismatches, contradictions and truncation. Empty categories mean no
such failure identified by this agent analysis, not independent proof of absence.

Native baseline logs are indexed/copied under `c12c/baseline/native`; their SHA-256 digests
and selection intervals are recorded. They establish that terminal extraction failed before
consolidation. The final baseline outputs were complete JSON/EOS, not truncated results.
The real-audio comparison preserves raw AI and agent-edited versions separately. Agent
editing is never counted as independent human review or substituted into model scoring.

## 3. Changes implemented

- Added `meeting_facts.py`: evidence-first analysis, compact keyed classification, a
  complete finding ledger, explicit uncertainty, conservative reconciliation and extractive
  summary construction. The legacy path remains available for compatibility.
- Added optional `FactFinding`/`AnalysisContent.findings` fields and additive JSON schemas.
  Old saved reports remain readable. Findings require verbatim source quotations; duplicate
  identities, foreign citations and invalid/backward supersession links are rejected.
- Added classifier output-budget accounting and one-to-one short-key mappings. Long real
  ASR UUIDs initially exhausted the output allowance; that attempt was rejected without
  partial persistence. Final mappings restore every original source ID deterministically.
- Added phase-specific validation, analysis and isolated-Studio acceptance scripts, tests,
  reviewer worksheet and source snapshots. C1.2B evidence is preserved.
- Added a small collapsible findings view to the existing Meeting Summary section; its
  JSON editor retains findings. No UI rewrite. A reviewed report is protected from
  regeneration in both admission and persistence paths; prior history is preserved.

## 4. Evidence-first design

1. **Prepare:** preserve source order, IDs and text. Join incomplete cue/question/conditional
   fragments to adjacent source evidence, including across a processing boundary.
2. **Candidate extraction:** use inspectable lexical cues as fallible hints. Keep every
   original region in the ledger; no numeric deduplication or repetitive-source skipping.
3. **Classification:** Qwen labels compact keyed slots as discussion, proposal, tentative,
   decision, task, completed, uncertain, cancellation, no_decision or revision. It selects
   topic IDs but generates no new decision/action wording, owner or deadline. Every slot
   is mandatory; unknown, omitted or extra slots fail validation. Raw classifications and
   the bijection to original IDs are retained per call.
4. **Verify:** original quotations become the finding wording. Model/rule disagreement,
   ambiguity and contradicting modality remain in the ledger for review. Owners come only
   from a narrow literal self-assignment pattern; deadlines only from explicit local
   weekday/date patterns. Unknowns stay null and do not suppress the task itself.
5. **Reconcile:** retain all unique findings and evidence. Exact duplicate report claims
   merge evidence. Explicit cancellation links a uniquely identifiable prior decision to
   its replacement; ambiguous targets are flagged and withheld from active consensus.
   Different supported claims are preserved, not collapsed into invented agreement.
6. **Summarize:** render selected source quotations with Persian labels, all active
   decisions/tasks, and visible uncertainty. No second free-form factual rewrite can
   substitute different task wording. All nonselected source findings remain available.

This is a deliberate reliability/style tradeoff: the executive summary is extractive,
not polished abstractive Persian. It preserves ASR mistakes rather than silently correcting
them. A source speaker's statement is not externally verified truth.

## 5. Baseline versus candidate evaluation

`external-assets/diagnostics/c12c/comparison.json` contains the final identical-input
comparison, all case timings, resources, raw classification calls and source fingerprints.
The original reference-topic strings are case titles, not annotated semantic topic spans;
semantic topic coverage therefore remains unscored. Source-ledger/citation coverage is
reported separately and must not be called semantic topic coverage.

Automated extractive proxies match a reference region/type and literal wording. Historical
and active decision facts both count for information retention; the UI's active-decision
list excludes superseded findings. Owner/deadline comparisons apply only to matched tasks,
including correctly unknown null values. These checks are not independent semantic
precision/recall. Human decision/action precision/recall, factuality, topic coverage,
unsupported-claim rate and semantic citation support remain **null** pending review.

Final automated **extractive proxies**, with the scope above:

| Measure | Frozen baseline | Final candidate |
| --- | ---: | ---: |
| Decision reference facts recovered | 2/6 | 6/6 |
| Decision precision / recall proxy | 1.000 / 0.333 | 1.000 / 1.000 |
| Action reference facts recovered | 0/4 | 4/4 |
| Action precision / recall proxy | 0.000 / 0.000 | 1.000 / 1.000 |
| Owners / deadlines correct on matched actions | no matched actions | 4/4 each, including nulls |
| Long source regions retained in candidate ledger | no complete ledger | 242/242 |

Extractiveness is enforced by construction; these values do not measure arbitrary
paraphrase entailment, independent model accuracy, or factual truth. All eight frozen
inputs and their unreviewed references remain visible, including the negative, revised,
ASR-error and unaligned cases.

## 6. Claim-level grounding and unsupported claims

Every ledger finding has a status and an explicit verification method/reason:

| Status | Meaning in this implementation |
| --- | --- |
| supported | Exact source wording plus narrow cue/local-classifier agreement |
| contradicted | Proposed decision/task conflicts with source negation, condition or completion |
| insufficient_evidence | Model proposes decision/task without a sufficient explicit cue |
| requires_human_review | Ambiguity, cue/model disagreement or unresolved reference |

These are conservative machine assessments, **not guaranteed semantic entailment or human
approval**. Only supported, current decision/task findings populate the automatic lists.
All other findings retain their original evidence for manual review. Every generated report
still has `needs_review`; the feature never automatically marks content `reviewed`.

The original wrong-task/valid-citation failure is structurally prevented for generated
finding wording. Classification and source transcription can still be wrong. Free user
edits are not silently blessed by the original finding assessments. Independent review
must examine the edited report itself and the raw audio when needed.

## 7. Long-meeting performance breakdown

The baseline's 31 original native logs establish:

| Component | Baseline seconds |
| --- | ---: |
| Loading, including integrity checks | 217.785 |
| Native prompt evaluation | 32.131 |
| Native token generation | 400.814 |
| Remaining orchestration/validation/serialization | 33.270 |
| Total | 684.000 |

Historical preparation/consolidation/validation/persistence were not separately timed;
they cannot honestly be reconstructed as separate invented numbers. Candidate metrics
record preparation, load, each native call, prompt evaluation, token generation,
reconciliation, report rendering, evidence validation, and total elapsed. Studio records
actual sidecar persistence separately. Very small durations may resolve to zero on the
host clock. These are wall-clock observations, not portable performance guarantees.

Final compact-key long result: **110.797 s**, an observed **6.17×** reduction in elapsed
time on identical input. It used 8 processes/calls, 46.797 s loading, 11.251 s native prompt
evaluation, 44.058 s generation and **2,203 generated tokens**. Native request wall time
was 55.452 s; remaining time includes native template/token accounting, diagnostics and
child cleanup. Report rendering and smaller stages resolved to 0.000 s
on this host. Offline benchmark JSON persistence is outside native-provider timings;
the earlier Studio sidecar persistence measured **0.016 s**; the final question-guard
rerun's small persistence duration resolved to **0.000 s**.

The selected profile uses 4096 context, 768 maximum output, 128 safety reserve, 32 maximum
regions per batch, temperature 0, seed 42, one slot, 37 reported CUDA layers, GPU KV,
mmap and no repacking. Native tokenizer accounting bounds both input and estimated JSON
output with margin; hard limit/truncation rejection remains in place. Owned process
recycling remains one batch per process. Total deadline remains 1800 seconds.

Experiments are retained: the first compact-label prototype was faster but omitted some
classifications; improved keyed classification restored coverage. Two-batch process reuse
took 89 seconds for the long case, but raised RAM/private peaks and failed the unchanged
2 GiB available-RAM criterion. It was **not selected** merely for its better latency.
No important source region was removed to improve speed.

## 8. RAM and VRAM acceptance

Measurements retain the existing 200 ms target sampling method: native child working set,
private bytes, whole-device GPU memory and available system RAM. They are sampled peaks,
not allocator maxima or whole-application aggregate RAM. Desktop load changes headroom.

Unchanged gates: GPU budget 3584 MiB; industrial-demo available system RAM at least
2 GiB throughout; critical RAM floor 256 MiB stops the owned child. The latter is an
emergency stop, not a relaxed acceptance target. Some candidate runs pass the 2 GiB
headroom check and others fail under different desktop load. Final recorded measurements
control the disposition; earlier better readings are not substituted for them.

Final long sampled peaks: GPU **3063 MiB**, native working set **2,951,409,664 bytes**,
private memory **3,723,620,352 bytes**; minimum system available **2,518,605,824 bytes**
(about **2.35 GiB**). All eight final compact-key runs passed the unchanged resource
thresholds in that measured session. The smallest available-RAM reading across those
eight runs was **2,343,354,368 bytes**. An earlier otherwise equivalent candidate run
fell below 2 GiB; this remains evidence that representative desktop-load acceptance
cannot be inferred from one successful session.

The final **real-transcript question-guard rerun** sampled available RAM as low as
**1,628,385,280 bytes** (about **1.52 GiB**) with 3063 MiB peak VRAM. It completed without
truncation/OOM and preserved all 24 findings, but **failed the unchanged 2 GiB host-RAM
acceptance gate**. Thus overall representative-resource acceptance remains failed/pending;
the successful synthetic benchmark readings do not override this latest evidence.

The previous ASR/LLM admission, idle-ASR unload, verified bundle/model hashes, loopback
authentication, cancellation and stop-condition protections remain. No ASR model runs
simultaneously with the LLM in the acceptance workflow.

## 9. Real Persian report and original-agent comparison

Existing real ASR job `1e717152-4824-4705-92c2-afcf88c687b4` is copied into fresh isolated
storage. No new transcription accuracy claim is made. It is a 122-second single-speaker
software-test recording, not a representative meeting. Original ASR artifacts are hashed
before and after and remain unchanged.

C1.2B `first-real-report.json` asserted that capability additions were confirmed; the
agent-edited report instead described a test/question and retained the next-phase condition.
Those edits are agent work, not a human-approved gold reference. The C1.2C raw real report
and later agent edit are preserved separately under `c12c/real-report*.json`. Source quotes
and boundary conditions remain visible, together with the full classification ledger.

## 10. Regression and integration verification

Deterministic tests cover negation/conditions/completion, unknown owners/deadlines, local
attribution, long UUID mappings, source-boundary context, serialization, cross-batch
information retention, cancellation/supersession, report-history protection and editor
roundtrips. Full ordinary Python and all six JavaScript suites cover A1/B1/B2/C1.1 behavior,
drafts, history, exports and existing Studio flows. CPU-environment rollback is checked
separately. Native results come from actual local inference, not these mocked contracts.

Logs under `c12c/` record exact final test counts. Optional marked model/media/GPU pytest
cases remain excluded from ordinary regression; this phase's native GPU runs are separate.
Studio acceptance checks raw `needs_review`, actual model identity, original IDs, progress,
editing, save/reload, default-config restart readback and preservation of historical ASR.
Reviewed-report protection is tested with explicitly simulated security fixtures, never
by pretending a real draft received independent human approval.

Final regression: **604 Python tests passed, 11 optional tests deselected** (60.35 s);
**125 JavaScript tests passed**; **108 CPU-environment tests passed**. Ruff lint and format
checks passed (109 Python files); `git diff --check` passed.

C1.2C source scope: `meeting.py`, `meeting_local.py`, new `meeting_facts.py`,
`studio_meeting.py`, `studio_meeting_service.py`, `meeting.js`; the three meeting report
schemas; `validate_meeting_facts.py`, `report_meeting_recovery.py`,
`accept_meeting_recovery.py`; factual/unit/Studio/JavaScript tests; this report, failure
matrix and `C1_2C_STATUS.json`. Final source hashes/snapshots are retained under
`external-assets/diagnostics/c12c/final-source-final`. Existing unrelated dirty work
was preserved. No commit/push was performed.

## 11. Human-review worksheet

`external-assets/diagnostics/c12c/human-review-worksheet.json` includes all eight full
sources, original unreviewed reference annotations, raw baseline/candidate report content,
raw local classifications with source-key mappings, and empty reviewer judgments. Reviewers
must validate the references, semantics/modality, decision/action precision and recall,
owner/deadline attribution, topic coverage, unsupported claims, citations and Persian style.
No reviewer name, counts or approval is filled in on their behalf.

The accompanying UTF-8 `human-review-worksheet.csv` provides editable per-claim rows with
source quotations, owner/deadline values, machine status and empty reviewer/judgment/note
columns. First validate the unreviewed reference annotations, then judge factual support,
modality, missing findings and historical/current status. Use the JSON's full source and
raw calls to identify false negatives; CSV prediction rows alone cannot establish recall.

`real-human-review.json` separately includes the real-audio source, C1.2B raw/agent-edited
reports and C1.2C raw/agent-edited reports. The raw C1.2C report lists the investigation
phrase in `r-d574619064325855bbe33f1a9b394134` as a task in an earlier candidate. The browser
agent edit withheld it. A final narrow investigation-question guard now withholds it
automatically, verified by another actual local-provider run on a fresh ASR-job copy.
The eight frozen cases were deterministically replayed against their saved native
classifications and produced identical report content after this guard. Earlier raw
and browser-edited reports are retained separately; neither agent correction nor the
professionalized agent summary counts as native-model quality or independent review.

The latest raw C1.2C real report has **zero automatic decisions/actions**, 24 retained
findings and initial `needs_review`. Its fresh store is `.test-temp/c12c-studio-question-fix`.
The browser verification used the earlier `.test-temp/c12c-studio-final` copy and saved
agent-edited revision 3. `browser-acceptance.json`/`browser-report.jpg` record that separate
UI workflow; `real-report-agent-edit-browser.json` preserves its exact report. The latest
API acceptance saved revision 2 with only a clearly identified agent test note. These
artifacts have different scopes and none represents independent human approval.

## 12. Remaining blockers

- Independent Persian review and representative meeting audio are still missing.
- Extractive wording avoids paraphrase substitution but does not prove correct classification.
  Lexical cues are deliberately narrow; implicit commitments and distant reference can
  remain in review rather than active lists. Global conflict resolution is conservative.
- A region/window receives one coarse category; mixed multi-fact clauses may need finer
  extraction and review. Keeping its complete text in the ledger is not proof that every
  semantic fact was classified correctly.
- ASR errors, including numbers and question fragments, remain in quoted summaries.
- System RAM headroom varies with desktop workload; the final resource record and failed
  reuse experiment must be honored. Model reloads still contribute latency.
- Original case-topic references are unsuitable for semantic topic coverage scoring.
- The fixed pinned runtime remains a prerelease. No cross-machine CUDA claim is made.

## 13. Recommendation and reproduction

Keep normal production generation disabled. Use only the isolated reviewable demonstration
until independent Persian review and representative resource/meeting acceptance pass.
This phase does not initiate another product phase or enable any production profile.

```powershell
Set-Location D:\PersianASR
.venv312/Scripts/python.exe -m scripts.validate_meeting_facts --regions 32 --output 768 --run fresh-run
.venv312/Scripts/python.exe -m scripts.report_meeting_recovery --candidate fresh-run
.venv312/Scripts/python.exe -m scripts.accept_meeting_recovery --candidate fresh-run --store .test-temp/c12c-fresh-studio
```

Runs reject existing candidate outputs or isolated jobs rather than overwrite evidence.
The frozen baseline and installed approved assets are prerequisites; no download/install
is performed. Diagnostics contain transcript text and should be reviewed before sharing.
