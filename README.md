# PersianASR Studio · 0.9.0

نسخهٔ آفلاین ویندوز برای رونویسی، تفکیک گوینده و بازبینی گزارش جلسه. این نسخه فعلاً برای آزمایش خصوصی است. تصمیم‌ها و تعهدات نیاز به ثبت و تأیید انسانی دارند.

- [راهنمای فارسی نصب و استفاده](scripts/windows_kit/README.fa.txt)
- [نتایج سنجش و وضعیت آمادگی انتشار](docs/product/PUBLIC_RELEASE_READINESS.fa.md)
- [آخرین آزمون یک‌ساعته در Canvas](docs/product/W6_1_1_ALIGNMENT_AND_RESOURCES.md)

Use the private Windows CPU kit for an isolated per-user trial. The source checkout and previous preview archives contain development materials and must stay private. The release checklist below the linked evaluation remains open. The default developer launch and strict GPU options remain available independently.

## Historical preview notes

**Core Recovery A1:** opt-in GPU file profiles are available with
`start-studio.cmd --profile small-gpu-strict` or `--profile turbo-gpu-strict`.
The no-argument CPU launch remains unchanged; file profiles keep live disabled.
See [A1 startup, profile, provenance and rollback instructions](docs/CORE_RECOVERY_A1.md).

**A2 experimental live:** add `--live` to an explicit accelerated profile;
see [launch, recovery behavior and measured acceptance](docs/LIVE_A2.md).
Live is disabled unless explicitly requested.

**Phase 8 (2026-11-03): transcript workspace implemented and validated.** Original-audio seeking/highlighting, segment edits preserving timestamps, title/history search/sort and guarded SRT/WebVTT exports reuse the existing draft store. 434 Python,86 JavaScript and2 native CUDA/VAD checks pass; browser checks cover desktop/mobile, save/reload and subtitle downloads. Defaults are unchanged; live remains experimental and the Phase7 continuous-speech blocker remains. See the [workspace report](docs/V0.9.0_TRANSCRIPT_WORKSPACE_PHASE8.md).

**Phase 7 (2026-11-03): continuous-speech production readiness FAIL; Turbo live remains EXPERIMENTAL.** A full thirty-minute paced CUDA session with pauses passes (RTF .4405, WER 30.80%, sampled peak 1205 MiB, queue 20/32, exact audio accounting and exit 0). An actual 51.61 s browser microphone session also passed. Forced continuous-speech prototypes were rejected for accuracy regression and incomplete native word alignment; the existing policy/defaults are preserved. See the [Phase 7 report](docs/V0.9.0_CONTINUOUS_STREAMING_PHASE7.md) for passing, failing and unverified gates. Earlier phase summaries below are historical.

**Phase 6 (2026-11-03): Turbo/int8_float16/beam5 is the recommended experimental hybrid live profile.** Original streaming WER is 28.13% (10/10 complete); local held-out offline WER is 37.16% versus Small 63.03%. A five-minute paced run passes at RTF .4443. Production defaults remain unchanged; gapless speech and thirty-minute Turbo acceptance remain open. See the [accuracy report](docs/V0.9.0_PERSIAN_ASR_ACCURACY_PHASE6.md).

**Phase 5 (2026-11-01): optional hybrid utterance finalization is EXPERIMENTAL.**
It completed 10/10 original recordings and actual five-/thirty-minute paced CUDA
sessions, with sample/hash accounting and clean exits. Pilot WER is 61.16% versus
the legacy failure-inclusive 71.43%; model quality and gapless-speech limits remain.
See the [hybrid report](docs/V0.9.0_HYBRID_STREAMING_PHASE5.md). The legacy policy,
production model and streaming-disabled defaults remain unchanged.

**Phase 4 status (2026-11-01): streaming stability remains blocked.** Reproduced
failures and rejected policy prototypes are documented in the
[stability recovery report](docs/V0.9.0_STREAMING_STABILITY_PHASE4.md).
Long-session acceptance is not established; production defaults remain unchanged.


v0.9.0 adds an optional local faster-whisper engine, explicit CUDA/CPU selection and
fallback, bounded WebSocket microphone streaming, Silero VAD, stable/partial text,
and measured replay benchmarks. Existing large-v3 CPU, recording, upload, history,
drafts and exports remain the defaults. Live mode is opt-in.

**Native GPU file acceptance passed on 2026-10-31:** RTX 3050 Small/int8_float16
completed the 11.22s clip without fallback or OOM (warm 0.399s, RTF .0356, sampled
peak 469 MiB). See [Phase 2 evidence](docs/V0.9.0_GPU_RECOVERY_PHASE2.md).
**GPU live acceptance remains FAIL / experimental (2026-11-01):** paced CUDA
inference works, but prefix conflicts interrupt sessions and the long-source
attempts stopped after about 55 seconds. Audio retention and native shutdown were
fixed; production defaults are unchanged. See the
[Phase 3 streaming report](docs/V0.9.0_GPU_STREAMING_PHASE3.md).
On the 10-recording pilot, small CPU int8 was faster (RTF .17)
but less accurate (58.04% WER versus 26.34% for large-v3). A real short adaptive live
replay completed at RTF .80; first partial was 4.16s. See the complete measurements
and limitations before selecting the new model.

- [v0.9.0 release notes](docs/V0.9.0_RELEASE_NOTES.md)
- [Windows GPU and model setup](docs/GPU_SETUP.md)
- [Streaming architecture](docs/STREAMING_ARCHITECTURE.md) and [protocol](docs/WEBSOCKET_PROTOCOL.md)
- [Benchmark evidence](docs/V0.9.0_BENCHMARK.md) and [engineering report](docs/V0.9.0_ENGINEERING_REPORT.md)

```powershell
# After installing the streaming dependencies and preparing the pinned local bundle:
python -m persianasr studio --config configs/studio-live-auto.json
```

The earlier workspace milestone is retained below for context.

v0.8.5 adds a cohesive Persian Studio, review-first recording, WAV drag-and-drop, dated history
at every screen size, retained-audio playback beside the editor, clear save/export feedback and
accessible keyboard navigation. Genuine Whisper file upload, editing, conflicts and downloads
were rechecked in the browser. The user confirmed microphone recording before this session;
**independent physical-device acceptance of the redesigned interface remains a manual gate.**
Start with the [v0.8.5 Windows checklist](docs/V0.8.5_ACCEPTANCE.md) and
[engineering report](docs/V0.8.5_ENGINEERING_REPORT.md).

A local Persian speech processing and evaluation platform, with local pretrained ASR
adapters (**Whisper large-v3** and opt-in **faster-whisper**) and an explicitly simulated backend. This is a development preview,
not a validated general-purpose Persian ASR product or a newly trained model.

## Current capabilities

| Component | Implemented | Limitations |
|---|---|---|
| Engine | Validated PCM WAV, lazy model lifecycle, CPU float32 Whisper plus optional CTranslate2 CUDA/CPU quantization and word timestamps | Small/int8_float16 short-file GPU acceptance verified; diarization unsupported |
| Live | Dedicated PCM worklet, VAD, bounded authenticated socket, stable/partial text, stop/drain/save | Experimental; measured browser microphone and 30-minute Turbo session with pauses pass; gapless speech without a safe VAD boundary remains unsupported |
| Studio | Persian RTL workspace, input-device selection, review-first recording, WAV picker/drop, retained-audio review, persistent history/drafts, safe-boundary cancel, retry/delete, original/edited exports | One active job; cooperative cancellation; PCM WAV only; no mid-inference resume; independent physical-device retest pending |
| Long audio | Explicit fixed nonoverlapping chunks, global segment times, provenance sidecar | Experimental; no VAD, context carry, overlap reconciliation or checkpoints |
| Text Core | Persian Unicode/orthographic normalization, preserved raw text | No semantic spelling correction or language-model post-editing |
| Lab tools | Dataset bundles/audits, manifest-driven pipeline benchmarks, raw/normalized WER/CER, measured RTF, provenance and compatible result comparison | Multiple local engines and paced live replay; no broad Persian accuracy certification |
| Export | UTF-8 TXT/JSON; SRT when complete model alignment exists | Whole-text edits do not align/rewrite subtitles |

Historical experiments and limitations are in [docs/HISTORY.md](docs/HISTORY.md) and the named pilot
reports. Historical test counts and timing/accuracy figures are distinct from new v0.8.2 runs.
Model weights, datasets, local experiment outputs and Python environments are not distributed with
source. The included `examples/sample.wav` is a generated tone, not Persian speech.

Current Studio changes, restart instructions and validation limits: [docs/STUDIO_RELIABILITY.md](docs/STUDIO_RELIABILITY.md).

For the benchmark runner, configurations, failure policy, timing boundaries and reproduction commands,
see [docs/BENCHMARK.md](docs/BENCHMARK.md). The v0.8.2 engineering report is
[docs/BENCHMARK_ENGINE_REPORT.md](docs/BENCHMARK_ENGINE_REPORT.md).

## Python and installation

The reference environment is **CPython 3.12**. Core metadata allows 3.10–3.13, but other versions
are not certified by this milestone. Optional NumPy/SciPy CPU pins target Python 3.12; they do not
establish Python 3.13 compatibility. Python 3.9 is unsupported. Git and Node are only needed for
repository/JavaScript checks. Optional FFmpeg/ffprobe are separate system tools.

Fresh Windows lightweight setup (does not install ASR libraries or download weights):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.venv\Scripts\python.exe -m pip install --no-build-isolation -e ".[dev]"
.venv\Scripts\python.exe -m pip check
```

On Linux use `python3.12 -m venv .venv` and `.venv/bin/python` for the corresponding commands.
Do not use `--system-site-packages` for a clean verification. On this prepared computer `.venv312`
is an existing development environment; it is not included in the repository or required by fresh
installs. `start-studio.cmd` checks `.venv-verify`, `.venv312`, then `.venv`. Set
`PERSIANASR_PYTHON` to an explicit interpreter to override selection; an invalid or incompatible
choice fails visibly without silent fallback. The launcher verifies Python 3.12, installed package
metadata, pinned Whisper dependencies, `pip check`, configuration and local model availability.
It does not install packages, recreate environments or download weights. The ordinary CLI remains
available for lightweight development without the launcher's reference CPU-ASR prerequisites.

For the reference CPU ASR installation, use a separate fresh Python 3.12 environment, install
`requirements-whisper-cpu.lock` **instead of** the lightweight lock, then install the project:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-whisper-cpu.lock
.venv\Scripts\python.exe -m pip install --no-build-isolation -e ".[dev,whisper]"
.venv\Scripts\python.exe -m pip check
```

These are pinned package lists, not hash-locked supply-chain attestations. The optional list uses
the official PyTorch CPU index. Safetensors is consistently 0.7.0. Transformers remains 4.57.6 for
compatibility and has documented residual vulnerabilities: read [SECURITY.md](SECURITY.md) before
using model bundles. A newer major runtime has not been certified here.

## Model preparation and trust

Run CLI commands from the repository root so relative config/model paths resolve correctly.
Only `models prepare --approve-download` may download the pinned ~3.1 GB model bundle:

```powershell
.venv\Scripts\persianasr.exe doctor
.venv\Scripts\persianasr.exe models list
.venv\Scripts\persianasr.exe models plan --config configs/whisper-cpu.json
# Requires your explicit authorization of the weight download:
.venv\Scripts\persianasr.exe models prepare --config configs/whisper-cpu.json --approve-download
.venv\Scripts\persianasr.exe models verify --config configs/whisper-cpu.json
```

Model: `openai/whisper-large-v3`, revision `06f233fe06e710322aca913c1bc4249a0d71fce1`.
There is no fallback model/device. Loading verifies actual bytes against the local manifest and
independent project-reviewed pinned-repository digests, and rejects extra root loader files.
`verification.integrity` describes byte integrity; `provenance` is the manifest's claim;
`trusted_reference` reports the independent comparison. `publisher_signature_verified` is **false**:
repository HTTPS/LFS metadata is not a cryptographic publisher signature. See
[docs/MODEL_ASSET_TRUST.md](docs/MODEL_ASSET_TRUST.md). Verification/inference do not download assets.

## CLI and Studio

```powershell
.venv\Scripts\persianasr.exe transcribe --backend mock --input examples/sample.wav --output outputs/mock-demo
.venv\Scripts\persianasr.exe transcribe --backend openai/whisper-large-v3 --config configs/whisper-cpu.json --input your-persian.wav --output outputs/real
.venv\Scripts\persianasr.exe transcribe --backend openai/whisper-large-v3 --long-audio --config configs/whisper-long-cpu.json --input long-persian.wav --output outputs/long
.venv\Scripts\persianasr.exe audio inspect --input examples/sample.wav
.venv\Scripts\persianasr.exe audio prepare --input examples/sample.wav --output outputs/prepared
.venv\Scripts\persianasr.exe dataset build --catalog examples/dataset-catalog.json --output outputs/dataset
.venv\Scripts\persianasr.exe dataset audit --manifests outputs/dataset/manifest.jsonl --output outputs/audit
.venv\Scripts\persianasr.exe evaluate --manifest examples/evaluation/manifest.jsonl --predictions examples/evaluation/predictions.json --output outputs/evaluation --allow-synthetic
.venv\Scripts\persianasr.exe benchmark run --manifest examples/benchmark-manifest.jsonl --descriptor examples/benchmark-dataset.json --config configs/benchmark-mock.json --output outputs/benchmark-demo
.venv\Scripts\persianasr.exe benchmark report --experiment outputs/benchmark-demo
.venv\Scripts\persianasr.exe studio --config configs/whisper-long-cpu.json --output outputs/studio-data --port 8765
```

Use a new output location for each run. Windows shortcut: `start-studio.cmd`. Open the printed
`http://127.0.0.1:8765` URL and keep the terminal open. Audio and text stay local; uploads/results
remain on disk. Microphone permission is required, with text produced **after** recording and model
processing, not live. See [docs/STUDIO.md](docs/STUDIO.md) for capture/storage limits.

The mock is explicitly labeled SIMULATED and recognizes no speech. Synthetic evaluation checks
scoring arithmetic only. Model availability, successful text generation, optional alignment and
reference-based ASR quality are separate claims. With incomplete/invalid model timestamps, text
and warnings remain; default CLI omits SRT. Explicit SRT requests fail. No timestamps are invented
by the legacy adapter. Accelerated timestamps can be bounded to the last real sample; incomplete coverage is withheld with a warning. For `timestamps: "none"`, explicitly request `--formats txt json` when needed.
Studio automatically selects short processing for <=30 seconds and long processing above it,
including ordinary browser recordings. See [B1 automatic processing](docs/B1_AUTO_AUDIO.md) for
actual byte/duration budgets and acceptance evidence.
New Studio jobs preserve validated timed regions and visible untimed text in a versioned
sidecar. See [B2 transcript regions](docs/B2_TRANSCRIPT_REGIONS.md) for editing, safe exports
and backward compatibility.
Studio long-file jobs commit validated chunk checkpoints and support explicit compatible
retry in a new job. See [B3 durable audio recovery](docs/B3_DURABLE_AUDIO.md) for identity
rules, partial results, cancellation, quotas and crash/restart acceptance.
Short Whisper calls accept <=30 seconds. Long mode is experimental fixed-boundary orchestration;
see [docs/LONG_AUDIO.md](docs/LONG_AUDIO.md). Compressed formats require optional FFmpeg preparation.

## Verification

```powershell
python -m pytest -q
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -m pip check
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs tests/studio_live.test.cjs
python -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .
python scripts/check_wheel.py dist/persianasr-0.9.0-py3-none-any.whl
# Optional library-only mechanics, with runtime installed; never downloads weights:
python -m pytest -q -m runtime
# Optional real speech smoke, using existing assets and legitimate short Persian WAV:
$env:PERSIANASR_REAL_AUDIO = 'D:\audio\consented-persian.wav'
$env:PERSIANASR_REAL_CONFIG = 'configs/whisper-cpu.json'
python -m pytest -q -m real_model
```

Use the selected environment's Python (activate it or use its full path). Default pytest excludes
`runtime`, `real_model`, `media_tools` and `gpu`; missing optional prerequisites skip explicitly. A random
untrained model smoke tests runtime mechanics, not speech accuracy. Ordinary CI uses Python 3.12,
lightweight tests, Node recorder checks, lint/format and wheel inspection; it installs no ASR model.
CI's actual hosted run remains unverified until the workflow runs on a remote repository.

Observed v0.8.1 commands, installation/build results and remaining risks are recorded in
[docs/FOUNDATION_STABILIZATION.md](docs/FOUNDATION_STABILIZATION.md).
The benchmark runner (v0.8.2) and draft/history recovery (v0.8.3) are implemented. Advanced
long-audio boundaries/checkpoints remain deferred. v0.8.5 implements focused UI/UX refinement;
see the v0.8.5 report for evidence and remaining acceptance gates.

For v0.9.0 scope, acceptance and remaining GPU/live gates, see [the engineering report](docs/V0.9.0_ENGINEERING_REPORT.md).
#   P e r s i a n A S R  
 
