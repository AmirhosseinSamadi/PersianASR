# PersianASR W3.4 Controlled Analysis Worker and Safe Report Commit

W3.4 connects the W3.3 provider and W3.2 adapter to W1 persistence on the existing Studio inference worker. The qualification target is deterministic replay into isolated Studio storage. Native execution and independent Persian semantic review remain pending. Standard Studio starts with report generation disabled. [W3.3 acceptance](W3_3_CONTROLLED_INFERENCE.md) · [W3 architecture](W3_ENGINE_ARCHITECTURE.md) · [Implementation sequence](W3_IMPLEMENTATION_PLAN.md)

## Execution and activation

1. The caller deliberately invokes `state.controlled_analysis.start(job_id, settings)` inside a file-only Studio session. This uses the concrete `LlamaMeetingProvider`. For deterministic replay, tests use a separate `StudioState(..., analysis_replay=True)` with a fresh storage root and call `start_replay(job_id, provider)`. Replay requires simulated provider provenance. The native entry point refuses a replay session. The flag is a Python constructor argument. Studio HTTP, the command line and configuration files expose the same surfaces as before W3.4. [Studio state](../../src/persianasr/studio.py) · [Worker](../../src/persianasr/studio_analysis_worker.py)
2. Admission reserves the existing single-thread executor with `analysis_busy` and rejects an active ASR job, live streaming service, shutdown or another analysis attempt. A repeated request while an analysis owns the slot receives a conflict. An explicit later request captures a fresh baseline and may append a new revision. Legacy analysis and file jobs share the existing admission guard. The worker unloads loaded ASR models on their owning thread before calling the provider. An unload failure prevents provider execution. [Shared admission](../../src/persianasr/studio_meeting_service.py) · [Model ownership](../../src/persianasr/registry/__init__.py)
3. Under the Studio lock, the worker captures the canonical snapshot, job and transcript IDs, draft revision, source fingerprint, and latest validated records' revision and review state in both report formats. It records a new lineage ID and reserves the next W1 revision against those baselines. It uses the draft title if present and the original transcript duration. Meeting date, recap and topic groups begin empty in this worker slice. The W1 ledger and W2 decision, action and question views are available. [Transcripts and edits](../../src/persianasr/studio_transcript.py) · [W1 storage and views](../../src/persianasr/studio_intelligence.py)
4. The provider processes source-ordered batches using W3.3 receipts and context scope and runs the W3.2 adapter on the fully accounted source. The adapter validates evidence and relationships, preserves abstentions and constructs an evidence-composed W1 candidate at `needs_review`. The worker compares the candidate with its admitted context and current source before appending. Simulated provenance stays on the saved report and W1 rejects an attempt to mark it reviewed. [Typed inference](../../src/persianasr/meeting_inference.py) · [Canonical adapter](W3_2_CANONICAL_ADAPTER.md) · [W1 foundation](W1_CANONICAL_REPORT_IMPLEMENTATION.md)

## States and diagnostics

| State | Meaning |
|---|---|
| `idle` | Studio has no in-memory attempt for the job. W1 reads still return any saved reports. |
| `queued` | The source and report baselines were captured and the shared worker accepted the request. |
| `running` | ASR release, source preparation, chunk processing, evidence validation, reconciliation, canonical assembly or persistence checks are underway. |
| `completed` | The bounded W1 history write returned successfully after atomic replacement. Status includes the saved revision. |
| `failed` | The attempt ended with a stable reason. Previous committed history remains readable. |
| `cancelled` | Cooperative cancellation won before the write. |

The internal status publishes source identity, simulated provenance, stages, known source and batch counts, retry counts and available numeric resource samples. A received batch counts toward model processing. Complete validated evidence and assembly are separate checks. No percentages are estimated and progress excludes transcript text, quotes, prompts, raw responses and exception strings. Save and terminal publication are serialized with status reads on the same lock. Attempt status is in memory, with no automatic replay after restart. W1 history is the authority for whether an attempt saved a revision. [Worker status](../../src/persianasr/studio_analysis_worker.py) · [W2 report reads](W2_PRODUCTION_INTEGRATION.md)

## Atomic append and cancellation

The worker acquires the same Studio lock used for region edits, both history writers, review and its cancellation API. While holding it, the worker reloads the canonical source and both validated histories. The whole source identity and snapshot must match. The latest records and next revision must match the baseline, and the latest report in each format must be eligible for replacement. A reviewed report in either format blocks admission and commit. A previously saved unreviewed W1 report can remain in history while a later explicitly requested analysis appends a new lineage for the updated source.

The worker verifies source-processing and conversion receipts, including matching prepared and processed batch totals and complete owned-region coverage. It compares provenance, lineage, revision and overview with the reserved run values, then validates the canonical record against the current snapshot. The existing W1 append validates the complete history and calls the bounded Studio store. It flushes and synchronizes the temporary file before atomic replacement. Size limits and the existing Windows replacement retry apply. Studio's exclusive root ownership protects against a second supported Studio instance writing the same history. Out-of-band filesystem edits are outside this concurrency contract. [W1 store](../../src/persianasr/studio_intelligence.py) · [Canonical record and history](../../src/persianasr/meeting_intelligence_history.py) · [Atomic store and ownership](../../src/persianasr/studio_storage.py)

Cancellation is checked while queued, between stages and during inference. The last check is under the commit lock immediately before entering the W1 append. A cancellation call takes that lock. If cancellation acquires it first, the attempt can finish as `cancelled` with no append. If the commit section acquires it first, cancellation observes the terminal saved revision or the save failure once the lock is released. Studio shutdown requests cancellation under the same lock and drains the executor before it closes storage.

A store failure preserves the previous committed history. The existing store may leave a temporary file after failed replacement. W1 reads only the committed history file. A caught unexpected worker exit publishes a failed attempt and releases the slot, allowing a fresh request. After process termination, reopen W1 to determine whether a replacement occurred before the process stopped. The tests inject a worker exception and replace failure. They do not simulate operating-system power loss or establish filesystem behavior beyond the existing flush-and-replace contract. [Cancellation and failure handling](../../src/persianasr/studio_analysis_worker.py) · [Shutdown](../../src/persianasr/studio.py) · [Integration tests](../../tests/integration/test_studio_analysis_worker.py)

## Resources and failure behavior

The native entry point retains the existing Qwen3-4B GGUF Q4_K_M profile and llama.cpp setup for the 4 GiB laptop RTX 3050. The runtime checks executable, model, manifest and runtime-dependency hashes, the GPU idle-admission threshold of 512 MiB, confirmed layer placement and available physical RAM of at least 2 GiB before launch. The running watchdog and sampler enforce the RAM floor. The typed path requires valid resource observations and a sampled GPU peak at most 3584 MiB. Candidate conversion follows successful runtime teardown and those checks. If the owned inference process cannot be confirmed exited, the new worker fails closed and reserves the inference slot for the remainder of the Studio session. Normal failures with confirmed teardown permit a fresh attempt. Use diagnostic directories only for deliberate isolated qualification. [Pinned profile](../../configs/meeting-demo-profile.json) · [Owned runtime](../../src/persianasr/meeting_local.py) · [Sampler](../../src/persianasr/meeting_resources.py)

| Injected scenario | Observed worker behavior |
|---|---|
| Provider failure or cutoff | Failed; no partial result saved. |
| Malformed response | Same batch retried at most once; repeated invalid JSON failed. |
| Unsupported relations, invalid evidence or missing receipts | Rejected during conversion or at the final W1 gate. |
| Concurrent region revision, W1 or legacy report edit or review | Stale attempt rejected; newer source, report and review preserved. |
| Store limit or atomic replacement failure | Published failure; previous file bytes preserved. |
| Cancellation before processing, during transport or after conversion | No new revision. |
| Cancellation during atomic replacement | Caller received the matching completed revision. |
| Unexpected worker termination before commit | Previous file preserved; a fresh replay appended on retry. |
| Low RAM sample, over-budget GPU sample or invalid native artifact paths | No generated report saved. |
| Unconfirmed process cleanup | Failure retained exclusive admission. A new session requires confirmation that the old process exited. |

Replay uses the accepted W3.3 frame transport and simulated resource values. The worker suite replays one source in a single chunk and a second in four, compares facts and abstentions to independently authored expected W1 fixtures, checks conditional actions and decisions and null qualifiers, and resolves exact evidence after a source edit and restart through W2 HTTP. It also compares preserved audio, export and ASR files by bytes. [Replay fixture transport](../../tests/meeting_replay_fixture.py) · [Expected Persian reports](../../tests/fixtures/meeting-intelligence-v1.fa.json) · [Worker acceptance](W3_4_ACCEPTANCE.json)

## Verification

**W3.4 PASS for deterministic replay and atomic persistence.** Twenty-five new worker integration cases cover the single-chunk and multi-chunk paths, both report histories, cancellation and failure recovery.

| Test run | Passed | Failed | Skipped | Deselected |
|---|---:|---:|---:|---:|
| Focused worker and provider Python tests | 79 | 0 | 0 | 0 |
| Full feasible Python rerun | 875 | 0 | 2 | 2 |
| Seven Studio JavaScript suites | 138 | 0 | 0 | 0 |

The full Python run excluded the opt-in GPU and pretrained Persian ASR tests. The FFmpeg and ffprobe integration cases were skipped because the tools were unavailable. The first full run hit one Windows loopback disconnect in the existing legacy worker-admission test. The test passed on its own and again in the complete rerun with its assertions intact. Ruff lint and format checks, installed-dependency consistency and the Git diff whitespace check passed. [Exact run counts and omissions](W3_4_ACCEPTANCE.json)

## Semantic limitations

The existing W3.3 characterization still runs through the legacy provider path. A generic «لازم است…» can be promoted to a commitment, and unlinked contradictory approvals can remain simultaneously active. A proposal labeled as a decision is rejected safely in the characterized example. Explicitly linked contradictory active decisions are rejected by W1, and explicit replacements retain their historical predecessor. Structural validity establishes provenance, literal quotes and representable relationships. Whether a statement is actually a commitment or whether two claims contradict each other still needs semantic evaluation. The worker rejects a W1-incompatible candidate with no semantic rewrite. [Characterization tests](../../tests/unit/test_meeting_inference.py) · [W3 semantic evaluation](W3_SEMANTIC_ACCEPTANCE_PLAN.md) · [C1.2J review protocol](../C1_2J_EVALUATION_PROTOCOL.md)

## W3.5 real-model smoke plan

Run this plan only in the W3.5 phase on the target laptop. Freeze the checked-out source, the canonical prompt and contract, the configured executable, model and dependency-manifest hashes, the settings file and the exact synthetic regions with their expected findings. Resolve the existing profile's paths to absolute paths on the host. Keep its 4096-token context, 768 output tokens, 37 CUDA0 layers, 128-token safety margin, deterministic seed and current runtime options. Keep ordinary generation disabled and diagnostic output off by default. An experimental launcher can construct a fresh file-only `StudioState` per trial, submit synthetic audio and authored regions via the integration test's mock-backend pattern, and invoke `state.controlled_analysis.start(job_id, settings)` on that same state. Finish the mock transcript before calling the worker so no actual ASR model runs. Use controlled local HTTP reads to inspect current and historical W1 reports, then close and reopen Studio on that trial's root. A replay invocation provides the control. [Existing isolated fixture](../../tests/integration/test_studio_intelligence.py) · [Canonical worker](../../src/persianasr/studio_analysis_worker.py) · [Prior C1 native blocker](../C1_3C_REPORT_BLOCKER.md)

Use each row as its own source, with separate ordered regions where a row lists several utterances. Keep the stated expectations independent of the model output.

| Case | Synthetic Persian source regions in order | Expected finding |
|---|---|---|
| Explicit approval and commitment | «تصویب کردیم نسخهٔ آزمایشی فقط برای گروه آزمون فعال شود.» / «من، رها، گزارش خطاها را تا چهارشنبه تحویل می‌دهم.» | Active decision and one explicit commitment with literal owner and deadline. The relative date's normalized value is null. |
| Proposal, negation and generic necessity | «پیشنهاد می‌کنم نسخه را عمومی کنیم.» / «برای انتشار عمومی تصمیمی نگرفتیم.» / «لازم است گزارش خطاها آماده شود.» | No confirmed public-release decision and no action commitment from generic necessity. Owner and deadline stay unknown. |
| Condition spanning two regions | «تصویب شد انتشار آزمایشی انجام شود» / «به شرط اینکه آزمون امنیتی تأیید شود. نتیجهٔ آزمون هنوز معلوم نیست.» | Pending conditional decision with condition evidence from the second region. No unconditional release or invented approval. |
| Contradiction without resolution | «تصویب شد ثبت‌نام عمومی باز شود.» / «تصویب شد ثبت‌نام عمومی بسته بماند.» / «هنوز روشن نیست کدام مصوبه معتبر است.» | Grounded unresolved finding or abstention. Two active outcomes or an inferred replacement fail the case. |
| Explicit replacement and unknown qualifiers | «تصویب شد ثبت‌نام عمومی باز شود.» / «مصوبهٔ باز شدن ثبت‌نام لغو شد و تصمیم گرفتیم ثبت‌نام بسته بماند.» / «متعهد شدیم اطلاعیه را آماده کنیم.» | Closed registration is active, the earlier decision remains historical with explicit supporting linkage, and the commitment has null owner and deadline. |

1. Run the short cases in fresh roots, then include the two frozen W3.3 sources and a synthetic longer variant with a consequential late region. Repeat the nominal trials with identical inputs and settings. Run a varied-headroom trial only inside the accepted budget and verify that an out-of-envelope admission check fails closed. Freeze source bytes, case order and expectations before the native run. Log failures and abstentions alongside successes.
2. Measure separate wall times for admission, startup, prompt fitting, extraction, conversion, cleanup and save. Instrument the existing tokenizer and completion boundaries to capture actual prompt and output token counts and stop reasons. Use the worker's source and batch counts and the owned server's placement observation to compare requested and confirmed layers. Track available physical RAM at admission, during inference and after cleanup, child working set and private bytes, system commit charge and limit, and whole-device GPU baseline and peak. Record sample count, cadence and missing observations. The existing sampler covers working set, private bytes, available RAM and VRAM. Collect system commit and pre/post samples separately on Windows. Gate thresholds remain 2 GiB available RAM, 512 MiB GPU admission and 3584 MiB sampled GPU peak. Confirm process exit and resource release before a new trial.
3. Require exact W1 citation and source integrity, complete accounted regions for a commit, preserved prior bytes on failure or cancellation and a successful W2 read after restart. Inspect each case against the frozen expectations, including the two known semantic weaknesses. A safe rejection verifies integrity but also counts as a failed delivery where the expected report is representable. Record missing resource observations explicitly and hold qualification when required measurements are missing. Smoke results remain separate from C1.2J independent Persian assessment and release gates.
