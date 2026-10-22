# Benchmark protocol (design; full runner deferred to M4)

2026-10-21 update: a real ten-sample one-model pilot against pinned published FLEURS references is
now complete. See `FIRST_SCORED_PILOT.md` for measured scores, fixed selection, normalization,
timing boundaries and limits. The no-real-accuracy statements below describe the earlier design
snapshot; this pilot does not satisfy the two-model M4 milestone or representative evaluation.

0.3 update: saved-text evaluation, manifests, provenance labels, count aggregation, groups, word
traceback/confusions and offline report exports are now implemented; see `OFFLINE_EVALUATION.md`.
The remaining design below still requires real adapters/data and an experiment runner. No model is
run by the offline evaluator and the two-real-model M4 acceptance criterion remains unmet.

Implemented primitives: WER/CER substitution/deletion/insertion counts, corpus aggregation, finite RTF,
raw/evaluation normalization CLI, and rejection of simulated TranscriptionResult objects for scoring.
No real model benchmark or accuracy claim exists in this release.

Freeze a JSONL manifest before experiments, with unique sample_id, relative audio source, audio SHA-256,
reference transcript, dataset name/version/revision, split, measured duration, optional domain, license
and consent provenance. Keep private audio and predictions outside Git. Validate duplicates, duration,
decodability and train/test overlap. Use the identical manifest for every model.

Record experiment UUID/date/timezone, manifest hash, package/Git revisions, model and processor commit,
runtime version, all library versions, OS/CPU/GPU/RAM, device, precision, decoding options, VAD settings,
conversion/segmentation details and full normalization policy. Record seeds, deterministic settings,
warmup, queue and load treatment. Unsupported decoding options must be documented rather than faked.

Keep original reference and raw prediction. Publish raw and separately normalized scores, stating the
policy exactly. `evaluation-v1`: NFC, Arabic Yeh/Kaf conversion and whitespace collapse; digits, ZWNJ
and punctuation preserved, no punctuation spacing. CER includes all remaining Unicode code points,
including spaces and ZWNJ; WER splits on whitespace. Other policies are separate experiments.

Levenshtein ties prefer substitutions, then deletions, then insertions. Rates are fractions and may
exceed 1. Empty/empty is zero. Empty reference with insertions is undefined (JSON null); count those
insertions in corpus totals and separately report the number of empty references. Nonempty reference
with empty prediction consists of deletions. Aggregate S+D+I over total reference units, not sample rates.

Measure inference with perf_counter around the model call, and end-to-end around queue/load/decode/
inference/normalization/validation. Current M1 end-to-end excludes exports and teardown; record this
boundary. Synchronize CUDA before/after future GPU timers. RTF = measured processing seconds /
measured audio seconds; report inference and end-to-end RTF separately with hardware, cold/warm state
and concurrency. Simulated timing measures software overhead only and is not an ASR efficiency result.

Future runner outputs: immutable experiment configuration, sample JSONL predictions/counts/timings,
aggregate JSON, sample CSV, and aligned error reports. Analyze substitutions/deletions/insertions,
numbers/names/terms, orthography/punctuation and silence hallucinations by domain. Alignment/error
categorization is not implemented by the count-only primitives. Do not tune on the final test set.
Use paired uncertainty estimates and sufficiently diverse audio before claiming superiority.

M4 acceptance remains two real models on one verified set; it has not been met by M1.
