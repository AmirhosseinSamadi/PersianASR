# PersianASR Studio

**A local-first Persian speech recognition and meeting transcription workspace for Windows.**

PersianASR Studio brings Persian audio transcription, transcript review, editing, and evaluation into one privacy-oriented desktop workflow. It combines local speech recognition engines with a browser-based RTL workspace and tools for reproducible ASR experiments.

> **Development status:** v0.9.0 · Experimental release  
> This is an actively developed engineering project, not a production-certified general-purpose Persian ASR service.

---

## What is PersianASR?

PersianASR is a local speech-processing platform focused on Persian transcription and transcript workflows.

Rather than treating speech recognition as a single model call, the project brings together:

- Local inference and model management
- Audio preparation and transcription
- A Persian right-to-left transcript workspace
- Recording review and transcript editing
- Evaluation and reproducible benchmarking
- Experimental microphone streaming

Audio and transcripts are processed locally. The project does not require a hosted transcription API for its local workflows.

## Highlights

| Capability | Description |
|---|---|
| **Persian ASR** | Local transcription using Whisper large-v3 and optional faster-whisper |
| **Transcript Studio** | RTL workspace for reviewing and editing recognized speech |
| **Audio review** | Recording, WAV upload, playback, and transcript navigation |
| **History & drafts** | Persistent local history and editable transcript drafts |
| **Exports** | TXT, JSON, and conditionally available SRT |
| **Evaluation Lab** | WER, CER, RTF, dataset audits, and benchmark reports |
| **GPU acceleration** | Optional CUDA inference with explicit CPU/GPU selection |
| **Live transcription** | Experimental microphone streaming with VAD and bounded processing |

## Product preview

The application provides a Persian RTL workspace for working with audio and transcripts.

**Interface screenshots:** To be added.

## Recognition engines

PersianASR supports multiple inference configurations:

- **Whisper large-v3:** Reference CPU transcription engine.
- **faster-whisper:** Optional CTranslate2-based engine with CPU and CUDA configurations.
- **Mock backend:** Explicitly simulated backend for testing application workflows without actual speech recognition.

Model weights and datasets are not distributed with the source repository.

### Selected experimental measurements

These are measurements from specific local experiments, not general accuracy guarantees.

| Experiment | Result |
|---|---|
| RTX 3050, Small, int8_float16 | RTF 0.0356, sampled peak VRAM 469 MiB |
| Turbo, int8_float16, beam 5 | RTF 0.4405 in a 30-minute paced session |
| Turbo live pilot | WER 28.13% on the original streaming evaluation |
| Local held-out offline evaluation | Turbo WER 37.16%, Small WER 63.03% |

Results depend on the dataset, hardware, configuration, and evaluation protocol. See the linked reports for methodology and limitations.

## Current limitations

Transparency matters more than impressive-looking feature lists.

- Live transcription remains experimental.
- Continuous speech without reliable VAD boundaries is not production-ready.
- Diarization is not supported.
- Long-audio processing uses experimental fixed-boundary orchestration.
- PCM WAV is the supported direct audio input for the core workflow.
- Subtitle export requires sufficiently complete model timestamps.
- The project has not undergone broad independent Persian ASR accuracy certification.

Production defaults remain conservative. Experimental GPU and live profiles require explicit opt-in.

## Getting started

### Requirements

- Windows or Linux development environment
- CPython 3.12 recommended
- Git
- Optional: NVIDIA CUDA-compatible GPU
- Optional: FFmpeg for compressed audio preparation

### Lightweight development setup

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.venv\Scripts\python.exe -m pip install --no-build-isolation -e ".[dev]"
.venv\Scripts\python.exe -m pip check
```

### Install the reference CPU speech recognition environment

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-whisper-cpu.lock
.venv\Scripts\python.exe -m pip install --no-build-isolation -e ".[dev,whisper]"
.venv\Scripts\python.exe -m pip check
```

### Prepare the model

Run commands from the repository root:

```powershell
.venv\Scripts\persianasr.exe doctor
.venv\Scripts\persianasr.exe models list
.venv\Scripts\persianasr.exe models plan --config configs/whisper-cpu.json
```

Model preparation requires explicit authorization:

```powershell
.venv\Scripts\persianasr.exe models prepare --config configs/whisper-cpu.json --approve-download
.venv\Scripts\persianasr.exe models verify --config configs/whisper-cpu.json
```

The pinned Whisper model bundle is approximately 3.1 GB. Model downloads are not performed automatically.

### Launch the Studio

```powershell
start-studio.cmd
```

Alternatively:

```powershell
.venv\Scripts\persianasr.exe studio --config configs/whisper-long-cpu.json --output outputs/studio-data --port 8765
```

Open the local URL printed in the terminal. Keep the terminal running while using the application.

For detailed Windows instructions, see the [Windows installation guide](scripts/windows_kit/README.fa.txt).

## Architecture and engineering

The project is organized around distinct speech-processing, application, and evaluation workflows.

Key engineering areas include:

- Audio validation and preparation
- Model lifecycle and asset verification
- Transcription adapters
- Transcript persistence and editing
- WebSocket-based experimental streaming
- Benchmark execution and metric calculation
- Provenance-aware evaluation outputs

Further documentation:

| Topic | Documentation |
|---|---|
| Product engineering | [Engineering report](docs/V0.9.0_ENGINEERING_REPORT.md) |
| Release history | [Release notes](docs/V0.9.0_RELEASE_NOTES.md) |
| GPU configuration | [GPU setup](docs/GPU_SETUP.md) |
| Streaming design | [Streaming architecture](docs/STREAMING_ARCHITECTURE.md) |
| WebSocket protocol | [Protocol](docs/WEBSOCKET_PROTOCOL.md) |
| Benchmarking | [Benchmark documentation](docs/BENCHMARK.md) |
| Model integrity | [Model asset trust](docs/MODEL_ASSET_TRUST.md) |
| Security | [Security policy](SECURITY.md) |
| Development history | [Engineering history](docs/HISTORY.md) |

## Verification

The project includes Python, JavaScript, and native-component checks.

```powershell
python -m pytest -q
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -m pip check
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs tests/studio_live.test.cjs
```

Optional runtime, real-model, media-tool, and GPU tests have separate prerequisites and are not part of the default lightweight test suite.

## Roadmap

Current development priorities include:

- Improving Persian transcription quality
- Strengthening long-session and continuous-speech reliability
- Expanding independent real-world evaluation
- Refining transcript review and editing workflows
- Improving release readiness and installation experience

## Project principles

**Local-first. Evidence-driven. Human-reviewed.**

PersianASR is designed to make speech recognition workflows inspectable and reproducible. Recognition results are not treated as unquestionable facts: users can review transcripts, inspect evaluation evidence, and distinguish implemented features from experimental capabilities.

---

**PersianASR Studio · v0.9.0**

[GitHub repository](https://github.com/AmirhosseinSamadi/PersianASR)
