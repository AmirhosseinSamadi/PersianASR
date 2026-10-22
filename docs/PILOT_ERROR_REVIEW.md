# Pilot error review and timestamp precision fix — 2026-10-21

Completed: textual policy ablation, preservation checks, real-model timestamp replay, narrow adapter fix, regression tests and a local listening worksheet. Manual listening remains pending; no reference or baseline score was edited.

## What the policy diagnostic shows

| Strip punctuation | ZWNJ to space | Latin digits | Word errors / units | WER | CER |
| --- | --- | --- | ---: | ---: | ---: |
| False | False | False | 59/224 | 26.34% | 7.16% |
| False | False | True | 59/224 | 26.34% | 7.16% |
| False | True | False | 47/235 | 20.00% | 6.45% |
| False | True | True | 47/235 | 20.00% | 6.45% |
| True | False | False | 53/224 | 23.66% | 6.64% |
| True | False | True | 53/224 | 23.66% | 6.64% |
| True | True | False | 40/235 | 17.02% | 5.92% |
| True | True | True | 40/235 | 17.02% | 5.92% |

These are post-hoc diagnostic views of the same saved predictions, not newly measured model accuracy. Primary WER remains 59/224 (26.34%). ZWNJ-to-space alone gives 47/235 (20%); punctuation removal alone 53/224 (23.66%). Digit-script conversion has no effect here. Changes interact and alter word denominators; do not interpret the rate differences as an exact share of acoustic errors. No number-word conversion was performed.

Candidate difference spans are in analysis.json. They use SequenceMatcher blocks, not Levenshtein error counts. Surface-equivalent spans may reflect spacing/punctuation; remaining differences require audio/reference review. Names, numbers and possible reference mistakes are not acoustically certified.

## The actual subtitle failure was an adapter precision bug

The replay reproduced exactly the original raw text and warning. The tokenizer returned one interval [0, 14.040000000000001] for a 14.04 s WAV: only 1.7763568394002505e-15 s beyond the float representation of its duration. Text coverage was complete. This was not evidence that the model omitted or materially misplaced its end timestamp.

The pinned Transformers tokenizer computes integer timestamp-token positions times 0.02 (local tokenization_whisper.py, _compute_offsets). The adapter now canonicalizes only values within four float ULPs of the same 20 ms token position using tick/50. It does not clamp to audio duration, widen duration/overlap limits, or round arbitrary off-grid values. Negative, nonfinite and materially out-of-range intervals remain invalid.

A second actual pretrained-model replay with the fix preserved raw text exactly, returned one segment ending at 14.04 and exported matching TXT/JSON/SRT without the warning. See timestamp-diagnostic/ and timestamp-diagnostic-fixed/. The issue array in the diagnostic reports describes the raw tokenizer floats before canonicalization; application_warnings and returned_segment_count describe adapter results. Timing agreement with spoken boundaries still needs listening.

220 default tests passed, 9 optional tests deselected; Ruff check/format passed. Seven added regression cases cover the observed endpoint through pipeline/schema/SRT, real overshoot (including 1e-10 s), nonfinite/huge values, off-grid preservation and overlap rejection. Existing pilot outputs remain unchanged.

## Human review

Open review.html in a browser. It contains all ten local WAVs, published references, raw hypotheses, candidate differences and baseline segment times. Fill reviewer name, listen, mark reference/timing decisions and export JSON. Notes are local browser storage when available; export a backup. No sample is marked listened/reviewed by this build script. Proposed corrections are notes only and do not change scoring inputs. Keep the review directory beside fleurs-fa-pilot-20261021 so relative audio paths work.

A broader 30–50-sample dataset has not been acquired in this step: the immediate reference/listening audit remains pending. Do not claim improved WER from the timestamp fix. Next, complete that audit and freeze a separate, more diverse set before further model comparisons or tuning.
