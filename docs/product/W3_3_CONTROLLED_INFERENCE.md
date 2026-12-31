# PersianASR W3.3 Controlled Inference and Provider Replay

**Scope · deterministic replay through the existing local provider.** Three authored Persian scenarios exercised typed extraction and W1 assembly. One replayed output was written through the existing W1 store in an isolated Studio job and read through the W2 production endpoint after restart. Ordinary production generation remains disabled. This milestone did not start llama.cpp or run Qwen. [W3.2 acceptance](W3_2_ACCEPTANCE.json) · [W3 architecture](W3_ENGINE_ARCHITECTURE.md) · [Machine-readable result](W3_3_ACCEPTANCE.json)

## Execution path

1. The caller passes the authoritative `AnalysisInput` snapshot, W1 overview and presentation, and expected report UUID, revision and timestamp. The provider validates the snapshot as W1, recomputes its identity and records the four source identity fields.
2. `LlamaMeetingProvider.infer_canonical` uses the existing runtime context manager and `OwnedLlamaServer.prompt`, `token_count` and `complete`. Both evidence-first lanes use the extracted `fit_evidence_batch` helper to halve source-ordered batches until the applied-template tokens, output reserve and safety reserve fit. The legacy lane keeps its original prompt, size calculation, response format and reducer.
3. The typed lane preserves the existing per-anchor continuation region preparation and sends a bounded context of up to two neighboring regions on each side plus any prepared continuation refs. Context is supplied as canonical IDs, text and original timing values. A batch's region ownership and authorized context originate with the host, and a region appearing as context earns no processing credit. The typed envelope's minimum possible response must fit the budget. The actual output uses the existing configured prediction limit and hard limit/truncation check. Canonical IDs are sent verbatim for this milestone.
4. `BatchResponse` echoes the source identity and batch number and returns exactly one outcome for each owned region. The completion uses the typed JSON schema and the host checks strict JSON, source equality and exact ownership. The host builds `ExtractionBatch` with its own context IDs.
5. After all batches finish and resource checks pass, conversion rejects exact duplicate candidates and runs `assemble_report`. W3.2 checks local scope and exact quotes, retains typed fact relationships, verifies evidence-composed recap and presentation, and constructs a W1 record marked `needs_review`. Fact and relationship validation uses the existing W1 rules. The legacy characterization tests separately exercise `analyze`, cue classification and `reconcile` on the existing legacy path.
6. The replay harness returns scripted transport responses to `OwnedLlamaServer`. It exercises the real template, tokenizer request and completion methods while substituting their lower-level `request` responses, runtime lifetime and telemetry. The fake tokenizer controls size decisions and the completion captures the actual requested schema. The prototype verifies the Python provider boundary. The socket transport, GGUF parsing, native tokenizer, generated tokens and allocator behavior remain outside replay evidence. [Batch planner](../../src/persianasr/meeting_facts.py#L355) · [Provider and runtime](../../src/persianasr/meeting_local.py#L366) · [Typed orchestration](../../src/persianasr/meeting_inference.py) · [Replay transport](../../tests/meeting_replay_fixture.py)

Both W3.2 Persian cases use independently stored expected W1 facts and states. They replay in three batches (4/4/1) and four batches (4/4/4/1), including a split approval, supersession, conditional decision and action, an unknown owner/deadline, untimed evidence, open and resolved questions, and a grounded abstention. A third authored case adds colloquial speech, mixed Persian-English QA and PDF terminology, a repeated commitment recorded under one fact with both sources, and instruction-like transcript text. Its initially oversized eight-anchor plan shrinks to two four-anchor batches. Matching outputs across repeated execution verify deterministic fixture replay. [W3.2 inputs](../../tests/fixtures/meeting-adapter-positive.fa.json) · [W3.3 authored case and failure vectors](../../tests/fixtures/meeting-provider-replay.fa.json) · [Focused tests](../../tests/unit/test_meeting_inference.py)

## Recovery and persistence

| Condition | Outcome |
|---|---|
| Malformed structured output | A single retry uses the same bounded prompt and batch. Each request, failure and retry is recorded. Exhaustion returns the existing `malformed_extraction` error. |
| Truncation, completion limit, transport/runtime failure or response missing from the replay | Stop the attempt and leave conversion unattempted. The existing completion guard rejects marked truncation. No fallback promotes the processed prefix into a report. |
| Incorrect fingerprint/revision, wrong batch or missing/repeated owner outcomes | Fail the batch with `source_mismatch` or `incomplete_coverage`. A repeated context region or an already completed prefix cannot supply missing coverage. |
| Wrong quote, foreign region or genuine region outside authorized context | Complete receipt accounting may be available, but final W3.2 grounding rejects the canonical conversion as `invalid_evidence`. This phase buffers bounded batch results until final W1 assembly. |
| Duplicate candidate or incompatible graph | Exact duplicate cited content is rejected even with a different ID. W1 also rejects repeated IDs, invalid predecessor/answer relations and explicit conflicts between two active decisions. Genuinely separate claims keep their distinct evidence. |
| Cancellation, deadline or resource failure | Stop without conversion. The test simulates cancellation after a response and verifies runtime cleanup. Injected missing RAM and one byte below 2 GiB reject the run. The real runtime's preflight, watchdog and cleanup remain unchanged, and the typed path requires qualifying measurements after each runtime cycle and uses the existing 3584 MiB peak GPU limit. These replay measurements are synthetic. |
| Changed source, concurrent review or failed append | The isolated integration harness reuses W1 preconditions, locks, history and review checks when calling the existing atomic append. Source edits and approval during replay block replacement. An injected error at file replacement leaves the previous report bytes intact. A missing response leaves the append unattempted. |

The production provider entry point returns an **uncommitted** W1 record. The integration harness is the only new caller into existing persistence. It uses temporary storage and ordinary W1/W2 reads. The positive test reopens the sidecar after restart and resolves the saved quote, and the failure tests check previous report or newly reviewed bytes. W3.4 remains responsible for a guarded generated-report worker path with production admission and cancellation/commit semantics. [Studio read and append](../../src/persianasr/studio_intelligence.py#L126) · [Version protections](../../src/persianasr/meeting_intelligence_history.py#L160) · [Replay integration](../../tests/integration/test_studio_meeting_inference.py)

## Known semantic behavior

| Replay characterization | Result |
|---|---|
| Generic «لازم است» marked as a task | **Known weakness.** Legacy cue/model agreement produces a supported task although a personal commitment is absent. The typed lane accepts upstream W1 classification and cannot detect an equivalent unlabeled mistake by quote validation alone. |
| Proposal marked as decision | **Rejected safely in the tested legacy path.** Cue disagreement retains the contradicted finding and no confirmed decision is returned. A typed proposal with compatible state remains a proposal. |
| Two unrelated-to-the-graph, contradictory approvals | **Known weakness.** The legacy reconciler retains both as supported if the contradiction has no explicit lifecycle link. Typed W1 rejects an explicit active-to-active conflict. It cannot infer an unmarked semantic conflict. |
| Authored explicit replacement across batches | **Correctly preserved.** The current replacement and historical predecessor appear in distinct W1 projections with the source relationship intact. |

Replay tests use authored classifications and expected facts. Accurate quotation, correct schema and stable ordering establish traceability and contract behavior. Independent Persian review and measured native output quality remain pending. [W3.1 probe](W3_ENGINE_AUDIT.md#confirmed-gaps-and-decisions) · [Existing reconciliation](../../src/persianasr/meeting_facts.py#L166) · [Independent evaluation protocol](../C1_2J_EVALUATION_PROTOCOL.md)

## Trust boundary and diagnostics

Only trusted code supplies the system message, configuration, controlled endpoint names, output schema and persistence inputs. The replay test places an instruction-like source phrase inside the user JSON and blocks host file opens, new processes and HTTP connections for the isolated inference call. The phrase cannot change settings, identity or report contents in this run. An extra instruction field in a response is rejected by the strict schema. Native template handling of adversarial role markers and model susceptibility still require later qualification. [Prompt assembly](../../src/persianasr/meeting_local.py#L366) · [Trust regression](../../tests/unit/test_meeting_inference.py)

The typed provider records source identity, total regions, fitted and processed batch counts, received anchor count, per-response outcome, retries, final conversion status and a stable failure category. Processed anchors are accepted receipts. Canonical assembly separately verifies grounding and completeness. The provider records persistence as `not_attempted`. The isolated harness records `committed` or `failed` after the atomic store action. Metrics keep transcript text, raw responses and prompts out of progress records. Older experimental diagnostics remain separate. [Provider diagnostics](../../src/persianasr/meeting_inference.py) · [Existing resource policy](../RELEASE_QUALIFICATION_REPORT.md#L23)

## Acceptance results

**W3.3 · PASS for deterministic provider replay.**

| Check | Result |
|---|---|
| Focused Python | 32 passed, zero failed, skipped or deselected. Includes three positive Persian replay scenarios, 16 authored failure vectors, three legacy characterization cases and five Studio integration scenarios. |
| Full feasible Python | 850 passed, zero failed, two skipped because FFmpeg and ffprobe were unavailable, and two deselected for native GPU and pretrained Persian ASR. |
| Studio JavaScript | 138 passed in all seven suites, zero failed, skipped or cancelled. |
| Static checks | Ruff lint, format for 151 files, dependency consistency and Git whitespace passed. Git reported Windows line-ending notices on existing changes. |

The tests used the production HTTP read path with synthetic job storage. There was no browser rerun or native LLM execution. [Exact acceptance record](W3_3_ACCEPTANCE.json)

## Remaining integration and next task

Use W3.4 to add one guarded internal generated-report worker integration using the existing ASR/LLM exclusion, W1 lock, source/revision comparison and reviewed protection. Keep replay as the acceptance driver for the first worker slice and test cancellation before commit, restart and write failure without changing the default generation gate. Native model measurements, typed prompt/token fit on real outputs, model-level grounding and independent Persian semantic qualification remain separate. [W3 plan](W3_IMPLEMENTATION_PLAN.md)
