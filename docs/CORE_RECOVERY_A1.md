# Core Recovery A1 — opt-in file execution profiles

The no-argument Windows launcher retains the reference CPU environment and large-v3
configuration. No dependencies or models are installed by startup. No live service
is enabled by file profiles. Existing live configurations remain separate.

From the repository root:

```bat
start-studio.cmd
start-studio.cmd --profile small-gpu-strict
start-studio.cmd --profile turbo-gpu-strict
start-studio.cmd --profile small-cpu
start-studio.cmd --runtime accelerated --profile legacy-large-cpu
```

Explicit file profiles choose `.venv312`; no arguments choose `.venv-verify`.
`--runtime reference|accelerated` overrides this choice. `PERSIANASR_PYTHON`
selects an exact interpreter and takes precedence; an invalid selection fails.
The reference interpreter bootstraps the CMD entry point, then dispatches before
model loading. Missing reference bootstrap requires an explicit interpreter.
No interpreter fallback occurs after selection or prerequisite failure.

Existing `--config`, `--output`, `--port` and `--storage-limits` overrides remain.
Use an isolated `--output` and different `--port` for acceptance. A file profile
overrides model/device/compute/beam settings while keeping audio and storage limits.
Combining file profiles with a live-enabled configuration is rejected.
Direct `python -m persianasr studio --profile ...` supports the same profile but
uses its current interpreter; use the launcher for interpreter selection/preflight.

The API adds `file_profiles`, `default_file_profile`, `default_backend` and runtime
information to `/api/info`. POST `/api/jobs?profile=small-gpu-strict&mode=short`
selects a profile; legacy `backend=...&mode=...` requests retain their behavior.
Supplying both must name the same canonical model. Unavailable profiles are not
substituted. Presence is structural; full bundle digest verification stays on load.
Readiness is a startup snapshot, and strict initialization rechecks native capability.

Canonical model IDs remain unchanged. Profile fingerprints include execution
settings. A changed profile unloads the old instance on the worker. Accelerated
resource grouping permits only one accelerated model at a time; unload failures
retain ownership and quarantine. The legacy CPU backend stays available.

Job status/result and draft schemas are unchanged. New file jobs write a bounded,
validated `execution.json` beside `status.json`. GET job responses add `execution`
when readable. Historical jobs without it stay readable without rewriting.
The record distinguishes explicit profiles from legacy API requests and captures
actual model/runtime/device/native compute precision and failure stage/category.
Original exports retain their existing schema; execution provenance is available
through the job API and sidecar. Per-chunk result metadata remains authoritative
for long files that change device; A1 does not change long-audio algorithms.

Rollback: shut down normally, then run `start-studio.cmd` with no overrides and
the legacy CPU config. Older code ignores the sidecar and can read unchanged
status/draft files. Do not delete active locks, environments, assets or history.
No default GPU promotion, Transcript V2, alignment migration, live recovery or
workspace redesign is included.


## A1 acceptance — 2026-11-06

- Baseline: 437 Python tests passed (11 native/optional cases deselected), 102 JavaScript tests passed.
- Final: 454 Python tests passed (11 deselected), 104 JavaScript tests passed; Ruff lint and format checks passed.
- Reference environment: 30 focused runtime/profile/registry tests passed before the final shutdown guard; CPU rollback was also checked through the actual launcher.
- Supported startup: `start-studio.cmd --profile turbo-gpu-strict --port 18765 --output <isolated-store>` dispatched from the reference bootstrap to `.venv312`, with live disabled.
- Existing 11.22s mono/16kHz Persian FLEURS WAV used; no downloads. Turbo GPU then Small GPU then Small CPU completed sequentially through HTTP and the Studio worker.
- Native CUDA/int8_float16 was required and reported for both GPU jobs. Small CPU resolved int8 to native int8_float32. All jobs retained one valid segment and TXT/JSON/SRT exports, with fallback=false and no warnings.
- Model switching and resource release were exercised. Whole-device sampled peaks were 1013 MiB (Turbo job), 917 MiB (Small GPU job), and 349 MiB (CPU job including residual CUDA-context allocations). These are sampled whole-device observations, not precise model allocations or comparative performance benchmarks.
- Draft save/read succeeded for each job. The reference CPU startup reopened all three completed jobs and drafts; status/draft hashes stayed unchanged. GPU usage returned to 0 MiB after process exit.
- Runtime dispatch now waits for child cleanup after Ctrl+C; the initial bootstrap traceback was corrected and covered by a regression.
- Acceptance data and the JSON evidence report are outside the repository under the chat artifact directory; production history and benchmark artifacts were not modified.

Changed implementation files: start-studio.cmd; src/persianasr/profiles.py,
config.py, cli.py, studio_launcher.py, registry/__init__.py,
backends/accelerated.py, studio.py and studio.js.
Changed tests: tests/unit/test_file_profiles.py, tests/unit/test_studio_launcher.py,
tests/integration/test_studio.py and tests/studio_recorder.test.cjs.
Documentation: README.md, docs/app-config.schema.json and this document.

Limits: this is file-profile integration, not GPU default promotion or a new
accuracy benchmark. Physical browser/microphone QA and real OOM fault injection
were not performed. Readiness is a startup dependency/device snapshot plus current
quarantine state, with digest checks and native selection enforced at load. Profile
initialization is performed before the existing pipeline timing boundary, so its
processing duration must not be interpreted as total upload-to-result latency.
Historical exports keep their schema; provenance is in the API and execution sidecar.
Long-audio alignment preservation, checkpoints, automatic routing, Transcript V2
and continuous live-speech recovery remain out of scope for A1.
