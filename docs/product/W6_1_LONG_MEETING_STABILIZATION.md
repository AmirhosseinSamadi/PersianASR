# W6.1 · Long-meeting engineering qualification

Studio 0.9.0 · Windows single-user offline pilot · 14 December 2026

[Acceptance record](W6_1_ACCEPTANCE.json) · [Frozen fixture](w61/reference.json) · [Scoring protocol](w61/scoring.md) · [Frame audit](w61/audit.json)

## Scope and baseline

Reviewed W6_RELEASE_CANDIDATE.md, W6_ACCEPTANCE.json and W6_WINDOWS.md, P3_SPEAKER_INTELLIGENCE_ACCEPTANCE.json, P3_1_ACCEPTANCE.json and P5_ACCEPTANCE.json. The reference is 944 default and seven additional Python passes, four opt-in skips and 139 JS passes. W6 recorded 1,985,781,760 available bytes at the RAM stop, with a sampled Studio working set peak of 1,048,633,344 bytes. Kept the model pins, W3.9 rejection, ordinary extraction policy, Canvas appearance, Windows single-user restrictions, W1.1 ledger and report history. All new runs use isolated synthetic stores. No prior meeting or reviewed report was rewritten.

## Root causes and correction

### Speakers

Three application checks composed the duration blocker. In studio_speakers.py the service rejected a duration above PILOT_SECONDS and reported ineligibility to Canvas. Its decode override constrained WAV input to 120 seconds. speaker_native.py checked the frame count against 16,000 × 120 before calling engine.process. The separate wall-clock deadline also killed a child after 120 seconds regardless of recording duration. [Pre-change experiment](w61/before.json) records the exact 300-second child rejection and a successful 120-second native control with the same approved models. The child loaded Sherpa before rejecting the longer WAV. The integrated five-minute run subsequently completed using the same installed runtime. The 15-minute speaker phase alone exceeded the old timeout.

The service enforces an upper bound of one hour alongside existing configured audio limits. It still validates the original bytes at intake and commit. Work remains exclusive under the existing Studio slot. A duration-dependent admission estimate reserves 320 MiB plus 16 bytes per normalized sample over the mandatory 2 GiB floor before preparation and again before native launch. The worker polls pressure, honors cooperative cancellation with the original kill grace, checks measured GPU use, rejects oversized output and waits at most max(120, 60 + duration) seconds for native work. This reserve is a conservative engineering estimate, not an allocator bound.

| Approach | Decision and evidence |
|---|---|
| Existing whole-input preparation | One complete decoded PCM, float waveform, clipping, integer conversion and byte copies, plus a PCM array and float array in the child. Measured only on the short control due to the two duration checks. |
| Bounded conversion and global native pass | Selected. Original source decode remains byte-limited. Prepare ten seconds at a time with a one-second margin at each edge, whole-second phase alignment, exact output trim and incremental PCM16 writes. Child converts at most 65,536 PCM frames at a time into one continuous float array. Run one global segmentation, embedding and clustering pass. Parent still uses bounded whole-file WAV reads and native memory grows with duration. |
| Independent local clustering and embedding reconciliation | Not implemented or benchmarked. It would require globally validated same-speaker thresholds, ambiguity handling and overlap reconciliation. Bare local cluster numbers are unsafe across segments. No justification to add this complexity while global processing passes its operating envelope. |

Native turns are mapped to absolute source frames with the existing validation. A cluster maps to one anonymous track in that run. Different runs and meetings have distinct IDs. Manual changes and explicit unknown attribution remain overlays on immutable history. There is no cross-meeting voice identity or embedding store. A cancelled speaker job has no publishable partial result. Restart the whole global pass. Previous completed runs remain readable. The 16,000-turn, 512 KiB child result and Studio metadata limits remain active.

### ASR and resource lifecycle

W6 pressure was real. Its trace cannot isolate a particular leaking allocation. The [same short synthetic input](w61/w61-garden-before.json) before the correction passed without Chrome under greater available memory, with 1,004,969,984 bytes peak working set and 2,950,828,032 bytes minimum free. The registry retained Small after completion until explicit release. Registry reuse across chunks is intentional. The short WAV is too small to explain the entire footprint. Startup imports, native allocations, other applications, memory commit and browser load all affect available headroom. There is no paired evidence proving a persistent leak.

Studio routes and checks the WAV, prepares source-bound checkpoints and drops the routing decode before native inference. The long path re-decodes and maintains a byte-limited PCM source, slices non-overlapping chunks, persists validated results and combines timestamps. No audio quality settings were changed. For the explicit Windows small-cpu profile, before a required cold load reserve 1,152 MiB plus twice the WAV bytes beyond the 2 GiB floor, accounting conservatively for PCM join. Reject unavailable or insufficient capacity with observed and required bytes. Recheck at model load, chunk boundaries and completion. Release native references and unload on completion, cancellation or failure. Avoid an unnecessary mono channel mean and defer SciPy resampling imports until needed. Existing strict CUDA profiles and fallback rules are unchanged. No LLM inference during ASR or speaker processing.

The guard runs at safe ASR boundaries and cannot pre-empt every in-flight native allocation. The qualification sampler also watches the system during the call. Stage markers bracket submission, routing, load or reuse, chunk progress, release and child completion. A marker uses the latest sampled process working set. Peak working set and private bytes are sampled rather than exact allocator measurements. Windows can retain pages after native release. Child and parent peaks are reported separately and must not be added as if simultaneous.

## Fixture, scoring and interpretation

scripts/w61_fixture.py verifies the P3 local SAPI DAVID and ZIRA files by SHA-256. It repeats six alternating clips with a short mix each minute. This is highly repetitive English synthetic engineering material, not natural Persian. A fixed request for two clusters tests consistency given the count. It cannot test automatic count estimation. The native Small model ran under the existing Persian profile, so transcript content cannot establish intelligibility or WER. The 60-minute fixture uses 12 kHz PCM16 from the outset to fit the 100 MiB limit. Earlier fixtures use 16 kHz. A 60-minute 16 kHz mono PCM16 file would contain 115,200,000 PCM bytes and exceed that limit. No user recording was downsampled or silently substituted.

The initial standalone runtime control showed pauses inside clips. Before integrated scoring, scoring.md specified a unique active speaker in a two-second central window, mapped by one global two-label permutation. The implementation maximizes center-window matches and a separate audit checks dominant duration by total clip overlap. Literal midpoint hits are reported separately. These probes are not speech-boundary annotations. The nominal mix includes source tails and pauses. Neither true concurrent voiced duration nor DER is available. Report missing overlap and unknown regions explicitly. Unresolved attribution must remain unknown. The independent audit compares every timed merged region with the original local segment plus its chunk offset, validates exact frame continuity, and checks for repeated same-chunk timestamps, unique IDs and matching WAV hashes. Frame coverage does not measure omitted speech or lost words at chunk boundaries.

## Reproduction

Use the prepared .venv312 from the project root, offline with the verified P3 bundle. Run scripts/w61_fixture.py first in a fresh test workspace. Preserve reference.json and scoring.md. Run scripts/w61_run.py with arguments 2 two small-cpu, then 5 cpu-5 small-cpu, 15 cpu-15 small-cpu, 30 cpu-30 small-cpu and 60 cpu-60 small-cpu, advancing only after a pass. Each tag needs an unused store. Keep earlier receipts instead of overwriting them. Run scripts/w61_audit.py for the completed stores. Use scripts/w61_recovery.py separately. For browser tests set W61_CASE to a passing tag and run node scripts/accept_p2_canvas.cjs. It verifies the WAV and copies the synthetic job into an isolated folder. Do not copy private stores or run other inference concurrently. A 120-minute run is outside both the current one-hour limit and the normal file budget.

## Measured results

All five serial fresh jobs ran faster-whisper/small on CPU with effective int8_float32, then the global Sherpa CPU child. No GPU memory use was observed by the sampler (0 MiB). Times include orchestration, exclude the separate browser exercise and are single observations. Memory is in MiB. The receipt for each duration includes source hashes, stage samples, execution configuration, process private memory, speaker metrics and cleanup markers.

| Minutes | Chunks | ASR s | Total s | RTF | Parent peak | Child peak | Min free | Turns | Single / unknown regions |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [2](w61/two.json) | 6 | 21.19 | 43.19 | .360 | 947.8 | 189.5 | 2796.4 | 36 | 4 / 12 |
| [5](w61/cpu-5.json) | 15 | 41.08 | 94.16 | .314 | 966.7 | 236.0 | 2794.6 | 90 | 9 / 31 |
| [15](w61/cpu-15.json) | 45 | 109.69 | 269.55 | .299 | 973.5 | 387.8 | 3021.7 | 270 | 26 / 94 |
| [30](w61/cpu-30.json) | 90 | 217.70 | 538.05 | .299 | 1003.3 | 615.1 | 2649.0 | 540 | 54 / 186 |
| [60](w61/cpu-60.json) | 180 | 521.84 | 1159.58 | .322 | 1077.1 | 1177.3 | 2315.8 | 1080 | 1 / 299 |

At 60 minutes the parent working set was approximately 393 MiB queued, 496 at routing, 678 after loading, 511 after release and 516 after speaker completion. Minimum free RAM was 2,428,342,272 bytes, only about 268 MiB above the floor. No claim of spare capacity for concurrent workloads. No 120-minute attempt beyond the supported envelope.

### W6 pressure reproduction

With W61_FRESH=1, scripts/accept_p2_canvas.cjs used the original garden WAV and a new Chrome and Studio session per attempt. [First](w61/fresh.log) and [retry](w61/retry.log) stopped before model load with 3,207,479,296 and 3,202,691,072 available bytes against 3,356,416,336 required. This reproduces the constrained workflow and demonstrates earlier refusal. The exact original mid-run breach was not induced again. A fresh browser-to-ASR pass under this pressure remains blocked. Close competing workloads or provide measured headroom before retrying. Keep the 2 GiB floor and 3584 MiB ceiling. Long-run timings are for Studio jobs without concurrent Chrome testing.

### Attribution and integrity

Both requested tracks were returned in every run. Central windows matched 12/12, 30/30, 90/90, 180/180 and 360/360. Dominant clip attribution agreed throughout, including first and last repetitions. No observed speaker swap at repeated slots or merge/split on these probes. Fixed count can mask count errors. There are no independent diarization segment boundaries. Literal midpoint hits were 0, 0, 0, 0 and 60 respectively. No simultaneous turns were returned at the mixed probes or elsewhere. Overlap detection remains unverified.

At 60 minutes all 43,200,000 source frames were covered. Across stages the audit found no missing or repeated chunk frames, duplicate timed entries in the same chunk or duplicate speaker turns. Absolute time reconstruction was within one microsecond. The transcription itself is repetitive and unreliable on these English inputs. Recomputing speaker_attribution.metrics over each 60-minute transcript region showed 70.198% to 75.263% voiced coverage. 299 of 300 fell below the 75% threshold. The single-speaker rule also requires 80% of voiced time and a 20% lead. Keeping unknowns prevents unsupported assignments. Global track consistency alone does not establish useful speaker-labelled transcripts.

### Interruption, Canvas and revision checks

[Native recovery](w61/recovery.json) was a separate two-minute multi-chunk run. Cancellation retained one validated chunk. Reopening Studio state and retrying reused one chunk and completed six contiguous ranges. Cancelling native speaker work published no partial run. A complete new pass survived reopen. No cancellation was injected into timed runs. Late-hour interruption, OS crash and power loss remain untested.

[Chrome receipt](w61/canvas-cpu-60/browser-run.json) covers a fingerprint-checked isolated copy of the newly processed hour. All 300 regions rendered in 122 ms and speaker filtering returned one in 12 ms. These are single interaction measurements with sparse attribution. [Timeline](w61/canvas-cpu-60/timeline-1440x900.png) seek returned 3594.05175 s for that exact target in the media API. This does not measure audible drift. [Assistant retrieval](w61/canvas-cpu-60/retrieval-1440x900.png) and [evidence](w61/canvas-cpu-60/evidence-1440x900.png) reached the final region starting at 3580 s. Manual reassignment persisted at speaker revision 2. Automated review exercised one synthetic question, report revision 5, summary revision 2 and a [reviewed Markdown export](w61/canvas-cpu-60/reviewed-report.fa.md). Historical read-only access and [restart](w61/canvas-cpu-60/recovered-report-1440x900.png) returned identical export bytes. The long source had a short report. Dense report export and large multi-party filtering still need coverage. No UI change was warranted.

## Regression and release blocker matrix

[Default Python](w61/python.txt) 956 passed, 11 deselected. [Complement](w61/extra.txt) seven passed, four skipped, 956 deselected. The skips cover two authorized Persian audio tests and two real FFmpeg/ffprobe tests. [JavaScript](w61/js.txt) 139 passed. Total 1,102 passes against W6's 1,090. Twelve additions in tests/unit/test_long_speaker_processing.py account for the difference. [Focused checks](w61/focused.txt) overlap this inventory. Browser admission failures are separate native scenarios.

| Dimension | Verdict | Remaining gate |
|---|---|---|
| Diarization duration | Pass within limits | One hour, byte cap and resource admission still apply |
| ASR resources | Conditional | Repeat fresh browser intake with sufficient headroom and monitor commit |
| Speaker continuity | Limited pass | Verify unknown count, overlaps, speaker splits and region coverage on annotated speech |
| Native long processing | Pass synthetic 60 min | Repeat with varied and natural recordings |
| Cancellation and recovery | Pass short | Exercise late interruption and full speaker restart at scale |
| Canvas performance | Pass tested scope | Dense source, multi-party filter and lengthy reviewed export |
| Historical integrity | Pass tested scope | Retain historical migration, archive and crash tests |
| Natural Persian | Blocked | Authorized extended recordings, voiced references and independent reviewers |
| RC1 | HOLD | All outstanding W6 gates remain, including semantic quality, second machine, distribution provenance, codecs and devices |

No ordinary semantic extraction, new model, dependency, release tag or distribution was authorized or activated. Studio remains at 0.9.0.
