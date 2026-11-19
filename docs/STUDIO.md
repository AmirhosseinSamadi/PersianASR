**Phase8 transcript workspace (2026-11-03):** open a completed session from history,
name it, and click a segment's time to play its original audio. Edit individual
segments to retain their timing; search and keyboard controls appear above the
list. Saves use the existing local revision-checked draft. SRT/WebVTT require
structurally valid segment timing and a successfully saved aligned draft. A
whole-text edit stays available but cannot be assigned invented subtitle timing.
Restart Studio after updating, keep its existing output folder, and reload the
page. See the [Phase8 report](V0.9.0_TRANSCRIPT_WORKSPACE_PHASE8.md).
GPU/live settings and production defaults remain unchanged; live is experimental.

> **Historical v0.8.5 instructions:** use [V0.8.5_ACCEPTANCE.md](V0.8.5_ACCEPTANCE.md).
> The launcher selects `.venv-verify`, `.venv312`, then `.venv` and checks CPU-ASR prerequisites.
> The professional Persian workspace adds review-first recording, WAV drop, dated history on
> mobile too, and playback of retained audio beside each completed transcript. Genuine browser
> upload/Whisper/edit/export checks passed. Microphone success is user-reported before this session;
> independent physical acceptance of the redesigned page remains manual. PCM WAV only.
> The dated v0.8.1/v0.8.3 sections below are historical evidence, including superseded launch and
> session-only storage descriptions. See [V0.8.5_ENGINEERING_REPORT.md](V0.8.5_ENGINEERING_REPORT.md).
>
> v0.8.3 preview: persistent history/drafts, safe-boundary cancellation, retry and explicit
> deletion are implemented. See [STUDIO_RELIABILITY.md](STUDIO_RELIABILITY.md) for current behavior,
> storage limits and validation. Older dated sections below describe historical verification;
> the real microphone/browser acceptance gap remains open.

# PersianASR Studio — 0.8.1 local preview

The UI/capture feature set remains the v0.8 preview. Current foundation/security/installation
verification is recorded in `FOUNDATION_STABILIZATION.md`; evidence counts below are historical
v0.8 observations, not new browser or microphone validation.

The redesigned Persian RTL workspace connects the existing local speech engine to recording, WAV upload, installed
model selection, short/long mode, per-chunk completion, text review/editing and export downloads.
This is a local development tool for one active job, not hosted/multi-user infrastructure.

## Start on this prepared Windows computer

Open PowerShell in the repository and run:

```powershell
.\start-studio.cmd
```

Then open **http://127.0.0.1:8765** in your browser. Keep the terminal open. Ctrl+C stops the server;
the shutdown waits for an active inference job before unloading the model. The launcher does not
install dependencies or download checkpoints. It uses the existing `.venv312`, or `.venv` on a fresh
supported installation. Source ZIPs contain neither the virtual environment nor model assets.

Equivalent command, with an alternate port if needed:

```powershell
.\.venv312\Scripts\persianasr.exe studio --config configs/whisper-long-cpu.json --output outputs/studio-data --port 8765
```

The server binds only 127.0.0.1 and prints its URL. No browser is opened automatically. There is no
LAN/public binding option. An already occupied port raises a readable startup error; select another
port explicitly. Start from the repository so the configured local model path resolves correctly.

## Use

1. Record with **ضبط صدا**, or choose a PCM WAV with **بارگذاری فایل**. The size cap is 100 MiB. Browser-side checks
   supplement server-side length limits and the core's actual WAV validation.
2. Select a locally installed model. Uninstalled candidates are disabled; the server also rejects
   them. There is no download or silent fallback. The mock option is explicitly simulated and its
   results/edited TXT retain simulation labels.
3. Short mode accepts at most 30 seconds. Enable long mode for longer recordings; it uses the
   configured duration/byte/chunk limits (20-second chunks, 3,600-second cap, 180 chunks in the
   supplied configuration). See `LONG_AUDIO.md` for fixed-boundary limitations.
4. Submit. Upload, model execution, chunk completion and failure/success are distinct states.
   Progress counts actual completed chunks, not an estimated percentage of model generation.
5. Review and edit the displayed text. Edited TXT is downloaded from the browser. Edited JSON keeps
   the original `raw_text`, `display_text`, metadata and segments, adding the whole-text `edited_text`.
   Edits stay in the current page until downloaded; page reload/navigation can discard them.
6. Download initial TXT/JSON/SRT, and the chunk sidecar in long mode. SRT is available only when the
   existing engine supplies complete recognized-text alignment. Whole-text edits do not rewrite the
   original SRT; segment-aware subtitle editing is not implemented.

The source audio, initial exports and `status.json` are retained under
`outputs/studio-data/<UUID>/`. Original filenames do not become server paths. The browser lists jobs
from the current server session; restarting does not reload old jobs into that list, but their files
remain on disk. There is no automatic retention cleanup, job deletion, cancellation or resume yet.
Closing a browser tab does not cancel inference. One active job is allowed; concurrent submissions
receive a busy response, and each server session accepts at most 20 jobs. Loaded models remain in
memory for subsequent jobs until shutdown.

## Microphone recording (0.8)

- Start/stop recording in the first tab. Grant browser microphone permission when prompted. The
  timer counts captured audio; the RMS meter shows input level, without claiming speech detection.
- By default, **پس از توقف، تبدیل به متن خودکار شروع شود** submits the WAV to the selected local
  model. Uncheck it to listen first and convert manually. Text appears after inference finishes;
  this is not live transcription. Mock results remain explicitly simulated.
- Stop waits for the final worklet buffer, then releases microphone tracks and the audio context.
  Cancelling a pending permission request stops a stream that arrives later. Page exit releases
  capture. Device removal retains partial capture for review without automatic submission;
  processor/context failures report an error. Existing playback pauses before recording.
- AudioWorklet downmixes channels and quantizes to signed 16-bit PCM. WAV preserves the actual
  AudioContext sample rate (8–192 kHz). There is no browser-side gain or resampling. Requests to
  disable echo cancellation, noise suppression and gain control are best effort: devices/browsers
  may still process microphone input.
- Capture stops at the exact smaller frame budget allowed by duration or WAV bytes. Short mode
  allows 30 seconds; enable long mode before recording for a longer capture. Higher sample rates
  may hit the byte cap before the duration cap. Buffers and final WAV assembly remain in memory.
- Listen in the player or use **دریافت صدای ضبط‌شده** to save WAV independently of transcription.
  Before submission, recordings exist only in page memory and can be lost on reload. After
  submission, the server retains WAV/results. No new dependency, FFmpeg or checkpoint is required.
- A current browser with getUserMedia and AudioWorklet is required, through the printed loopback
  HTTP URL. Permission denial, absent/busy microphones and unsupported APIs have visible errors.
  References: [getUserMedia](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
  and [AudioWorklet](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet).

## Transport boundaries

The small standard-library HTTP server uses an unpredictable per-process request token, exact local
Host checks, same-origin checks, no cross-origin API access, bounded raw uploads and fixed export
routes. It never accepts arbitrary filesystem paths or serves the upload directory. WAV bytes travel
only from the browser to this local server; model loading uses prepared local assets. There are no
external scripts, fonts, telemetry or inference endpoints in the interface. These controls do not
turn this development server into an authenticated public service. Do not expose it through a tunnel
or alter its binding as part of the current design.

## Verified evidence and remaining browser check

- 268 default tests passed, 9 optional tests deselected; Ruff check/format passed (47 Python files).
- 27 Studio tests exercise actual loopback HTTP and simulated inference: page/token, model list,
  short/long uploads, chunk progress/sidecar, bad WAV, duration/size/content-type/query rejection,
  busy jobs, restricted export/static recording routes and origin/Host/token checks. No external network is used.
- HTTP tests initially hit the environment's WinError10013 socket restriction; they passed after
  network permission was granted. Preflight rejection tests send declared headers without body
  bytes because Windows can reset a rejected connection with unread payload bytes.
- Actual pretrained Whisper large-v3 was exercised through HTTP upload/status/download endpoints on
  the 36-second artificial FLEURS composite. Two chunks completed; real TXT/JSON/SRT and chunk JSON
  downloads matched the engine exports. This is an integration smoke, not a new accuracy benchmark.
  See `outputs/studio-http-smoke-v07/verification.json`; source attribution is retained in the prior
  `long-audio-smoke-v06` artifacts. Some default tests overlapped the smoke, so its times are not a
  controlled performance comparison.
- `node --test tests/studio_recorder.test.cjs` passes 12 deterministic JavaScript checks: PCM mixing,
  quantization, final buffers, frame caps, WAV bytes/native rate, permission denial/late cancellation,
  stop/interruption/failure cleanup and auto/manual submission with returned text. These use fake
  devices and a minimal DOM; they do not establish actual browser or microphone behavior.
- JavaScript syntax was checked with Node. **Visual layout, file chooser, client-side editing,
  download interactions and real microphone capture have not been browser-verified.** In-app localhost navigation timed out,
  and the subsequent file-URL preview was rejected by the browser URL security policy. No alternate
  browser/transport workaround was attempted. The HTTP smoke ran in one permitted loopback process
  context; it does not establish that this tool environment's listener is reachable by the desktop
  browser. Launching via the command above on the computer is the next user-visible check.

The next product steps are browser interaction verification, recovery of edited drafts and
segment-aware subtitle editing. Representative accuracy, listening/reference review and model
comparison remain separate open evaluation work.

After upgrading, restart Studio and reload the HTTP page. Remaining browser acceptance: microphone
permission/denial, short capture and playback, releasing the microphone indicator on stop, returned
text after local processing, review-before-submit, 30-second cap, file upload, keyboard and narrow
layout. The earlier browser URL-policy rejection remains respected; no alternate browser, renderer,
file preview or tunnel was used to bypass it.


## 2026-10-23 — silent microphone diagnosis and input selection

Five recent user recordings had valid 48 kHz mono PCM16 WAV headers and positive duration,
but every PCM sample was exactly zero. This confirms digital silence in captured files;
it does not establish which device, driver, hardware mute or OS permission caused the silence.
Both prepared Python environments resolve this same D-drive source checkout.

Studio now provides a microphone selector, an input-list refresh button and the active track label.
The selected input is passed as an exact browser device ID; an unavailable device produces a
visible error rather than silently choosing another. Browser permission is still requested only
when the user starts recording. Names may become available only after permission is granted.

The level meter now reads actual captured PCM instead of a separate analyser branch. After
three seconds of zero PCM, the page warns about the silent input. No incoming PCM frames produces
a visible capture error and releases the microphone. On stop, an all-zero recording remains
available for playback/download but is not submitted automatically or manually for transcription.
Any nonzero PCM, including extremely quiet audio, passes this exact-silence check: this is not VAD,
speech detection or a claim that the correct microphone is working. Switching to a valid recording
or uploaded file restores transcription controls.

To retest: restart Studio, reload with Ctrl+F5, select the physical microphone and record a short
sentence. Confirm the meter moves, stop and listen to the WAV. If it remains silent, check the
physical mute switch and Windows Settings > System > Sound > Input for the same microphone,
including its input level and desktop/browser microphone permission. Select Whisper large-v3
for real transcription; the mock does not recognize speech. Existing silent files cannot recover
speech that was never captured.

Validation: 18 deterministic Node checks passed, including exact device constraints, native WAV
sample preservation, PCM meter level, silent versus quiet input, signal recovery, missing-frame
cleanup and blocking silent submission. Tests use simulated devices; actual microphone acceptance
still requires the user's physical-device retest. No browser-policy workaround or automatic
microphone activation was used. The v0.8.2 source release and measured benchmark artifacts remain
unchanged; these are subsequent uncommitted Studio fixes in the working tree.


## v0.9.0 optional live extension

See [streaming architecture](STREAMING_ARCHITECTURE.md), [protocol 1.0](WEBSOCKET_PROTOCOL.md),
[Windows setup](GPU_SETUP.md), and [measured acceptance](V0.9.0_BENCHMARK.md).
Existing HTTP routes, default CPU upload/recording and storage contracts remain. Live is disabled by default.
