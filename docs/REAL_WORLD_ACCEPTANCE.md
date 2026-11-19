> Historical v0.8.4 evidence. For the redesigned current Studio, use
> [V0.8.5_ACCEPTANCE.md](V0.8.5_ACCEPTANCE.md). The user subsequently confirmed recording,
> real transcription, editing and saving; that report is distinct from this agent's tests.

# PersianASR v0.8.4 — real-world acceptance

2026-10-23, Asia/Tehran. Implementation and automated verification are complete. Browser file
inference/edit/export/restart checks passed. **Physical microphone acceptance is pending. Do not
call this preview presentation-ready until the microphone-to-real-ASR path below passes.**

## Environment and startup

Use Windows, the prepared CPU Whisper environment, the existing approved large-v3 bundle, and a
current Chrome or Edge on the printed loopback URL. Allow Windows microphone access, desktop-app
access and the browser's site microphone permission. Check the physical mute switch and
Windows Settings > System > Sound > Input using the same physical microphone.

```powershell
Set-Location D:\PersianASR
.\start-studio.cmd
```

Expected terminal: PersianASR 0.8.4, Python 3.12, the interpreter path, selected config, model
directory and `http://127.0.0.1:8765`. Open that URL; keep the terminal open. The launcher uses
`.venv-verify`, then `.venv312`, then `.venv`. It does not fall through after a selected environment
fails validation. An optional explicit override is:

```powershell
$env:PERSIANASR_PYTHON = 'D:\PersianASR\.venv-verify\Scripts\python.exe'
.\start-studio.cmd
```

If metadata is stale, install this checkout into the chosen environment using the existing offline
build tools: `.\.venv-verify\Scripts\python.exe -m pip install --no-index --no-deps --no-build-isolation -e .`.
Missing dependencies need the documented CPU setup in README; no environment recreation is automatic.
Use `-m pip check` with that same Python. Check assets using
`-m persianasr models verify --config configs/whisper-long-cpu.json` before a demonstration.
Model loading still hashes assets against the independent trusted reference; startup only checks
structural availability. No model download is authorized by starting Studio.

Equivalent explicit launch:

```powershell
.\.venv-verify\Scripts\python.exe -m persianasr studio --config configs/whisper-long-cpu.json --output outputs/studio-data --storage-limits configs/studio-storage-limits.json --port 8765
```

A second instance using that output directory should exit with an ownership warning. Use the
existing browser tab. For an independent test instance use
`.\start-studio.cmd --port 8766 --output outputs/studio-acceptance` and keep that folder for restart
tests. Never delete an active `.studio.lock`. Ctrl+C waits for the active safe processing boundary.
On restart reload the browser (Ctrl+F5); the request token changes. Use the same output directory.

## File-to-transcript demonstration

1. Select **بارگذاری فایل**. Choose a legitimate Persian PCM WAV: nonempty, within 100 MiB and
   30 seconds for short mode. Supported integer PCM widths are 8/16/24/32 bits, one or two channels,
   subject to server limits. Browser recordings are mono PCM16 at the actual AudioContext rate.
   MP3/M4A/FLAC and float WAV are not accepted by Studio. This machine has no FFmpeg/ffprobe;
   compressed conversion is not verified. Native preparation remains a separate CLI operation.
2. Preview with the audio player; confirm intelligible sound. Select **openai/whisper-large-v3**.
   The **نمایشی** model is simulated and cannot recognize speech.
3. Press **تبدیل صدا به متن**. Expect upload, then local model preparation/execution. One job runs
   at a time. CPU initialization can take time; indeterminate progress is honest while total work
   is unknown. Long mode shows actual completed chunks, not a model-generation percentage.
4. On completion, verify readable Persian text and a completion message. Listen and review the
   result; successful inference does not imply perfect recognition.
5. Download original TXT/JSON and SRT when offered. SRT is available only with complete valid model
   alignment. Whole-text edits do not change subtitle timing. No timestamps are invented.
6. Try a zero-byte WAV, unsupported extension, malformed WAV and an all-zero PCM WAV. Expect safe
   failure and useful guidance. Exact digital silence never invokes ASR. Very quiet but nonzero
   audio is not classified as digital silence; this is not VAD or a speech-quality check.

## Physical microphone checklist — essential remaining gate

1. Choose **ضبط صدا**. Uncheck automatic transcription to review the recording first. Optionally
   expand **عیب‌یابی اختیاری صدا** and check the diagnostic box. Details stay on this page; they
   contain state/counts/levels, no samples, transcripts, track labels or device IDs. Disable it
   after troubleshooting. There is no console or telemetry logging of audio.
2. Press **شروع ضبط** and grant the browser microphone prompt for this loopback site. If it stays
   waiting, check browser/Windows permission controls; use **انصراف** to return to idle safely.
   Refresh input names after granting permission and select the physical microphone explicitly.
   A stale exact selection should fail visibly; choose another input rather than expecting fallback.
3. Speak a short Persian sentence for 5–10 seconds. Require a changing PCM meter and increasing
   captured duration. Diagnostics should show `permission: granted`, a live/enabled track,
   `context: running`, actual sample rate, increasing batches and samples, nonzero peak/RMS.
   A timer alone is not acceptance evidence. A muted track or all-zero signal needs OS/device review.
4. Press stop. Expect final-buffer delivery and release of the browser microphone indicator. Play
   the result and personally confirm that your sentence is audible. Press **دریافت صدای ضبط‌شده**
   to save the WAV locally; recording exists only in page memory before submission/download.
   Inspect with `-m persianasr audio inspect --input <saved.wav>` if needed. Keep private WAVs out
   of Git, source archives, screenshots and shared diagnostic reports.
5. Three seconds without initial PCM must show an error and release resources. Three seconds
   without further PCM after a partial capture stops recording as interrupted; preview/download
   may be available, but automatic submission must not occur. Stop acknowledgement also has a
   bounded timeout. Digital silence remains downloadable for diagnosis but cannot be transcribed.
6. For valid audible speech, submit manually to real Whisper. Require a completed genuine result.
   Repeat once with automatic transcription enabled. Test denial, no device, busy/stale input,
   unplugging the microphone, immediate stop, cancelling a pending prompt and starting again.
   Errors must restore usable controls and retain previous saved transcript data.

The execution environment's in-app browser reached the permission-wait state and cancellation
worked, but exposed no actionable permission prompt/device stream. No physical capture, recording
playback, hardware mute/device removal or microphone-to-Whisper acceptance is claimed.

## Editing, restart, conflicts and recovery

1. Edit Persian text; wait for **پیش‌نویس روی همین رایانه ذخیره شد**. Test manual save too. Save an
   empty editor and reload: it must remain empty. Restore or enter text, save, switch jobs and return.
2. Download edited TXT/JSON. Original JSON `raw_text` and `display_text` must stay unchanged;
   edited JSON adds `edited_text`. Original downloads always retain the initial model result.
3. Stop with Ctrl+C, restart with the same output folder and reload. History and draft must return.
   Unsaved browser audio will not return. Interrupted jobs require explicit retry; they never
   become a false completed result. Older unreadable history stays on disk with warnings.
4. Open a second tab on the same origin. Load the same draft, change/save in one, then save a stale
   edit in the other. Expect 409 conflict guidance and preservation of the second tab's text.
   Export it before explicitly restoring the saved version. No automatic merge is performed.
5. Cancel queued work and then running work. Queued cancellation must avoid model loading; active
   model calls can finish before cancellation takes effect. Expect **در انتظار لغو**, eventual
   cancellation, no partial success/exports, and a usable retry action creating a new history ID.
6. For a connection failure, keep the current editor open, export edited text if needed, restart
   Studio and reload. Failed uploads preserve selected source and existing editor. A lost upload
   response may still mean the server accepted a job: refresh history before trying again.
   Server/disk save failures must show unsaved/non-durable warnings. Do not intentionally fill a
   real disk; disk-full/quota cases are covered by isolated automated tests.

## Console and Network troubleshooting

In Chrome/Edge F12, check Console for worklet/context/module errors. Do not paste private text,
audio or session tokens into a shared report. Network should show `/recorder.js`,
`/capture-worklet.js`, `/drafts.js`, token-protected `/api/info`, `POST /api/jobs?...` (202), job
polling, `/draft` GET/PUT and export requests (200). Audio stays on the loopback server.

- 403: reload the page after server restart; use the exact printed 127.0.0.1 origin/port.
- 409: inspect busy/history/draft-conflict guidance; preserve text before restoring/deleting.
- 413: reduce file/request size or review configured limits; never bypass server bounds.
- Failed job after 202: read the Persian status; check real model availability, PCM format,
  duration, digital silence and storage. An accepted upload is not inference success.
- No PCM versus zero PCM: no samples/batches indicates delivery/setup trouble; increasing
  samples with zero peak/RMS indicates a digitally silent input. Neither establishes a specific
  Windows/device root cause without a physical retest.
- Connection refused/time-out: keep Studio's terminal open and check the printed URL. No tunnel,
  public binding, browser security bypass or fake microphone should be used for acceptance.

## Evidence levels and sign-off

| Level | Current evidence |
|---|---|
| Automated | Python HTTP/lifecycle tests with simulated backends; Node simulated capture/DOM tests |
| Real browser | File chooser, decoded playback state, genuine inference/retry, cancellation/control recovery, empty save/autosave, conflicts/job switching, downloads, refresh/restart, laptop layout |
| Real Whisper | Existing FLEURS 11.22 s PCM16 sample; large-v3 pinned revision; CPU float32; original exports verified |
| Physical device | **Pending**: audible spoken capture, PCM feedback, exported WAV and real microphone-to-ASR |

Use one row per workflow; attach only sanitized evidence. No one should infer a physical-device
pass from simulated PCM or a playback UI state. Human listening remains required before the demo.

```text
Date/time (Asia/Tehran):
Tester / Windows / browser version:
Application version / interpreter / config / output folder:
Device (friendly name only) / Windows input meter / browser permission:
Workflow / input provenance:
Result: PASS / FAIL / BLOCKED / NOT EXECUTED
Observed PCM batches/samples/rate/peak/RMS; audible speech confirmed by:
Expected vs observed status / exports / restart result:
Sanitized evidence path / issue / retest outcome:
```

Remaining limitations: one active job; cooperative cancellation; fixed long-audio boundaries;
bounded local storage with explicit deletion; browser rescue is best effort; CPU latency and
recognition errors; absent compressed media tools; retained dependency risks in `SECURITY.md`.
