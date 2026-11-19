# Local model preparation — 2026-10-21, Asia/Tehran

Historical download record. In v0.8.1, runtime/CLI also compare every selected asset to packaged
independent repository digests; see `MODEL_ASSET_TRUST.md`. The "publisher" hash below means the
official repository's advertised digest, not a verified publisher signature. Current security
limitations are in `../SECURITY.md`.

Subsequent update: a real public Persian recording has now been transcribed; see
`REAL_INFERENCE_SMOKE.md`. The no-inference statements below describe download-time evidence.

The user explicitly authorized downloading the weights after previously deferring them.

- Model: `openai/whisper-large-v3`.
- Revision: `06f233fe06e710322aca913c1bc4249a0d71fce1`.
- Location, relative to the repository: `models/whisper-large-v3`.
- Weight file: `model.safetensors`, exactly 3,087,130,976 bytes.
- Publisher SHA-256 (Hugging Face `x-linked-etag`):
  `a8e94b85976e5864ba3e9525c7e6c83b2a1eca42d4b797a0c7c24d778e40fd95`.
- Assembled file SHA-256 matched the publisher value.
- All ten selected model/processor assets were prepared by the project CLI and recorded in
  `models/whisper-large-v3/persianasr-model.json` with individual sizes and SHA-256 hashes.
- `models verify --config configs/whisper-cpu.json` passed with `verified: true`.
- `models list --config configs/whisper-cpu.json` reports the baseline installed, not loaded.
- Safetensors header inspection succeeded: 1,259 tensor entries. Tensors were not loaded for inference.

The initial full-file download stalled. Bounded HTTP range downloads fetched the same pinned public
file with response range/size checks and resumable parts. A connection interruption at approximately
81% was recovered without discarding completed parts. After assembly and publisher hash validation,
the standard project preparation command recognized the local checkpoint and finished the bundle.
Completed range parts were removed after successful verification. No other model was substituted.

## Run with your own recording

From the repository root in PowerShell, replace the input path with a real Persian PCM WAV
recording at most 30 seconds long:

```powershell
.\.venv312\Scripts\persianasr.exe transcribe --backend openai/whisper-large-v3 --config configs/whisper-cpu.json --input 'C:\path\to\your-persian.wav' --output outputs/real
```

This configured adapter runs locally on CPU in float32. Transcription never downloads weights.
No real Persian recording was supplied, so no inference, accuracy, latency or memory benchmark is
claimed here. Download/asset verification does not satisfy real ASR acceptance criteria.
Model weights and virtual environments remain excluded from source archives and Git.
