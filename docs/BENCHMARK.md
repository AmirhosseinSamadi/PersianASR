# Reproducible benchmark engine — v0.8.2

The benchmark runner executes local manifest audio through the existing registry and
`TranscriptionPipeline`, then passes its predictions to the existing offline scorer. It does
not download models or datasets. It does not train or correct a model. Historical pilot results
remain historical until a new measured run and independent rescoring are recorded.

## Commands

Run these commands from the repository root with the prepared Python environment, or replace
`.venv-verify` with your installed environment. Every run needs a **new** output directory.

```powershell
# Included generated tone: checks orchestration, never Persian recognition.
.\.venv-verify\Scripts\python.exe -m persianasr benchmark run --manifest examples/benchmark-manifest.jsonl --descriptor examples/benchmark-dataset.json --config configs/benchmark-mock.json --output outputs/benchmark-tone-A
.\.venv-verify\Scripts\python.exe -m persianasr benchmark report --experiment outputs/benchmark-tone-A
.\.venv-verify\Scripts\python.exe -m persianasr benchmark run --manifest examples/benchmark-manifest.jsonl --descriptor examples/benchmark-dataset.json --config configs/benchmark-mock.json --output outputs/benchmark-tone-B
.\.venv-verify\Scripts\python.exe -m persianasr benchmark compare --experiments outputs/benchmark-tone-A outputs/benchmark-tone-B

# Real evaluation requires prepared local weights and a legitimate dataset bundle.
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
.\.venv-verify\Scripts\python.exe -m persianasr benchmark run --manifest outputs/fleurs-fa-pilot-20261021/dataset/manifest.jsonl --config configs/benchmark-whisper-cpu.json --output outputs/benchmark-fleurs-reproduction
.\.venv-verify\Scripts\python.exe -m persianasr benchmark report --experiment outputs/benchmark-fleurs-reproduction --json

# Independent reuse of the offline scoring entry point. Audio remains in its original bundle.
.\.venv-verify\Scripts\python.exe -m persianasr evaluate --manifest outputs/fleurs-fa-pilot-20261021/dataset/manifest.jsonl --predictions outputs/benchmark-fleurs-reproduction/predictions.json --output outputs/benchmark-independent-score --verify-audio
```

Exit codes: 0 completed; 2 invalid configuration/data/artifact or operational error; 3 partial,
all-failed or inspected incomplete run; 130 user interruption. A successful synthetic run exits
0 but is explicitly `synthetic`, `headline_eligible=false`, with null model timings/RTF.

## Dataset contract and preparation

Reuse `dataset build --catalog ... --output ...` for your own authorized WAV recordings with
references. See [DATASET_TOOLS.md](DATASET_TOOLS.md). Its `manifest.jsonl` references audio
relative to the manifest directory; `dataset.json` records identifier, version, kind, license,
usage basis, catalog hash and manifest hash. `--descriptor` defaults to the adjacent `dataset.json`.
The runner preserves reference text and manifest line order. A run contains exactly one dataset
version and split. It verifies WAV decoding, duration, byte hashes, duplicate identifiers and
duplicate file/PCM content using the existing dataset utilities before loading a scored run.
Invalid datasets abort; they are not silently filtered. Paths escaping the local source root,
absolute audio paths, empty manifests, zero duration and exceeded resource budgets are rejected.

The included fixture is a generated tone with an empty reference. Its nonempty mock output may
have an undefined WER/CER (`null`) because the reference denominator is zero. This is intentional.
It demonstrates plumbing, not useful recognition. The real preset requires `data_kind=recordings`;
provenance declarations remain declarations, not a rights or speaker-consent certification.

No retrieval occurs in benchmark commands. To restore the historical public pilot, consult
[FIRST_SCORED_PILOT.md](FIRST_SCORED_PILOT.md), its saved `protocol.json` and dataset catalog if
available locally. The upstream dataset is `google/fleurs`, `fa_ir`, `test`, revision
`70bb2e84b976b7e960aa89f1c648e09c59f894dd`, declared CC-BY-4.0. Obtain and prepare data only with
appropriate authorization; licensing does not establish individual consent or training independence.
The precise pilot WAV conversion and selection protocol matter: a different manifest or PCM
conversion is a different experiment. Audio is not redistributed in the source release.

## Effective configuration and provenance

`configs/benchmark-whisper-cpu.json` pins the existing Whisper large-v3 revision, CPU float32,
Persian, beam 1, segment timestamps, seed 0, four Torch threads and one inter-op thread. It uses
the current <=30-second short pipeline. No VAD, diarization, batching, GPU, streaming or long-audio
orchestration is added. Use a fresh process if Torch inter-op settings were already initialized.
Python/NumPy/Torch seeds and actual thread/deterministic settings are recorded. Deterministic
algorithms default to false, matching the historical pilot; seeds do not guarantee bitwise
equivalence across hardware, versions, kernels or threads.

`resolved_config.json` contains all defaults. The physical model directory is replaced by
`<local-assets-identified-by-digests>` to avoid machine-specific paths in identity. **Do not feed
this placeholder back to the runner**: use the preset or replace it with your own local path.
`expected_model_revision` and optional `expected_manifest_sha256` enforce frozen identities.
The real preset accepts legitimate datasets generally; the saved snapshot records the actual
manifest hash, all references and verified audio facts of that run.

`provenance.json` records application version, UTC start, model/runtime/revision, verified asset
digests, source-file digests, available Git revision/dirty status, whitelisted CPU/OS/Python/RAM
description, dependency versions, seed/thread settings and the sequential single-pass protocol.
No environment dump, host name, user directory or credentials are collected. Unknown Git/model
metadata is not inferred. Shared host scheduling, cache state and model load state affect timing.
Source digests identify uncommitted code; a Git revision alone would not identify this checkout.

## Artifacts and failures

```text
experiment/
  state.json                  # mutable run status; includes active sample on interruption
  resolved_config.json
  manifest.jsonl              # exact input bytes, no audio copies
  manifest_snapshot.json      # references, descriptor, verified audio facts
  provenance.json
  predictions.jsonl           # durable per-sample journal with explicit status
  predictions.json            # existing offline-scorer input contract
  results/000000.json          # original TranscriptionResult for each success
  scores/                     # existing scorer JSON/CSV/error reports
  metrics.json                # typed corpus metrics, coverage, timing, identities
  REPORT.md
  artifacts.json              # relative file SHA256 index
```

JSON Schemas are provided for configuration, sample records, aggregate summary and dataset
descriptor. Existing reference, prediction and transcription schemas remain unchanged.
Successful records preserve raw, display and evaluation text separately. Original result files
retain capabilities, execution metadata, warnings and genuine optional alignment. Nothing is
invented to fill absent timestamps or confidence.

Expected sample-level processing errors produce a record with stage, error class and sanitized
static details. Raw text/result pointers remain null. Full exception messages are not persisted
because they may contain private paths or transcript content. No fallback or retry is hidden.
Unexpected exceptions/interruption stop the run; the durable journal and active sample remain
inspectable. There is no resume feature. Reports for incomplete runs expose coverage but no final
scores. If finalization itself is interrupted, final files may exist but are not certified complete.

Every attempted failure is represented as an **empty prediction** for scoring all original
references. It is never removed from WER/CER denominators. This penalty is an explicit policy,
not a claim that failed inference recognized silence. The journal distinguishes failures from
successful empty text. Partial runs disclose both sample and audio coverage; all-failed scores
are diagnostic and have no headline eligibility. All runs report zero skipped samples; preflight
failures abort rather than creating a selectively scored dataset.

Existing result directories are rejected. The journal is flushed and fsynced after each record;
state is replaced through a sibling temporary file. This reduces partial-write damage but is not
a filesystem transaction or guaranteed protection from power loss. Completed artifact hashes are
checked on report/compare. These detect corruption, not malicious rewriting of both files and index.
Reports do not require original audio/model files, but rerunning inference does.

## Metrics and timing

The runner calls existing `build_report`/`write_report`; it does not implement another edit-distance
algorithm. WER/CER use aggregate substitutions, deletions, insertions and reference units, never an
unweighted average of sample rates. Raw and normalized results are separate. The effective policy
is frozen in config and summary: NFC, Persian Yeh/Kaf conversion and whitespace normalization;
digits, punctuation and ZWNJ are preserved. CER counts Unicode code points including spaces and
ZWNJ. Orthographic score changes are not changes to underlying model recognition. Empty references
yield 0 for zero errors, otherwise an undefined rate (`null`); counts remain visible.

RTF is measured seconds divided by successful audio duration using the existing `rtf` helper:

| Field | Boundary |
|---|---|
| `model_load_seconds` | Registry load/checks before samples; separately reported, excluded from sample RTF |
| `inference_seconds`, `inference_rtf` | Backend-provided generation measurement; adapter-call time if a backend supplies none |
| `pipeline_seconds`, `pipeline_rtf` | Existing pipeline wall time: decode, lease, waveform processing, generation and schema construction with the model preloaded |
| `failed_attempt_wall_seconds` | Failed sample wall time, separate from successful RTF |
| `experiment_loop_and_scoring_seconds` | Sample loop and scoring/export work before final summary; excludes model load, final report/index and teardown |

Pipeline RTF excludes benchmark hash rechecks, exports, scoring, teardown and model load. It is
**not** full application startup-to-exit latency. Successful RTF excludes failed samples; coverage
and failure wall time must be considered alongside it. No warmup, repeats, percentile latency,
peak-memory or timing confidence claim is made. Non-finite and inconsistent timings are rejected.
For synthetic or no-success runs both RTF values are null.

The nested offline scorer labels imported real predictions `external-unverified`, because that
component did not run the model. Measured execution evidence belongs to the enclosing benchmark;
the conservative offline label is deliberately retained.

## Comparing experiments

`benchmark compare` requires the same dataset snapshot (including references/order/provenance),
normalization/scoring implementation policy, missing-prediction policy and real/synthetic kind.
Incomplete/all-failed runs are refused. It reports differences without declaring a winner.
Inference and timing identities expose seed/settings, environment, source version, load state and
successful-subset differences. Matching conditions are a necessary check, not evidence of
statistical superiority. Independent replication, representative data and controlled repeated
runs are still needed. Copying the same saved run twice is only a comparison-command smoke test.

## Security and scope

The v0.8.1 Transformers advisory risk remains open: see [../SECURITY.md](../SECURITY.md).
Local-only Safetensors loading and trusted byte checks remain enforced; they are not a runtime
patch, sandbox or publisher signature. Dataset/reference/transcript artifacts may contain private
content: the engine keeps them local and does not automatically publish them. The source package
excludes local results, weights and datasets. Studio reliability is the next milestone, not part
of this engine change.
