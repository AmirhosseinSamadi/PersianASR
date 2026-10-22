# Candidate verification

0.2 update: a pinned local-only large-v3 adapter is now implemented, but model weights are absent and
real transcription remains unvalidated. Other candidates below remain unintegrated. See
`MILESTONE_2_PROGRESS.md`. The original verification details/revisions remain the selection record.

Verified public documentation and Hub metadata on 2026-10-20. None is installed or integrated.
These are research candidates, not runtime-compatible interchangeable checkpoints. Revisions below
are repository commits observed via the public API; pin both processor and weights to the same commit.
Hardware memory and timing have **not** been measured. No checkpoint was downloaded.

| Exact identifier | Observed revision | Hub license label | Status |
| --- | --- | --- | --- |
| openai/whisper-large-v3 | 06f233fe06e710322aca913c1bc4249a0d71fce1 | Apache-2.0 | Preferred baseline; M2 pending |
| openai/whisper-large-v3-turbo | 41f01f3fe87f28c78e2fbf8b568835947dd65ed9 | MIT | M3 candidate |
| BuzzASR/persian | 3903cb82fdebfb9471deaab108aa8e4359067e24 | MIT | Separate tokenizer compatibility work |
| nvidia/stt_fa_fastconformer_hybrid_large | 249cf5bf70dda7220a60ddeeecff2f6aad8e1784 | CC-BY-4.0 | Isolated NeMo environment planned |

## Whisper large-v3

[Publisher model card](https://huggingface.co/openai/whisper-large-v3),
[revision metadata](https://huggingface.co/api/models/openai/whisper-large-v3).
Encoder-decoder Transformer; card size 1.55B parameters. Transformers supports its own processor,
language/task selection, beam search, temperature fallback, segment and word timestamps, and fine-tuning.
Input uses 128 Mel bins; adapter must supply the processor's expected audio rate and mono waveform.
Public metadata reports ungated access. Preserve Apache-2.0 license/notice and attribution when distributing
covered material; check upstream artifacts before redistribution. Peak RAM/VRAM is unknown here.
Hallucination and repetition require silence/domain tests. Published examples are not local validation.

## Whisper large-v3-turbo

[Publisher model card](https://huggingface.co/openai/whisper-large-v3-turbo),
[revision metadata](https://huggingface.co/api/models/openai/whisper-large-v3-turbo).
Pruned large-v3 encoder-decoder, four decoder layers; card size 809M parameters. Transformers documents
processor-based decoding, language/task, beam/temperature settings, segment/word timestamps, and fine-tuning.
Use its own processor and verify the feature extractor rate; do not reuse another checkpoint's assets.
Public API reports ungated access. MIT-labeled artifacts require retaining their copyright/license notice.
Runtime-specific memory requirements are unverified. Speed and Persian quality must be measured locally;
published tradeoffs are not acceptance results.

## BuzzASR Persian

[Publisher model card](https://huggingface.co/BuzzASR/persian),
[pinned configuration](https://huggingface.co/BuzzASR/persian/blob/3903cb82fdebfb9471deaab108aa8e4359067e24/config.json).
Full Whisper large-v3 fine-tune with replaced language tokenizer; API reports 1,545,548,800 parameters.
MIT label; retain license/copyright notices. Public metadata is ungated. Documented runtime is Transformers
`WhisperForConditionalGeneration` with its own `WhisperProcessor`, 16 kHz mono input. Retrieved configs
confirm 128 features, WhisperTokenizer, vocabulary 53,474, decoder start ID 51,866, and generation
language `fa` / task `transcribe`. The card demonstrates beam=1, repetition penalty=1.2 and no-repeat
3-grams. Do not override prompts with base Whisper defaults. Timestamp behavior, faster-whisper
conversion, peak memory and further fine-tuning recipe remain unverified. Claimed dataset results
are publisher claims, not reproduced here. Check split leakage because training uses FLEURS/Common Voice.

## NVIDIA FastConformer Persian

[Publisher model card](https://huggingface.co/nvidia/stt_fa_fastconformer_hybrid_large),
[revision metadata](https://huggingface.co/api/models/nvidia/stt_fa_fastconformer_hybrid_large).
FastConformer hybrid RNNT/CTC, approximately 115M parameters. NeMo supports inference/fine-tuning;
model input is 16 kHz mono WAV. Decoder modes RNNT and CTC differ and must be recorded. Public
metadata is ungated. CC-BY-4.0 requires attribution, license reference and indicating modifications.
Timestamp behavior and compatible NeMo/Torch/CUDA versions are not validated; isolate dependencies
before integration. Peak memory is unknown. Its Common Voice 15 evaluation uses custom splits;
official splits cannot be assumed disjoint from training. No runtime or performance test was attempted.

## Integration decision

Start M2 with a pinned Transformers large-v3 adapter only after explicit download approval and hardware
feasibility checks. Do not substitute turbo/tiny or a converted checkpoint implicitly. Resolve installed
runtime versions and processor behavior in an isolated environment, then transcribe consented Persian
speech. No blanket faster-whisper compatibility claim is made for these candidates.

## Optional diarization assessment (not integrated)

[Community-1 publisher card](https://huggingface.co/pyannote/speaker-diarization-community-1)
lists CC-BY-4.0, gated condition acceptance and a Hugging Face token. It uses pyannote.audio,
16 kHz mono, CPU by default with optional CUDA; exact hardware cost is unmeasured. Dependency
compatibility needs a separate environment test. Exclusive diarization helps associate turns with
imperfect transcript times; it is not verified word alignment or real-person identification. Keep this
branch optional; a diarization failure must leave a usable unlabeled transcript. No account conditions
were accepted, token requested, or pipeline downloaded in M0/M1.
