# Long PCM WAV transcription — 0.6 preview

Long mode is explicit and runs the selected local backend sequentially on fixed, nonoverlapping
frame intervals. The short-audio command keeps its previous behavior and 30-second Whisper limit.
No model/device substitution, weight download, overlap merging, VAD or automatic spelling repair occurs.

## Run

From the project directory in PowerShell:

```powershell
.\.venv312\Scripts\persianasr.exe transcribe --backend openai/whisper-large-v3 --long-audio --config configs/whisper-long-cpu.json --input 'C:\audio\recording.wav' --output outputs/long-recording
```

Use an uncompressed PCM WAV. Mono PCM16/16 kHz is a practical prepared format for this adapter.
The checked configuration accepts at most 100 MiB and 3,600 seconds, with at most 180 chunks of
20 seconds. All limits apply simultaneously: high-rate/multichannel recordings reach the byte cap
sooner. Change explicit JSON limits/chunk settings deliberately; this is not an unlimited streaming
reader. The WAV is decoded into bounded memory before model execution. Short mode and its original
configuration do not silently enable long mode.

`long_audio.chunk_seconds` is in (0,30], and `long_audio.max_chunks` caps model calls before loading.
The frame length is floor(chunk_seconds * source_sample_rate), computed from a decimal rational.
Chunks partition frames [0,N) exactly once, including the final partial chunk. PCM widths 8/16/24/32
bit and mono/stereo interpretation are preserved until the backend's existing waveform preparation.

## Outputs and failure behavior

- TXT/JSON retain every returned chunk text, joined with newlines between nonempty outputs. Repeated
  words/phrases are not deduplicated. Individual raw outputs remain exact in the sidecar.
- SRT is produced only when recognized text in every chunk has complete structural segment coverage.
  Local timestamps are mapped to source time using the chunk start frame/sample rate. Shared
  boundaries use actual source frames to avoid cumulative rounding drift. No missing time is guessed.
- If one chunk has text without complete alignment, merged text is retained but all merged segments
  and automatic SRT are withheld; valid local segments remain available in `.chunks.json`. Explicit
  `--formats srt` still fails when merged alignment is unavailable.
- `<job-id>.chunks.json` contains `long-audio-1.0`: the ordinary transcription result, source PCM
  fingerprint, configured chunk duration, complete frame ranges, per-chunk PCM fingerprints and each
  local result/settings/warnings/times. Its schema validates frame continuity, coverage, model/PCM
  identity and assembled text. See `long-audio-result.schema.json`.
- Standard output remains final JSON. Per-chunk completion messages go to standard error.
- A failed chunk aborts the job with an indexed error and no merged success result or transcript
  exports. There is no resume/checkpoint feature yet: retry starts again. Inference happens before
  export. Filesystem errors during the final export can still leave partial new artifact files.
- Memory failure never triggers a smaller model or a device switch. Word timestamps and diarization
  across chunks are explicitly rejected in this version.

Inference duration is the sum of chunk generation timings (or the measured backend call when a
backend supplies none). Merged pipeline duration includes source decoding, fingerprinting, model
load/queue, chunk processing and assembly; it excludes exports/cleanup and final wrapper serialization.
Aggregate `processing.execution` is null; exact runtime settings remain in every chunk result.

## Practical limits

This first version proves sample coverage and result handling, not seamless speech recognition across
boundaries. Fixed splits can cut words or sentences, lose language context, and introduce recognition
errors/repetition. No transcript heuristic can prove that every spoken word was recognized.
Resampling currently occurs independently per chunk when needed; pre-preparing 16 kHz mono WAV
avoids that resampling boundary effect. Whole-recording speaker identity, VAD-aware splits, overlap
reconciliation, cancellation/resume and an interactive product interface remain future work.

## Verification

241 default tests passed, 9 optional tests deselected; Ruff check passed. Twenty-one new tests include
exact byte reconstruction across all PCM widths and mono/stereo, non-integer chunk/frame boundaries,
global time mapping, repeated speech preservation, missing alignment, failure in a middle chunk,
preflight model-call budget, silence, CLI sidecar/SRT exports and no exports after inference failure.
The existing short-audio tests remain green after reusing the decoded-audio pipeline path.

A separate real-model CLI smoke uses a 36-second artificial concatenation of three actual FLEURS
clips, with attribution retained. This checks the new path on a >30-second input; it is not a natural
continuous-recording or accuracy benchmark. See the retained `outputs/long-audio-smoke-v06/` evidence
and its verification report for the actual outcome; no performance for hour-long recordings is claimed.
