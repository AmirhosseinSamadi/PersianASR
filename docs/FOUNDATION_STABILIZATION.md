# v0.8.1 Foundation Stabilization — engineering verification

Date: 2026-10-22, Asia/Tehran. Repository: D:\PersianASR. Baseline commit: 4d5f2b0.

## 1. Summary

Implemented and verified the scoped foundation changes on Windows / CPython 3.12.14. Existing
architecture and inference defaults are preserved. No deferred draft/history, benchmark-runner,
VAD, cancellation, extra backend or GPU work was implemented. No commit, tag or push was created.
The release remains a development preview with an explicitly retained vulnerable runtime version;
it is not a general security or Persian-accuracy certification.

Initial Git status was clean. No applicable AGENTS.md or existing CI workflow was found. The
original supplied technical audit was read and each in-scope finding checked against actual code.

## 2. Changes

| Files | Purpose |
|---|---|
| pyproject.toml, src/persianasr/__init__.py | Version 0.8.1; align Safetensors to tested 0.7.0; include trusted JSON as package data. Existing locks' other pins unchanged. |
| src/persianasr/backends/whisper_assets.py | Preserve integrity-only API; add independent reference verification and explicit scope fields; reject extra runtime loader inputs. |
| src/persianasr/backends/whisper-trusted-assets.json | Ten project-reviewed reference digests from official pinned repository/LFS metadata; no publisher signature claim. |
| src/persianasr/backends/whisper.py | Require independent reference before library loading; explicit remote-code opt-out; remove overbroad named-class security comment. |
| src/persianasr/cli.py | Strong verification for prepare/verify; define the meaning of legacy verified=true with computed verification fields. |
| tests/unit/test_foundation_stabilization.py | Seven trust-boundary/dependency regressions, including forged config+manifest and missing independent trust. |
| tests/unit/test_whisper_adapter.py | Inject synthetic trust reference only for library spies; check explicit loading flags. |
| tests/integration/test_whisper_runtime.py | Separate text success from optional alignment; validate times when present; two default text-only contract cases; no invented SRT. |
| README.md, docs/HISTORY.md | Replace conflicting status/install narrative with current instructions; preserve old README separately as history. |
| SECURITY.md, docs/MODEL_ASSET_TRUST.md | Advisory reachability, residual risks and integrity/provenance/reference/signature semantics. |
| docs/ARCHITECTURE.md, MILESTONE_2_PROGRESS.md, MODEL_DOWNLOAD_STATUS.md, STUDIO.md | Distinguish historical evidence from current status; link current trust/security/verification documents. |
| .github/workflows/ci.yml | Python 3.12 lightweight+audio tests, Ruff, Node checks and wheel inspection; no ASR runtime/model download; read-only repository permissions. |
| scripts/check_wheel.py | Verify Studio assets and independent reference in wheel; reject accidental audio/weight payloads. |
| docs/DEVELOPMENT_LOG.md | Record the observed scoped implementation and validation. |

## 3. Audit resolution

| ID | Status | Evidence / boundary |
|---|---|---|
| F01 | Resolved | All 36 CPU lock pins match installed versions in a new isolated environment; project extras agree; pip check/editable/build pass. |
| F07 | Partially resolved | Advisory/source reachability reviewed, trust boundary hardened, risk documented. Transformers 4.57.6 remains affected; no patched-major validation or comprehensive dependency scan claimed. |
| F08 | Resolved | Local integrity and claimed provenance are distinct from independent reference matching. Publisher-signature verification remains false. Actual pinned local bundle and forgery regressions pass. |
| F10 | Resolved | Current README, reference install/startup/testing instructions and explicit limitations; old narrative moved to history. |
| F11 | Resolved | Text-only output accepted; absent alignment warns when requested and omits SRT; present times validated; invalid-offset regressions retained; real pretrained smoke passes. |

F07's remaining upgrade is not marked complete. The milestone's documented-risk alternative is
fulfilled; the package must not be described as fully patched or certified safe for arbitrary
third-party model bundles. See SECURITY.md for selected advisories and follow-up criteria.

## 4. Verification

All commands ran from D:\PersianASR. Outputs are retained locally under
`outputs/v081-stabilization-20261022/` (not distributed as benchmark evidence).
On this sandbox TEMP/TMP were set to D:\PersianASR\.test-temp.

### Installation and isolation

Created a new .venv-verify using bundled CPython 3.12.14 with ordinary `-m venv`, without
`--system-site-packages`. include-system-site-packages=false and ENABLE_USER_SITE=false were
checked. Imported packages resolve inside .venv-verify, not the old environment or global packages.

Executed installation sequence:

```powershell
& 'C:\Users\p Lenovo\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m venv .venv-verify
.\.venv-verify\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv-verify\Scripts\python.exe -m pip install --no-deps --no-index --no-build-isolation -e .
.\.venv-verify\Scripts\python.exe -m pip install --no-build-isolation -e '.[dev,audio]'
# Normal full CPU install was interrupted while the official Torch wheel stalled:
.\.venv-verify\Scripts\python.exe -m pip install -r requirements-whisper-cpu.lock
# After independently downloading/checking that same official library wheel:
.\.venv-verify\Scripts\python.exe -m pip install --no-deps 'outputs/v081-stabilization-20261022/library-wheel/torch-2.8.0+cpu-cp312-cp312-win_amd64.whl'
.\.venv-verify\Scripts\python.exe -m pip install -r requirements-whisper-cpu.lock
.\.venv-verify\Scripts\python.exe -m pip install --no-build-isolation -e '.[dev,whisper]'
.\.venv-verify\Scripts\python.exe -m pip check
```

The normal 619,352,539-byte Torch **library** transfer stalled and was explicitly interrupted.
The same official CPU-index wheel was fetched with checked byte ranges and verified against the
index's SHA-256 `2be20b2c05a0cce10430cc25f32b689259640d273232b2de357c35729132256d` before installation.
The subsequent full-lock and editable installation succeeded. No model weight was downloaded.
This is a verified clean package installation with a transport workaround, not a claim that the
first uninterrupted one-command network download succeeded.

`fresh-reference.json` records all 36 matching lock versions and actual import paths for Pydantic,
NumPy, SciPy, Torch, Transformers, Safetensors and Hub. Named Whisper classes import successfully.
The pre-existing development environment also passed pip check and was updated editable to 0.8.1.

### Actual command results

| Command | Actual result |
|---|---|
| `.\.venv-verify\Scripts\python.exe -m pytest -q --tb=short` (dev only) | Passed: 254; skipped: 23 missing optional audio-library cases; deselected: 9. |
| Same command after `.[dev,audio]` | Passed: 277; deselected: 9. |
| Same command after full CPU reference installation | Passed: 277; deselected: 9 (final integration). |
| `.\.venv-verify\Scripts\python.exe -m pytest -q -m runtime --tb=short` | Passed: 6; deselected: 280. Includes untrained local Safetensors load/generate and PCM conversions; not Persian recognition. |
| `.\.venv-verify\Scripts\python.exe -m pytest -q -m real_model --basetemp outputs/v081-stabilization-20261022/real-fresh --tb=short` | Passed: 1; deselected: 285. Existing pretrained weights and legitimate public FLEURS sample. No reference-scored quality claim. |
| `& 'C:\Users\p Lenovo\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' --test tests/studio_recorder.test.cjs` | Passed: 12; failed: 0. Used bundled Node executable; fake devices/DOM, not browser/microphone acceptance. |
| `.\.venv-verify\Scripts\python.exe -m ruff check src tests scripts` | Passed. |
| `.\.venv-verify\Scripts\python.exe -m ruff format --check src tests scripts` | Passed: 49 files formatted. |
| `.\.venv-verify\Scripts\python.exe -m pip check` | Passed: no broken requirements. |
| `.\.venv-verify\Scripts\python.exe -m pip wheel --no-deps --no-build-isolation --wheel-dir dist .` | Passed: persianasr-0.8.1-py3-none-any.whl, 65,501 bytes. |
| `.\.venv-verify\Scripts\python.exe scripts/check_wheel.py dist/persianasr-0.8.1-py3-none-any.whl` | Passed: HTML, both JS files and trusted JSON included; no model/audio in wheel. |
| `.\.venv312\Scripts\python.exe -m persianasr models verify --config configs/whisper-cpu.json` | Passed: local SHA256 + independent reference matched; publisher_signature_verified=false. |
| `.\.venv312\Scripts\python.exe -m pytest -q -m media_tools -rs` | Skipped: 2; deselected: 284. FFmpeg/ffprobe absent; not passed. |
| `git -c core.safecrlf=false diff --check` | Passed. Final changes remain uncommitted. |

For real smoke, HF_HUB_OFFLINE=1, TRANSFORMERS_OFFLINE=1, OMP_NUM_THREADS=4 and MKL_NUM_THREADS=4
were set, plus PERSIANASR_REAL_CONFIG=configs/whisper-cpu.json and PERSIANASR_REAL_AUDIO pointing to
`outputs/fleurs-fa-pilot-20261021/dataset/audio/000000-28dbef9ddfce.wav`. Source SHA-256:
`28dbef9ddfce00ae19e9dc09b0ead90bba4a2b7b02dd9d882d1a97d2f32c5209`.
The development environment independently passed its own 277 default / 6 runtime / 1 real tests.
Outputs are preserved; no transcript/segment was replaced to make a test pass.

Not executed: hosted GitHub Actions, a patched Transformers major, comprehensive transitive
advisory scanning, other Python/OS combinations, real browser/microphone QA, representative Persian
quality or new benchmark scoring. CI YAML was parsed locally; hosted success is not inferred.

## 5. Remaining risks

Transformers' retained version is affected; refer to SECURITY.md. Repository digests are an
independent project trust anchor, not a publisher signature or defense against modified project
code / post-check filesystem races. Locks are pinned lists without distribution hashes. The fresh
reference was Windows/3.12 only. Browser and compressed-codec acceptance remain unverified.
Existing draft loss, restart history, cancellation, fixed-boundary audio limitations and lack of
reproducible benchmark packaging remain deferred. Test success is not a Persian ASR accuracy claim.

## 6. Next milestone

For v0.8.2, version the manifest-driven inference runner, public-data retrieval instructions,
frozen reference policies/provenance and independent score verification. Keep model comparison
claims conditional on actual adapters and shared inputs. Separately validate the patched-runtime
migration before broader distribution; do not add unrelated product features to this milestone.
