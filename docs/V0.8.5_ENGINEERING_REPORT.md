# PersianASR v0.8.5 — Professional Studio UI/UX & Presentation Experience

2026-10-23, Asia/Tehran. Implemented in the existing dirty v0.8.4 checkout. Earlier
uncommitted reliability, recorder, benchmark and model-trust work is preserved. No commit,
tag, push, destructive Git operation, user-job deletion, model/dependency download, new framework,
ASR algorithm change or benchmark overwrite was performed.

**Delivery:** professional Persian Studio implemented; genuine browser file inference and
review/edit/save/download/restart verified. The user confirmed microphone success before this
session. This agent did not independently verify audible hardware capture in v0.8.5; final
physical presentation acceptance remains in the Windows checklist.

## A. Baseline and UI/UX audit

Reviewed architecture, docs/reports, all Studio assets, API/storage/draft contracts, launcher,
tests, approved local speech/model assets and release process. No applicable AGENTS.md was
found in the repository or D-drive parent. Before substantial redesign: **339 Python passes,
9 optional deselected; 43 JS passes**, plus actual browser upload of public Persian speech to
genuine Whisper. See [V0.8.5_BASELINE.md](V0.8.5_BASELINE.md).

| Previous issue | Implemented improvement |
|---|---|
| History hidden on mobile; wording implied session-only retention | Persistent-history wording, mobile top link and reachable history at all sizes |
| ID-only history lacked selection/date context | Actual Persian creation date/time, status, isolated short ID and current-item styling |
| Advanced model/storage/debug controls crowded capture | Expandable settings, storage and diagnostics, with no additional pages |
| Automatic submission default discouraged listening first | Review-first recording; explicit opt-in automatic conversion remains available |
| Upload looked like a drop target without a drop interaction | Real single-WAV drop shares picker validation and busy-state guards |
| Reopened transcript had no audio player | Separate retained-job audio player beside the editor, with retryable load errors |
| Recovery/original exports competed with current-text actions | Prominent edited TXT/JSON; disclosed original exports, timing, raw text and restoration |
| Empty instructions remained during processing | State-aware processing/failure/cancellation/interruption guidance and honest progress |
| Mobile history could reveal the result panel's bottom | Opening a job explicitly focuses and scrolls to its result header |
| Small type and mixed-direction metadata hindered review | Larger RTL editor, consistent surfaces/spacing/focus, LTR media/model data and isolated IDs |

## B. Implementation and integration

The semantic shell provides simple anchor navigation, upload/record tabs, a three-step journey,
last-confirmed local-connection state and disclosed processing settings. Recording defaults to
review-first and pauses both players. Existing device/PCM/timer/meter/silence/flush/cleanup and
draft revision algorithms are preserved.

Selection/drop checks extension, emptiness, configured byte budget, one-file policy and busy
state before replacing the source. Browser duration is measured metadata; server PCM decoding
remains authoritative. Failed selection/upload preserves usable source and editor. Uploaded
files never start expensive inference automatically.

The UI distinguishes transport upload, queue, running, cancelling, complete, failed and
interrupted states. Model preparation/execution share actual backend `running`, since the API
provides no finer stage. Indeterminate progress clears previous chunk values; determinate
progress uses only actual completed chunks. No percentage, estimate, waveform or alignment
is invented. Terminal-view polling reconciles another active job until its slot clears.

The selected transcript has its own native audio player: play/pause, seeking and elapsed/total
time. It is distinct from the next-input preview; playing either pauses the other. Serial
guards reject stale audio responses, and Blob URLs are revoked when replaced/deleted/exited.
Audio-load errors leave editing available and expose retry.

Existing autosave/manual save, empty drafts, local rescue, revision conflicts and explicit
restoration remain. Job switching updates draft feedback; a no-op explicit save gives feedback.
Edited TXT/JSON use current editor text. Original raw/display/export data stays separate.
Original SRT is offered only when actually supplied by the backend, with unavailable guidance
otherwise. Deletion retains native confirmation and moves under job management. Cancellation,
retry and persistence schemas remain unchanged.

Incrementally split presentation into `studio.html`, `studio.css` and `studio.js`, retaining
plain JavaScript and existing recorder/draft modules. There is no frontend build dependency,
external font request or new framework. New assets are explicitly served and packaged.

The sole backend feature is **GET /api/jobs/{id}/audio**: completed jobs only, fixed `input.wav`
path, existing safe-path/store reads, configured upload-byte bound and existing token/Host/origin
guard. Header-authenticated fetch produces a Blob URL, keeping tokens out of media URLs.
Unreadable/missing/oversized audio fails safely. No API or persistent schema was replaced.
Audio is buffered within the upload budget; HTTP Range streaming is not implemented.

## C. Design system

| Convention | Decision |
|---|---|
| Theme | Offline light theme: slate text, gray background, white surfaces, restrained indigo |
| Primary / hover / soft | `#4d46bd` / `#3e379f` / `#efedfb` |
| Background / surface / ink / muted | `#f5f6fa` / white / `#202c42` / `#59657a` |
| Semantic states | Success `#176b53`, warning `#7a5315`, error `#a02740`, corresponding pale surfaces |
| Typography | Tahoma / Segoe UI / Arial system fallback; 14 px body; 17 px, 2.3 line-height editor; 16 px mobile editor |
| Spacing / shape | Named 4/8/12/16/24/32 px scale; 16 px panels, 9 px controls, subtle borders/shadow |
| Interaction | 44 px button/disclosure targets; 48 px primary action; 3 px focus outline; short 150 ms transitions |
| Components | Primary/secondary/text/danger buttons, disclosures, status/warnings, native file/audio, source preview, editor/save row, export bar |
| RTL | Logical properties, RTL editor, LTR model/audio, bdi IDs/times and plaintext isolation; no copied direction-control characters |
| Responsive | Desktop/laptop columns, compact stacking, mobile history below with top link; reduced laptop decoration keeps initial conversion action in view |
| Accessibility | Skip link, named landmarks/inputs, keyboard tabs/Home/End, native disclosures/confirmations, result focus, deduplicated live statuses, reduced-motion rule |

Keyboard/semantics were checked; this is not a formal WCAG or physical NVDA sign-off.

## D. Significant files

| File | Purpose |
|---|---|
| `src/persianasr/studio.html` | Persian capture/review/history/navigation, accessible labels and disclosures |
| `src/persianasr/studio.css` (new) | Tokens, consistent components, recording/status, responsive/focus styles |
| `src/persianasr/studio.js` (new) | Extracted coordinator, drop/selection, UI state, history and retained-audio review |
| `src/persianasr/studio.py` | Two new static assets and bounded authenticated audio route |
| `tests/studio_recorder.test.cjs` | Preserve previous assertions; extracted-script harness; 10 new UI regressions |
| `tests/integration/test_studio.py` | Static/audio HTTP coverage; deterministic Windows quota preflight fixture |
| `pyproject.toml`, `src/persianasr/__init__.py` | Matching 0.8.5 version, packaged assets |
| `scripts/check_wheel.py`, `.github/workflows/ci.yml` | Verify frontend assets and versioned wheel |
| `README.md`, `docs/STUDIO.md`, `docs/ARCHITECTURE.md`, `docs/REAL_WORLD_ACCEPTANCE.md` | Current guidance/contracts, clear separation from historical evidence |
| `docs/V0.8.5_BASELINE.md`, `docs/V0.8.5_ACCEPTANCE.md`, this report, development log | Baseline/audit, Windows acceptance, results and milestone record |

Recorder/worklet/drafts, ASR, benchmark code and storage schemas were left as found at session
start. The full Git diff contains older uncommitted work, which is not all attributable to v0.8.5.

## E. Automated checks

From `D:\PersianASR`, existing Python 3.12.14 environments and bundled Node:

| Actual command | Final result |
|---|---|
| `.\.venv-verify\Scripts\python.exe -m pytest -q --tb=short --basetemp .test-temp/v085-final2` | **343 passed, 9 deselected**, 20.07 s |
| `node --test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs` | **53 passed**, no failures/skips |
| `node --check src/persianasr/studio.js` | Passed |
| `.\.venv-verify\Scripts\python.exe -m pytest -q -m 'runtime or media_tools' --tb=short --basetemp .test-temp/v085-optional` | **6 passed, 2 skipped, 344 deselected**, 9.62 s |
| `.\.venv-verify\Scripts\python.exe -m ruff check src tests scripts` | Passed |
| `.\.venv-verify\Scripts\python.exe -m ruff format --check src tests scripts` | 56 files already formatted |
| Both environments: `python -m pip check` | No broken requirements |
| Both: `python -m pip install --no-index --no-deps --no-build-isolation -e .` | Existing editable installs updated offline to 0.8.5 |
| `.\.venv-verify\Scripts\python.exe -m pip wheel --no-index --no-deps --no-build-isolation --wheel-dir dist .` | Final 0.8.5 wheel built |
| `.\.venv-verify\Scripts\python.exe scripts/check_wheel.py dist/persianasr-0.8.5-py3-none-any.whl` | New assets/modules/reference present; no audio/model weights |
| `git diff --check` | Passed; only existing LF/CRLF conversion notices |
| Standard-library HTML nesting check | Passed |

The default nine exclusions are 6 runtime, 2 media-tool and 1 real-model case. Runtime mechanics
were exercised separately; random-weight tests are not ASR validation. Media cases skipped
because FFmpeg/ffprobe are absent on PATH. The real-model pytest marker was not run; actual
browser real-model evidence is separate. Hosted CI and other operating systems were not run.

Nonpassing attempts: sandbox baseline had 290 passes/49 WinError10013 socket failures;
permitted loopback execution passed. A new oversize-audio test initially expected 413, whereas
the existing bounded-storage GET contract returns 400; its new expectation was corrected and
fixture reduced. A later full run had 342 passes and one Windows WinError10053 response reset
in a quota test. It now declares the same upload length without sending unread audio to an
early rejection; **409/507 assertions are retained**. Final full run passed. Two old JS scenarios
needed explicit automatic-submit opt-in after the product default changed; their assertions
were retained. Sandbox pip attempts hit temp-directory permissions; permitted offline installs
succeeded. No approval rejection remained unresolved.

## F. Browser and genuine inference acceptance

| Evidence level | Observed in this session |
|---|---|
| Automated frontend | 53 fake-device/worklet/minimal-DOM/API tests, including drop/busy guards, recording states, keyboard tabs, audio races/recovery, save feedback, conflicts, export availability and confirmations |
| Actual browser | File chooser, duration preview, upload/processing/result, Persian edit/manual save, two-tab conflict retention/exported rescue/explicit restore, history switching, native decoded playback, TXT/JSON/SRT downloads, reload/server restart, keyboard settings/tabs, responsive layouts |
| Invalid selection | Unsupported file rejected, retaining selected legitimate WAV, current editor and enabled submission |
| Physical microphone | User-reported prior success; independently unverified. Permission-wait exposed no stream here; cancellation restored controls and text |
| Real pretrained inference | Two genuine uploads, before/after redesign, approved Whisper large-v3, CPU float32, simulated=false, Persian output |
| Manual gaps | Native Windows drag, audible capture/listening, device error matrix, NVDA, Escape/deletion interaction. Cancel/retry/disk failures pass current automated tests; no new real running-job cancellation claim |

Input: existing attributed FLEURS `fa_ir/test/10051486205118679596.wav`, retained PCM16
conversion, 16 kHz mono, 11.22 s, 359084 bytes. SHA256:
`9e4e59cda7428016714a494358b10e623b5b2df283dc633a68c658ea597cb1d5`.
Attribution/conversion remains under `outputs/fleurs-fa-pilot-20261021/ATTRIBUTION.md` and
`sample-provenance.json`. No speech or weights were downloaded or synthesized for this check.

Model: `openai/whisper-large-v3`, revision `06f233fe06e710322aca913c1bc4249a0d71fce1`,
Transformers 4.57.6, Torch 2.8.0+cpu, Persian, beam size 1, no sampling. Baseline job:
`53e41b6e-74fa-4830-a41e-69b865beb9bc`. Redesigned browser job:
`7e7b2210-26d9-4d2a-9d39-e7517dda221a`, reported processing 38.913 s, inference 22.755 s.
These uncontrolled single-run times are evidence, not performance claims. Recognition errors
were present; no new WER/CER/general accuracy claim.

Original browser TXT/JSON/SRT matched server export bytes. Edited JSON retained raw/display
fields while adding changed text; edited TXT matched the saved editor. Review audio reported
duration=11.22, readyState=4 and paused=false after keyboard playback; that is not human hearing
acceptance. Real two-tab conflict preserved stale typing, exported before explicit restoration.
Real Ctrl+C/restart through the v0.8.5 launcher restored history, draft and audio. Fresh-page
console capture contained no warnings/errors; intentional 409 responses occur during conflicts.
Sanitized metadata: `outputs/v085-acceptance/verification.json`.

## G. Actual screenshots and responsive checks

Local runtime captures: `outputs/v085-acceptance/studio-1440.jpg`, `studio-1366.jpg`,
`studio-1024.jpg`, `studio-390.jpg`, `studio-mobile-review.jpg`, `studio-desktop-record.jpg`.
They contain public test speech, not fabricated UI. Screenshots/audio/transcripts are excluded
from the source archive. Measured viewport/content widths: 1440/1425, 1366/1351, 1024/1009,
390/375; no horizontal overflow, history available at every size. Stable viewport images were
visually inspected. Laptop's initial conversion button ends near y=760 at 1366×768; selected
audio preview can require ordinary vertical scrolling. Compact layout stacks panels.

An initial resize batch targeted another selected tab and was replaced with correctly targeted
captures. A mobile full-page renderer stitching artifact was replaced by stable separate input
and review viewport images. No inaccurate capture is used as final mobile evidence.

## H. Manual checklist and source release

[V0.8.5_ACCEPTANCE.md](V0.8.5_ACCEPTANCE.md) gives exact Windows startup, microphone,
upload, preview, genuine inference, save/conflict/export/history/restart, keyboard, responsive,
safe-deletion/error-matrix steps and sign-off criteria.

Existing source release command:
`.\.venv-verify\Scripts\python.exe scripts/build_source_release.py`.
Deliverables: `releases/PersianASR-v0.8.5-preview.zip`, `.zip.sha256` sidecar and
`releases/PersianASR-v0.8.5-ENGINEERING-REPORT.md`. Exclusive ZIP creation, CRC and per-file
SHA256 verification use `SOURCE-MANIFEST.json`. New assets/reports are included; environments,
weights, datasets, runtime outputs, private audio/transcripts, caches and credentials excluded.
Historical source releases and benchmark evidence remain. Wheel:
`dist/persianasr-0.8.5-py3-none-any.whl`.

## I. Known limits and v0.8.6 — Usability & Release Hardening

No known P0 regression remains in independently tested workflows.

1. **P1 acceptance:** repeat audible physical recording → genuine ASR on the actual Windows,
   browser and presentation device, including denial/mute/unplug/retry. User-reported prior
   success does not replace a new-version rehearsal.
2. **P2 release hardening:** complete native drag, NVDA/Escape confirmations, longer-session
   and larger-audio checks; run hosted CI and clean offline source/wheel installation on the
   presentation computer. Address observed defects, then rehearse both live and file demos.
3. **P2 existing limits:** PCM WAV only, absent FFmpeg/ffprobe, one active job, cooperative
   cancellation, fixed long-audio cuts, bounded storage, best-effort browser rescue, CPU latency
   and recognition errors. Playback buffers audio within the upload budget; large-file memory
   stress remains manual. Whole-text edits do not retime subtitles.
4. **P2 existing security debt:** pinned runtime risks/model-trust limits remain in SECURITY.md;
   this UI milestone does not upgrade that runtime or introduce models.

v0.8.6 recommendations are limited to closing these acceptance/release gaps. No v0.8.6 work
was implemented in this task.
