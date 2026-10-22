# Offline text evaluation — 0.3

0.5 update: `evaluate --verify-audio` now also rejects repeated exact PCM identities even if WAV
headers differ. `dataset build/audit` supplies portable manifests and separate overlap review;
see `DATASET_TOOLS.md`. The original 0.3 evidence below is retained as release history.

This tool compares saved text without running, downloading or importing an ASR model. It is
preparatory evaluation infrastructure. M2 real inference and M4 two-model benchmarking remain
incomplete. The user's instruction to defer checkpoint downloads is unchanged.

## Run the included software fixture

In PowerShell from the repository root:

```powershell
.\.venv312\Scripts\persianasr.exe evaluate --manifest examples/evaluation/manifest.jsonl --predictions examples/evaluation/predictions.json --output outputs/my-evaluation --allow-synthetic
```

The output directory must be new; choose a different name on subsequent runs. All inputs are explicitly
synthetic text examples. They do not describe recorded speech, model predictions, silence robustness
or measured model accuracy. `--allow-synthetic` makes their use explicit; mock/synthetic data cannot
be relabeled as external model evidence or supplied with model-performance timings.

For this fixture alone, expected word-error counts are raw S=2, D=1, I=1, N=4; the selected default
normalization changes them to S=0, D=1, I=1, N=4. These arithmetic checks are not evidence of an ASR
improvement. No processing time, inference time or RTF is manufactured for the fixture.

## Outputs

| File | Contents |
| --- | --- |
| REPORT.md | Human-readable count/rate summary with provenance status |
| summary.json | Counts, policy, input hashes, supplied provenance, timing coverage, groups and confusions |
| samples.jsonl | Original and normalized references/predictions, counts and supplied timing per sample |
| samples.csv | Parallel inspection table, including source-kind labels |
| word_errors.jsonl | Actual word substitution/deletion/insertion trace for both views |
| word_errors.csv | Word-error inspection table with zero-based indices |
| README.txt | Report meaning and limitations |

JSON retains exact supplied text. CSV prefixes formula-like strings with an apostrophe for safer
inspection; this formatting is never used for scoring. Files use UTF-8 and deterministic input ordering.
Reports include creation time, so whole report bytes need not match across runs; scores and edit traces
do match for identical inputs/configuration. Raw input SHA-256 hashes identify the exact source bytes.
Existing output directories are refused. Validation/scoring finishes before creating output; filesystem
write failures may still leave partial output. No cleanup deletes existing user files.

## Reference manifest

UTF-8 JSONL: one object per nonblank line. Fields are strict; duplicate keys/IDs are errors.

```json
{"sample_id":"lecture-001","reference":"متن مرجع","dataset":"private-consented","dataset_version":"v1","split":"test","domain":"lecture"}
```

`sample_id`, `reference`, `dataset`, `dataset_version` and `split` are required. Reference text can be
empty. Domain and audio metadata are optional for text-only evaluation. If audio metadata is included,
all of the following must be present:

```json
{"source":"clips/lecture-001.wav","sha256":"<actual 64 lowercase hexadecimal SHA-256 characters>","duration_seconds":12.4}
```

This illustrates the shape of the `audio` field, not an actual file/checksum. Source paths must be
relative to the manifest directory; drive paths and parent traversal are refused. Duplicate audio hashes
within a manifest are rejected, including across declared splits. This does not prove the absence of
training leakage outside the manifest.

Add `--verify-audio` to check every referenced PCM WAV's hash, decodability and duration (tolerance one
sample), including resolved path containment. Without this flag, audio is not opened and metadata is
only declared. Text-only manifests cannot pass audio verification. File identity does not verify that
the reference is what was spoken, or that consent/license assertions are correct.

Generated schemas: `evaluation-reference.schema.json` describes each JSONL record;
`evaluation-predictions.schema.json` describes the whole predictions document.

## Saved predictions

One JSON document, independently versioned as input schema 1.0:

```json
{
  "schema_version":"1.0",
  "source_kind":"external-unverified",
  "model":{"id":"the-actual-model-id","revision":"the-actual-commit","runtime":"the-actual-runtime","runtime_version":"the-actual-version","simulated":false},
  "configuration":{"language":"fa","beam_size":1},
  "predictions":[{"sample_id":"lecture-001","raw_text":"متن خروجی ذخیره‌شده"}]
}
```

The values above illustrate field meanings; replace them with genuine metadata. This tool does not
certify externally supplied predictions. Use `synthetic` plus `model.simulated=true` for software
fixtures. `recorded_at` is optional but must include a timezone if supplied. Configuration is a flat
dictionary of scalar decoding/settings values; nested configurations are not accepted in input 1.0.
Prediction IDs must exactly equal reference IDs, even if their order differs; missing/extra/duplicate
predictions fail. The original raw text must be supplied; this tool does not guess edited-text provenance.

Optional per-prediction `inference_seconds` and `end_to_end_seconds` must be finite and nonnegative,
with inference no greater than end-to-end when both are present. They require corresponding audio
duration metadata, model runtime version and a supplied hardware object containing `os`, `cpu`,
`device` and `precision` (optional `gpu` and `ram_bytes`). These values are explicitly unverified,
never replaced with the scoring computer's hardware. Missing dates/configuration/metadata remain
absent or empty rather than guessed. The evaluator's own version/OS is recorded separately.

RTF aggregates summed supplied time over summed declared audio duration for each timing category's
covered samples. Inference/end-to-end coverage can differ and is reported separately. Missing values
remain null. Offline scoring does not measure model speed and does not synchronize a remote GPU.

## Metrics, normalization and bounded resources

Both raw and normalized WER/CER always appear. Default evaluation policy: NFC, Yeh/Kaf conversion,
whitespace collapse, preserved digits/ZWNJ/punctuation, no punctuation-spacing changes. Select another
explicit JSON policy via `--normalization-policy configs/evaluation-normalization.json`; the complete
policy is embedded in the report. This does not overwrite raw text or imply semantic correction.

Corpus and dataset/version/split/domain group rates sum edit counts over total reference units,
never average sample rates. WER splits on whitespace; CER counts Unicode code points including spaces
and ZWNJ. Empty/empty is zero; empty reference plus insertions is undefined (`null`) per sample, with
insertions retained in corpus totals. Empty-reference counts are reported for both views.

Word traceback matches the metric tie policy: substitution, deletion, insertion, with exact tokens
matched diagonally. Indices are zero-based; the absent side marks the insertion/deletion boundary.
Confusion counts are word pairs, not automatic classifications of numbers, proper names or technical
terms. Character alignment, statistical significance and semantic error categories remain future work.

Default limits: 50 MiB per input, 10,000 samples, 20,000 characters per text, 2 million edit cells per
metric/view, 100 million total word/character edit cells, 100,000 word-error records. JSON nesting,
unknown fields, nonfinite numbers and invalid timing fail. Use `--limits configs/evaluation-limits.json`
to set explicit budgets. Metric computation remains quadratic; limits make oversized jobs fail clearly
before writing reports, rather than silently dropping samples or truncating text.

## Verification

Version 0.3: 147 default tests passed, 7 optional inference/runtime tests deselected. Ruff check and
format checks passed. New tests cover edit traceback/count agreement, known corpus counts, custom
normalization, groups, strict IDs/JSON, source provenance, timing coverage, input/resource limits,
actual WAV identity/duration checks, CSV escaping, CLI behavior and refusal to overwrite output.
The first checksum-mismatch test accidentally altered the WAV header; modifying only its PCM payload
fixed the fixture, and the subsequent suite passed. No real-model inference was executed in this work.
