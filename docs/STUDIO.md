# PersianASR Studio — 0.8 local preview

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
