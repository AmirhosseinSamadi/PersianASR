# C1.3B — Reliable report experience

Date: 2026-11-17. Repository: `D:\PersianASR`.

**Report states and rejection diagnostics are clearer, and a fresh isolated technical demo
passed save/reload/restart checks. Prose recovery was not achieved.** The new native run
reproduced A's two rejected synthesis candidates and retained the conservative fallback.
Production generation remains disabled. Independent Persian factual/writing assessment
remains pending; no review judgments were created or modified.

Machine-readable results: [C1_3B_STATUS.json](D:/PersianASR/docs/C1_3B_STATUS.json).

## Inspection and priorities carried forward

Read the [A integration report](D:/PersianASR/docs/C1_3A_MVP_INTEGRATION.md),
[I recovery report](D:/PersianASR/docs/C1_2I_DECISION_RECOVERY.md), I/J status, actual A native
diagnostics, A's initial and edited reports, the current Studio service/editor/storage,
synthesis guards, frozen 26-case suite and I source manifest. Existing upload, extraction,
validation, fallback, evidence, editing and history were already connected; they were reused.

A's three priorities were (1) complete J independent review and adjudication, (2) evaluate
consented real Persian meetings with reviewed ASR/report references, and (3) investigate
resource reliability, restart/status recovery and initialization responsiveness. These
priorities limit this phase: a display fix cannot establish human quality, this software-test
recording cannot establish representative meeting quality, and one more native run cannot
establish reliable operation under all Windows memory loads. B addresses a narrow report
experience defect while retaining those gates. It does not start those later work packages.

## A source-to-report diagnosis

Original evidence remains at
`D:\PersianASR\outputs\c13a-demo-20261117\native\0a5f3562-5b9d-4ae3-9a22-7877c7992f22-facts.json`.
The complete derived trace, including source text, raw candidates, validation records,
unit-to-original-region mappings and the original displayed report, is
[c13a-source-to-report-trace.json](D:/PersianASR/external-assets/diagnostics/c13b/c13a-source-to-report-trace.json).
It uses A's original report, not the agent-edited version as a reference answer. Diagnostic
classifications here are engineering observations, not independent human annotations.

A's 24 canonical transcript regions became 24 preserved findings and 13 synthesis units
with linked region quotes. There were **zero extracted decisions and zero actions** in
this single-speaker software-test recording. Nothing demonstrates a decision reconciliation,
owner or deadline defect in this run. The report's source/quote identities validate.

| Attempt / stage | Exact finding | Classification |
|---|---|---|
| First native synthesis | 2114 prompt tokens; generated all 1024 output tokens; `stop_type=limit`, `truncated=false`; completion still rejected by its stop reason | Incomplete generation. Partial JSON ends inside an `ids` array and cannot be committed. This is not an invalid completed JSON response or evidence-ID failure. |
| First partial text, secondary inspection | Repeated topic titles, repeated broad citation lists and causal phrases such as «به دلیل محدودیت زمانی» are visible | Generation defects/suspicious unsupported causality. These are agent observations of an unfinished candidate; its claim validators and entailment audit were never reached. Increasing the budget alone has no demonstrated safe benefit. |
| Second synthesis | 2187 prompt tokens; 900 output tokens; `stop_type=eos`; parsed complete JSON | Formatting completed. A syntactically valid response is not factual acceptance. |
| Second claim guards | `sentences[4] ['g11', 'g15']: explicit uncertainty/condition lost`; `sentences[5] ['g3', 'g11']: explicit uncertainty/condition lost` | Conservative modality checks rejected omission of source qualification. The fifth sentence blends the earlier fast-processing account with the conditional future-test account. |
| Second coverage checks | `topic coverage incomplete: g0,g1,g14,g17,g8,g9` | Missing six required source units under the existing coverage policy. The proposed topics cover only seven of thirteen units. |
| Second numerical checks | `required source numbers/alternatives omitted: g9 values=100,3600,6` | Source numbers were omitted. Inconsistent source wording about 3600 seconds / six minutes must not be silently corrected into a new asserted duration. |
| Audit / contradiction | No audit call was made after the failed deterministic checks | No native contradiction verdict or independent contradiction judgment exists for this candidate. Do not invent one. |
| Final synthesis | `fallback_needs_review`; both rejection records retained in native diagnostics | Valid conservative rejection under unchanged policy; not accepted LLM prose. Source-grounded fallback and `needs_review` persisted. |

`g3` includes «شاید» and an open test condition; `g15` includes «اگر اوکی باشه» and a
conditional next phase. `g11` is the earlier processing-speed account. `g9` contains the
uncertain duration/volume statements. The six omitted units are not all equally important:
`g0` is the goal, `g1` the long-audio toggle, `g9` the limits, `g14` a question, and `g8`/`g17`
include a fragment/closing. The current mandatory-unit policy intentionally includes them.
That granularity deserves future human-informed assessment; it does not justify removing
coverage checks in this phase, especially alongside real missing numbers and modality.

All cited IDs in the completed candidate belonged to allowed synthesis units. Foreign
evidence, invented owners/deadlines and lost current decisions were not its rejection
reasons. The fallback retains the exact source language, including ASR errors, uncertain
claims and contradictions. Reference validity is not a claim that those statements are true.

## Minimal correction scope

No safe, demonstrated general prose correction emerged from this trace. Prompts, model,
context/output budgets, extraction, decision reconciliation, synthesis, factual validation
and resource thresholds remain unchanged. I's final scoped inference source hashes still
match. This avoids propagating an untested prompt/budget change to the other 25 cases.

Two existing implementation files changed:

- [studio_meeting.py](D:/PersianASR/src/persianasr/studio_meeting.py) `read_report` adds the
  read-only response fields `generation_synthesis_status` and `generation_revision`. They
  come from the first saved revision with the current `report_id`, not an editable field
  or the first unrelated report in the job. Editing keeps the original generation outcome;
  regeneration gets its own origin. No report schema, stored revision or write path changes.
- [meeting.js](D:/PersianASR/src/persianasr/meeting.js) separates generation outcome, manual
  edits and user-declared human review. Concise Persian diagnostic hints appear before the
  summary. Full original warnings/limitations remain in a collapsed section there, and
  model/hash metadata moves into its own collapsed section. Text still uses `textContent`.
  Active analysis also disables generation immediately when reloading a running job.

Three regression checks were added to existing test files: one history/provenance test and
two UI tests. No parallel editor, analysis system, cloud service or model was introduced.

| State | Before B | After B |
|---|---|---|
| Accepted automated draft | Generic needs-review text and internal status | Explicit automated acceptance label **plus** a human-review requirement; never human approval |
| Conservative fallback | Banner visible initially, easily lost after summary edit changes synthesis status | Original fallback outcome derived from history and visible through editing/restart |
| Edited report | Internal `edited_needs_review` / JSON state | Explicitly says the current edit has no fresh automated prose approval; original outcome remains separate |
| User-marked reviewed report | Still displayed generic “needs human review” banner | Says human review is recorded by the user and is **not independent Persian quality approval** |
| Rejection details | Last raw warning was deep below a long report | Short explanations for coverage/modality/numbers (when present in stored warnings); exact warnings remain available collapsed |

The hints translate recognizable warning text; they do not rerun validators or create new
verdicts. Only available stored warnings are summarized: the output-limit event from the
first A attempt is in the native trace, while the displayed report warning records the last
failed attempt. Unrecognized messages remain in the full warning section. No raw candidate
is edited, accepted by a shortcut, or counted as a successful summary.

`reviewed` remains a user-set report flag, not an authenticated reviewer identity or an
independent evaluation attestation. B does not mark any real report reviewed. Reviewed-report
regeneration protection, source fingerprint conflicts and exact evidence checks remain active.

## Fresh development workflow and measurements

Used the existing isolated launcher without modifications, a fresh directory
`D:\PersianASR\outputs\c13b-demo-20261117`, and new job
`5977284a-65e8-403d-95ec-3fba0d9ce5e0`. The previously authorized 122.021333-second PCM WAV
software-test recording was uploaded through Studio and transcribed afresh. It is not a
representative multi-speaker meeting. Audio bytes match the historical source; original
ASR output is not overwritten by transcript/report editing.

| Check | Result |
|---|---|
| Real ASR | CUDA `int8_float16`, Turbo strict profile, no CPU fallback; 7/7 chunks and 24/24 canonical regions |
| Transcript review | All region editors present; title/draft saved; report analysis uses the saved source |
| Native report analysis | Qwen3-4B Q4_K_M, llama.cpp build 12244, actual 37/37 GPU layers |
| Prose validation | **Failed again**; two raw synthesis attempts and rejection diagnostics match A exactly |
| Displayed report | Conservative fallback, needs human review; zero accepted native prose drafts / one fallback |
| Evidence | Actual first quote focused `segment-edit-0` with matching text |
| Manual editor | Invalid JSON visibly rejected; agent storage-test note saved as revision 2 with `edited` status |
| Reload | Revision 2, all 24 regions and fallback origin retained |
| Server restart | Normal disabled defaults reopened revision 2; origin still fallback / generation revision 1; generation POST returned 503 |
| Preservation | Original report revision, decisions/actions/findings and all 18 pre-report ASR files unchanged |

The manual-editor operation was performed by the agent to test storage, **not by an
independent human reviewer**. It is not a quality judgment, reference answer, or replacement
for J review. No real review record was prefilled or marked reviewed.

| Measurement | A | B |
|---|---:|---:|
| ASR core processing seconds, excluding upload/model load | 8.504386 | 7.9471674 |
| Provider analysis seconds including fallback | 59.766 | 58.266 |
| Native loading seconds | 10.563 | 9.641 |
| Minimum available system RAM during native execution, bytes | 2,983,714,816 | 3,229,286,400 |
| Minimum available RAM, GiB | 2.779 | 3.008 |
| Peak whole-device VRAM, MiB | 3148 | 3148 |
| Peak native working set, bytes | 776,585,216 | 775,995,392 |
| Peak native private allocation, bytes | 4,039,454,720 | 4,039,770,112 |
| Source regions covered / total | 24/24 | 24/24 |
| Accepted prose / conservative fallback | 0/1 | 0/1 |

These are single runs on a shared Windows desktop, not evidence of a performance improvement.
Native RAM/VRAM are sampled during execution, not inferred from post-cleanup headroom.
Private allocation is not resident physical RAM. The resource gates remain 2 GiB available
RAM and 3584 MiB peak VRAM; the separate emergency floor is unchanged.

The copied I/G configuration remains `mmap=false`, `cache_ram_mib=0`, context 4096,
extraction output 768, safety 128, synthesis output 1024, batch/microbatch 128/64,
one worker, one native slot, CUDA0/37 layers, KV GPU offload and no thinking. Actual logs
confirm no-mmap load mode, disabled prompt cache, one slot, context/batches and GPU placement.
The observer saw at most one llama-server and no registered loaded ASR models at observed
LLM stages. ASR and LLM run sequentially. No model/runtime/dependency download or installation
was performed. Ordinary configuration files remain unchanged.

## Tests and reproducibility

Run from `D:\PersianASR` with the existing installed environment/assets:

```powershell
Set-Location D:\PersianASR
$demoDirectory = 'outputs/c13b-demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
& .\.venv312\Scripts\python.exe -m scripts.demo_meeting_mvp --directory $demoDirectory --port 18765 --serve
```

Open `http://127.0.0.1:18765`. Use a fresh directory, never a historical or reviewed store.
Select authorized PCM WAV, click **تبدیل صدا به متن**, inspect source regions, save any region
corrections, and wait for saved status. Click **تولید خلاصه** and inspect outcome/review labels,
diagnostic hints and evidence links. If rejected, retain the fallback. Edit only through the
existing report editor, preserve IDs/revision/fingerprint and save; do not mark an agent QA
edit reviewed. Reload. Stop when idle with Ctrl+C and reopen with normal disabled defaults:

```powershell
& .\.venv312\Scripts\python.exe -m persianasr studio --config configs/whisper-long-cpu.json --output "$demoDirectory/data" --port 18765
```

Confirm revision, edit and original outcome persist and generation is disabled. Stop after
inspection. The helper refuses existing directories and missing/unproven profiles fail
visibly. Do not substitute a model/device, lower resource gates, or enable normal generation
to overcome a failure. Both phase demo servers were stopped; data and evidence were retained.

```powershell
& .\.venv312\Scripts\python.exe -m pytest -q --basetemp=.test-temp/c13b-python-final
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs tests/studio_meeting.test.cjs tests/studio_workspace.test.cjs
& .\.venv312\Scripts\python.exe -m ruff check src tests scripts
& .\.venv312\Scripts\python.exe -m ruff format --check src tests scripts
& .\.venv312\Scripts\python.exe -m pip check
& .\.venv312\Scripts\python.exe -c "import runpy; runpy.run_path('external-assets/diagnostics/c13b/inspect-evidence.py')"
node external-assets/diagnostics/c13b/replay-review-ui.cjs
```

Use a fresh `--basetemp` on future runs to retain existing test evidence.

- Full Python suite: **702 passed, 11 deselected**, 81.03 seconds. An initial new-test failure
  used Python-mode validation for JSON lists; it was corrected to the existing strict JSON
  boundary, followed by focused and clean full passing reruns. No production validator changed.
- JavaScript suite: **130 passed**, zero failures, 977.6765 ms; includes 13 meeting UI tests.
- Ruff passed; all 134 Python files pass formatting; dependency consistency passed.
- Offline frozen-suite replay: **26/26**, original 9 / held-out 10 / decision 7, all 354
  source regions. Current structural/evidence validators pass; extraction/reconciliation
  replay preserves decisions/actions/history. I inference module hashes still match.
- Offline UI component replay: **26/26**, report text, findings, decisions/actions and raw
  warnings preserved; all 354 source-region links navigable. Historical 17 draft / nine
  fallback labels remain separate. These are replays of frozen outputs, **not fresh 26-case
  native generation or new generalization/quality scores**. Inference code was unchanged;
  the measured native run is the separate fresh audio workflow above.
- Preservation manifest: **7455 unchanged files**, exactly two expected implementation-file
  changes and zero unexpected changes. Covers prior JSON/JSONL/CSV config/output/diagnostic
  records, ASR Python sources, fixtures, I/A reports and the UI source baseline. Historical
  data, J review records and frozen inference files remain untouched. It is not a hash of
  every weight/audio/image in the repository; native assets retain adapter integrity checks.

Evidence is retained under `D:\PersianASR\external-assets\diagnostics\c13b`: complete A trace,
`native-comparison.json`, `frozen-suite-regression.json`, `frozen-ui-replay.json`, initial/edited
report snapshots, ASR/preservation manifests, `restart-verification.json`, `system-timeline.json`,
test logs and source-before snapshots. New native raw outputs remain under the B demo's
`native` directory. The read-only observer's HTTP timeout was increased from 3 to 15 seconds
to reduce self-induced client aborts during initialization; no product timeout was changed.

The actual reopened report keeps edit and fallback labels with generation disabled:

![Edited fallback reopened with generation disabled](D:/PersianASR/external-assets/diagnostics/c13b/studio-edited-fallback-reopened.jpg)

## Remaining blockers and next three priorities

The report experience is suitable for a **controlled review demonstration**, with explicit
rejection and manual-review paths. It is not a production-ready summarizer. Remaining blockers
include failed complete prose coverage/modality/numerical preservation; pending independent
Persian quality review; no representative consented multi-speaker reference evaluation;
conditional memory feasibility under shared desktop load; and non-durable analysis task/error
state across restart. Saved reports and transcript history are durable, but restart does not
restore an active analysis or its progress journal. User-marked reviewed state is self-declared.

Next three prioritized tasks, refining A's priorities:

1. **Complete J independent review/adjudication and use its errors to specify synthesis work.**
   Include current fallbacks; keep judgments blank until real reviewers submit them. Implement
   only evidence-supported corrections against broader source cases, with valid guards intact.
2. **Exercise this same integration on consented real Persian meetings with reviewed references.**
   Attribute ASR errors separately from summarization errors; include genuine decisions/actions,
   noise/overlap and unknown owners/deadlines, without claiming diarization.
3. **Implement narrowly scoped operational recovery after measured failure reproduction.**
   Prioritize durable analysis status/error recovery and initialization status responsiveness,
   using the existing store/worker, then repeat sequential workloads under comparable Windows
   loads. Preserve the current RAM/VRAM and production gates.

Stop after C1.3B. No following development phase was started.
