# PersianASR v0.8.4 — Functional Reliability & Presentation Readiness

2026-10-23, Asia/Tehran. This is a continuation of the existing dirty v0.8.3 working copy.
No commit, tag, push, destructive Git operation, user-recording deletion, model download, dependency
upgrade or benchmark overwrite was performed. No AGENTS.md was present in the repository or its
applicable D-drive parent. The repository, v0.8.3 report, Studio reliability documentation, source,
tests, local environments and actual job artifacts were inspected before implementation.

**Implementation complete. Automated verification complete. Real-world acceptance partial.**
Real file-to-Whisper/browser/edit/export/restart acceptance passed. Physical microphone acceptance
is explicitly pending. The release remains a preview and is **not yet certified presentation-ready**.

## A. Implementation summary

- Resume and recheck AudioContext after asynchronous permission/worklet setup; reject a context
  that still cannot run and tracks that ended during setup. Capture never reports readiness merely
  because the click/timer succeeded.
- Ignore empty PCM batches, count actual nonempty batches/samples, compute cumulative peak/RMS
  and distinguish no PCM from exact digital silence. Detect PCM delivery stopping after initial
  signal; retain a partial interrupted WAV for review, suppress automatic ASR, and bound stop wait.
- Opt-in page-local diagnostics show permission/track/context/rate/counts/signal/WAV bytes and
  upload initiation/response. They contain no samples, transcripts, device IDs or track labels;
  they are not logged to Console, persisted or sent as telemetry. Friendly input names remain
  visible only in the existing input selector/active-device UI.
- Maintain native-rate mono PCM16 WAV capture and existing worklet downmix, transfer and final
  flush contracts. Do not change gain, add VAD, invent audio or switch capture backends.
- Reject digitally silent uploads in Studio before any ASR load, including unsigned PCM8's 128
  midpoint and signed PCM16/24/32 zero samples. Keep core/research silence behavior unchanged.
- Validate selected file extension/size/emptiness before replacing the current source. Server
  decoding remains authoritative. Upload failure retains the visible editor and source preview;
  move to a new job only after acceptance. Translate common upload/silence/network failures.
- Existing Windows entry point chooses `.venv-verify`, then `.venv312`, then `.venv`; explicit
  `PERSIANASR_PYTHON` overrides selection without silent fallback. Check Python 3.12, matching
  package metadata, pinned core/Whisper requirements, `pip check`, config and structural model
  availability. Print effective version/environment/config/model path and local URL. Explain
  occupied-directory recovery; leave direct developer CLI workflows available.
- Real browser cancellation exposed a terminal/cleanup race: the page stopped polling after
  terminal metadata appeared, while the backend still owned the active slot. That stale info kept
  retry/record/upload disabled until manual refresh. Continue bounded-interval reconciliation
  until the slot is released. The regression reproduces delayed cleanup without weakening the
  server's ownership guard or enabling work before cleanup completes.
- Bump source/package to 0.8.4, update wheel/CI checks, add a source-only release packager and
  current startup/acceptance documentation. No UI redesign or advanced ASR feature was added.

## B. Microphone root-cause analysis

**Confirmed historical evidence:** the earlier report inspected five 48 kHz mono PCM16 user WAVs
with positive duration and every sample zero. This confirms digital silence in those files. It
does not identify Windows permissions, a device, a driver, muted hardware, browser processing or
graph/channel behavior as the cause. Those private recordings were not copied or archived here.

**Confirmed code findings:** the old capture flow resumed its context before permission, but did
not assert it was running after asynchronous setup; it did not reject a track ending while the
worklet loaded; the no-frame watchdog only handled the case where no frame ever arrived. Regressions
reproduce these states with controlled devices and verify guards/recovery. The existing graph is
source -> capture worklet -> zero-gain output -> destination, retaining an active silent output
branch. The existing processor averages input channels and transfers PCM16 buffers; tests verify
quantization, native-rate WAV headers, exact budgets, partial flush and sample preservation.

**Software evidence:** suspension, late setup/cancellation, missing frames, post-signal stalls,
permission/device failures, digital silence versus one-LSB signal, final WAV assembly failure,
cleanup and opt-in aggregate statistics pass deterministic tests. They do not prove hardware capture.
Opposite-polarity channels can cancel under arithmetic downmix; there is no evidence that this
caused the historical recordings, so the channel contract was not changed speculatively.

**Real browser observation:** the normal loopback page loads. Starting capture reaches permission
waiting, with no actionable permission prompt or stream exposed by this in-app environment.
Cancellation restores idle controls and preserves the saved editor. No browser security bypass,
fake input, tunnel or alternative origin was used. There is no physical-microphone success claim.
Device selection/permission denial, live track mute, audible speech capture, recording playback,
WAV download and microphone-to-Whisper remain manual gates in REAL_WORLD_ACCEPTANCE.md.

## C. Significant modified files

| File | v0.8.4 change |
|---|---|
| `src/persianasr/recorder.js` | Context/track guards, stall handling, aggregate diagnostics, explicit no-PCM/WAV errors |
| `src/persianasr/studio.html` | Opt-in diagnostics, file validation, Persian failure guidance, editor retention on upload failure |
| `src/persianasr/studio.py` | Studio-only exact digital-silence rejection before ASR |
| `src/persianasr/studio_launcher.py` | Reference CPU environment/config/model preflight and startup/occupied-directory guidance |
| `start-studio.cmd` | Deterministic environment selection, explicit override and forwarded CLI options |
| `tests/studio_recorder.test.cjs` | Targeted simulated recorder/device/diagnostic/upload regressions |
| `tests/integration/test_studio.py` | Real HTTP silent-upload rejection for four integer PCM widths |
| `tests/unit/test_studio_launcher.py` | Metadata/pin/dependency checks and option/error behavior |
| `pyproject.toml`, `src/persianasr/__init__.py` | Matching version 0.8.4 |
| `scripts/check_wheel.py`, `.github/workflows/ci.yml` | Include launcher and inspect the 0.8.4 wheel |
| `scripts/build_source_release.py` | Explicit source allowlist, per-file manifest, CRC/hash verification, no overwrite |
| `README.md`, `docs/STUDIO.md` | Correct current launch/version/status; older dated evidence stays clearly historical |
| `docs/REAL_WORLD_ACCEPTANCE.md` | Exact startup, manual physical checks, troubleshooting and sign-off |
| This report / release copy | Implementation, evidence, limitations and risks |

The worktree also contained earlier modified/untracked benchmark, model-trust, persistence and
draft files at session start. Those are preserved and are not falsely attributed to this milestone.
`drafts.js`, `studio_storage.py`, capture-worklet and research contracts were reused as-is.

## D. Verification matrix

| Workflow/check | Status | Evidence and practical limits |
|---|---|---|
| Baseline | Passed | 330 Python tests, 9 deselected; 32 Node tests before changes |
| Recorder DSP/lifecycle/diagnostics | Passed, automated | Simulated devices/worklet/DOM only; 43 total JS tests including drafts |
| Actual physical microphone | Blocked/pending | Browser permission request did not yield an exposed stream; cancellation passed |
| File chooser/preview | Passed, real browser | Existing FLEURS PCM WAV selected; player duration 11.22, readyState 4, paused false; human listening not asserted |
| Real Whisper upload/result | Passed, real browser + model | Genuine Persian text, model.simulated=false, pinned large-v3, CPU float32 |
| Draft manual/empty save/reload/autosave | Passed, real browser | Empty editor remained empty after reload; Persian edit saved as revision 2 |
| Original/edited downloads | Passed, real browser + file comparison | Original TXT/JSON/SRT byte-identical to server exports; edited JSON retained raw/display and matched draft |
| Restart history/draft | Passed, real server + browser | Ctrl+C, same output root/launcher, reload restored completed job and edited draft |
| Revision conflicts/job switching | Passed, automated + real browser | Stale second-tab edit retained after conflict; explicit restore and switching completed jobs preserved drafts |
| Queued/running cancellation and retry | Passed, automated + real browser | Two real jobs cancelled with no exports; fixed automatic control recovery; a real retry completed; queued case automated only |
| Invalid/empty/silent upload | Passed, automated | Real HTTP bad input rejection; PCM8/16/24/32 silence never loads backend |
| Disk/quota/network failure | Passed, automated | Isolated persistence tests and UI upload-failure regression preserve existing data |
| Laptop layout/Console | Passed, real browser | 1366x768 and 1024x768 without horizontal overflow; RTL editor; no captured warning/error logs |
| Windows launcher/reference runtime | Passed | Existing entry point starts 0.8.4 in `.venv-verify`; occupied root rejected with URL guidance |
| Package/dependencies/lint | Passed | Commands below; hosted CI not executed |
| Compressed media conversion | Blocked | FFmpeg/ffprobe absent; no conversion acceptance claim |
| Physical-device error matrix | Not executed | OS mute, denial, busy/unplugged input and hardware start/stop checks remain manual |

### Actual commands and results

Commands were run from `D:\PersianASR`, with the prepared Python 3.12.14 and bundled Node:

```powershell
.\.venv-verify\Scripts\python.exe -m pytest -q --tb=short --basetemp .test-temp/v084-baseline
# 330 passed, 9 deselected (18.66 s)
.\.venv-verify\Scripts\python.exe -m pytest -q --tb=short --basetemp .test-temp/v084-final2
# 339 passed, 9 deselected (19.10 s)
.\.venv-verify\Scripts\python.exe -m pytest -q --tb=short --basetemp .test-temp/v084-final3
# Final source: 339 passed, 9 deselected (18.65 s)
node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs
# 43 passed, 0 failed
.\.venv-verify\Scripts\python.exe -m ruff check .
.\.venv-verify\Scripts\python.exe -m ruff format --check .
.\.venv-verify\Scripts\python.exe -m pip check
.\.venv312\Scripts\python.exe -m pip check
git diff --check
# All passed; Git emitted only existing LF/CRLF conversion notices.
# Ruff format check: 56 Python files already formatted.
.\.venv-verify\Scripts\python.exe -m pip install --no-index --no-deps --no-build-isolation -e .
.\.venv312\Scripts\python.exe -m pip install --no-index --no-deps --no-build-isolation -e .
# Both offline editable installs: 0.8.4; no dependency/weight downloads.
.\.venv-verify\Scripts\python.exe -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .
.\.venv-verify\Scripts\python.exe scripts/check_wheel.py dist/persianasr-0.8.4-py3-none-any.whl
# Wheel built and resources inspected; no audio/model assets in wheel.
.\start-studio.cmd --output outputs/v084-acceptance/jobs --port 8765
# Actual browser acceptance instance; separate from all existing user jobs.
```

Sandbox attempts were not counted as passing tests: default pytest temporary-directory creation
failed; a later sandbox run had 49 HTTP failures with WinError10013 and 290 passes. Re-execution
with granted loopback/filesystem permission passed all 339. Offline pip initially hit sandbox temp
permissions and succeeded with approval. Initial browser navigation to the sandbox-isolated listener
timed out; the same documented loopback launcher with network permission loaded normally. No URL
security restriction was bypassed. Earlier lint findings were corrected before final checks.
Nine optional pytest cases remain deselected; they are not additional passes. The genuine browser
Whisper run is separate evidence rather than a claim that optional markers ran. No hosted CI or
new representative accuracy benchmark was executed.

### Genuine inference evidence

Input: existing attributed Google FLEURS `fa_ir/test/10051486205118679596.wav`, retained decoded
PCM16 conversion, 16 kHz mono, 179,520 samples, 359,084 bytes, 11.22 s. Attribution/license and
conversion history: `outputs/fleurs-fa-pilot-20261021/ATTRIBUTION.md` and sample-provenance.json.
Input SHA256: `9e4e59cda7428016714a494358b10e623b5b2df283dc633a68c658ea597cb1d5`.
This was legitimate retained public speech; no synthetic tone or mocked text substituted for ASR.

Model: `openai/whisper-large-v3`, revision `06f233fe06e710322aca913c1bc4249a0d71fce1`;
Transformers 4.57.6, Torch 2.8.0+cpu, NumPy 1.26.4, SciPy 1.13.1, CPU float32, Persian transcription,
beam size 1, do_sample false, segment timestamps. Job: `4867e277-9917-4ee5-bf6f-908bac754b19`.
Reported processing 58.268 s, inference 23.031 s. These single-run times include uncontrolled local
conditions and are not performance claims. Text contained recognition errors; no new WER/CER is
claimed. Complete valid model alignment allowed the original SRT download.

Additional genuine browser lifecycle acceptance: jobs `9ce0e405-964a-48cd-bdf0-9f2e9db681fa`
and its retry `64f9adb4-a7af-4f34-af82-1b31757a9474` reached cancelled with null results and no
exports. The initial run exposed stale disabled controls after cleanup; the fixed page recovered
without manual refresh in the retest. Retrying again created `28f6e8e2-d8c9-4608-8f27-7e334949ab09`
and completed genuine ASR (reported processing 36.907 s). The original completed job/draft stayed
intact. A second tab then received a real revision conflict, retained its typing, restored the
saved version explicitly and switched completed jobs without losing their saved drafts. Neither
cancelled job was deleted. The queued-cancellation boundary remains separately verified in tests.

Sanitized aggregate evidence: `outputs/v084-acceptance/verification.json`; actual job/audio/exports
and drafts remain in the separate acceptance output root. Browser screenshot:
`outputs/v084-acceptance/studio-laptop.png`. Browser downloads remain in Windows Downloads. None
of these runtime artifacts or transcripts belongs in the source archive.

## E. Acceptance guide

Follow [REAL_WORLD_ACCEPTANCE.md](REAL_WORLD_ACCEPTANCE.md) for exact machine startup, recording,
WAV export, browser Console/Network checks, all workflows and the pass/fail recording template.
It separates automated, browser, physical-device and real-model evidence. Physical recording is
the essential remaining demonstration gate, together with human playback/listening confirmation.

## F. Engineering risks

- The original all-zero recording root cause is unproven. Software guards/diagnostics do not
  establish that the selected physical Windows input produces audible speech.
- The in-app browser cannot complete the exposed permission flow here; real Chrome/Edge with the
  user's physical device must complete the guide. No recording download/playback is claimed from
  hardware. Browser file playback state does not certify the user's speakers/headphones.
- CPU initialization/generation can be slow. Cancellation is cooperative and cannot immediately
  interrupt an active model call; retry creates a new job without deleting original retained data.
- Studio-only exact-silence rejection is not VAD: nonzero noise, inaudible low-level signal or
  anti-phase stereo cancellation is not certified as useful speech. All uploads remain bounded.
- No FFmpeg/ffprobe were found. Studio accepts integer PCM WAV; compressed conversion and broad
  browser/OS coverage remain unverified.
- Keep existing bounded storage, revision conflicts, offline/trusted-model checks and local-only
  Host/origin/token protections. Local file rescue is best effort, not a filesystem transaction
  or power-loss guarantee. Upload responses can be lost after server acceptance; inspect history.
- `SECURITY.md`'s documented Transformers 4.57.6 residual vulnerability risk remains OPEN. No major
  runtime upgrade, new advisory scan or patched-security claim is made. Independent asset hashes,
  named offline loaders, safetensors and trust_remote_code=false remain intact. Do not expose
  Studio publicly or substitute untrusted model files.

## G. v0.8.5 recommendations — not implemented

After completing physical acceptance: refine Persian status/save hierarchy, keyboard focus and
accessibility, compact laptop spacing, legibility/contrast, microphone selection and review-first
discoverability. Use observed user feedback to refine the existing design. Do not infer permission
to add models, VAD, diarization, training, analytics or broad architectural changes.

## H. Release artifact

`releases/PersianASR-v0.8.4-preview.zip` is created from the reviewed working source, including
pre-existing uncommitted source improvements. It contains a SOURCE-MANIFEST.json with every file's
size/SHA256; ZIP CRC and per-file hashes are verified, with adjacent whole-archive SHA256.
Explicit allowlisted source roots exclude Git metadata, environments, build/dist, weights, cached
datasets, user WAVs/transcripts, credentials and all runtime outputs. Only the existing generated
`examples/sample.wav` fixture is included. Existing releases stay untouched. Packaging uses
`python scripts/build_source_release.py` and refuses to overwrite an existing archive.
