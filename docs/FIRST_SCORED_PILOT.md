# PersianASR: first scored Persian pilot

Artifact root: `outputs/fleurs-fa-pilot-20261021/` relative to the repository.

2026-10-21, Asia/Tehran. Completed ten real offline pretrained Whisper large-v3 transcriptions against
published references. This is a small nonrandom read-speech pilot, not a representative Persian ASR
benchmark or the two-model M4 milestone.

## Data and fixed selection

Source: [Google FLEURS](https://huggingface.co/datasets/google/fleurs), fa_ir/test,
revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`. Credit: Google FLEURS / Conneau et al. (2022) and dataset
contributors; [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Ten distinct upstream sentence IDs, 146.16 seconds total, selected in original archive
order before inference. Protocol, sample provenance and manifest were hashed before predictions.
Only the first 16 MiB of the 657 MB archive was needed; the full archive hash is not claimed verified.
Source member and prepared WAV hashes are retained. Original float32 WAVs were quantized to PCM16
with nearest-even rounding and saturation; no trim, gain, denoising or resampling.

The reference is the exact published `raw_transcription`, independently supplied by the dataset,
not generated or corrected from this model's output. The complete source TSV, publisher column
mapping and dataset card are preserved. References have not been manually audited here.
All 871 gender labels in this upstream language/test split are MALE. These are dataset labels;
speaker identity/diversity is unknown. Training overlap is unknown. No model settings were tuned.

## Error rates

Lower rates mean fewer errors. Rates are corpus sum(S+D+I)/sum(reference units), not averages of
sample rates and not an accuracy percentage. CER counts Unicode characters, including spaces/ZWNJ.

| View | WER | CER |
| --- | ---: | ---: |
| Raw | 26.34% (59/224) | 8.04% (91/1132) |
| Primary: evaluation-v1 | 26.34% (59/224) | 7.16% (81/1132) |
| Secondary: explicit orthography-tolerant policy | 17.02% (40/235) | 5.92% (66/1114) |

Primary policy: NFC, Arabic Yeh/Kaf mapping and whitespace collapse; punctuation, digits and ZWNJ
preserved. Secondary policy was defined before inference: additionally remove Unicode punctuation,
map digits to Latin and turn ZWNJ into spaces. The secondary score changes both errors and word
denominators; it is a separate view, not an improved model or an official FLEURS benchmark score.

Primary word counts: 44 substitutions,
2 deletions, 13 insertions.
Exact alignments, raw text and per-sample counts are in `run-02/scores-primary/` and
`run-02/scores-secondary/`. These offline scoring reports label imported predictions/timings
`external-unverified`: the scorer itself runs no model. Actual execution evidence is in `run-02/run.json`,
individual transcript JSON files and the hashed execution script.

## Timing and timestamps

- CPU float32, pinned large-v3, beam 1, greedy/no sampling, Persian, segment timestamps.
- Torch 4 intra-op / 1 inter-op threads; sequential samples; no warmup or repeated timing trials.
- Audio total: 146.16 s.
- Generation-call total: 161.96 s; generation RTF **1.108**.
- Preloaded pipeline total: 164.11 s; pipeline RTF **1.123**.
- Separate model load including checksums: 10.45 s.
- Model/file caches may have been warm from a preceding aborted load; no cold-start claim.
- RTF above 1 means processing slower than playback under this run's conditions.
- Peak memory was not measured. Exports, teardown and model load are outside per-sample pipeline times.
- 9/10 samples returned valid structural segment alignment and SRT.
  One retained text/JSON with a timestamp warning and no SRT; no intervals were invented.
  Timestamp agreement with actual spoken boundaries was not manually evaluated.

| Sample | Audio seconds | Primary WER | SRT |
| --- | ---: | ---: | --- |
| fa-test-1665-10039392309700583023 | 16.98 | 21.43% | exported |
| fa-test-1966-10051486205118679596 | 11.22 | 26.67% | exported |
| fa-test-1903-1010306930168345338 | 13.80 | 9.52% | exported |
| fa-test-1812-10124979281588232806 | 18.84 | 46.88% | exported |
| fa-test-1943-10129388121687242275 | 14.04 | 25.00% | withheld: alignment warning |
| fa-test-1766-10130894543333251273 | 10.74 | 56.25% | exported |
| fa-test-1822-10140044754665750794 | 18.66 | 20.83% | exported |
| fa-test-1794-10197441927924455618 | 13.02 | 24.00% | exported |
| fa-test-1727-10199698364975966614 | 15.06 | 14.29% | exported |
| fa-test-1897-10213981242266256621 | 13.80 | 16.67% | exported |

## What the errors indicate

Some primary errors reflect spacing and punctuation (for example `می‌تواند` versus `می تواند`).
Others remain under the secondary view, including names, spelling and incorrect word recognition.
Examples against the supplied references include `سند` → `صند`, `طبق` → `تقوی`, and
`شش‌روزه` → `16`. Levenshtein alignment groups differences; these are not manually verified acoustic
causes. The results do not justify a general accuracy, dialect, meeting or long-recording claim.

## Verification and audit trail

`run-02/verification.json` records successful validation of all ten result schemas, all 29
TXT/JSON/SRT export roundtrips, source/prepared identities, frozen inputs, prediction provenance hashes
and independent two-row Levenshtein total-distance/denominator checks for both scoring policies.
The application source was unchanged; historical default-suite counts were not rerun or claimed anew.

The first runner (`run-01`) was explicitly stopped before its first completed sample after review
found an unpacking error in the reporting call. It is retained as aborted evidence, not a scored run.
The corrected `run-02` completed all samples without exclusions or inference failures.
The dataset viewer API also failed with its upstream scan-size limit, so data was acquired from the
pinned publisher archive/TSV instead. No model or text reference was substituted.

Reproduction: inspect `protocol.json`, `frozen-inputs.json`, source metadata and `run_pilot.py`.
The script uses the existing local model and explicitly disables Hub/network access during inference.
For a fresh rerun, copy the script and change its `RUN` target to a new directory; it deliberately
rejects the existing run directory. Record that script's hash. Keep the manifest and both policies fixed.

Next: manually review reference/audio pairs and the timestamp-warning case, then extend evaluation
to a separately documented set with broader speakers/domains. Use a separate development split for
parameter tuning; do not tune on this test pilot. Two-model comparison and production acceptance remain open.
