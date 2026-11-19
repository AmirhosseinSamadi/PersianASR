# PersianASR Studio — Phase 9B-1 & 9B-2

**Date:** 2026-11-03, Asia/Tehran. **Result: PASS for this interaction/recovery milestone.**
Ready to begin the visual implementation stage. This is not a stable-release or
continuous Live acceptance: the Phase 7 continuous-speech limitation remains and
Live is still experimental.

## Scope and preserved work

Implemented the functional priorities from [Phase 9A](PHASE9_PRODUCT_UX_AUDIT.md):
U01, U02, U03, U05, U06, U09, U13 and the relevant status/copy aspects of U14.
The existing plain HTML/CSS/JavaScript shell, navigation, recording, playback,
history, editing and export architecture remain in place. No framework or new
visual shell was introduced.

The checkout already contained substantial uncommitted work. Changes were made
against a byte-hash snapshot, without resetting, staging or committing that work.
Of 203 snapshotted source/configuration/test/document files, 15 existing files
changed for this milestone and 188 remain byte-identical. All configuration files,
production defaults, dependency locks, model/runtime implementations, VAD,
inference settings, recorder and audio worklets are unchanged. The streaming
Python change is confined to read-only `info()` metadata. No dependency, model or
driver was installed. The final wheel's changed application assets match source.

[Scope and persistence verification](../../outputs/interaction-phase9b-20261103/evidence-verification.json)
records these checks. It compares with the start of this milestone, not Git HEAD;
the latter would incorrectly attribute earlier phases' uncommitted work here.

## Before and after

| Area | Before | Verified resulting behavior |
| --- | --- | --- |
| Search-result editing | A matching segment could hide itself while its text was being changed. | Focused row stays visible through ordinary typing and same-job refresh. Blur reapplies the query; explicitly changing the query updates results. |
| Caret and composition | Filtering and asynchronous updates could interfere with the editable field. | Existing native textarea remains mounted; same-value assignments are avoided. Composition candidates are not committed/autosaved, and refresh does not replace a composing field. Composition also keeps unload protection active. |
| Timestamp rollover | `59.999` could display `00:60.00`. | Round centiseconds before decomposition: `59.999 → 01:00.00`, `3599.999 → 01:00:00.00`. Original times/results are untouched. |
| Live boundary/disconnect failure | Error metadata was not exposed as an actionable recovery path. | Persistent recovery panel identifies the original job, separates retained audio from incomplete text, offers confirmed-text download, refresh and original-history access. |
| Retry | Recovery support was unclear. | Only a supported failed/cancelled/interrupted job with retained input, durable state, installed backend and free worker can offer a separate-job retry. Fresh facts are checked again before POST. No automatic retry, reconnect or CPU fallback. |
| Live readiness | Model availability, microphone readiness and persistence were easy to confuse. | Separate backend, permission/capture, finalization and persistence messages. Device/precision come from the server's execution fields. A warning alone is never called CPU fallback. Experimental/continuous-speech warning is visible before Start. |
| Draft status | Generic save feedback and an indirect conflict resolution path. | Explicit loading, clean, unsaved, saving, saved, failed, offline and conflict states. A 409 preserves local title/text/segment map/base revision and browser rescue, and stops repeated autosaves. |
| Conflict inspection/replacement | Comparing versions required indirect steps. | Read-only saved-version view, local copy and recovery JSON download. Replacement has a separate inline confirmation and cancel action naming the inspected revision. A newer local edit or server revision prevents stale replacement. |
| Recording limit | Actual short/long limit was hidden in settings. | Actual duration and byte ceiling appear before permission/recording and update with mode. Short uses the existing `min(30, max_seconds)` rule. |
| Storage text | Old pale text on white measured about 1.60/1.68:1. | Storage summary and supporting text use the existing muted token, `#63736b`, about 5.01:1 on white. No whole-app accessibility certification is claimed. |
| Persian copy | Formal and informal commands were mixed. | Touched status/recovery flows and common mapped errors use consistent formal Persian. Unknown diagnostics can still expose technical detail. |

Native per-field undo/redo remains browser-owned. Loading an explicitly chosen
saved version replaces that field's value; persistent or cross-field undo history
is not introduced. Committed Live segment IDs remain immutable and partial text
remains separate from confirmed text.

## Implementation and API details

`GET /api/jobs/{id}/recovery` is a small authenticated, read-only endpoint using
the existing Studio token/origin/path checks. It returns job status,
`audio_state`, `transcript_state`, `retry_available` and `retry_blocker`. It does
not change job/draft persistence schemas or the existing `POST .../retry` action.
Retry remains authoritative on the server and may reject a race for the worker.

`audio_state=retained` means a nonempty PCM input file exists for a terminal job
whose state has no persistence warning. It does **not** assert that rejected
frames were captured, every spoken word was recognized, or a failed session has
complete acoustical coverage. `done` with the existing ended-early warning is
reported as incomplete. Stale retry facts are discarded if refresh fails.

Streaming `info()` now describes availability/loading state, experimental status,
policy and the configured hybrid boundary window. It does not enable streaming
or modify the boundary. `session.ready.execution` supplies actual device/precision;
a configured model being installed is not presented as a loaded CUDA engine.

Local recovery download uses `studio-local-recovery-1.0` and contains text, title,
segment edits, job identity, simulation marker and base revision. It is an explicit
rescue artifact, not an automatic merge/import or replacement for the saved draft.
The existing subtitle save/alignment gates, original exports and revision checks
remain active.

## Verification and evidence

| Check | Result and scope |
| --- | --- |
| Full ordinary Python regression | **437 passed, 11 deselected**, 25.90 s. Real-model/runtime/GPU/media tests are intentionally outside the default selection. |
| Full JavaScript regression, final source | **102 passed, 0 failed**, including the additional recovery refresh and stale-confirmation guards. |
| Explicit native runtime/CUDA | **2 passed**, 14.28 s: bundled Silero silence plus actual Turbo CUDA load, two real transcriptions, model reuse and unload. CPU fallback explicitly disabled. This is not a new browser-to-GPU streaming acceptance. |
| Static/dependency/package | Ruff check, format check (79 files), `pip check`, offline wheel build, wheel-content check and `git diff --check` passed. |
| Focused Persian editing, browser | Query matched original segment; character entry changed it to `درود فارسی و نیم‌فاصله`. Same field stayed focused/visible with caret at 22; Ctrl+Z/Ctrl+Shift+Z changed/restored the native edit. Explicit nonmatching query hid it; clearing restored it. |
| Composition lifecycle | Deterministic tests plus synthetic DOM CompositionEvent/InputEvent sequence in the real editor: intermediate candidate stayed focused/visible across refresh; final `فارسی‌نویسی نمونه` committed once, caret 17; original timing unchanged. |
| Real two-tab HTTP 409 | One tab saved; the other retained its different local title and segment after actual 409. Inspect showed server revision/text without replacing local. Downloaded rescue JSON was read back and verified against the conflicting local edits/base revision. |
| Inline replacement, browser | Saved revision 4 was named before replacement. Cancel preserved `ویرایش محلی نباید بدون تأیید جایگزین شود.` Explicit confirm restored server text/title and reported saved. Unit guards also reject subsequent local edits and newer remote revisions. |
| Offline save/reconnect, browser | Test-only fetch rejection on draft PUT produced explicit offline status while keeping the local title. Restoring the connection and explicitly saving persisted it. This was controlled network-error injection, not a physical network outage. |
| Live recovery, browser + actual HTTP | Synthetic boundary error/disconnect supplied recovery metadata to the real client. Retained-audio/incomplete-text states appeared, confirmed local text survived, and no retry POST occurred automatically. Explicit click created a different completed **mock** job with `retry_of` pointing to the failed original and identical input bytes. Original failed status remained unchanged. |
| Keyboard, browser | Shift+Tab from the first textarea reached its timestamp control; ArrowDown moved focus/selection to the second timestamp. Native Persian undo/redo also worked. Existing keyboard/playback/export tests pass. |
| Recording/storage, browser | Before microphone access: 30-second/100-MiB limit visible. Long-mode limit tested against configured 3600 seconds. Storage summary computed `rgb(99,115,107)`. |
| Original persistence | Copied reference job's original `input.wav`, `status.json`, `live.json` and `coverage.json` remain byte-identical to the source. Draft changes remain separate. Original export behavior is covered by the passing regression suite. |

The user confirmed use of the standard Windows Persian keyboard. Browser text
entry used Persian Unicode characters through the native editable control and
verified its undo/caret behavior. Synthetic composition exercises the lifecycle,
not a physical third-party transliteration IME or candidate window. No such
hardware/OS IME certification is claimed.

Browser testing ran only against an isolated loopback store with copied public
reference audio and explicitly labelled fixtures. The boundary error was injected;
the recovery GET, conflict PUT, separate-job retry POST and persistence checks used
the real application handlers. No private microphone recording or new long Live
replay was required for this functional milestone. A native browser confirmation
dialog was unreliable under automation; replacement was changed to the tested
inline two-step confirmation, and the earlier native-dialog attempt is not counted
as a passed cancel test.

Evidence directory: [interaction-phase9b-20261103](../../outputs/interaction-phase9b-20261103/).
Key records:

- [Python](../../outputs/interaction-phase9b-20261103/python-final.log),
  [JavaScript](../../outputs/interaction-phase9b-20261103/javascript-final.log),
  [native CUDA/runtime](../../outputs/interaction-phase9b-20261103/native-final.log).
- [Composition DOM observations](../../outputs/interaction-phase9b-20261103/composition-browser.json),
  [scope/package/retry/download checks](../../outputs/interaction-phase9b-20261103/evidence-verification.json).
- [Focused edit](../../outputs/interaction-phase9b-20261103/focused-edit.png),
  [conflict inspection](../../outputs/interaction-phase9b-20261103/conflict-inspection.png),
  [final recovery UI](../../outputs/interaction-phase9b-20261103/live-recovery-final.png).

Reproduce ordinary checks from the project environment:

```powershell
.venv312/Scripts/python.exe -m pytest -q
node --test tests/*.test.cjs
.venv312/Scripts/python.exe -m ruff check src tests scripts
.venv312/Scripts/python.exe -m ruff format --check src tests scripts
.venv312/Scripts/python.exe -m pip check
```

The isolated fixture server and fault controls live only under `outputs/`; they
are not part of the production page or packaged wheel. The native test command
and explicit existing audio/configuration are recorded in
[run_regressions.py](../../outputs/interaction-phase9b-20261103/run_regressions.py).

## Changed files

| File | Purpose |
| --- | --- |
| `src/persianasr/workspace.js` | Focus pinning, composition-safe segment editing and rollover-safe display formatter. |
| `src/persianasr/drafts.js` | Explicit save states, conflict latch, read-only inspect, revision/generation-checked restore and composition scheduling. |
| `src/persianasr/studio.js` | Draft recovery/inline confirmation, actual recording limit, network classification and formal status copy. |
| `src/persianasr/studio.html` | Accessible labelled recovery/status/confirmation controls and preflight warnings in the existing shell. |
| `src/persianasr/studio.css` | Storage contrast and small recovery/state styles. |
| `src/persianasr/live.js` | Preserve error metadata for recovery; bound error finalization wait to the existing 120-second timeout convention. |
| `src/persianasr/live-ui.js` | Factual readiness/persistence states, retained local text and explicit separate-job retry. |
| `src/persianasr/studio.py` | Read-only recovery facts endpoint. |
| `src/persianasr/studio_stream.py` | Read-only capability/readiness metadata only. |
| `tests/studio_workspace.test.cjs`, `tests/studio_drafts.test.cjs` | Focus, composition, timing, state/revision/rescue guards. |
| `tests/studio_recorder.test.cjs`, `tests/studio_live.test.cjs` | Duration UI, conflict actions, confirmation guards and error/disconnect metadata. |
| `tests/studio_live_recovery.test.cjs` (new) | Six presentation/retry/readiness/persistence cases. |
| `tests/integration/test_studio.py`, `tests/integration/test_stream_socket.py` | Actual recovery HTTP/auth/retry provenance and metadata regressions. |
| This report | Results, evidence, limitations and design handoff. |

## Remaining limitations and next stage

- Continuous speech without a safe boundary remains unreliable. Phase 7's engine
  result is unchanged; warning and recoverability do not repair segmentation.
- No automatic merge, seamless reconnect/resume or automatic CPU fallback exists.
  Failed saves remain local until a successful server acknowledgement; browser
  storage itself can fail, in which case copy/download is explicitly offered.
- Fresh real microphone/CUDA Live, 30-minute replay, physical IME candidate windows,
  full screen-reader acceptance and a new mobile device matrix are **unverified in
  this milestone**. Existing regressions and historical evidence are not substitutes.
- Phase 9A's shell density, navigation semantics, on-demand history, typography,
  playback ownership and visual token consolidation remain for the visual stage.
  Preserve the new state/recovery logic and native editing controls during it.

**Recommendation:** proceed to visual implementation with these functional checks
as regressions. Keep GPU Live experimental and production defaults unchanged.
