# W4 + W5 real-world meeting qualification

**Disposition · Blocked at audio intake.** No local recording was identified as both a natural Persian meeting in the requested duration range and authorized for this evaluation. No recording was admitted. No W4/W5 audio was imported, transcribed, listened to, or submitted to native inference. [Acceptance record](W4_W5_ACCEPTANCE.json) · [Authorized audio manifest](W4_W5_AUDIO_MANIFEST.json)

## What the intake established

- The workspace contains 28,380 media-path entries, including repeated test outputs and copies. A size-screened WAV header check found three 5-minute files and five 30-minute files under prior streaming experiments. Their provenance is derived or paced test material. The largest apparent test WAV outside those runs has an invalid or unreadable header. These files supply no natural-meeting evidence. [Thirty-minute replay scope](../V0.9.0_CONTINUOUS_STREAMING_PHASE7.md) · [Five-minute Persian accuracy replay](../V0.9.0_PERSIAN_ASR_ACCURACY_PHASE6.md#L226) · [Earlier derived streaming fixtures](../V0.9.0_GPU_STREAMING_PHASE3.md)
- The previously authorized native ASR material is a 122.021-second single-speaker software-test recording and an excerpt of it. Earlier playback and resource results came from that recording. They remain historical evidence for that path. [Historical native ASR and playback](../MVP_FINAL_QA_REPORT.md)
- The current attachment contains the brief. Workspace and common user media locations were checked by file metadata and selective PCM WAV headers. Unclassified personal media had no documented W4/W5 authorization, so it was excluded from processing. The audit makes no claim about media in unexamined locations.
- The accepted W1.1 and P1 contracts, W3.6 acceptance and both saved Persian reference samples were inspected. The W3.6 samples present stable citations, typed conditions, explicit unknowns and separate transcript excerpts. They also repeat selected findings across the executive, detailed and overview sections. Whether readers find that level of repetition useful on a natural meeting remains a review question. W3.9 still records candidate not selected. [W1.1](W1_1_CANONICAL_CONTRACT.md) · [P1](P1_ACCEPTANCE.json) · [W3.6 sample](../../outputs/w3_6-2026-12-07-verified/native-reviewed-report.fa.md) · [Regenerated sample](../../outputs/w3_6-2026-12-07-verified/regenerated-reviewed-report.fa.md) · [W3.9 verdict](W3_9_ACCEPTANCE.json)

## Missing inputs

The first missing input is **one authorized 5–10 minute natural Persian meeting recording**. A local PCM WAV, preferably 16 kHz mono PCM16, fits the existing file-ingest path for this duration. Provide its local path and confirm authorization for offline transcription, extraction, report evaluation and access by the designated Persian reviewers. Record separate permissions for retaining or sharing screenshots, excerpts and reports. An independent timestamped Persian transcript, if available, enables quantitative accuracy scoring. A recording alone can start technical qualification and source annotation under the same authorization.

| Stage | Missing recording | Preferred content |
|---|---|---|
| Short | One natural meeting, approximately 5–10 minutes | Multiple participants, a genuine decision or commitment, a stated name or owner, and an unresolved item if present |
| Medium | One distinct meeting, approximately 15–30 minutes | A topic change, technical terminology, numbers or dates, and a condition or deadline |
| Multi-topic | One distinct meeting, approximately 30–60 minutes within the current file budget | Several agenda topics and dependencies or findings spanning ASR boundaries |
| Long or challenging | One distinct meeting around 60 minutes where the file meets the current caps. A longer file exceeds the current duration cap. | Natural interruptions, overlap, acoustics, or cross-topic dependencies. Progression depends on earlier measurements. |

These are intake slots for staged engineering qualification. The existing Release 1 plan sets a separate corpus and independent-review requirement. [Release 1 acceptance plan](RELEASE_1_ACCEPTANCE_PLAN.md)

## What the existing product can exercise

The ordinary Studio file profile selects strict CUDA Whisper Large-v3-Turbo through faster-whisper, with int8_float16 and beam size 5. The file router selects the short or long path by the decoded source and uses the existing 20-second ASR chunk planner for long audio. Capture the effective profile, actual chunk ownership, raw ASR and separate W1.1 source revisions. Controlled native extraction uses the existing analysis admission mechanism and releases ASR before loading Qwen3-4B. W1.1 keeps each review event and authorized quote. W3.6 binds the derived report and export to an approved revision. [ASR profiles](../../src/persianasr/profiles.py) · [File routing](../../src/persianasr/file_routing.py) · [Controlled analysis worker](../../src/persianasr/studio_analysis_worker.py) · [W3.6 derivative](W3_6_MEETING_SUMMARIZATION.md)

Two limits affect the staged qualification:

- **C1 cycle 2 is a bounded extractor.** Its preserved guard uses the W3.7 adapter, which accepts at most 48 segmented text units, builds one classification context and checks the 4,096-token budget. Record any refusal on the complete source as a stage outcome. W3.6's eight context-selection chunks do not demonstrate cross-chunk C1 extraction. [C1 wrapper](../../scripts/w3_8_candidates.py#L223) · [Extraction bound and single batch](../../scripts/w3_7_experimental.py#L412) · [W3.6 acceptance](W3_6_ACCEPTANCE.json)
- **File ingest has both byte and duration caps.** The default limits are 100 MiB and 3,600 seconds. A 16 kHz mono PCM16 WAV fits approximately 54 minutes and 37 seconds below the byte cap with a conventional header. A 60-minute file at that format costs about 110 MiB. Shorter files at higher rates or with two channels may reach the byte cap earlier. Studio reads the retained WAV and the browser builds a Blob for playback. Existing timed citations validate the saved region and audio association before seeking. [Audio limits](../../src/persianasr/config.py#L10) · [Retained audio read](../../src/persianasr/studio.py#L614) · [Playback validation](../../src/persianasr/intelligence.js#L1018)

The 3,584 MiB peak GPU limit, 2 GiB available-RAM floor, and sequential offline ASR and LLM policy remain the acceptance limits. This audit confirmed the local RTX 3050 target and preserved the pinned baselines. It did not measure load or sustained resources for a meeting. FFmpeg and ffprobe were both absent from PATH in the application tool check. PCM WAV intake remains available. Compressed-media preparation and codec qualification require separately authorized offline binaries with pinned provenance. [Resource sampler](../../src/persianasr/meeting_resources.py) · [Pinned local model profile](../../configs/meeting-demo-profile.json) · [Audio preparation](../AUDIO_PREPARATION.md)

## Seven qualification verdicts

| Area | W4/W5 verdict | Missing evidence |
|---|---|---|
| ASR | **Not run** | Real multi-speaker input, raw ASR and independently transcribed reference for accuracy |
| Meeting intelligence | **Not run** | Raw native draft, evidence mapping, and reference decisions, actions, conditions and open questions |
| Persian report quality | **Unverified on natural meetings** | Real W3.6 report and locked, independent Persian judgments |
| Human review efficiency | **Not measured** | Timed reviewer sessions, actual review actions and a comparable manual baseline if available |
| Long-meeting reliability | **Not run** | Eligible staged recordings, complete chunk receipt audit and cancellation/restart runs |
| Evidence playback | **Not run on authorized real meetings** | Ground-truth audio intervals and actual device or browser checks at citations across the recording |
| Resource safety | **Not measured under W4/W5 load** | Native timings, sampled RAM and VRAM, free commit, ASR teardown and process exit on a consented case |

Real transcript samples, native drafts, reviewed exports, operation counts, real Studio screenshots and scored review packets are unavailable. The intake manifest and the empty offline Persian review packet are ready to use after a case is admitted. Missing metrics are recorded as null. [Blank Persian review packet](W4_W5_PERSIAN_REVIEW_PACKET.fa.md) · [Machine-readable verdicts](W4_W5_ACCEPTANCE.json)

## Evaluation records to collect after intake

1. **Freeze input and reference.** Retain exact fingerprints and permission for the original audio and any authorized conversion. Keep raw ASR, canonical transcript edits, raw extraction responses, admitted draft and reviewed final in separate versions. Record delivery and absent output by stage. Keep scoring cases outside prompt tuning.
2. **Measure ASR.** Report raw and normalized WER and CER with substitutions, deletions, insertions and reference denominators. Freeze Persian script, digits, diacritics, spacing and ZWNJ rules before scoring. Annotate name, numeral/date and terminology opportunities with literal expected and observed spans. Compare timestamps against manually annotated offsets. Record ASR core time, audio duration, real-time factor, wall time and resources. Use the reference form for recordings without an independent transcript.
3. **Score automated and reviewed output separately.** Freeze references from authorized audio and an adjudicated transcript. Report decision and action precision and recall with matched and missing items. Record owners, deadlines, conditions, unresolved questions and unsupported claims against the adjudicated audio, and separately test whether the same claims are supported by the frozen ASR. Check exact evidence authorization separately from semantic entailment. Attribute upstream ASR errors, candidate omissions, extraction/verification failures and review changes without crediting human corrections to the model.
4. **Review the Persian composition and effort.** Use two independent Persian-speaking reviewers and an adjudicator. Score coverage, factual and decision/action fidelity, qualifiers, evidence, completeness and readability. Record separate judgments for executive usefulness, coherence, concision, and redundancy across sections. Instrument active review time, elapsed time, acceptance/rejection/replacement/addition events and evidence opens. Compare with manual drafting only with a matched source scope, comparable reviewer tasks and a protocol that controls prior exposure. Retain the timed records and denominators.
5. **Observe long routing and playback.** Record chunk start/end and receipts, across-boundary findings, missing evidence, actual browser seek error, initial audio load, responsiveness, interruption/recovery and restart. Log peak device VRAM, available physical RAM, commit headroom, teardown and stage durations. Preserve the existing safeguards and allow a failed admission or invalid receipt to remain visible as a failure. [Real-meeting protocol](../C1_2J_EVALUATION_PROTOCOL.md#10-separate-protocol-for-consented-real-persian-meetings)

## Release blockers and W6 recommendation

| Priority | Release condition | Current state |
|---|---|---|
| 1 | Consented natural Persian meetings and independent reference annotation | No case admitted for W4/W5. |
| 2 | Independent Persian quality and actual review-effort evidence | No reviewer has scored W4/W5 output. |
| 3 | Long native extraction, resources and evidence playback on real meetings | C1's static bound and the file caps apply. Cross-chunk semantic coverage and sustained host behavior are unverified. |
| 4 | Media tooling and deployment envelope | FFmpeg/ffprobe coverage pending. No new second-machine or physical-mobile result. |
| 5 | Offline distribution provenance and activation safety | Earlier controlled demo packaging is historical. The current build needs its own distribution evidence, artifact handling and CI coverage. Ordinary production generation remains disabled. |

**W6 recommendation · Hold release readiness.** The controlled Studio acceptance remains in force. Start real qualification when the first authorized natural Persian meeting is identified. No production activation is warranted by this intake. [Outstanding release criteria](RELEASE_1_ACCEPTANCE_PLAN.md) · [Historical distribution qualification](../RELEASE_QUALIFICATION_REPORT.md) · [Second-machine guide](../SECOND_MACHINE_TEST_GUIDE.fa.md)
