# Decoding and gain diagnostic — 2026-10-21, Asia/Tehran

## Decision

Neither beam 5 nor the tested +20 dB gain fixed the conspicuous spelling/word errors in these three selected clips. Keep the existing defaults. This is evidence about these exact interventions on this tiny diagnostic subset, not proof that beam search or gain never helps, nor proof of a single root cause.

## Fixed design and evidence

Three previously inspected pilot test clips were hand-selected: one loud high-error clip (1766) and two quiet clips (1966,1943). Total audio per arm is 36.00 seconds, with 55 reference words under the primary policy. Selection is post-hoc; this is not an unbiased benchmark or an independent validation set. Published references were not changed or manually listened through here. Model, revision, CPU float32, language, timestamps and thread settings were held fixed. Nine real jobs ran offline with the same model instance preloaded, rotated arm order, no warmup and one timing trial per job. The protocol and transformed-input provenance were hashed before new predictions. No spelling correction was applied.

| Arm | Primary WER | Primary CER | Secondary WER | Generation seconds | RTF |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: Original audio, beam 1 | 19/55 = 34.55% | 9.82% | 24.14% | 58.10 | 1.614 |
| B: Original audio, beam 5 | 20/55 = 36.36% | 10.18% | 24.14% | 150.46 | 4.179 |
| C: Beam 1, +20 dB on two quiet clips; unchanged loud control | 19/55 = 34.55% | 9.82% | 24.14% | 61.28 | 1.702 |

Primary policy preserves punctuation, digits and ZWNJ (NFC, Arabic Yeh/Kaf mapping, whitespace collapse). Secondary policy additionally strips Unicode punctuation, maps digits to Latin and changes ZWNJ to spaces. Score changes are corpus count ratios, not average sample rates or accuracy percentages. These subset rates are NOT the original ten-sample WER of 26.34%; the original report remains unchanged.

## What actually changed

- Beam 5 took 2.59 times the generation time of beam 1 in this run. Timing is one rotated trial, so no statistical speed guarantee is claimed.
- On clip 1766, all three outputs were identical, including the malformed phrase `بعضیت هم ها` against published reference `بعضی اتم‌ها`.
- On clip 1966, beam 5 removed the final full stop and otherwise preserved the same text. That single punctuation difference explains its extra primary word/character error. Its spelling/word choices did not improve; its secondary counts match beam 1.
- On clip 1943, beam 5 matched the original text exactly. Gain changed `متقرار` to `متقراح`; the published reference is `مطلق`. The recognized forms `مصبت‌تر` and `تمانای` remained. The change did not improve WER/CER on this clip.
- Gain left clip 1966 text unchanged; clip 1766 was deliberately not amplified and served as a repeated unchanged control.
- All three fresh arm-A raw outputs exactly reproduced the original pilot. All nine jobs now exported structurally valid SRT with no application warnings. Spoken-boundary alignment has not been manually checked.

## Gain integrity

Only the two quiet PCM16 inputs with peak <= 0.02 were multiplied by 10 (+20 dB); the louder control used factor 1. Frame counts, 16 kHz rate and duration were unchanged. Nearest-even rounding, zero clipping, no trimming/resampling/denoising. Gain was applied to existing PCM16, so it amplifies existing noise and quantization error as well as speech. Original float-to-PCM conversion was not rerun as a confounding second change. All original audio files remain intact. See run-01/gain-provenance.json.

## Verification and preserved outputs

run-01/verification.json records nine schema checks, 27 exact export roundtrips, independent two-row Levenshtein distance checks, count/denominator aggregation, audio gain identity/no-clipping checks, all three original-text reproductions and protocol/script/input hashes. No application code changed in this experiment; no new default test-suite result is claimed.
The run folder contains jobs.jsonl (all texts, per-sample scores/timings/settings), transcripts/, protocol.json, frozen.json, gain-provenance.json and run.json. The parent run_experiment.py is the exact executed script. It sets offline environment flags and never downloads models. For another trial, copy it and select a fresh RUN directory; do not overwrite this evidence.

## Next decision

Do not add automatic gain, increase the default beam or conceal errors with spelling replacement based on these results. Complete listening/reference review, then check a small independent development set. If conspicuous errors persist, compare one case through a reference inference path before attributing everything to the model; only then consider a second model using a separate validation set. These data alone do not identify the acoustic, linguistic or runtime root cause. Broad 30–50-sample evaluation and manual review remain open.
