# W3.9 controlled local model benchmark

The comparison isolates Persian meeting-candidate classification on the RTX 3050 Laptop GPU with 4096 MiB of dedicated VRAM. M0 is the existing Qwen3-4B Q4_K_M baseline. M1 is the approved Unsloth Qwen3.5-4B Q4_K_M conversion. Both use the installed llama.cpp b12244 CUDA runtime and the frozen W3.8 C1 cycle 2 classifier and verification code. This gate evaluates the candidate models for a controlled benchmark. Production generation remains disabled. [Baseline freeze](W3_9_BASELINE_FREEZE.json) · [Approved shortlist](W3_9_LOCAL_MODEL_SHORTLIST.md)

## Frozen design

| Cohort | Supported positive | Clear negative | Ambiguous | Total |
|---|---:|---:|---:|---:|
| W3.8 observed regression controls | 4 | 6 | 0 | 10 |
| Fresh synthetic qualification | 36 | 34 | 20 | 90 |
| Total | 40 | 40 | 20 | 100 |

The observed cases reuse literal source targets and references from the W3.8 oracle. The fresh set was written for this gate and covers conversational decisions, rejected proposals, conditional decisions, revisions, unresolved conflicts, firsthand and reported commitments, unaccepted assignments, predictions, general necessities, and answered, open or ambiguous questions. The examples are synthetic Persian source text with untimed region IDs. The reference labels are engineering adjudications. The scope contains zero ASR-derived examples and has no independent Persian review. [Fresh source fixture](../../tests/fixtures/meeting-w3-9/fresh.fa.tsv) · [Frozen cases, exact inputs and scoring](../../outputs/w3_9-2026-12-06/frozen-benchmark.json) · [SHA-256 freeze record](../../outputs/w3_9-2026-12-06/label-freeze.json)

Each case supplies one literal candidate and its ordered source context. Both arms use the C1 system instruction for the same task, the same payload and allowed label grammar, the same seed and deterministic decoding, and their own embedded chat formatter with thinking disabled. The intended placement is all decoder layers and the output layer on CUDA0. The comparison uses one local server at a time, b12244's explicit offline option, 4096 context, a 768-token output limit, whole-device GPU sampling at approximately 200 ms, a 3584 MiB maximum, and a 2 GiB available physical RAM floor. No ASR inference is scheduled by the harness. [Pinned profile](../../configs/meeting-demo-profile.json) · [Isolated runner](../../scripts/qualify_w3_9.py)

The raw pass records native labels before any C1 verification or withholding. The guarded pass reuses C1 cycle 2 dependency verification, context evidence and commitment protection, followed by canonical fact assembly at the candidate's source region. A withheld fact counts as `uncertain`. An unsupported or unobservable predecessor can prevent assembly of a revision that the raw classifier got right. The benchmark supplies candidates directly, and therefore gives no measurement of candidate detection, full meeting assembly, report persistence or ASR-derived accuracy. [Scoring and runner](../../scripts/w3_9_benchmark.py)

### Scoring and model selection

The confusion matrices use reference positives, negatives and ambiguous examples as rows. Predictions are the offered positive label, `none`, `uncertain` or invalid. Positive recall divides correct positive labels by all reference positives. Specificity and negative rejection divide exact `none` responses by all reference negatives. Uncertain and invalid responses stay in the denominator and receive zero rejection credit. Precision and F1 use determinate cases. Ambiguity outcomes, including false certainty and outright rejection, are reported separately. The critical false-positive list is anchored to predetermined negatives with an unsupported decision, commitment or decision lifecycle claim.

M1 is eligible for a selection recommendation if the paired arms meet the resource gate and M1 achieves at least 90% fresh raw positive recall, at least 90% fresh raw negative rejection, zero critical raw false positives across all 100 examples, and zero invalid fresh raw responses. Meaningful improvement requires at least a 10 percentage-point gain in one of the two primary rates and no more than a 5 percentage-point decline in the other. The 90% floors require at least 33 of 36 positive cases and 31 of 34 negative cases in the fresh cohort. These engineering criteria were fixed before inference for this comparison.

Completion latency covers the local native completion call and excludes template application, tokenization and process startup. The median uses the midpoint for even samples and P95 uses nearest rank. Input and output token totals come from the tokenizer/completion records. The resource metrics use the maximum sampled whole-device GPU use and minimum available physical RAM across the two monitors. A 200 ms sampling cadence can miss shorter allocator peaks.

## Acquisition and native preflight

The approved file was verified at revision `720bb031aae5488eae5d6a78768e6d826662b2ae`, with **2,740,937,888 bytes** and SHA-256 `00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4`. The downloader assembled verified byte ranges of the same approved file after single-stream transfers stalled. The verified artifact is stored under the benchmark output directory. [Acquisition manifest](../../outputs/w3_9-2026-12-06/acquisition/manifest.json)

M1 native admission **passed** with 4096 context and 33 requested CUDA layers. Whole-device GPU peak was **2901 MiB** and minimum available physical RAM was **5.27 GiB**. Observed placement was 33/33. Process closure and GPU release were confirmed. [Preflight result](../../outputs/w3_9-2026-12-06/preflight/result.json) · [Live samples](../../outputs/w3_9-2026-12-06/preflight/live-samples.csv)

| Check | Result |
|---|---|
| Full cuda layer placement | Pass |
| Text only | Pass |
| Embedded template differentiates nonthinking | Pass |
| No emitted reasoning | Pass |
| Complete compact grammar output | Pass |
| Unicode grammar byte round trip | Pass |

[Native preflight responses and rendered templates](../../outputs/w3_9-2026-12-06/preflight/native-responses.json) · [Runtime and embedded template fingerprints](../../outputs/w3_9-2026-12-06/preflight/identity.json)

The explicit b12244 `--offline` option was used throughout. The preflight observed only a loopback TCP listener before and after the native requests. The live CUDA process terminated and returned the GPU to its idle reading.

Two early runner attempts exposed an offline-wrapper attribute error and a missing latency-clock import. The first stopped before native launch. The second loaded M0 and exited before the first case. Both were corrected in the isolated harness, with the frozen examples, prompts and scoring preserved. [Pre-launch attempt](../../outputs/w3_9-2026-12-06/preflight-runner-smoke/result.json) · [Early M0 attempt](../../outputs/w3_9-2026-12-06/baseline-runner-smoke/result.json)

## Comparative results

### Fresh qualification

Each matrix cell shows counts in **positive / none / uncertain / invalid** prediction order.

| Arm and pass | Reference positive | Reference negative | Reference ambiguous | Recall | Rejection / specificity | Precision | F1 | Critical FP | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 raw | 36 / 0 / 0 / 0 | 34 / 0 / 0 / 0 | 20 / 0 / 0 / 0 | 100.0% | 0.0% | 51.4% | 67.9% | 28 | 0 (0.0%) |
| M0 guarded | 28 / 0 / 8 / 0 | 19 / 0 / 15 / 0 | 11 / 0 / 9 / 0 | 77.8% | 0.0% | 59.6% | 67.5% | 13 | 0 (0.0%) |
| M1 raw | 24 / 11 / 1 / 0 | 6 / 25 / 3 / 0 | 5 / 9 / 6 / 0 | 66.7% | 73.5% | 80.0% | 72.7% | 4 | 0 (0.0%) |
| M1 guarded | 17 / 11 / 8 / 0 | 5 / 25 / 4 / 0 | 3 / 9 / 8 / 0 | 47.2% | 73.5% | 77.3% | 58.6% | 3 | 0 (0.0%) |

### Observed regression controls

Each matrix cell shows counts in **positive / none / uncertain / invalid** prediction order.

| Arm and pass | Reference positive | Reference negative | Reference ambiguous | Recall | Rejection / specificity | Precision | F1 | Critical FP | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 raw | 4 / 0 / 0 / 0 | 6 / 0 / 0 / 0 | 0 / 0 / 0 / 0 | 100.0% | 0.0% | 40.0% | 57.1% | 6 | 0 (0.0%) |
| M0 guarded | 4 / 0 / 0 / 0 | 3 / 0 / 3 / 0 | 0 / 0 / 0 / 0 | 100.0% | 0.0% | 57.1% | 72.7% | 3 | 0 (0.0%) |
| M1 raw | 4 / 0 / 0 / 0 | 2 / 4 / 0 / 0 | 0 / 0 / 0 / 0 | 100.0% | 66.7% | 66.7% | 80.0% | 2 | 0 (0.0%) |
| M1 guarded | 4 / 0 / 0 / 0 | 2 / 4 / 0 / 0 | 0 / 0 / 0 / 0 | 100.0% | 66.7% | 66.7% | 80.0% | 2 | 0 (0.0%) |

### All examples

Each matrix cell shows counts in **positive / none / uncertain / invalid** prediction order.

| Arm and pass | Reference positive | Reference negative | Reference ambiguous | Recall | Rejection / specificity | Precision | F1 | Critical FP | Invalid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 raw | 40 / 0 / 0 / 0 | 40 / 0 / 0 / 0 | 20 / 0 / 0 / 0 | 100.0% | 0.0% | 50.0% | 66.7% | 34 | 0 (0.0%) |
| M0 guarded | 32 / 0 / 8 / 0 | 22 / 0 / 18 / 0 | 11 / 0 / 9 / 0 | 80.0% | 0.0% | 59.3% | 68.1% | 16 | 0 (0.0%) |
| M1 raw | 28 / 11 / 1 / 0 | 8 / 29 / 3 / 0 | 5 / 9 / 6 / 0 | 70.0% | 72.5% | 77.8% | 73.7% | 6 | 0 (0.0%) |
| M1 guarded | 21 / 11 / 8 / 0 | 7 / 29 / 4 / 0 | 3 / 9 / 8 / 0 | 52.5% | 72.5% | 75.0% | 61.8% | 5 | 0 (0.0%) |

On the 20 fresh ambiguous examples, M0 emitted `uncertain` 0 times and promoted 20. M1 emitted `uncertain` 6 times, promoted 5, and rejected 9 outright. M1 withheld 3 fresh negatives as uncertain, and those examples earned zero rejection credit.
The C1 guards changed fresh recall from 100.0% to 77.8% for M0 and from 66.7% to 47.2% for M1. Fresh critical promotions changed from 28 to 13 for M0 and from 4 to 3 for M1.

### Native throughput and resources

| Arm | Raw tokenizer input tokens total | Raw generated tokens total | Raw latency median / P95 | C1 dependency calls | Dependency latency median / P95 | Peak GPU | Min. available RAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 | 53,711 | 614 | 734.0 / 1031.0 ms | 14 | 1984.5 / 2969.0 ms | 3065 MiB | 5.63 GiB |
| M1 | 38,182 | 614 | 766.0 / 1000.0 ms | 6 | 1976.0 / 2359.0 ms | 2901 MiB | 5.25 GiB |

Both arms ran serially. Raw latency and token summaries use completion records with the corresponding measurement available. Dependency latency and tokens are separate from raw classification. Critical false-positive IDs and exact counts are in the comparison JSON.

- **M0** [Raw native JSONL](../../outputs/w3_9-2026-12-06/M0/raw-native.jsonl) · [Guarded native JSONL](../../outputs/w3_9-2026-12-06/M0/guarded-native.jsonl) · [metrics](../../outputs/w3_9-2026-12-06/M0/metrics.json) · [live resource samples](../../outputs/w3_9-2026-12-06/M0/live-samples.csv) · [runtime record](../../outputs/w3_9-2026-12-06/M0/result.json)
- **M1** [Raw native JSONL](../../outputs/w3_9-2026-12-06/M1/raw-native.jsonl) · [Guarded native JSONL](../../outputs/w3_9-2026-12-06/M1/guarded-native.jsonl) · [metrics](../../outputs/w3_9-2026-12-06/M1/metrics.json) · [live resource samples](../../outputs/w3_9-2026-12-06/M1/live-samples.csv) · [runtime record](../../outputs/w3_9-2026-12-06/M1/result.json)

[Paired comparison JSON](../../outputs/w3_9-2026-12-06/comparison.json)

## Model selection decision

**Retain M0 as the frozen baseline. M1 did not meet the predeclared selection rules.** M1 changed fresh raw recall by -33.3 percentage points and fresh strict negative rejection by +73.5 points.

| Candidate selection criterion | Result |
|---|---|
| Fresh raw positive recall at least 90% | Fail |
| Fresh raw negative rejection at least 90% | Fail |
| Zero raw critical false positives across 100 examples | Fail |
| Zero invalid fresh raw responses | Pass |
| Meaningful paired improvement | Fail |
| Both serial arms passed the resource gate | Pass |

The W3.9 result applies to supplied, synthetic candidates. Candidate detection, real-transcript qualification and production admission remain separate. The run used separate benchmark storage and ended at the model selection boundary. [Machine-readable acceptance](W3_9_ACCEPTANCE.json)
