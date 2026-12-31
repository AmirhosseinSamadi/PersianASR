# C1.3A — Integrated local development MVP

Date: 2026-11-17. Repository: `D:\PersianASR`.

**The existing local workflow is connected and was exercised with fresh ASR, native meeting
analysis, conservative fallback, evidence navigation, editing, saving and reopening.**
Normal Studio defaults still disable meeting generation. A separate development launch is
required. This run accepted **zero generative prose drafts** and displayed one conservative
fallback. Its report passes structural/source-evidence checks, requires manual review, and
does not establish factual or Persian-writing acceptance. No production release is approved.

## Verified starting state

Read the [C1.2I report](D:/PersianASR/docs/C1_2I_DECISION_RECOVERY.md) and
[status](D:/PersianASR/docs/C1_2I_STATUS.json), then inspected their actual provider configuration,
Studio acceptance runner, current source and installed assets. I's final scoped evaluation
accepted 17/26 native drafts and retained nine conservative fallbacks; its independent human
review was pending. The [J status](D:/PersianASR/docs/C1_2J_STATUS.json) also records pending
independent evaluation. These are historical findings, not new quality results from A.

The checked-out source is an editable `persianasr` 0.9.0 installation in Python 3.12.14.
Both `.venv312` and `.venv-verify` exist. This demonstration used `.venv312`, with its installed
accelerated ASR dependencies. No environment, runtime, model or dependency was downloaded or
installed. The checkout contains substantial pre-existing staged research/test material; no
Git reset, cleanup, commit or historical-data migration was performed. Imports resolve to
`D:\PersianASR\src\persianasr`, rather than the older `build/lib` copies.

## Architecture and entry points

| Component | Actual entry point / implementation | Responsibility and integration boundary |
|---|---|---|
| Local launch | [start-studio.cmd](D:/PersianASR/start-studio.cmd), [studio_launcher.py](D:/PersianASR/src/persianasr/studio_launcher.py) `main/preflight`; [cli.py](D:/PersianASR/src/persianasr/cli.py) `main`, `studio` command | Launcher selects an installed environment, checks dependencies/assets and invokes existing Studio. The batch entry initially selects `.venv-verify`; launcher selection can choose accelerated `.venv312`. README prose about automatic interpreter fallback is stale; do not assume such fallback. |
| HTTP service and orchestration | [studio.py](D:/PersianASR/src/persianasr/studio.py) `StudioState`, `StudioServer`, `StudioHandler`, `serve` | Loopback-only HTTP, token/origin guards, raw WAV upload, job/history endpoints, one shared inference worker. |
| File ASR | [profiles.py](D:/PersianASR/src/persianasr/profiles.py), [file_routing.py](D:/PersianASR/src/persianasr/file_routing.py), [registry](D:/PersianASR/src/persianasr/registry/__init__.py), [pipeline](D:/PersianASR/src/persianasr/pipeline/__init__.py), [long_audio.py](D:/PersianASR/src/persianasr/pipeline/long_audio.py) | Explicit execution profile, automatic short/long routing, bounded chunks, native backend ownership. [accelerated.py](D:/PersianASR/src/persianasr/backends/accelerated.py) provides faster-whisper/CTranslate2; [whisper.py](D:/PersianASR/src/persianasr/backends/whisper.py) retains the legacy CPU path. |
| Transcript and edits | [transcript.py](D:/PersianASR/src/persianasr/transcript.py), [studio_transcript.py](D:/PersianASR/src/persianasr/studio_transcript.py), [studio_checkpoints.py](D:/PersianASR/src/persianasr/studio_checkpoints.py) | Original result plus versioned regions and separate revisioned region edits. Canonical IDs, text, original timing and durable long-file checkpoints are retained. Whole-text edits lacking region evidence block report analysis. |
| Analysis admission | [studio_meeting_service.py](D:/PersianASR/src/persianasr/studio_meeting_service.py) `configured_service`, `MeetingService.start/run` | Opt-in provider only; rejects concurrent ASR/analysis and streaming service use; unloads ASR on its owning worker before native LLM execution; exposes progress/cancel/failure. |
| Local runtime and analysis | [meeting_local.py](D:/PersianASR/src/persianasr/meeting_local.py) `LocalLLMConfig`, `OwnedLlamaServer`, `LlamaMeetingProvider`; [meeting_facts.py](D:/PersianASR/src/persianasr/meeting_facts.py) `infer_evidence_first/reconcile`; [meeting_synthesis.py](D:/PersianASR/src/persianasr/meeting_synthesis.py) `synthesize` | Pinned local binary/bundle/model integrity checks, bounded context, extraction and decision history, guarded Persian synthesis/audit and conservative fallback. Each owned runtime is terminated after inference. No external LLM API. |
| Validation | [meeting.py](D:/PersianASR/src/persianasr/meeting.py) `analyze`, `verify`, `ReportHistory`; synthesis guards/audit above | Bounded strict JSON, schema, source fingerprints, exact region quotes, explicit owner/deadline evidence, ordered supersession and revision history. Semantic guards and model audit can reject prose. These checks are not human factual proof. |
| Report storage | [studio_meeting.py](D:/PersianASR/src/persianasr/studio_meeting.py) `prepare`, `generate`, `commit`, `update_report`; [studio_storage.py](D:/PersianASR/src/persianasr/studio_storage.py) `StudioStore` | Revision/source conflict checks, reviewed-report regeneration protection and append-only report revisions via bounded atomic file replacement. ASR files are separate. No database or second report store is needed. |
| Studio UI | [studio.html](D:/PersianASR/src/persianasr/studio.html), [studio.js](D:/PersianASR/src/persianasr/studio.js), [workspace.js](D:/PersianASR/src/persianasr/workspace.js), [drafts.js](D:/PersianASR/src/persianasr/drafts.js), [meeting.js](D:/PersianASR/src/persianasr/meeting.js) | Persian upload/history/player, timed-region review and draft saving, report request/poll/cancel, evidence-to-region navigation, structured JSON report edits and reopen. Existing Live controls remain disabled in this run. |

The actual HTTP path is:

1. `POST /api/jobs?profile=turbo-gpu-strict&mode=auto` with PCM WAV bytes.
2. `GET /api/jobs/{id}`, `/transcript`, `/region-draft`; `PUT /region-draft` saves edits.
3. `POST /api/jobs/{id}/meeting-report` admits analysis; `GET /meeting-analysis` polls it.
4. `GET /meeting-report` returns report, source regions, source-change state and availability.
5. `PUT /meeting-report` appends a validated revision with the supplied current revision/fingerprint.

All of these job subpaths are under `/api/jobs/{id}`. Browser requests use the existing
per-server token. No new API routes were introduced.

Files in the isolated `data/{job-id}` include `input.wav`, `status.json`, `execution.json`,
`routing*.json`, `transcript.v1.json`, `region-draft.v1.json`, `checkpoints.v1/`, `exports/`,
and `meeting-report.v1.json`. Report history contains both the bound source snapshot and
every committed report revision. Original ASR output remains available separately from edits.

## Implemented / missing matrix

| User capability | Before A | Evidence after A / remaining limit |
|---|---|---|
| Upload recorded Persian audio | Implemented | Fresh browser upload passed; PCM WAV only. MP3/M4A need separate existing audio preparation. |
| Real transcription | Implemented, local assets present | Fresh strict Turbo CUDA run passed; no CPU fallback. This does not measure WER. |
| Review audio and transcript; save draft | Implemented | Player, all 24 region editors and title/draft save exercised. Segment/whole-text edit guards covered by regressions. |
| Generate a report in normal Studio | Intentionally disabled | Still disabled; default restart rejects generation with HTTP 503. |
| Generate a development report in the same UI | Existing opt-in route; preparation scattered among phase diagnostics | Small launcher prepares a fresh isolated configuration using the proven I/G profile and existing Studio. Native run committed a conservative fallback, not accepted generated prose. |
| Processing/failure visibility | ASR/chunk UI, analysis poll, fallback/review labels existed | Analysis stages now have Persian names; same-process job reopen retains a failed/cancelled task's specific diagnostic. Task state itself remains in memory. |
| Inspect source evidence | Implemented | Clicking an actual report citation focused `segment-edit-0` with the matching original quote. |
| Edit/save/reopen report | Implemented structured JSON editor | Invalid JSON visibly rejected. Agent storage-test note saved as revision 2, marked `edited`, reopened in browser and after server restart. It is not a human review. |
| Preserve decisions/actions/history | Implemented | No extraction or reconciliation code changed. Demo has zero decisions/actions; positive/revised/cancelled cases rely on existing automated tests and I evidence, not this audio. |
| Independent Persian quality acceptance | Pending | Still pending. The demo's fluent-prose attempts were rejected. No human judgments entered or changed. |
| Representative multi-speaker meeting acceptance | Unverified | Existing sample is a single-speaker software test. Diarization is not supplied; no new recording was acquired. |

**Answer to the workflow question:** an ordinary launch cannot generate reports while the
production gate is closed. An explicit isolated development launch can perform the entire
technical sequence in one Studio UI, including a safe fallback and manual editing. A reliably
accepted, human-validated abstractive meeting summary is still a blocker to production.

## Small changes made

- Added [demo_meeting_mvp.py](D:/PersianASR/scripts/demo_meeting_mvp.py). It reads the existing
  frozen I/G provider profile, checks its bounded evidence-first configuration, and writes
  only a **new** directory under `outputs`. It refuses existing directories or paths outside
  that root. Only the diagnostic destination changes in the copied provider. `--serve`
  performs the existing launcher preflight and starts the existing CLI/Studio.
- Updated `meeting.js` to display readable analysis stages, retain a failed/cancelled task's
  error when reopening the job during the same server session, and reset cancel availability
  from actual task state. Existing fallback banners, evidence links and manual editing remain.
- Added three launcher isolation tests and two JavaScript visibility regressions. Test provider
  fixtures do not execute models or require local weights in CI.

No ASR, extraction, synthesis, validator, report schema, resource policy, production config,
Live or diarization implementation was changed. Diagnostic observer/finalizer files under
the new `external-assets/diagnostics/c13a` directory are phase evidence helpers, not a second
processing pipeline. Prior phase runners were read but not rerun: some write fixed historical
diagnostic destinations or reuse completed ASR instead of performing a fresh upload.

## Reproducible local demo

Run PowerShell from the repository root. This assumes the currently installed `.venv312`,
ASR bundle, Qwen weights, native runtime and I/G profile remain available. Missing assets,
dependency/preflight failures, a busy GPU or failed integrity verification must stop the
demo; do not install/download substitutes or switch devices silently.

```powershell
Set-Location D:\PersianASR
$demoDirectory = 'outputs/c13a-demo-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
& .\.venv312\Scripts\python.exe -m scripts.demo_meeting_mvp --directory $demoDirectory --port 18765 --serve
```

Open `http://127.0.0.1:18765`. Do not point this run at `outputs/studio-data` or a prior phase
store. The helper refuses reuse; choose another fresh directory for another complete run.
It can also prepare without serving by omitting `--serve`.

1. Select an authorized local PCM WAV. The actual A test used the previously authorized
   software-test recording at
   `D:\PersianASR\outputs\studio-data\437ba8f3-6be2-44fb-bd0c-c9dd4245856a\input.wav`.
   It is 122.021333 seconds, mono 48 kHz, 16-bit, 11,714,092 bytes. Do not describe it as a
   representative multi-speaker meeting or use `examples/sample.wav` (a tone) as speech proof.
2. Click **تبدیل صدا به متن**. Verify completed status and actual `cuda int8_float16`,
   `turbo-gpu-strict`, and `fallback: false`. Inspect/listen to source regions. Save any
   transcript corrections as region edits and wait for **ذخیره‌شده** before analysis.
   Whole-text unaligned changes are intentionally blocked as report evidence.
3. Click **تولید خلاصه**. Observe ASR release, model load, fact extraction and synthesis/check
   stages. Do not start ASR/Live or another LLM. A loading stage can take time; analysis
   cancellation is available. Do not assume a task marked completed has accepted prose.
4. Read the report, review status, fallback banner and **یادداشت‌ها و محدودیت‌های تحلیل**.
   If synthesis fails validation, retain the conservative report and review its source.
   An inference/admission/resource failure is an error, not a successful model draft.
5. Click an evidence quote; confirm the corresponding transcript region gains focus. Use
   the existing audio controls to review it. Evidence identity does not prove semantic truth.
6. Use the existing JSON editor to make a reversible test edit. Preserve source/revision,
   finding and evidence fields; use `review_status: "edited"`, not `"reviewed"` for agent QA.
   Save **ذخیرهٔ بازبینی**, then reload. Invalid JSON/conflicts must remain visible and must
   leave the prior committed report intact. Do not use a storage-test edit as a reference answer.
7. Stop with Ctrl+C when idle. Reopen the same **new demo** data with normal disabled defaults:

```powershell
# In the same PowerShell session, after stopping the demo:
& .\.venv312\Scripts\python.exe -m persianasr studio --config configs/whisper-long-cpu.json --output "$demoDirectory/data" --port 18765
```

Confirm the report and edit remain and the generation button is disabled. Stop this server
when finished. To resume this isolated development opt-in deliberately, use its generated
`studio-development.json` with the same existing CLI; do not copy it into normal configs.

The actual run directory was `D:\PersianASR\outputs\c13a-demo-20261117`, job
`4bf9db66-30ae-4731-9459-fb58041da216`. Data and diagnostics were retained. No microphone
permission, Live service or new consented meeting acquisition was needed for this test.

## Measured native result and conservative rejection

The copied runtime profile remains Qwen3-4B Q4_K_M, model SHA-256
`7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`, official repository
revision `bc640142c66e1fdd12af0bd68f40445458f3869b`. The existing llama.cpp binary logged
build **12244 / d5bbcd1f3**, Clang 20.1.8 Windows x86_64. Integrity verification is still
performed by the existing adapter before starting it.

Settings: context 4096, extraction output 768, safety 128, synthesis output 1024,
temperature 0, seed 42, `mmap=false`, `cache_ram_mib=0`, KV GPU offload, CUDA0 / 37 layers,
batch 128 / microbatch 64, `--parallel 1`, `--fit off`, one owned native process, no thinking,
evidence-first pipeline and unchanged 1800-second total timeout. The shared Studio executor
has one worker. ASR unload precedes LLM startup; registered ASR models were unloaded at
the observed LLM stages. A duplicate analysis request during synthesis returned HTTP 409.
An additional malformed ASR probe returned HTTP 415 at media-type validation; it does not
prove the native ASR admission guard. That guard is covered by existing automated tests.

| Measurement | Observed value / scope |
|---|---|
| ASR duration | 8.504386 seconds, stored core inference processing; excludes upload/model loading/orchestration |
| ASR coverage | 7/7 durable chunks; 24/24 canonical regions |
| LLM/provider duration | 59.766 seconds, extraction plus rejected synthesis and fallback |
| Native model loading | 10.563 seconds |
| Prompt evaluation / token generation | 4.286774 / 44.484294 seconds |
| Actual GPU layer placement | 37/37 confirmed by runtime log |
| Minimum available system RAM during native run | 2,983,714,816 bytes = 2.779 GiB; above unchanged 2 GiB requirement |
| Peak whole-device VRAM | 3148 MiB; below unchanged 3584 MiB budget |
| Peak native working set / private bytes | 776,585,216 / 4,039,454,720 bytes; private allocation is not resident physical RAM |
| Generated prose accepted / conservative fallbacks | 0 / 1 |
| Report versions after edit | 2; original revision unchanged; final `edited`, `edited_needs_review` |
| Decisions / actions in this sample | 0 / 0; no positive precision/recall inference is warranted |

These are sampled measurements from **one** native run, not a new repeated hardware
feasibility certification. The native sampler targets 200 ms; separate system observation
targets 250 ms but is interrupted by HTTP/inventory reads. Do not use post-cleanup RAM alone
as acceptance evidence. The existing 256 MiB emergency stop is distinct from the 2 GiB
acceptance threshold; neither was changed. Existing evidence-first code may preserve a
review-only result with a resource-failure warning; such a result must not pass resource
acceptance. This run's native samples passed the 2 GiB/VRAM gates.

The actual native log confirms `load_mode = none`, `n_ctx = 4096`, batch/microbatch
128/64, CUDA KV layers, 37/37 model layers, one slot and disabled prompt cache. Thus the
copied no-mmap/zero-cache configuration is reflected in runtime observations. There were 258 native
RAM samples; the separate system observer's minimum was 2.783 GiB.

The first synthesis attempt reached its output limit. The second lost explicit uncertainty,
omitted source topics `g0,g1,g14,g17,g8,g9`, and omitted required source numbers `100,3600,6`.
The validator rejected both; no check was weakened. The final fallback kept source quotes
and remained `needs_review`. Raw rejected content and completion diagnostics remain in
the new run's native `*-facts.json`, independently of the later agent-edited report.

## Test and preservation evidence

```powershell
& .\.venv312\Scripts\python.exe -m pytest -q --basetemp=.test-temp/c13a-python-final
& .\.venv312\Scripts\python.exe -m pytest -q -m runtime --basetemp=.test-temp/c13a-runtime
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs tests/studio_meeting.test.cjs tests/studio_workspace.test.cjs
& .\.venv312\Scripts\python.exe -m ruff check src tests scripts
& .\.venv312\Scripts\python.exe -m ruff format --check scripts/demo_meeting_mvp.py tests/unit/test_meeting_mvp_demo.py
& .\.venv312\Scripts\python.exe -m pip check
```

Use another fresh `--basetemp` name for reruns if preserving previous test outputs matters.
The native default/optional tests ran separately from the measured model workflow.

| Check | Result |
|---|---|
| Complete ordinary Python suite | **701 passed, 11 deselected**, 87.83 seconds |
| Optional installed runtime mechanics | **7 passed, 705 deselected**, 15.84 seconds; includes local untrained Whisper, PCM/downmix and bundled VAD mechanics; no new model download or Live implementation |
| JavaScript suite | **128 passed**, 0 failures, 1379.484 ms |
| Focused new launcher tests | 3 passed; included in 701 |
| Meeting UI tests | 11 passed; included in 128 |
| Ruff / new Python formatting / dependency consistency | Passed |
| Native real ASR and Qwen run | Fresh real upload/ASR and local analysis completed; fallback counted separately above |
| Original ASR artifacts in new job | All 18 pre-report files unchanged |
| Existing configuration/transcript/report/review evidence | **7363 frozen files unchanged**, zero missing/modified |
| Report validation / history | Both revisions validate with bound source/evidence; decisions, actions and findings unchanged by edit |
| Reopen under normal defaults | Revision 2 retained; generation unavailable; POST generation returns HTTP 503 |
| Independent human acceptance | **Pending** |

Evidence directory: `D:\PersianASR\external-assets\diagnostics\c13a`.
Key files: `demo-acceptance.json`, `preservation-before.json`,
`preservation-verification.json`, `new-asr-artifacts-before-report.json`,
`report-edit-verification.json`, `restart-verification.json`, `system-timeline.json`,
`observed-events.json`, `native-admission-check.json`, `python-tests-final.txt`,
`runtime-tests.txt`, `javascript-tests.txt`, `ruff.txt` and the two saved report snapshots.
The preservation manifest covers pre-existing JSON/JSONL/CSV in normal configs, output
stores and earlier diagnostic directories, plus the I report/status and config source. It
does not claim to hash every weight, audio file or source file. Native model/runtime bytes
are separately checked by the adapter; the source recording was also copied without edits.

Initial restricted runs could not make local socket connections and were stopped, not
counted as passing. Rerunning with permitted local/native access produced the results above.
The read-only observer used a three-second HTTP timeout; ASR initialization held registry
state longer than that, causing observer timeouts and server client-abort tracebacks. The
UI and actual job completed. Those gaps remain in the timeline rather than being filled
with invented samples. This responsiveness limitation is separate from inference quality.

Screenshot: the actual edited report reopened under normal generation-disabled defaults:

![Saved report reopened with generation disabled](D:/PersianASR/external-assets/diagnostics/c13a/studio-reopened-generation-disabled.jpg)

## Blockers and next three prioritized tasks

The integrated **technical development demonstration is complete**. Production remains
blocked by independent human review and known synthesis failures; one sampled memory pass
does not remove G's conditional-feasibility limitation. The sample does not establish
performance or factual quality on a real multi-speaker meeting. Report editing remains the
existing structured JSON interface, not a new polished report editor. Analysis task/error
state survives same-process navigation but is not persisted across server restart; report
and transcript revisions are persisted. No claim of end-to-end autonomous factual validation
is made.

1. **Complete the existing J independent Persian review** with two actual reviewers and
   adjudication. Keep accepted drafts and fallbacks separate; do not approve production
   from the test counts or this agent's storage edit.
2. **Run the J consented real-meeting protocol through this same Studio workflow**, with
   reviewed ASR references, genuine decisions/actions and source-grounded report judgments.
   Measure ASR-to-report error propagation and resource checkpoints on representative files.
3. **Address measured operational gaps with evidence before release:** repeat combined
   ASR/LLM runs under comparable Windows loads, exercise interruption/restart, and investigate
   initialization status responsiveness and durable analysis-failure recovery. Reuse the
   existing worker/report store; preserve the same thresholds and fail-closed production gate.

Stop after C1.3A. No subsequent implementation phase was started.
