# Initial implementation report — PersianASR 0.1.0

Historical M0/M1 report. For current 0.2 adapter work and outstanding real-inference validation,
see `MILESTONE_2_PROGRESS.md`; the results below refer to the initial delivery.

2026-10-20, Asia/Tehran. Initial scope: Milestones 0 and 1 only.

## A. Implementation summary

M0: environment inspection, local CPU strategy, isolated Python 3.12 environment, initialized Git,
source-layout repository, verified model cards/revisions and documented architecture/research policies.

M1: strict immutable versioned schemas, JSON configuration, bounded PCM WAV validation and actual
decoding, abstract backend interface, lazy locked registry with failure quarantine/unload, explicitly
simulated mock, shared pipeline, separate raw/display/edited fields, conservative Persian text policies,
TXT/JSON/SRT export, WER/CER edit counts/corpus aggregation, RTF utility, doctor and installed CLI.

**No real speech recognizer exists at this milestone.** Mock output establishes workflow behavior
only. It is labeled in every nonempty export and rejected by result benchmarking. Silence stays empty.

## B. Repository structure

```text
README.md, pyproject.toml, requirements-dev.lock, .gitignore, .env.example
configs/default.json
src/persianasr/
  config.py, cli.py, doctor.py, errors.py, __main__.py, __init__.py
  schemas/, audio/, backends/, registry/, pipeline/, text/, evaluation/, exporters/
tests/conftest.py
tests/unit/          audio, schemas, text, metrics, registry and invariants
tests/integration/  pipeline, CLI, export and failure tests
scripts/make_sample.py
examples/sample.wav, README.md
docs/               environment, architecture, model selection, benchmark protocol,
                    dataset policy, development log, this report, JSON Schema/snapshot
```

`.venv312/` contains the working local environment; `outputs/demo/` holds generated demo exports.
Both are excluded from Git and the source ZIP. Intermediate files use the parent task's work/ directory.

## C. Test results

Executed on Windows 11 / CPython 3.12.14:

| Command | Observed result |
| --- | --- |
| `python -m pip install --no-cache-dir -e ".[dev]"` | Editable build/install succeeded |
| `python -m pytest -q --tb=short` | **85 passed**, zero failed/skipped |
| `python -m ruff check src tests scripts` | All checks passed |
| `python -m ruff format --check src tests scripts` | 24 files already formatted |
| `python -m pip check` | No broken requirements found |
| `persianasr doctor` | Actual local environment JSON; GPU unknown with permission error reported |
| `persianasr models list` | Mock installed; four real candidates unavailable; none loaded on startup |
| `python scripts/make_sample.py` | Original one-second tone fixture generated |
| `persianasr transcribe --backend mock --input examples/sample.wav --output outputs/demo` | Simulated TXT/JSON/SRT written |
| `persianasr metrics --reference "سلام دنیا" --prediction "سلام"` | WER 0.5: one deletion / two words; CER 5/9 |

Commands used explicit `.venv312\Scripts\python.exe` / `persianasr.exe` paths. The PATH setting
below selects the same executables. Initial full testing encountered 36 sandbox TEMP setup errors;
moving TEMP/TMP into workspace work/ resolved them. Lint findings were fixed and rechecked.

Tests cover Unicode/raw retention, exact metrics/empty references, four PCM widths, missing/invalid/
truncated/oversized/overlong inputs, timestamp/word invariants, serialization, exports, unsupported
features, load/unload/factory/inference/memory failures, concurrency, mock workflow and CLI errors.
No code-coverage percentage was measured. No real-model tests were collected; the marker is reserved
for M2. There are no fabricated passes or mock accuracy claims.

Unresolved: GPU/VRAM unknown, FFmpeg/Docker absent, default Python 3.9 below supported minimum,
other OS/Python versions untested, no genuine Persian recording provided. Real-model performance
is unmeasured. PCM WAV only; VAD, resampling, segmentation and alignment remain future work.

## D. Demonstration

From this repository in PowerShell, using its prepared environment:

```powershell
New-Item -ItemType Directory -Force ..\..\work\temp | Out-Null
$env:TEMP = (Resolve-Path ..\..\work\temp).Path
$env:TMP = $env:TEMP
$env:PATH = "$PWD\.venv312\Scripts;$env:PATH"
python -m pip install -e ".[dev]"
python -m pytest -q
persianasr doctor
persianasr models list
python scripts\make_sample.py
persianasr transcribe --backend mock --input examples\sample.wav --output outputs\demo
persianasr metrics --reference "سلام دنیا" --prediction "سلام"
```

Fresh installation: select Python 3.10+ explicitly, create a venv, install `.[dev]`, then run the same
tests/CLI commands; see README. Tested interpreter is 3.12.14. No activation-policy change is needed.
`requirements-dev.lock` pins observed transitive packages. `--normalization evaluation-v1` selects
the documented evaluation policy. Configuration: `--config configs/default.json`. Selecting no
timestamps requires `--formats txt json`; SRT refuses to manufacture missing segment intervals.

## E. Architectural decisions

- One package/shared schema before API/frontend; no Redis/Celery/service dependencies.
- Decode once into bounded PCM plus original metadata; native wave works without absent FFmpeg.
- Lazy registry leases default to one inference; per-backend locks protect non-thread-safe instances.
  Unload waits for leases. Failed cleanup retains quarantined instances for explicit retry.
- Strict capability checks; no silent model/device substitution, fabricated confidence or word times.
- Separate raw/display/edited text; semantic restoration absent. Whole-text edits cannot align SRT.
- Small pinned core; Torch, NeMo and pyannote are future optional environments.
- Deterministic count-based metrics with explicit empty-reference behavior and simulation exclusion.

Tradeoffs: decoding retains bounded PCM in memory, cached real models will need explicit unload,
and filesystem failures can leave partial exports. See ARCHITECTURE.md for exact boundaries.

## F. Research readiness

Ready: deterministic metric primitives, independent normalization, provenance-ready contracts,
original text/audio metadata, measured software stages, cited model and dataset starting points.

Missing: real adapters/predictions, licensed evaluation audio, validated manifests, experiment runner,
full runtime/device/precision metadata, CUDA synchronization, alignment/error-category reports,
confidence intervals and two actual systems on the same set. No thesis research contribution or
model superiority is claimed from this engineering foundation.

## G. Next milestone

M2: assess usable GPU/VRAM or explicit CPU feasibility, obtain approval for the named baseline
`openai/whisper-large-v3` at its recorded commit, and obtain short consented Persian speech. Add its
own verified Transformers processor/model adapter in an isolated environment, record runtime/device/
precision, execute real transcription and timestamp/export checks, then add a marked integration test.
If large-v3 is infeasible, propose a named lightweight integration-test checkpoint or explicit remote GPU
plan. No substitution has been selected. No checkpoint download, training, paid compute, external audio
upload or later-milestone implementation was started.
