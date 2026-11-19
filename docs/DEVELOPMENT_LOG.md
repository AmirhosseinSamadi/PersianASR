# Development log

## 2026-10-23 — v0.8.5 Professional Studio UI/UX

Implemented offline Persian design tokens, accessible/responsive workspace, review-first recording,
shared WAV picker/drop validation, dated persistent history, explicit processing/save/export feedback
and retained-job playback beside the editor. Split HTML/CSS/coordinator while preserving recorder,
worklet, revisioned drafts, ASR and storage contracts. Added one bounded token-protected audio GET.

Verified 343 Python tests (9 optional deselected), 53 Node tests, plus 6 optional runtime passes and
2 media-tool skips; lint/format/dependencies/wheel checks passed. Real Whisper browser upload,
editing/conflicts/restoration, exports/history/server restart and four responsive widths checked.
Microphone success remains user-reported before this session; the in-app browser exposed only
permission-wait/cancellation, not audible hardware capture. No commit/tag/push or model download.
See V0.8.5_ENGINEERING_REPORT.md and V0.8.5_ACCEPTANCE.md for exact evidence and remaining gates.

## 2026-10-20 — M0 / M1 delivery

- Read the master prompt and retained its initial-execution boundary: M0 and M1 only.
- Found no existing source. Inspected OS, CPU, RAM, disk, tools and default Python/Torch.
- Selected CPU mode. GPU/VRAM unknown because system queries were denied; no elevation used.
- Verified four official model cards and public API revisions. Inspected BuzzASR's pinned model,
  processor, tokenizer and generation JSON (small metadata only). Recorded unknown compatibility.
- Recovered from Python 3.9 venv launcher failure using bundled Python 3.12 with copied executable.
  Recovered missing pip using base pip's --python option. Network permission was granted for
  packages/metadata. Workspace TEMP/TMP resolved sandbox pip/pytest file permission failures.
- Built strict contracts/configuration and Persian normalization; first suite: 11 passed.
- Added decoder, adapters/registry, pipeline, exporters, metrics and CLI. Initial full run: 45 passed,
  36 setup errors from sandbox TEMP. After TEMP workaround: 81 passed. Fixed lint/style findings.
- Executed editable install, doctor/models, tone generation, mock CLI exports, known-pair metrics,
  Ruff check/format and pip dependency check successfully.
- Added four regression tests for copied-schema validation, model identity, failed cleanup and global
  concurrency. Final suite: 85 passed, zero failed/skipped. Ruff and pip check passed.
- Generated JSON Schema/environment snapshot and captured observed dependency versions.
- Initialized local Git on main; no commits/remotes. Prepared source ZIP excluding environments,
  caches, Git internals and generated transcripts. No private audio, tokens or model weights exist.

No real ASR accuracy, GPU latency, dataset benchmark, API/frontend, VAD, segmentation, alignment or
diarization was claimed. M2 requires approved model/device/audio selection; see implementation report.

## 2026-10-20 — M2 preparation, checkpoint download deferred

- User requested continuation, then explicitly chose not to download model weights for now.
- Added a pinned, local-only large-v3 adapter, explicit download plan/approval/verification commands,
  CPU audio conversion, actual generation timing and schema 1.1 runtime/settings provenance.
- Added preservation of unaligned text with warnings and automatic omission of unavailable SRT.
- Installed the separate CPU runtime in .venv312; no global package changes, pretrained checkpoint
  downloads, paid services or audio uploads. Torch's library wheel is not a model checkpoint.
- Default suite: 108 passed, 7 deselected. Optional runtime suite: 6 passed, 109 deselected.
  Real-model suite: one skip because no legitimate Persian test recording was supplied.
- Fixed the untrained smoke fixture's missing generation metadata after two observed failures;
  explicit generation configuration made the final runtime suite pass.
- Ruff check/format and pip check passed. Editable version 0.2.0 installed. Captured the complete
  optional dependency lock, updated JSON Schema, environment snapshot and actual mock demo exports.
- M2 acceptance is pending actual pretrained inference on Persian speech. No accuracy, efficiency
  improvement, GPU support, additional model integration or frontend completion is claimed.

## 2026-10-20 — Offline evaluation tooling, version 0.3

- User requested further work without downloading weights. Added standalone saved-text evaluation,
  leaving pretrained inference/API/frontend out of scope.
- Built bounded word traceback; four initial tests passed, including all 225 pairs of short sequences
  checked against existing metric edit counts and deterministic tie policy.
- Added strict reference/prediction schemas, identity/provenance checks, optional local WAV verification,
  raw/normalized scores, corpus/group counts, confusion reports and supplied-unverified timing coverage.
- Added exclusive report directories, UTF-8 JSON/CSV/Markdown outputs and formula-like CSV escaping
  while preserving JSON raw text. Resource budgets bound input size, edit work and error records.
- Corrected a checksum test fixture that inadvertently changed the WAV header instead of only PCM.
  New targeted suite then passed. Final default suite: 147 passed, 7 optional tests deselected.
- Ruff checks passed. No model/network/data download, real inference, paid service or audio upload.
- Updated CLI, example fixtures, generated input schemas, report documentation and source package.
  The synthetic demonstration verifies software arithmetic, not speech recognition or model superiority.

## 2026-10-20 — Local audio tooling, version 0.4

- Continued under the user's no-checkpoint-download instruction. No tools/data/models were installed.
- Confirmed FFmpeg/ffprobe are absent, including the known bundled runtime locations. Read official
  tool documentation before implementing a separate optional adapter; did not claim actual codec tests.
- Implemented channel-preserving signal inspection with hashes, exact silence, RMS/dBFS/DC/endpoint
  statistics. The first nine inspection tests passed.
- Implemented native WAV preparation using already-installed NumPy/SciPy, with explicit mono/rate/
  PCM16 conversion, quantization diagnostics and original/output metadata and hashes.
- Added safe subprocess contracts for optional FFmpeg, bounded output/time, local-only accepted formats,
  fixed first-audio selection, no shell interpolation, no script launchers and no silent truncation/fallback.
- Native inspection/preparation tests first passed 20 cases. After contracts/stability regressions,
  the final default suite passed 190 tests (9 optional tests deselected); Ruff checks passed.
- Two actual codec integration tests were explicitly run and skipped because tools are absent.
  Contract tests use simulated responses and are not evidence of actual media decoding.
- Prepared the 0.4 package, local tone demonstration, schema and user instructions. No API/frontend,
  actual Persian ASR, VAD, diarization or model-accuracy improvement is claimed.

## 2026-10-20 — Local dataset preparation and overlap audit, version 0.5

- Continued without checkpoint downloads or new dependencies. Added portable PCM WAV/reference
  bundles, declaration/provenance descriptors and audits over one or multiple existing manifests.
- Shared strict JSONL reading with offline evaluation; its 35 regression tests initially remained green.
- Implemented actual file hash/duration checks, exact PCM fingerprints including interpretation, ID/file/
  PCM duplication findings and review-only normalized text repetition across declared split labels.
- Added the PCM duplicate guard to evaluator audio verification. No acoustic-near-duplicate detector,
  automatic splitting, speech verification, license certification or training-leakage proof is claimed.
- Dataset/evaluation targeted tests first passed 52 cases. Fixed lint findings and a missing Path import
  in a new integration test. Final default run: 213 passed, 9 optional tests deselected.
- Ruff checks passed. Bundle copy is exclusive and rehashed; source changes or resource problems fail
  without a complete published manifest. Structural audit errors emit reviewable reports with exit 3.
- Prepared the synthetic-tone build/audit/evaluate demonstration, input schemas, user guide and source
  package. This is software validation; real Persian inference and two-model benchmarking remain pending.

## 2026-10-21 — user-authorized model download

The user explicitly reversed the earlier download deferral. Prepared the pinned Whisper large-v3
bundle locally: model.safetensors is 3,087,130,976 bytes and matches the publisher SHA-256
`a8e94b85976e5864ba3e9525c7e6c83b2a1eca42d4b797a0c7c24d778e40fd95`.
Recovered a range-download connection failure at about 81% using saved parts. Final standard CLI
preparation and explicit verification passed; registry reports installed=true, loaded=false.
Safetensors header inspection found 1,259 tensor entries. No inference or benchmark was performed.
See MODEL_DOWNLOAD_STATUS.md for evidence and the local execution command. No application source
changed and the prior test counts are historical, not a new test run.

## 2026-10-21 — first real public Persian speech inference

At the user's request, downloaded one attributed CC BY-SA 4.0 Wikimedia sample by Alborzagros.
A direct download timed out; a Range request succeeded (165,510 bytes). Used SoundFile 0.13.1,
cffi 1.17.1 and pycparser 2.23 from a separate task work/media-helper directory to decode MP3;
no application dependency or FFmpeg branch changed. Native preparation produced a 10.3445 s WAV.
Pinned pretrained Whisper large-v3 ran offline on CPU float32 with 4 intra-op/1 inter-op threads:
load including checksum 28.2943 s, generation 17.6672 s, preloaded pipeline 18.9284 s.
Produced real Persian text, two valid timestamp segments and TXT/JSON/SRT artifacts. Validated the
saved result schema, export roundtrips, audio duration and source/output checksums. No source code
changed; default tests were not rerun and historical test counts are not new validation evidence.
No independent reference was supplied by the source; WER/CER were not computed. One public clip
is not a representative benchmark. See REAL_INFERENCE_SMOKE.md and the preserved run.json.

## 2026-10-21 — first scored real Persian pilot

Pinned google/fleurs fa_ir/test revision 70bb2e84b976b7e960aa89f1c648e09c59f894dd (CC BY 4.0).
Viewer rows API failed upstream scan-size limits; acquired a bounded first 16 MiB archive range and
published TSV instead. Retained originals, references, licensing, transformations and hashes.
Selected ten distinct sentence IDs before predictions, 146.16 s total. All upstream test gender
labels are MALE; neither diverse speakers nor training independence is asserted. No reference edits.
The first runner was explicitly aborted before completing a sample to fix report tuple unpacking;
retained as run-01/aborted, then corrected run-02 completed all ten without inference exclusions.
Pretrained Whisper large-v3 CPU float32, beam1, Torch intra-op4/inter-op1, no sampling/warmup.
Primary conservative WER: 59/224 = 26.3393%; CER: 81/1132 = 7.1555%.
Predeclared secondary orthography-tolerant WER: 40/235 = 17.0213%; CER: 66/1114 = 5.9246%.
Generation total 161.9623 s, RTF1.1081; preloaded pipeline 164.1134 s, RTF1.1228.
Nine samples exported SRT; one returned incomplete/invalid model alignment and retained TXT/JSON
with its warning. No invented timestamps, model substitution, tuning or accuracy generalization.
Verification passed: 10 result schemas, 29 export roundtrips, frozen/hash consistency and independent
two-row Levenshtein total distances/denominators. Core source unchanged; no new default-suite claim.
See FIRST_SCORED_PILOT.md and outputs/fleurs-fa-pilot-20261021/run-02/ for preserved evidence.

## 2026-10-21 — 0.5.1: pilot review and real timestamp precision fix

One real-model diagnostic exactly reproduced the baseline warning/text and captured the full offset:
[0.0,14.040000000000001] for a 14.04 s source. The 1.776e-15 s difference was float noise, not missing
model alignment. Normalize only within four ULPs of the same Whisper 20 ms timestamp token grid;
keep arbitrary off-grid times, real overshoot/overlap and schema checks strict. No audio-end clamping.
A second actual pretrained replay preserved raw text, returned end14.04 and exported matching SRT
without warning. Original pilot and predictions remain unchanged. Added seven regression cases;
220 default tests passed, 9 optional deselected, Ruff check and formatting passed.
Eight post-hoc diagnostic scoring policies isolate punctuation/ZWNJ/digit effects: ZWNJ-to-space alone
WER20%; punctuation-only23.6607%; digit-script conversion no effect. These are scoring diagnostics,
not improved model accuracy. Generated a local ten-audio listening worksheet with pending statuses,
separate notes export and preserved references. HTML audio references and JS syntax verified; no
browser visual check or manual listening claimed. A broader dataset is still pending the hearing audit.
See PILOT_ERROR_REVIEW.md and outputs/fleurs-fa-review-20261021/.

## 2026-10-21 — controlled beam/gain diagnostic, no application change

Three previously inspected pilot samples (1766,1966,1943), 36.00 s total, fixed before new predictions.
Executed nine actual local large-v3 CPU float32 jobs with rotated arm order: A beam1/original,
B beam5/original, C beam1/+20dB on the two quiet PCM16 inputs and unchanged loud control.
No clipping, frame/rate/duration changes, model substitutions, new dependencies or default changes.
All three A outputs exactly reproduced prior pilot text. B fixed no selected spelling errors;
its extra primary error came solely from dropping a final full stop. C changed one erroneous word
to another with no rate gain. All arms have secondary WER14/58=24.1379%. Primary A/C19/55=34.5455%,
B20/55=36.3636%. These hand-selected subset scores do not replace the ten-sample WER26.3393%.
Generation totals A58.1044 s, B150.4598 s, C61.2753 s; B/A2.5895 in this single trial.
All nine jobs exported SRT after the 0.5.1 precision fix, without alignment warnings; spoken boundary
accuracy remains unaudited. Verification passed: nine schemas, 27 exact export roundtrips,
independent edit distances/denominators, gain identity, frozen input/script hashes and originals.
No source code changed and the default test suite was not rerun. See DECODING_DIAGNOSTIC.md.

## 2026-10-21 — 0.6: explicit bounded long-audio mode

Added --long-audio with configurable <=30 s fixed frame chunks, preflight max_chunks budget,
sequential decoded-PCM pipeline reuse, exact source-frame coverage, rational time mapping, preserved
raw chunk outputs and validated long-audio-1.0 sidecar. No overlap, VAD, diarization, word alignment,
deduplication, streaming or resume is claimed. Missing local alignment withholds whole merged SRT;
failed chunks produce indexed failures without merged success exports. Existing short mode unchanged.
Added 21 meaningful long-mode cases: all PCM widths/mono/stereo reconstruction, fractional source
frames, repetition, partial alignment, middle failure, call budget, silence, unsupported features,
CLI output behavior and sidecar invariants. Full default suite241 passed/9 optional deselected;
Ruff check/format passed (45 files), pip check passed. No new dependencies or checkpoint downloads.
Actual offline CLI smoke on a 36 s artificial concatenation of three attributed FLEURS recordings
completed using pinned large-v3 CPU float32, beam1, threads4/inter-op1. Frame ranges [0,320000),
[320000,576000) at16kHz; reconstructed PCM exactly, source/chunk hashes and JSON/TXT/SRT roundtrips
verified. Global segments [0,10],[10,20],[20,36]; recognized-text coverage complete, spoken boundary
accuracy not manually checked. Generation sum43.232 s; pipeline including model load57.680 s.
This single composite is not natural continuous speech or an hour-long accuracy/performance test.
Sources, attribution, CLI settings and verification retained in outputs/long-audio-smoke-v06/.
See LONG_AUDIO.md and configs/whisper-long-cpu.json. Installed local package0.6.0.

## 2026-10-21 — 0.7: first local Persian Studio

Implemented loopback-only standard-library HTTP Studio and packaged RTL HTML/JS interface.
Raw bounded WAV uploads, installed model selection, explicit short/long mode, one active job,
real completed-chunk progress, retained job input/status/initial exports, original text view,
client-side edited TXT/JSON, initial SRT and long chunk-sidecar downloads. No dependencies,
checkpoint downloads, remote audio processing, silent fallback or automatic correction added.
Mock and edited mock TXT retain simulation labels. Edited whole text does not rewrite SRT.
Added Host/Origin/session-token controls, fixed export routes, upload contracts and a 20-job
session cap. Browser drafts do not persist automatically; jobs/files survive on disk but old
jobs are not reloaded into session history after restart. No cancellation/resume/delete UI.
25 actual HTTP contract tests passed after granting localhost socket permission (initial run
hit WinError10013). Preflight tests were adjusted to avoid Windows TCP reset on unread body
bytes; all expected HTTP errors then verified. Full suite266 passed/9 optional deselected;
Ruff/format47 files passed, JS syntax passed. No browser interaction success is claimed.
Real pretrained CPU Whisper HTTP smoke accepted the public36s composite, completed2 chunks,
and downloaded TXT/JSON/SRT/chunk JSON with verified render/schema roundtrips. Inference58.002s,
pipeline76.898s, with some tests overlapping; these are not controlled benchmark times.
Retained outputs/studio-http-smoke-v07/verification.json and job/download evidence.
A persistent tool listener was not reachable across execution contexts/in-app browser (timeout).
File preview was then rejected by browser URL security policy; no policy workaround attempted.
Local HTTP integration was validated in one permitted process context. Visual browser/file-chooser,
editing/download click verification remains explicitly pending. Added start-studio.cmd and STUDIO.md.
Installed0.7.0 and built a wheel to verify packaged studio.html.

Packaging note: pip wheel stalled after announcing build, so it was explicitly stopped. Calling the
same configured setuptools build backend directly completed successfully; the resulting wheel was
inspected and contains persianasr/studio.py and studio.html. Local editable0.7.0 and pip check had
already passed. This packaging fallback did not change application source or dependencies.

## 2026-10-21 — 0.8 microphone and workspace redesign

User requested a more developed UI and recording directly inside Studio. Replaced the form layout
with a responsive Persian workspace, recording/upload tabs, separate result editor, session sidebar,
empty/progress/error states, word count and keyboard focus/tab controls. Added local recorder/worklet
assets to the exact HTTP allowlist and package data. Worklet captures native-rate mono PCM16 with
bounded duration/byte frames and final-buffer handshake. Added explicit permission errors, cleanup,
track removal handling, timer, RMS meter, playback, WAV download and optional auto-submit after stop.
No dependency, model asset or speech-engine/default change. Text appears after processing, not live.
Added polling epochs to ignore responses for previously selected jobs.

Validation: 268 Python tests passed (9 optional deselected), Ruff check/format passed (47 files),
12 Node checks passed using fake devices/minimal DOM (DSP, WAV, cleanup, permission races,
auto/manual submit and returned text). Initial HTTP tests hit WinError10013; loopback network
permission was granted and they then passed. Browser/microphone/visual acceptance remains pending
under the earlier browser policy restriction; no bypass or alternate browser was attempted.

## 2026-10-22 — v0.8.1 Foundation Stabilization

Verified F01/F07/F08/F10/F11 against the actual clean baseline and supplied audit. Unified
Safetensors at 0.7.0, packaged independent official pinned-repository digests, required them before
Whisper loading, rejected unverified extra loader inputs and separated integrity/provenance/trust
from publisher signatures. Retained Transformers 4.57.6 with explicit advisory/reachability and
residual-risk documentation; no claim of a patched dependency. Corrected optional real-test
alignment assumptions and added nine default regression cases. Replaced README's mixed milestone
history, preserved it in HISTORY.md, and added minimal non-model CI and wheel asset checks.

New isolated Python 3.12.14 environment: all 36 CPU lock pins/imports matched; editable installation,
pip check and wheel build/inspection passed. The official Torch library transfer stalled; checked
range download matched the CPU index SHA256, then installation completed. No model weights fetched.
Final lightweight 277 passed (9 deselected), runtime 6 passed, actual pretrained real-speech smoke
1 passed; Node 12 passed; Ruff check/format passed for 49 files. FFmpeg tests skipped (2), hosted CI,
patched-major validation and real browser QA not executed. See FOUNDATION_STABILIZATION.md for
exact commands and evidence boundaries. No commit/tag/push or deferred milestone implementation.

## 2026-10-22 — v0.8.2 Reproducible Benchmark Engine

Added validated experiment contracts, dataset preflight using existing audit helpers, sequential
registry/pipeline inference, preserved raw/display/evaluation predictions, durable failure journals,
existing-scorer integration, coverage, separate measured timing scopes, portable identities and
read-only report/compatible compare CLI. Added explicit mock/Whisper presets, tone metadata,
schemas and 31 targeted synthetic cases. No new dependency, download or unrelated Studio feature.

Verified 308 default / 6 runtime / 1 existing real-model regression and 12 Node tests; lint, format,
pip check, editable installation and 0.8.2 wheel build/asset checks passed. Two actual media-tool
tests skipped because FFmpeg/ffprobe are absent. Real new-engine run: 10 FLEURS samples, 146.16 s,
100% coverage, WER 59/224 and normalized CER 81/1132. Independently rescored counts and historical
raw strings match exactly. Measured generation RTF 1.52198; preloaded pipeline RTF 1.52961; neither
implies speed superiority or broad accuracy. See BENCHMARK_ENGINE_REPORT.md for full A–I evidence,
limitations and release details. v0.8.1 dirty changes preserved; no commit, tag or push.


## 2026-10-23 — silent microphone capture follow-up

Investigated the user's flat meter and silent recordings: five recent WAVs contained entirely zero
PCM samples despite positive duration. Added exact input-device selection/active label, a meter
based on saved PCM, zero-signal/missing-frame diagnostics, and preservation without submission of
all-zero recordings. Quiet nonzero data remains usable; no speech detection or hardware recovery
is claimed. Added six Node regression cases (18 total passed). Physical microphone retest is
pending; existing released ZIPs and benchmark evidence were preserved.


## 2026-10-23 — v0.8.3 Studio reliability preview

Implemented persistent validated history, legacy recovery/interrupted status, root ownership,
bounded storage and explicit confirmed deletion; separate version-checked server drafts with
browser rescue; safe-boundary cancellation, explicit retry/quarantine cleanup and reconnectable
progress. Added draft controller asset, schemas, storage-limit config/CLI flag and targeted failure,
concurrency and HTTP/DOM tests. Raw model results/exports remain separate from editor drafts.

Final automated verification: 330 Python tests passed (9 optional deselected), including 49 Studio
HTTP cases; 32 Node recorder/draft/page checks passed; lint/format and both environments' pip check
passed. Editable 0.8.3 and wheel packaging verified offline. No new ASR benchmark/model download,
commit/tag/push or runtime security upgrade. Physical microphone, visual browser and cross-platform
acceptance remain pending; source release is a preview. See STUDIO_RELIABILITY.md for commands,
architecture, bounded retention, cancellation/draft limits and verification details.


## 2026-10-25 — v0.9.0 optional GPU/live preview

Completed the repository audit before implementation, preserving the dirty v0.8.5
baseline. Added pinned local faster-whisper/CT2 with visible CPU fallback, model
resource-group ownership, secure bounded streaming, stateful capture resampling,
Silero ONNX endpointing, stable word-prefix text and adaptive inference scheduling.
Existing recording/upload/history/draft APIs remain. Actual browser upload/edit/save
was verified in an isolated output root; raw result was preserved.

Checks: 381 Python and 67 JavaScript passes; native Silero silence passed separately.
Strict CUDA acceptance was attempted and failed because no CUDA device is accessible;
CUDA/cuBLAS dependencies are incomplete. No system driver/CUDA installation was made.
Matched 10-recording baselines: large-v3 CPU WER 26.34%, CER 8.04%, RTF 1.504;
small int8 CPU WER 58.04%, CER 21.55%, RTF .170. Adaptive real short live replay
processed all 11.22s, RTF .803, first partial 4.157s, finalization 2.062s, no rejected
frames. These are socket receive timings; physical microphone/render latency,
30-minute wall-clock stability and GPU VRAM/OOM acceptance remain unverified.

See V0.9.0_ENGINEERING_REPORT.md, V0.9.0_BENCHMARK.md and GPU_SETUP.md for exact
scope, phase file lists, commands, evidence and risks. Existing defaults stay CPU
large-v3; live remains opt-in given the measured small-model quality regression.
