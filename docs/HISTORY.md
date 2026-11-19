# Historical v0.8 README (archived, not current instructions)

This is the prior milestone narrative, retained verbatim for historical context.
Use the repository README and FOUNDATION_STABILIZATION.md for current status.

# PersianASR — 0.8 development preview

New in 0.8: **redesigned Persian Studio with microphone recording**. Separate recording/upload tabs,
native-rate mono PCM WAV capture, level meter, timer, playback/audio download and optional automatic
transcription after stop. Text appears after local processing finishes, not live while speaking.
Microphone permission and a browser with AudioWorklet are required. Actual microphone/visual browser
verification remains pending; 12 JavaScript DSP/lifecycle/UI-flow checks use simulated devices/DOM.
See `docs/STUDIO.md` for limits, startup and the remaining browser acceptance check.

New: **local Persian Studio** for PCM WAV upload, installed-model selection, short/long processing,
actual chunk progress, text editing and export downloads. Start with `start-studio.cmd` on this
prepared Windows machine, then open the printed `http://127.0.0.1:8765` URL. See `docs/STUDIO.md`.
The real HTTP upload/inference/download path passed; browser visual/edit/download interaction
verification remains pending because the tool browser could not reach localhost and rejected
the file-URL preview. No public hosting or model download is involved.

```powershell
.\start-studio.cmd
# Or:
.\.venv312\Scripts\persianasr.exe studio --config configs/whisper-long-cpu.json
```

New: explicit **long PCM WAV transcription** with frame-exact nonoverlapping chunks, global
segment timestamps, indexed failures and a per-chunk provenance sidecar. A real local 36-second
composite passed the new CLI path (20+16 seconds) with TXT/JSON/SRT exports. Fixed cuts can split
words and lose context; this is not an hour-long accuracy/performance validation.
See `docs/LONG_AUDIO.md` and `outputs/long-audio-smoke-v06/REPORT.md`.

```powershell
.\.venv312\Scripts\persianasr.exe transcribe --backend openai/whisper-large-v3 --long-audio --config configs/whisper-long-cpu.json --input 'C:\audio\recording.wav' --output outputs/my-long-recording
```

0.5.1 fixes a real timestamp precision bug: the same 14.04 s token boundary represented as
14.040000000000001 no longer incorrectly suppresses SRT. Real overshoots remain invalid.
See `docs/PILOT_ERROR_REVIEW.md` for replay evidence, eight diagnostic scoring views and the
local listening worksheet. Manual reference/boundary listening remains pending.

The subsequent three-clip decoding/gain diagnostic completed nine real runs. Beam 5 did not fix
the selected spelling errors and took 2.59x the generation time in this single trial; +20 dB on
two quiet clips did not improve their scores. Defaults remain unchanged. See
`docs/DECODING_DIAGNOSTIC.md`; these hand-selected diagnostics do not replace the ten-sample pilot.

A tested local Python foundation with an optional, local-only Whisper large-v3 adapter.
**Whisper large-v3 now has a completed ten-sample scored Persian pilot on this computer.**
Against published FLEURS references, conservative-normalized WER is 26.34% and CER 7.16% on
146.16 seconds of audio. This tiny nonrandom read-speech subset does not establish general Persian
accuracy. See `docs/FIRST_SCORED_PILOT.md` for policies, measured CPU times and the timestamp warning.
The earlier single-recording integration smoke is retained in `docs/REAL_INFERENCE_SMOKE.md`.
The user subsequently authorized the download. Publisher SHA-256 and project bundle checks passed.
See `docs/MODEL_DOWNLOAD_STATUS.md`. Source ZIPs do not include model weights or the environment.
No speech datasets, frontend or external inference are included.

Implemented: strict versioned schemas, bounded PCM WAV decoding, capability checks, lazy registry
and inference locks, raw/display/edited separation, Persian normalization policies, UTF-8 TXT/JSON/SRT,
WER/CER counts and corpus aggregation, RTF utility, environment inspection, JSON configuration and CLI.

New in 0.2: pinned local Whisper loading, model-asset checksum validation, explicit download approval,
PCM-to-float32/downmix/resampling, actual generation-call timing, runtime/settings provenance and
honest handling of incomplete model timestamps. See `docs/MILESTONE_2_PROGRESS.md` for verified status.

New in 0.3: **offline evaluation of saved text**, strict JSONL manifests and prediction provenance,
raw/normalized corpus and domain scores, word-error traces, confusion counts, CSV/JSON/Markdown
reports, optional local audio verification and bounded resource use. No model or network is used.
See `docs/OFFLINE_EVALUATION.md` for formats and limitations.

New in 0.4: **local audio inspection and preparation**. Inspect per-channel signal levels and exact
digital silence, then explicitly convert PCM WAV to mono/16-bit/16 kHz with source/output provenance.
The native route is tested. FFmpeg support is optional; its binaries are absent and real compressed
codec integration is still unverified. See `docs/AUDIO_PREPARATION.md`.

New in 0.5: **local dataset bundles and overlap audits**. Build a portable reference manifest with
checksummed WAV copies; audit multiple manifests for file/PCM duplicates, colliding IDs and metadata
mismatches. Cross-split repeated text is a review warning. No model or extra dependency is needed.
See `docs/DATASET_TOOLS.md`; structural checks do not certify training independence or usage rights.

```powershell
.\.venv312\Scripts\persianasr.exe dataset build --catalog examples/dataset-catalog.json --output outputs/my-dataset
.\.venv312\Scripts\persianasr.exe dataset audit --manifests outputs/my-dataset/manifest.jsonl --output outputs/my-dataset-audit
```

```powershell
.\.venv312\Scripts\persianasr.exe audio inspect --input examples/sample.wav
.\.venv312\Scripts\persianasr.exe audio prepare --input examples/sample.wav --output outputs/my-audio
```

```powershell
.\.venv312\Scripts\persianasr.exe evaluate --manifest examples/evaluation/manifest.jsonl --predictions examples/evaluation/predictions.json --output outputs/my-evaluation --allow-synthetic
```

The included fixture is explicitly synthetic and tests arithmetic only. Use a new output directory
each run. This advances evaluation tooling; real-inference and multi-model benchmark acceptance
criteria remain unmet. Nothing in this command downloads weights or uploads data.

## Use the prepared environment on this computer

Open PowerShell in this repository. The prepared Python is `.venv312\Scripts\python.exe`.

```powershell
# Work files stay in the parent task's work directory; avoids sandbox TEMP restrictions.
New-Item -ItemType Directory -Force ..\..\work\temp | Out-Null
$env:TEMP = (Resolve-Path ..\..\work\temp).Path
$env:TMP = $env:TEMP
$env:PATH = "$PWD\.venv312\Scripts;$env:PATH"

python -m pip install -e ".[dev]"
python -m pytest -q
# Optional library-only checks; never download model weights:
python -m pytest -q -m runtime
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -m pip check
persianasr doctor
persianasr models list
persianasr models plan --config configs/whisper-cpu.json
python scripts\make_sample.py
persianasr transcribe --backend mock --input examples\sample.wav --output outputs\demo
persianasr metrics --reference "سلام دنیا" --prediction "سلام"
```

The last metrics example yields WER 0.5 (one deletion, two reference words), not model accuracy.
Exports use generated UUID filenames and conspicuous simulation labels. Digital silence gives empty
text and empty SRT; this mock check is not speech activity detection. Default configuration is in
`configs/default.json`; supply it using `transcribe --config configs/default.json`.
With `timestamps: "none"`, select `--formats txt json`; SRT cannot invent missing intervals.
Unsupported devices/features and malformed files exit with code 2 and a readable error.

Default exports are TXT/JSON plus SRT when complete timestamps exist. If a real model returns
incomplete/invalid timestamps, raw text is retained, a warning is returned and default SRT is omitted.
Explicitly requesting SRT without alignment fails. No timestamp is guessed or clamped.

## Optional real-inference setup (checkpoint now prepared on this computer)

`models list`, `models plan`, `models verify` and `transcribe` never download weights.
The CPU adapter accepts at most 30 seconds and uses float32, Persian transcription and configurable
beam search. Word alignment, CUDA, VAD and long recording segmentation are not enabled.
Use `configs/whisper-cpu.json` to validate the short-audio limit before loading a model.

Optional runtime dependencies are separate from the lightweight core:

Use Python **3.12** for this pinned optional environment (the version actually tested here).
The NumPy/SciPy pins do not provide a Python 3.13 environment; the core's broader Python range
does not assert compatibility of every optional inference extra.

```powershell
# CPU PyTorch comes from the official CPU index; this installs a library, not a checkpoint.
python -m pip install "torch==2.8.0+cpu" --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e ".[dev,whisper]"
python -m pytest -q -m runtime
```

For a fresh installation, after explicitly authorizing a checkpoint download, the following command downloads
only the pinned large-v3 Safetensors bundle (approximately 3.1 GB weights plus processor assets):

```powershell
persianasr models prepare --config configs/whisper-cpu.json --approve-download
persianasr models verify --config configs/whisper-cpu.json
persianasr transcribe --backend openai/whisper-large-v3 --config configs/whisper-cpu.json --input "your-persian.wav" --output outputs/real
```

The checkpoint ID is `openai/whisper-large-v3`, revision
`06f233fe06e710322aca913c1bc4249a0d71fce1`. There is no tiny/turbo fallback. The adapter reads a
prepared local directory, verifies hashes, and calls named Transformers classes with
`local_files_only=True`. It does not upload audio. One public CPU run is now recorded in
`docs/REAL_INFERENCE_SMOKE.md`; representative latency and Persian accuracy remain unmeasured.

An opt-in real test requires a legitimate short Persian recording and previously prepared weights:

```powershell
$env:PERSIANASR_REAL_AUDIO = 'C:\path\to\consented-persian.wav'
$env:PERSIANASR_REAL_CONFIG = 'configs/whisper-cpu.json'
python -m pytest -q -m real_model
```

Without the recording variable this test skips with a concrete reason. Default pytest excludes both
`runtime` and `real_model` markers. The optional random-weight smoke uses a tiny untrained network;
it tests Torch/Transformers mechanics only and cannot validate speech recognition.

## Fresh installation

Use CPython 3.10–3.13 (tested here: 3.12.14). The system's default Python 3.9 is too old.
Select a supported interpreter explicitly; no global environment modification is needed.

```powershell
# Replace the executable with your installed Python 3.12 path.
& 'C:\path\to\Python312\python.exe' -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\persianasr.exe doctor
```

On Linux: `python3.12 -m venv .venv`, activate `.venv/bin/activate`, then use the same Python/CLI
commands. Linux and other Python versions have not been executed in this session.
For the exact tested dependency set, install `-r requirements-dev.lock` before the editable install.
The lock records Python packages, not CUDA or system codecs. No Torch/NeMo dependency is needed.

`requirements-dev.lock` preserves the M1 lightweight environment. Optional runtime versions are
pinned separately in the `whisper` extra; do not interpret the core lock as a complete ASR environment.
`requirements-whisper-cpu.lock` records the complete optional environment actually tested here,
including the official PyTorch CPU index. Current default suite: 266 passed, 9 optional tests
deselected. The last optional runtime check (0.2) passed 6 tests; the real-model test skipped without
a supplied Persian recording. Actual FFmpeg tests skipped because the tools are absent. Optional
inference code was not changed in 0.3/0.4/0.5. Those test runs preceded the subsequently authorized
checkpoint download and first real speech execution; see `docs/REAL_INFERENCE_SMOKE.md`.

## Meaningful repository structure

```text
pyproject.toml                 package, pinned direct dependencies and CLI
requirements-dev.lock         complete observed dependency versions
configs/default.json          explicit conservative limits and inference settings
src/persianasr/
  schemas/                    immutable, strict result and capability contracts
  audio/                      validated bounded PCM WAV decoding
  backends/                   abstract interface and labeled mock
  registry/                   lazy lifecycle, failure quarantine, inference locks
  pipeline/                   shared decode/infer/normalize workflow
  text/                       independent display/evaluation policies
  evaluation/                 manifests, offline reports, edit counts/alignment and RTF
  exporters/                  TXT, JSON and SRT
  config.py, doctor.py, cli.py configuration and local entry points
tests/unit/                   normalization, decoding, schemas, metrics, registry
tests/integration/            mock pipeline, CLI, exports and failures
scripts/make_sample.py        reproducible original tone fixture
examples/                     tone WAV and provenance
docs/                         environment, architecture, models and research protocol
```

## Status and next step

See `docs/IMPLEMENTATION_REPORT.md` for the required A–G report and exact validation evidence,
`docs/ENVIRONMENT_REPORT.md` for hardware constraints, and `docs/MODEL_SELECTION.md` for cited
model revisions and compatibility caveats. Git is initialized locally; no remote, commit, or push
has been created. Generated outputs, weights, private audio, environments and secrets are ignored.

M2 remains incomplete until an approved checkpoint and consented short Persian speech run through
the actual adapter. Schema 1.1 adds runtime/decoding provenance; the reader still accepts schema 1.0.
Studio/Lab UI, API, VAD, segmentation and diarization are deliberately deferred.
