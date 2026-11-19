# Milestone 2 progress — local Whisper adapter

Historical milestone log; its "current"/"latest" headings refer to their original dates.
Use the repository README and `FOUNDATION_STABILIZATION.md` for v0.8.1 installation/current status,
and `../SECURITY.md` for the retained runtime risks. This file is not a fresh installation guide.

Scored-pilot update: ten real clips now have published-reference scores and preserved execution
evidence; see `FIRST_SCORED_PILOT.md`. This is limited pilot evidence, not full production acceptance.

Latest update, 2026-10-21: one actual public Persian speech clip has now been transcribed offline
with the pinned pretrained baseline; TXT/JSON/SRT outputs and valid segments were produced.
See `REAL_INFERENCE_SMOKE.md`. The statements below about missing speech/no real execution are
historical. Accuracy, generalization and full milestone acceptance are not established by this smoke.

Current update, 2026-10-21 (Asia/Tehran): the user later authorized the checkpoint download.
The pinned large-v3 bundle is now present and verified. See `MODEL_DOWNLOAD_STATUS.md`.
The deferred-download statements below describe the earlier milestone snapshot; real Persian
inference acceptance remains unmet.

Date: 2026-10-20, Asia/Tehran. This updates the historical 0.1 implementation report.

## Current boundary

The user explicitly chose **not to download model weights for now**. No checkpoint was fetched,
no paid/remote execution was activated, and no audio was uploaded. M2's real-Persian-inference
acceptance criterion remains unmet. The included tone is not Persian speech and cannot satisfy it.

## Implemented

- Optional named Transformers Whisper classes; pinned baseline ID/revision and no automatic substitute.
- Runtime imports remain lazy. Base installation/default tests do not require Torch or model assets.
- `models plan`: inspect the exact checkpoint, location and approximate download size without network.
- `models prepare`: requires an explicit approval flag; downloads only audited Safetensors/processor
  assets from the pinned public repository. No user token or remote modeling code is selected.
- `models verify`: checks prepared bundle identity/configuration, sizes and SHA-256 digests offline.
- `transcribe`: reads only local assets, rechecks hashes and uses `local_files_only=True`.
- CPU float32, Persian transcription, explicit beam count, no sampling, <=30-second input. No CPU/GPU
  switch, truncation, word alignment, VAD, diarization or long-audio algorithm is silently enabled.
- Unsigned 8-bit and signed 16/24/32-bit PCM conversion, mono averaging and SciPy polyphase resampling
  to 16 kHz; source
  duration/channels/rate/width remain in the result metadata. No signal denoising or gain adjustment.
- Generation-call timing excludes waveform/features/token decoding. End-to-end time still includes
  queue/load/hash checks/audio conversion and assembly; exports/teardown are excluded.
- Schema 1.1 stores runtime version, precision, actual execution settings and library versions; 1.0
  results remain readable. No output claims a model revision inferred from a different checkpoint.
- Segment offsets come from the tokenizer's public `decode(output_offsets=True)` operation. Invalid,
  missing, incomplete or out-of-bounds times discard alignment with a warning while preserving text.
  Default export writes TXT/JSON; SRT is added only when alignment exists. Explicit SRT still fails
  clearly when unavailable. No interval is padded, guessed or clamped.
- Separately marked optional runtime and real-model tests. Synthetic assets in unit tests test
  checksums/load flags only; they are never presented as genuine weights or actual recognition.

## Verified evidence so far

- Final default suite: **108 passed**, 7 optional tests deselected.
- Optional CPU runtime suite: **6 passed**, 109 tests deselected. This includes PCM conversion,
  downmix/resampling, local Safetensors loading and untrained-network token generation.
- Opt-in real-model suite: **1 skipped**, 114 deselected. Concrete reason: no short legitimate
  Persian recording was supplied via PERSIANASR_REAL_AUDIO. Model weights are also intentionally absent.
- Ruff check and formatting: passed; 29 Python files formatted.
- CLI plan printed pinned metadata with `downloads_started: false`.
- CLI prepare without approval rejected the operation; no model directory was created.
- Existing mock workflow remained operational in the expanded default suite.

- `pip check`: no broken requirements found. Editable package 0.2.0 installed successfully.
- Prepared runtime: Torch 2.8.0+cpu, Transformers 4.57.6, NumPy 1.26.4, SciPy 1.13.1,
  huggingface-hub 0.36.2 and Safetensors 0.7.0. Core M1 lock remains unchanged; the full observed
  optional environment is `requirements-whisper-cpu.lock` (official CPU index included).
- `doctor --probe-torch`: CPU build, CUDA unavailable in this environment; GPU hardware still unknown.
  See `environment-m2.snapshot.json`.
- Post-install mock CLI still produced valid labeled TXT/JSON/SRT exports using schema 1.1.

The random-weight smoke initially failed because the synthetic generic generation configuration
lacked pretrained language metadata. An initial configuration adjustment still triggered Transformers'
legacy default reconstruction. Defining and passing its generation configuration explicitly fixed the
fixture. Final rerun passed. This was a test-fixture correction, not a measured accuracy improvement.
No failed validation is presented as a pass, and no random-model output is presented as speech.

## Next action when ready

Follow README's optional setup only after approving checkpoint retrieval. Provide a short, legitimate
Persian WAV, execute the marked real-model test, retain actual outputs/settings/timings and compare
against its reference. The baseline remains large-v3. The current CPU-only adapter does not establish
GPU compatibility or model accuracy, and no M3/M4/frontend work is started.

## Documentation sources

[Transformers Whisper API](https://huggingface.co/docs/transformers/v4.57.1/en/model_doc/whisper)
documents generation and tokenizer offset operations. The installed 4.57.6 implementation was also
inspected for the exact decode/generate signatures. The
[baseline publisher card](https://huggingface.co/openai/whisper-large-v3) supplies model identity,
processor and architectural details. Local tests and future real inference are separate evidence.
