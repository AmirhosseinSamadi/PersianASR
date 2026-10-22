# Dataset policy

0.5 update: local catalog-to-manifest building and multi-manifest file/PCM/text overlap audits are
implemented in `DATASET_TOOLS.md`. These preserve declarations but do not verify consent/license
rights, spoken references or the absence of training leakage. No public speech data was downloaded.

No speech dataset was downloaded or used. The included one-second WAV is an original generated
440 Hz tone, not Persian speech and not a research evaluation sample. Tests generate PCM locally.

| Candidate | Verified evidence | Decision |
| --- | --- | --- |
| Google FLEURS Persian | [Official card](https://huggingface.co/datasets/google/fleurs) lists CC-BY-4.0 and multilingual train/dev/test resources | Record precise Persian configuration, revision, split and attribution before retrieval |
| Mozilla Common Voice Persian | [Publisher release 27.0](https://mozilladatacollective.com/datasets/cmu5xazgy00finq074vaqo1b3), dated September 17, 2026: CC0-1.0, `fa`, MP3, 10.46 GB; listed train/dev/test counts 30,411 / 10,755 / 10,755 | Available in publisher catalog; account/download flow not exercised. Observe portal restrictions against speaker identification and rehosting/resharing; no download authorized |
| Independent real-world Persian | No existing recordings provided | Obtain explicit consent and independent references; store privately |
| ParsVoice | [Research paper](https://arxiv.org/abs/2510.10774) identifies a Persian multi-speaker corpus designed for TTS | Secondary candidate; artifact license/access not verified, so excluded until audited |

Never assume a model's evaluation corpus is independent of its training. BuzzASR's card names
FLEURS/Common Voice training; NVIDIA's card explicitly replaces Common Voice 15 standard splits.
Verify exact examples and publish uncertainty about overlap rather than treating official test labels
as a guarantee. Whisper training provenance cannot establish zero overlap with every public recording.

[Mozilla's old Hub card](https://huggingface.co/datasets/mozilla-foundation/common_voice_17_0)
documents the October 2025 move to Data Collective. Avoid obsolete Hugging Face download recipes.
Common Voice counts above are publisher metadata, not locally inspected samples. A newer release
does not guarantee disjoint audio from Common Voice 15/25 training.

Split by speaker/source/recording where possible. Reject hash duplicates and near-duplicate utterances
across training, tuning and testing; retain an untouched final evaluation set. Capture dataset revisions,
audio checksums, original license notices and source identifiers in the future manifest. Attribution and
redistribution rights must be reviewed before shipping audio. No license is granted to third-party
recordings by this repository.

The independent set should include read/conversational speech, lectures, noise, regional accents and
technical vocabulary. Do not claim representative coverage until it is measured and documented.
Consent must cover the intended processing/research use. Keep personal metadata separate, collect only
what is needed, define retention, and provide deletion. External inference is opt-in only.
