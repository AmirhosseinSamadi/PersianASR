Current v0.8.5 Studio presentation: `studio.html` supplies semantic RTL structure, `studio.css`
defines the offline light theme/responsive components, and `studio.js` coordinates the existing
API, recorder and drafts. `recorder.js`, `capture-worklet.js` and `drafts.js` keep their capture
and revision contracts. A bounded, token/origin/Host-protected `GET /api/jobs/{id}/audio` reads
only completed jobs' retained `input.wav`; the browser uses a revocable Blob URL for native
playback, so tokens do not enter media URLs. The input preview and selected-job player are
separate; serial checks reject stale audio responses. No waveform, synchronization or range
streaming is promised. See the v0.8.5 engineering report for evidence and limits.

Persistent Studio additions: `StudioStore` owns one local output root, validates bounded
snapshots on startup, marks unfinished work interrupted and preserves unreadable records. Drafts
are separate revision-checked files; the original transcription/export contracts are unchanged.
Cancellation uses an Event checked outside backend calls and between long-audio chunks; it does
not interrupt a leased model or resume unfinished generation. Existing benchmark/scoring paths
remain reusable. See `STUDIO_RELIABILITY.md` for boundaries and evidence.

# Architecture and decisions

Current v0.8.2 path: local Studio or CLI -> validated config/PCM WAV -> lazy registry lease ->
mock or pinned Whisper -> raw/display result -> alignment-aware exports. The benchmark runner
reuses dataset validation, this same pipeline and the existing offline scorer, adding experiment
contracts, durable failure records, coverage, provenance and compatible saved-result comparison.
It preloads one registry model, processes manifest order sequentially and unloads on exit; it does
not hold an outer inference lease or duplicate metric algorithms. See `BENCHMARK.md` for precise
timing boundaries and artifact schemas. Whisper loading requires a packaged independent asset
reference; see `MODEL_ASSET_TRUST.md` and `../SECURITY.md`.
Milestone/status statements below are historical, not the current feature inventory.

0.6 update: explicit long mode reuses the decoded-PCM pipeline, partitions source frames without
overlap, shifts valid segments to source time and preserves every local result in a validated sidecar.
Source byte/duration and chunk-call budgets apply before inference. A failed chunk aborts the merged
job, and missing text alignment withholds whole merged SRT. See `LONG_AUDIO.md` for current limits;
fixed cuts are not VAD/context-aware segmentation or a streaming decoder. The milestone/status
statements below describe earlier historical implementation snapshots.

Status: Milestones 0 and 1. Local Python library and CLI; simulation only.

Historical foundation decisions below remain applicable. Version 0.2 adds a local Whisper adapter,
schema 1.1 provenance, optional waveform conversion and alignment-aware default exports. Weights are
intentionally absent and real inference remains unvalidated; see `MILESTONE_2_PROGRESS.md`.

Version 0.3 adds standalone saved-text evaluation (`OFFLINE_EVALUATION.md`); 0.4 adds explicit local
audio inspection/preparation (`AUDIO_PREPARATION.md`). These do not change ASR capability claims.
Preparation retains original-file provenance in its sidecar and leaves the core decoder WAV-only.

Version 0.5 adds local dataset bundling/audits (`DATASET_TOOLS.md`) and a shared exact-PCM fingerprint.
Evaluation reuses the strict manifest reader; only its explicit audio-verification mode opens files
and checks their PCM identity. Dataset tools do not depend on optional inference or audio libraries.

```text
CLI / future Studio API / future Lab runner
                     |
     TranscriptionPipeline + AppConfig
       decode bounded PCM WAV -> registry lease
       -> capability validation -> backend inference
       -> display normalization -> validated result
                     |
                 TXT / JSON / SRT

Independent: text policies, WER/CER edit counts, RTF, doctor
```

1. **One source-layout Python package.** Shared contracts avoid divergence between future Studio
   and Lab. No FastAPI, frontend, Redis, Celery, Torch, or NeMo installation in M1.
2. **Decoded-audio interface.** Backends consume immutable `DecodedAudio` metadata and PCM bytes,
   rather than reopening paths. Decode once, preserve original channels/rate/width, and let a future
   adapter explicitly convert to its required representation. Real adapters are not implemented.
3. **Strict contracts.** Pydantic rejects unknown keys, coercible strings, nonfinite numbers,
   invalid durations, out-of-bounds/overlapping segments, and unknown speakers. Instances are frozen
   and nested instances are revalidated. M1 uses a nonoverlapping transcript sequence; an eventual
   overlapping diarization branch needs its own interval contract. UUIDs are generated internally.
4. **Capability honesty.** Unsupported language/device/word times/beam size/VAD/diarization fail.
   The mock exposes simulated segment times only. No confidence values or invented word times.
5. **Registry lifecycle.** Factories are lazy, identities checked, and duplicate loads prevented.
   A global bounded semaphore defaults to one active inference lease; per-backend locks protect
   non-thread-safe instances. Unload waits for leases. Initialization errors attempt cleanup;
   failed cleanup retains a quarantined instance so explicit unload can retry. No automatic retry
   or model/device fallback. Direct `load()` is for inspection; inference consumers must use `lease()`.
   Different heavyweight models can remain cached; explicitly unload between real-model runs to
   control cumulative memory. Residency budgeting is future work.
6. **Text provenance.** Raw text is never normalized. Display and evaluation policies are separate;
   default NFC preserves digits and ZWNJ. Basic normalization changes Yeh/Kaf/whitespace and Persian
   punctuation spacing. Semantic restoration is absent. Edited fields are separate and exporters
   use them only when requested. Whole-text edits cannot provide aligned SRT segment edits.
7. **Error boundaries and privacy.** Public exceptions distinguish audio/capability/backend failures.
   Standard logging carries stage names and IDs with structured `extra` fields, never PCM or text.
   The CLI is local, accepts explicit local paths, and executes no user-supplied shell commands.
   No upload service, credentials, telemetry, or network inference exists. CLI output cleanup is
   manual; future API uploads need generated paths and retention/deletion policy.
8. **Exports.** UTF-8 TXT/JSON/SRT, UUID filenames, exclusive creation to avoid overwriting existing
   results. All formats render before writing; filesystem failures can still leave partial files.
   SRT requires real supplied segment intervals (simulated intervals remain visibly labeled).
   JSON preserves all raw, display and edited fields. Empty silence yields empty SRT.
9. **Evaluation semantics.** Counts use deterministic Levenshtein; corpus rates sum counts, never
   average sample rates. WER uses whitespace-delimited tokens; CER includes spaces and ZWNJ.
   Empty-reference/nonempty-prediction rates are undefined (`null`) with insertion counts retained.
   Simulated results are rejected by result scoring. No research performance can be inferred from
   mock timings. Timing excludes export and includes queue/load/decode in end-to-end duration.

## Deferred explicitly

First real adapter and genuine Persian speech test (M2); multi-model compatibility (M3);
manifest runner, experiment provenance and error analysis (M4); API/jobs/storage/RTL Studio (M5);
VAD, segmentation/assembly/deduplication, alignment and diarization (M6). Their interfaces do not
constitute implementations. Physical execution location is independent of the shared data contract;
no remote transport is implemented in this release.


## v0.9.0 optional live extension

See [streaming architecture](STREAMING_ARCHITECTURE.md), [protocol 1.0](WEBSOCKET_PROTOCOL.md),
[Windows setup](GPU_SETUP.md), and [measured acceptance](V0.9.0_BENCHMARK.md).
Existing HTTP routes, default CPU upload/recording and storage contracts remain. Live is disabled by default.
