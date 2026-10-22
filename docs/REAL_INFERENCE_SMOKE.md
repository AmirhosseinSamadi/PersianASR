# First real Persian inference — 2026-10-21, Asia/Tehran

One actual public Persian recording was downloaded at the user's request and processed locally.
This advances real integration validation; it is not a representative accuracy or performance benchmark.

## Source and preparation

[Persian language sample voice by male.mp3](https://commons.wikimedia.org/wiki/File:Persian_language_sample_voice_by_male.mp3),
by [Alborzagros](https://commons.wikimedia.org/wiki/User:Alborzagros),
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
Original and converted WAV files retain attribution and the same license in the run directory.
The original MP3 is 165,510 bytes, SHA-256:
`33ee90b138fd6d0b03b49cbf5f931dab7e82199bb6c8b5cb6b7133c508dffb29`.

The file was decoded using SoundFile 0.13.1 and its bundled libsndfile, then processed by the project's
native mono/PCM16/16 kHz preparation route. These helper packages were placed only in the task's
`work/media-helper` directory, not added to the application environment or dependency requirements.
FFmpeg remains absent; this does not validate the FFmpeg branch.
Container duration and decoded sample duration differ due to MP3 decoding details; the model input's
actual duration, measured from prepared WAV frames, is **10.3445 seconds**. No manual trim was applied.

## Executed configuration and measured result

- Pinned `openai/whisper-large-v3`, revision `06f233fe06e710322aca913c1bc4249a0d71fce1`.
- Real pretrained weights; `simulated: false`. No substitute model or remote inference.
- CPU, float32, Persian transcription, beam size 1, no sampling, segment timestamps.
- Torch 2.8.0+cpu, Transformers 4.57.6, Python 3.12.14, NumPy 1.26.4, SciPy 1.13.1.
- This run explicitly used 4 Torch intra-op threads and 1 inter-op thread on the 8-logical-CPU host.
- Separate model load, including checksum verification: **28.2943 s**.
- Generation call: **17.6672 s**, generation-only RTF **1.7079**.
- Pipeline with model already loaded: **18.9284 s**, preloaded-pipeline RTF **1.8298**.
- Total script interval through exports, including runtime initialization/load/pipeline: **51.2394 s**.
- Two valid nonoverlapping in-range segments; no application result warnings.
- TXT, JSON and SRT files were successfully exported; raw recognized text is retained without correction.

These are measurements of one run, not averages. Peak memory was not measured. RTF over 1 means
generation was slower than playback for this sample and configuration. Timings have different
boundaries; the preloaded-pipeline number excludes the separately measured model load.

## Artifacts and reproduction

Artifacts are under `outputs/public-speech-smoke-20261021/` relative to the repository:

- `source.mp3`, `decoded-source.wav`, `prepared/prepared.wav`, `prepared/preparation.json`.
- `ATTRIBUTION.md`, `source-provenance.json` and `run.json` (settings, exact timings and raw text).
- `transcript/278dcbcc-2d52-4852-9a5c-fdabee35e13d.{txt,json,srt}`.
- `run_public_speech_smoke.py`, a copy of the exact execution script. It resolves the project root
  from its own location and reuses the prepared local sample. Exports use new job IDs on a rerun.

The model-loading/transcription phase explicitly sets `HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1`. Sample acquisition was a prior, separate network operation.

```powershell
# Same one-run measurement setup; writes run.json for the new run and adds new exports.
.\.venv312\Scripts\python.exe outputs/public-speech-smoke-20261021/run_public_speech_smoke.py
```

No trusted independent verbatim transcript was supplied by the source page, so WER/CER remain null.
Do not turn the model output into its own reference. Public-source overlap with training is unknown.
This sample does not establish dialect coverage, long-audio handling, diarization, alignment accuracy,
production reliability or general Persian accuracy. The next evaluation step requires independently
verified references and a broader, documented sample set.
