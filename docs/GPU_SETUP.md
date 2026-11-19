# Windows 11 GPU and model setup (v0.9.0)

**Phase 7, 2026-11-03 — continuous production readiness FAIL; existing Turbo profile remains EXPERIMENTAL:** full thirty-minute paced CUDA/int8_float16/beam5 replay with pauses completes at RTF .4405, WER 30.80%, sampled device peak 1205 MiB, queue 20/32, complete sample accounting and exit 0. An actual browser microphone session also passes. New forced-boundary strategies were rejected for accuracy regression and ambiguous native word timing; no model, dependency, driver or production default changed. See the [Phase 7 report](V0.9.0_CONTINUOUS_STREAMING_PHASE7.md). Earlier phase summaries are historical.

**Phase 6, 2026-11-03 — measured Turbo candidate, EXPERIMENTAL:** `int8_float16`, beam5 completes the ten original hybrid scenarios (WER 28.13%) and a 300 s paced session (RTF .4443, queue 18/32, sampled peak 1205 MiB). The new [explicit Turbo profile](../configs/studio-live-hybrid-turbo-cuda-experimental.json) requires a prepared local bundle and `experimental_turbo=true`. Default model/device/policy remain unchanged. See the [accuracy report](V0.9.0_PERSIAN_ASR_ACCURACY_PHASE6.md) for held-out results and continuous-speech limitations.

**Phase 5, 2026-11-01 — optional hybrid mode is EXPERIMENTAL:** 10/10 recordings,
five minutes and thirty minutes of actual paced CUDA replay completed with exact
sample accounting and process exit 0. WER is 61.16% on the pilot; use this as
experimental reliability evidence, not a production-quality claim. Arbitrary
gapless speech beyond the bounded window remains unsupported without a safe VAD gap.
See the [Phase 5 report](V0.9.0_HYBRID_STREAMING_PHASE5.md).

**Phase 4 follow-up, 2026-11-01 — stability recovery remains blocked:** the four
original failures were reproduced. Candidate commitment/context changes either
duplicated a boundary word or could not align the committed boundary safely;
they were rejected and archived. Only Unicode-equivalence comparison and new
safety tests were retained. Long-session tests were not started because the
correctness gate failed. See the [Phase 4 report](V0.9.0_STREAMING_STABILITY_PHASE4.md).

**Phase 3 follow-up, 2026-11-01 — GPU live acceptance FAIL:** real paced CUDA
streaming is confirmed, but committed-prefix conflicts terminate some sessions.
The long-source attempts stopped after about 55 seconds. Matched warmed replay
measured GPU RTF 0.3436 versus CPU 0.8761; this is not a reliable long-session pass.
Queued-audio retention and native worker-thread shutdown issues were fixed and
tested. See the [streaming validation report](V0.9.0_GPU_STREAMING_PHASE3.md).
Production defaults remain unchanged; keep GPU live mode experimental.

**2026-10-31 Phase 2 update — GPU acceptance PASS:** after the user re-enabled
Windows' RTX 3050, project-local CUDA 12.4/cuBLAS/cuDNN 9.1/NVRTC libraries and
DLL discovery enabled actual native Small/int8_float16 inference. The 11.22s clip
completed with fallback disabled: warm median 0.399s, RTF 0.0356, sampled peak
469 MiB on the 4096 MiB GPU. See the [Phase 2 evidence and exact scope](V0.9.0_GPU_RECOVERY_PHASE2.md).
The [Phase 1 disabled-device report](V0.9.0_GPU_RECOVERY_2026-10-31.md) is historical.
Production defaults and CPU-only PyTorch remain unchanged.

This is an opt-in local engine. The existing CPU large-v3 configuration remains
the default. No system CUDA components are installed by the application.

## Reproducible environment

Use Python 3.12 x64. In the project directory, create a dedicated environment or
use the project's `.venv312` environment. Install the Windows/Python 3.12 snapshot:

```powershell
python -m venv .venv-live
.\.venv-live\Scripts\python -m pip install -r requirements-streaming-windows-py312.lock
.\.venv-live\Scripts\python -m pip install --no-build-isolation --no-deps -e .
.\.venv-live\Scripts\python -m pip check
```

The lock captures the existing CPU Whisper environment plus the optional live
engine. It includes CPU PyTorch for the legacy adapter; faster-whisper does not
use PyTorch. On other platforms, install `.[streaming]` with the exact direct pins
in pyproject.toml, then retain a platform-specific resolved dependency lock.
Lightweight CI needs only `.[dev,audio]`; it uses simulated native engines.

| Component | Pinned version | Observed here |
| --- | --- | --- |
| faster-whisper | 1.2.1 | Real CPU and CUDA file inference exercised |
| CTranslate2 | 4.6.2 | One CUDA device; actual int8_float16 inference passed |
| ONNX Runtime | 1.23.2 | Bundled Silero v6, CPU execution exercised |
| websockets | 15.0.1 | Actual loopback lifecycle tests |
| CUDA runtime / cuBLAS | 12.4.127 / 12.4.5.8 | Official Windows wheels in .venv312; DLLs load |
| cuDNN / NVRTC | 9.1.0.70 / 12.4.127 | Matching component DLLs load; native GPU inference passed |
| NVIDIA driver / dedicated VRAM | 566.26 / 4096 MiB | Driver supports CUDA 12.7; 3965 MiB initially free |

For native Windows GPU use, add the optional library wheels to the same environment:

```powershell
.\.venv-live\Scripts\python -m pip install --only-binary=:all: -r requirements-cuda-windows-py312.lock
.\.venv-live\Scripts\python -m pip check
```

This additive lock preserves the existing pins and uses hash-pinned official PyPI
Windows wheels. NVRTC 12.4.127 is required by the Windows cuDNN wheel; it is pinned
to avoid selecting a newer CUDA 12.9 dependency. The adapter discovers these wheel
DLL directories inside its own Python environment and keeps their handles alive.
No system PATH edit or CUDA-enabled PyTorch replacement is needed for this tested
setup. The .venv312 environment already has this installation; other environments
need their own optional library install. Do not repeat the existing model download.

The [pinned faster-whisper guidance](https://github.com/SYSTRAN/faster-whisper/tree/v1.2.1)
specifies CUDA 12 cuBLAS and cuDNN 9 for recent CTranslate2. Older combinations
listed upstream (CT2 3.24/CUDA 11/cuDNN 8; CT2 4.4/CUDA 12/cuDNN 8) are outside this
project's tested dependency set. Generic CT2 installation documentation may describe
other builds; do not mix it with a different wheel's requirements.

Install NVIDIA libraries only after checking the existing driver and the
[official CUDA compatibility guide](https://docs.nvidia.com/deploy/cuda-compatibility/)
and [cuDNN Windows instructions](https://docs.nvidia.com/deeplearning/cudnn/installation/latest/windows.html).
Use official vendor installers and the matching x64 Visual C++ runtime. Make the
chosen CUDA/cuDNN library directories visible to the launching process, restart its
terminal, and run diagnostics. Do not copy isolated cuDNN shim DLLs into the app:
secondary graph/ops/engine libraries must be present too. The adapter preflights
these DLLs on Windows before GPU model initialization. It never changes PATH or
system settings itself.

```powershell
nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv
.\.venv-live\Scripts\python -m persianasr doctor --probe-accelerated
```

DLL loadability and a reported CUDA device are diagnostics, not hardware acceptance.
A real CUDA model load and Persian transcription are required. A cuDNN shim may
abort its process on a version query when graph libraries are missing; diagnostics
therefore never call that unsafe symbol. Unknown versions remain null.

## Explicit model preparation

The verified upstream small-model revision is
`536b0662742c02347bc0e980a01041f333bce120`, from
[Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small/commit/536b0662742c02347bc0e980a01041f333bce120).
It includes model.bin, config.json, tokenizer.json and vocabulary.txt. An optional
preprocessor_config.json is included in the digest record when present.

```powershell
.\.venv-live\Scripts\python -m persianasr.backends.accelerated_assets --model small --revision 536b0662742c02347bc0e980a01041f333bce120 --output models/faster-whisper-small --approve-download
```

Choose a new directory. Preparation never overwrites an existing bundle; a failed
download leaves an incomplete directory for inspection. Move that directory aside
explicitly before retrying. A bundle is unavailable until its manifest is complete.
The manifest records immutable revision and SHA256 digests; these establish local
byte identity, not a publisher signature. Only prepare sources you trust. Every load
rehashes the files and rejects unrecorded preprocessing or alternative vocabulary
files. The original large-v3 adapter retains its independent pinned trust checks.
No ordinary test, model list, transcription, or live session downloads weights.

For base or experimental medium, resolve an immutable revision from that upstream
repository, prepare it in a different directory, and change model_size and
model_directory together. Medium additionally requires experimental_medium=true.
Phase 6 additionally verifies Turbo INT8/FP16 offline inference and the selected
INT8/beam5 ten-recording and five-minute hybrid workloads on this 4GB GPU. Base,
medium, Persian fine-tunes and unmeasured workloads still require their own
VRAM and stability acceptance. Turbo uses vocabulary.json and a mandatory
preprocessor_config.json; every required file is digest-verified. It requires
model_size=large-v3-turbo and experimental_turbo=true in addition to its local
model_directory. Preparation supports the pinned converted source explicitly.

## Configuration and launch

```powershell
.\.venv-live\Scripts\python -m persianasr studio --config configs/studio-live-auto.json
```

- `studio-live-auto.json`: small, prefer CUDA int8_float16, explicit CPU int8 fallback.
- `studio-live-cpu.json`: small CPU int8, no device fallback.
- `benchmark-faster-cuda.json`: strict CUDA; fallback disabled to avoid misleading comparisons.
- `benchmark-faster-cpu.json`: strict CPU int8, matched dataset/decoding settings.
- `studio-live-existing-cpu.json`: diagnostic legacy large-v3 streaming only; slow and
  segment-only, unsuitable as the recommended live configuration.

For the Windows launcher, set PERSIANASR_PYTHON to the chosen environment's Python
before using start-studio.cmd with `--config configs/studio-live-auto.json`.
The runtime device/precision are controlled by faster_whisper configuration; the
result always records the actual execution device, including fallback warnings.
Set allow_cpu_fallback=false to require GPU success. Model switching is serialized
through ModelRegistry resource groups; unload completes before another accelerated
instance is created. Decode uses one worker and beam 1 by default. No batched GPU
model instances are created.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| No CUDA device / nvidia-smi denied | Check driver access on the actual host; use CPU meanwhile |
| Missing cuBLAS/cuDNN secondary DLL | Install a complete compatible official library set; restart launcher |
| Initialization fails | Check manifest hashes, installed pins, DLLs and permissions; restart to clear quarantine |
| GPU OOM | Use base/small, int8_float16, beam 1, free competing VRAM; explicit CPU fallback can retry once |
| Slow speech processing / audio_backpressure | Stop; inspect saved accepted audio; reduce model/beam or use GPU |
| unstable_context_limit / unstable_committed_prefix | Confirmed text is preserved; inspect live.json and source audio; restart a shorter session |
| Native process crashes after otherwise completed CUDA work | Use the Phase 3 cleanup fix: unload on the inference worker before stopping it; no driver reinstall is indicated by this evidence |
| Model unavailable in live UI | Prepare the complete local bundle and install the streaming extra |
| Port / Origin failure | Use the exact 127.0.0.1 Studio URL; the authenticated info route advertises its companion port |

The 10-sample pilot found substantially worse accuracy with small than with large-v3.
See the benchmark report before choosing the faster model for consequential text.
Live mode remains opt-in; old upload/recording defaults are unchanged.

## Strict experimental streaming profile

For VAD-based whole-utterance finalization with independent mutable previews:

```powershell
.\.venv312\Scripts\python.exe -m persianasr studio --config configs/studio-live-hybrid-cuda-experimental.json
```

This selects `streaming.policy=hybrid_utterance_finalization`, strict CUDA and
int8_float16 with fallback disabled. It does not change the application defaults.
Legacy LocalAgreement is still available in the earlier profile below and retains
its known prefix-instability limitations. Hybrid output records/coverage can be
audited in `live.json` and `coverage.json` in each local job directory.

Use the existing `.venv312` runtime explicitly for the validated library set:

```powershell
.\.venv312\Scripts\python.exe -m persianasr studio --config configs/studio-live-cuda-experimental.json
```

This profile requires CUDA/int8_float16, disables CPU fallback and opts into
`streaming.measure_timings`. The application's default remains streaming disabled
and timing diagnostics disabled. Initialization success is not streaming acceptance:
inspect actual execution metadata, terminal errors and persisted audio. A prefix
conflict remains a failed transcription even when queued PCM was retained for recovery.
The 1200 ms interval experiment was rejected because it worsened full-reference
stability; the experimental profile retains the existing 800 ms default.
