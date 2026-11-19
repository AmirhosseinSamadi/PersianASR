# PersianASR v0.8.2 — engineering and scientific verification

Date: 2026-10-22, Asia/Tehran. Development preview, local Windows / CPython 3.12 reference.
Repository: `D:\PersianASR`. Implementation and evidence below are distinct from earlier versions.

## A. Implementation summary

Implemented a local, sequential, manifest-driven benchmark engine with strict experiment
configuration, dataset verification, registry model reuse, pipeline inference, durable per-sample
records, existing offline scoring, typed aggregate metrics, coverage, measured RTF, provenance,
human-readable reporting and compatibility-checked saved-result comparison. The CLI exposes
`benchmark run`, `benchmark report`, and `benchmark compare`.

Raw/display/evaluation text remain separate. Every expected sample failure is recorded and scored
as an explicit empty prediction, with no exclusion from reference denominators. Interrupted runs
retain their journal and report no final score. Existing directories are not overwritten.
Synthetic runs are identified as such and cannot claim ASR quality or model RTF.

No dependency was added. No new model, download, UI, VAD, GPU, diarization, distributed execution,
long-audio benchmark, background job management or training feature was implemented. Existing
v0.8.1 work was preserved. No commit, tag or push was performed.

## B. Modified files

These are the v0.8.2 additions/edits relative to the pre-existing dirty v0.8.1 checkout:

| Files | Purpose |
|---|---|
| `src/persianasr/evaluation/benchmark.py` (new) | Existing-pipeline orchestration, measured execution, scoring, provenance and artifact publication |
| `src/persianasr/evaluation/experiment.py` (new) | Strict configuration/sample/summary contracts, fingerprints, safe inspection and comparison |
| `src/persianasr/evaluation/datasets.py` | Descriptor contract and benchmark preflight reusing existing manifest/audio/duplicate audit helpers |
| `src/persianasr/cli.py` | Existing argparse CLI integration and predictable exit codes |
| `tests/integration/test_benchmark.py` (new) | 31 synthetic orchestration/contract/failure/CLI cases; no real-ASR claims |
| `configs/benchmark-mock.json`, `configs/benchmark-whisper-cpu.json` (new) | Resolved, explicit simulated and real CPU presets |
| `examples/benchmark-manifest.jsonl`, `examples/benchmark-dataset.json` (new) | Portable metadata for existing generated tone; no new audio |
| `docs/benchmark-config.schema.json`, `docs/benchmark-sample.schema.json`, `docs/benchmark-summary.schema.json`, `docs/dataset-descriptor.schema.json` (new) | Machine-readable public contracts |
| `docs/BENCHMARK.md`, this report (new) | Methodology, commands, limitations and evidence |
| `README.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT_LOG.md`, `examples/README.md` | Current capabilities and integration documentation |
| `pyproject.toml`, `src/persianasr/__init__.py`, `.github/workflows/ci.yml` | Version 0.8.2 and matching wheel check |
| `scripts/check_wheel.py` | Confirm new benchmark modules alongside existing packaged assets |
| `.gitignore` | Exclude local `experiments/` |

Pre-existing v0.8.1 changes include Safetensors consistency, trusted asset digests/loading,
security/foundation/history documentation, runtime/adapter regression fixes and lightweight CI.
Those remain in the uncommitted diff and source package; they are not attributed to this benchmark
implementation. The historical foundation report is preserved as its own dated evidence.

## C. Architecture

```text
manifest + descriptor + ExperimentConfig
  -> existing reference reader / containment / audio facts / duplicate audit
  -> registry.load once + capability/revision validation
  -> each sample: existing TranscriptionPipeline.transcribe (registry lease)
  -> original TranscriptionResult + durable success/failure journal
  -> existing PredictionBatch / LoadedInputs / build_report / write_report
  -> typed metrics + coverage + separate timing scopes + source/data/config identities
  -> read-only report / compatible comparison
```

Audio is processed sequentially and not retained decoded across samples. The runner does not
hold a registry lease around the loop (the pipeline obtains its own lease). It unloads on exit.
Neither edit distance nor Persian normalization was reimplemented or tuned. Existing reference,
prediction and transcription schemas were not changed. New schemas are separately versioned.

Completed reports verify relative artifact paths and SHA256 index entries before trusting metrics.
The index is a corruption check, not cryptographic authorship. Incomplete runs expose durable
coverage and active sample without inventing a final score or rewriting the journal.

## D. Verification report

Commands were executed from the repository root using `.venv-verify\Scripts\python.exe`.
`TEMP`/`TMP` pointed to `D:\PersianASR\.test-temp`. Loopback permission was granted for existing
local HTTP tests; no model or dataset downloads were performed.

### Passed

| Actual command/check | Result |
|---|---|
| `python -m pytest -q --tb=short` | **308 passed**, 9 optional deselected; includes 31 new cases and existing CLI/Studio/registry/dataset/scorer regressions |
| `python -m pytest -q -m runtime --tb=short` | **6 passed**, 311 deselected; PCM/resampling and untrained local Safetensors runtime, not ASR accuracy |
| `python -m pytest -q -m real_model --basetemp outputs/v082-real-regression-20261022 --tb=short` | **1 passed**, 316 deselected; existing real Persian recording regression with prepared local model |
| Bundled Node `--test tests/studio_recorder.test.cjs` | **12 passed**, 0 failed; simulated devices/DOM, not live microphone acceptance |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed, 52 files |
| `python -m pip install --no-index --no-deps --no-build-isolation -e .` | Editable 0.8.2 installed; no dependency download |
| `python -m pip check` | No broken requirements |
| `python -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .` | Built `persianasr-0.8.2-py3-none-any.whl`, 78,092 bytes |
| `python scripts/check_wheel.py dist/persianasr-0.8.2-py3-none-any.whl` | Studio assets, benchmark modules and trusted reference present; no audio/model weights |
| `git -c core.safecrlf=false diff --check` | Passed after removing a trailing documentation blank line |
| Real `benchmark run` and `benchmark report --json` | Completed 10/10; artifact index and contracts validated |
| Independent CLI `evaluate ... --verify-audio` | All raw/normalized corpus edit counts exactly equal new engine results |
| Historical raw prediction comparison | All ten new raw strings exactly equal original run-02 strings |
| Source digest check after execution | All recorded package/source/pin digests still match the executed checkout |
| Included-tone CLI run twice and compare | Both synthetic; comparison compatible; no quality/speed superiority claim |

Real smoke environment: `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `OMP_NUM_THREADS=4`,
`MKL_NUM_THREADS=4`, `PERSIANASR_REAL_CONFIG=configs/whisper-cpu.json`,
`PERSIANASR_REAL_AUDIO=outputs/fleurs-fa-pilot-20261021/dataset/audio/000000-28dbef9ddfce.wav`.

### Failed

No unresolved final verification failure. During development, two new test expectations used the
wrong exception class/message; they were corrected to the existing capability/manifest contracts.
Initial formatting/line-length checks and a trailing documentation blank line were also corrected.
No production safeguard or unrelated test was weakened to obtain a pass.

### Skipped

`python -m pytest -q -m media_tools -rs`: **2 skipped**, 315 deselected, because FFmpeg/ffprobe
are absent on PATH. Actual compressed-codec integration is not verified. The default suite's nine
deselections are optional markers, not nine additional passing tests; runtime/real runs are above.

### Blocked

No essential v0.8.2 acceptance check remained blocked. The pre-existing live browser/microphone
acceptance gap remains outside this milestone and was not bypassed through another browser.

### Not executed

Hosted GitHub Actions; other Python versions/operating systems; patched Transformers migration;
representative Persian quality study; repeated controlled timing trials; a second real backend;
live Studio browser/microphone QA. These are not implied by local test success.

## E. Scientific validation

**Synthetic evidence:** the 31 new automated cases use explicit test doubles/generated WAVs.
They establish pipeline/scoring integration, corpus weighting, empty-reference policy, raw versus
normalized separation, ordering, invalid manifests, checksum/path/schema/resource rejection,
failure inclusion, interruption/truncation honesty, saved-artifact checks, comparisons and CLI
exit codes. Timing arithmetic fixtures are not model measurements. The included tone has no
reference words and nonempty simulated output: its WER/CER are null with insertions retained;
all simulated model timing/RTF fields are null.

**New real experiment:** `outputs/benchmark-fleurs-fa-v082-20261022/`, experiment ID
`2dcafcab-29cf-4bd3-ba06-975df9814af5`, started `2026-10-22T14:35:58.725459+00:00`.
The new runner actually executed inference; the old predictions were used only for comparison
after completion. No output/reference, decoder or normalization setting was tuned to match them.

Dataset: Google FLEURS fa_ir/test, version `70bb2e84b976b7e960aa89f1c648e09c59f894dd`,
declared CC-BY-4.0. Same ten distinct sentence IDs in original archive order, selected before the
historical inference; exact published `raw_transcription` references, prepared mono 16 kHz PCM16
WAVs, **146.16 seconds**. Manifest SHA256:
`4682aa7ca7099293c8cfe98186fc298ff913655e34197bb7d5a50105795c00b3`.
The descriptor's rights/consent declarations are not independently certified.

Model: `openai/whisper-large-v3`, revision `06f233fe06e710322aca913c1bc4249a0d71fce1`.
Actual asset hashes and independent trusted reference matched. Weight SHA256:
`a8e94b85976e5864ba3e9525c7e6c83b2a1eca42d4b797a0c7c24d778e40fd95`.
Publisher signature verification remains **false**.

Configuration: `configs/benchmark-whisper-cpu.json`, CPU float32, Persian, beam 1, segment
timestamps, no VAD, seed 0, four Torch threads, one inter-op thread, deterministic algorithms
false, sequential manifest order, zero warmup, one repetition. Windows 11, 8 logical CPUs,
Intel64 Family 6 Model 140, about 16.95 GB reported RAM; no peak memory measurement. Python
3.12.14; Torch 2.8.0+cpu; Transformers 4.57.6; NumPy 1.26.4; SciPy 1.13.1; Safetensors 0.7.0.

| New observed view | S | D | I | Reference units | Errors | Corpus rate |
|---|---:|---:|---:|---:|---:|---:|
| Raw WER | 44 | 2 | 13 | 224 | 59 | **26.3393%** |
| Normalized WER | 44 | 2 | 13 | 224 | 59 | **26.3393%** |
| Raw CER | 36 | 27 | 28 | 1132 | 91 | **8.0389%** |
| Normalized CER | 36 | 27 | 18 | 1132 | 81 | **7.1555%** |

Normalization: existing evaluation-v1 NFC/Yeh/Kaf/whitespace policy, preserving punctuation,
digits and ZWNJ. CER includes spaces/ZWNJ. Its reduction is orthographic normalization, not a
model improvement. Coverage: **10 successful / 10 total, 0 failed, 0 skipped, 100% audio**.

| Actual timing | Measured result |
|---|---:|
| Model registry load, separate from sample timing | 16.1234 s |
| Generation total / RTF | 222.4521 s / **1.52198** |
| Preloaded pipeline total / RTF | 223.5674 s / **1.52961** |
| Loop and scoring before final report/index | 223.8999 s |
| Failed-attempt wall time | 0 s |

The precise timing boundaries are in `metrics.json` and [BENCHMARK.md](BENCHMARK.md).
Pipeline RTF excludes model loading, benchmark hash rechecks, exports/scoring and teardown;
it is not complete process latency. No repeated-trial speed confidence is claimed. Current RTF
is higher than the historical approximately 1.123 pipeline RTF; environments/cache/host scheduling
and measurement conditions have not been controlled well enough to attribute the difference.

Independent validation used the original manifest and the new `predictions.json` via the existing
CLI scorer with audio verification. Every aggregate count matched. All raw predictions also
matched the historical run-02 exactly, so the historical WER/CER were successfully reproduced for
this same small subset and policy. This is a reproduction, not new evidence of wider accuracy.
Local verification details: `outputs/v082-verification/independent-validation.json`.

Execution source fingerprint:
`8ef7a41a2527e59152c99b66b59b71670bacb49a291e67b679b4c19d22bc6e33`.
Git HEAD `4d5f2b0930e0cb78786c0dcfca2498e93c4e51b2`, dirty=true; that commit alone does not
describe the executed source. Dataset/config/policy and individual source/asset digests are in the
saved artifacts. Source hashes were rechecked after execution and still matched.

Limits: tiny nonrandom read-speech subset; references not manually audited; no noisy/conversational
coverage; upstream gender labels all MALE, identity/diversity unknown; training/test overlap unknown;
no statistical superiority claim or new spelling-correction capability. General Persian ASR quality
and other adapters remain unvalidated. Test success is separate from model accuracy.

## F. Reproducibility instructions

Use the actual commands in [BENCHMARK.md](BENCHMARK.md) with a new output directory each time.
The prepared environment is local and excluded from distribution. Fresh installs follow README's
Python 3.12 setup; installing dependencies needs its own connectivity, while benchmark inference
requires only already prepared local model/data. The original public-data preparation/selection
protocol remains under `outputs/fleurs-fa-pilot-20261021/protocol.json` and its historical report.
The source package deliberately does not contain these audio assets or weights.

To inspect the measured run on this machine:

```powershell
Set-Location D:\PersianASR
.\.venv-verify\Scripts\python.exe -m persianasr benchmark report --experiment outputs/benchmark-fleurs-fa-v082-20261022
```

To freeze a new protocol, set `expected_manifest_sha256` in a copy of the real preset before
inference, keep reference policy/seed/thread settings fixed and use an authorized held-out split.
Saved resolved configuration replaces the private model path with a placeholder: restore a local
asset directory when rerunning, rather than passing that placeholder as a usable path.

## G. Known risks

The documented Transformers 4.57.6 security issue remains **open**; see [../SECURITY.md](../SECURITY.md).
Offline trusted Safetensors loading is retained, not a patch/sandbox/signature or defense against
modified project code and filesystem races. Locks are pinned, not hash-locked attestations.
Input/output and resource guards are bounded local safeguards, not hostile multi-user isolation.
Artifact SHA256 indices detect accidental corruption but can be rewritten alongside their files.
Journal/state writes are not a transactional power-loss guarantee; interrupted runs cannot resume.
No representative quality, inference timing distribution, cross-platform certification or live UI
reliability claim is made. A failed-as-empty penalty must always be read with explicit coverage.

## H. Next milestone — v0.8.3 Studio Reliability

Prioritize persistent draft/job recovery after reload/restart; explicit cancellation with safe
backend cleanup; clear busy/failure/retry states; bounded storage/retention; microphone permission,
device-loss and stop-handshake acceptance in a real browser; and durable progress/history behavior.
Keep generated raw text separate from edits and preserve existing export/alignment limits.
Use the new benchmark engine as the regression measurement path when model/decoding changes are
later proposed. These UI/lifecycle features were not implemented in v0.8.2.

## I. Release artifact

Source package: `releases/PersianASR-v0.8.2-preview.zip`, containing current source/tests/configs/
schemas/documentation plus the existing generated tone, with a per-file digest manifest.
Virtual environments, model weights, local/public/private dataset audio, local result directories,
Git internals, credentials and temporary outputs are excluded. The generated tone is the only
included WAV. Release SHA256 and inventory verification are supplied beside the archive.
The actual local experiment/report directory remains inspectable separately; it is not silently
published with the source archive. No commit/tag/push accompanies packaging.
