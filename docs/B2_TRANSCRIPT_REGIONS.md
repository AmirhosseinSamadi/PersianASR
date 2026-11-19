# B2 — robust transcript regions and partial alignment

Client session date: 2026-11-07. B2 implemented and verified; stop here. No B3 work started.

## Corrected causes and scope

Inspection found three lossy alignment boundaries: the reference Whisper parser
returned zero segments after any invalid timestamp or incomplete text coverage;
the accelerated adapter clipped/filtered rows and then cleared all segments if text
coverage differed; the long merger cleared all mapped segments if any chunk lacked
alignment. The workspace only rendered the legacy segment list, so untimed text was
only accessible through the whole-text editor.

New Studio file jobs now opt into a separate region transcript. The adapters capture
model row text/timing candidates before the legacy projection discards them. Independent
region validation preserves safe neighbors. The long pipeline merges those regions
with existing exact source-frame offsets. Its existing legacy result, chunk planning,
model selection, progress, cancellation and failure boundaries remain operational.
A failed inference chunk still fails the complete job; B2 handles recognized text with
bad alignment, not missing inference results or resumable processing.

The strict legacy `TranscriptionResult` / stored-job / long-result schemas are unchanged.
Partial canonical timing is never projected as complete timing to legacy readers.
New Studio jobs with partial alignment retain the legacy conservative empty-segment
projection plus warning; the sidecar preserves the valid timed regions. Low-level
pipeline callers can opt in using `transcript_sink`; existing CLI consumers continue
using their legacy contracts unless they explicitly collect this representation.

## Complete B2 file list

Relative to the already modified pre-B2 working tree:

| File | Change |
|---|---|
| `README.md` | Link B2 workflow/compatibility report |
| `docs/B2_TRANSCRIPT_REGIONS.md` | This report |
| `docs/transcript-regions.schema.json` (new) | Canonical transcript reader schema |
| `docs/studio-region-draft.schema.json` (new) | Separate saved region draft schema |
| `src/persianasr/transcript.py` (new) | Versioned region contract, mapping, validation, global merge |
| `src/persianasr/studio_transcript.py` (new) | Bounded readers, versioned drafts, complete-subtitle gate |
| `src/persianasr/backends/__init__.py` | Optional internal alignment candidates |
| `src/persianasr/backends/whisper.py` | Capture malformed/missing timestamp rows without losing neighboring candidates |
| `src/persianasr/backends/accelerated.py` | Capture original rows before legacy clipping/filtering; retain raw text on invalid timing |
| `src/persianasr/pipeline/__init__.py` | Optional transcript sink and conservative legacy projection |
| `src/persianasr/pipeline/long_audio.py` | Collect/merge canonical chunk transcripts; exact frame planner unchanged |
| `src/persianasr/studio.py` | Publish sidecar only with successful jobs; versioned API and history metadata |
| `src/persianasr/workspace.js` | Timed and untimed rows, stable IDs, editing/search/playback gates |
| `src/persianasr/studio.js` | Canonical workspace, structured JSON downloads and safe region subtitle route |
| `src/persianasr/drafts.js` | Separate endpoint/payload/cache namespace for region drafts |
| `tests/unit/test_transcript_regions.py` (new) | Region, adapter, invariant, Unicode, persistence and export tests |
| `tests/integration/test_studio.py` | Versioned HTTP contracts/security and legacy title compatibility |
| `tests/studio_workspace.test.cjs` | Partial rows, search, safe seeking, editing and identity/reload tests |
| `tests/studio_drafts.test.cjs` | Separate region transport, stable IDs and rescue namespace tests |

Earlier uncommitted A1/A2/B1 work was preserved. No dependencies or weights changed.

## Contract and invariants

Canonical schema: `persianasr-transcript-1.0`, persisted as `transcript.v1.json`.

- `raw_text` is the full, exact original recognition string; legacy display text remains
  separately preserved in the original result.
- Ordered regions partition every original code point exactly once, with no gaps,
  duplicate text, fuzzy substitution or normalization of the stored raw string.
- Each region stores stable UUID-derived identity, exact raw slice, original code-point
  offsets, separately checked UTF-16 offsets, alignment status, issue codes, nullable
  times, source chunk index, and `speaker_id: null`.
- IDs derive from the immutable recognition result UUID and original raw offsets.
  User edits are overlays keyed by these IDs; they do not regenerate IDs or rewrite
  recognition offsets/timestamps.
- Top-level result/model/processing identity and per-source result/model/processing
  references preserve provenance. Source chunks cover the complete source frame range
  once, in order. Region references and timed intervals must stay within their chunk.
- Aligned regions require finite positive-duration intervals, global order and no
  overlap. Untimed regions require **both times null** and structured issue codes.
- Read validation checks raw coverage, IDs, both offset units, source coverage,
  model identity, timing and completeness. Studio also binds the sidecar to the stored
  result UUID, raw text, frame count, sample rate and model identity.

Issue codes include missing/nonfinite timestamps, invalid intervals, out-of-range
intervals, overlap, temporal order, ambiguous text correspondence and unmapped text.
Both participants of an overlapping or reversed-time conflict lose timing; unrelated
valid regions remain. No boundary clipping, interpolation, proportional allocation,
forced alignment or guessed time is applied to canonical regions. The reference
adapter retains its existing narrowly tested floating-point token-grid canonicalization.

Text correspondence uses NFC combining clusters, Arabic/Persian yeh/kaf equivalents
and whitespace folding **only for matching**. It keeps punctuation and ZWNJ significant.
Exact full candidate sequences map repeated phrases in output order; otherwise only
unique exact normalized anchors are trusted. Ambiguous repetition and unmatched gaps
remain original untimed text. No nearest-match or acoustic-time assumption is made.
UTF-16 coordinates always refer to the original raw string, including emoji and
combining marks; edited text remains separate. Newline separators inserted by the
existing long merger are retained with the preceding raw region, without changing timing.

## Versioned persistence, API and rollback

Historical job files and draft revisions are never migrated or rewritten on read.
The legacy `status.json`, original exports, `draft.json` and `/draft` endpoint keep their
existing schemas. Canonical region drafts use `region-draft.v1.json` with
`persianasr-region-draft-1.0`, transcript identity and optimistic revision checks.
Their browser rescue cache uses `persianasr:region-draft:v1:<job>` instead of the legacy key.

| Endpoint under `/api/jobs/<id>` | Behavior |
|---|---|
| GET job | Existing fields plus `transcript` for successful new jobs |
| GET `/transcript` | Original canonical structured JSON; 404 for jobs without a sidecar |
| GET/PUT `/region-draft` | Separate versioned region overlay, title and revision |
| GET `/region-subtitles/srt` or `/vtt` | Complete original/region-edited subtitles only |
| Existing `/draft`, `/files/*`, `/subtitles/*` | Legacy semantics and schemas retained |

A region write body contains `text`, `revision`, optional `title`, optional
`region_texts: {<stable-region-id>: <edited-text>}`. Region overlays require exactly
all original IDs and their concatenation must equal the submitted complete text.
Whole-text drafts remain allowed, but cannot manufacture region/subtitle alignment.
All new routes retain session-token/same-origin checks, bounded bodies, strict JSON,
unknown-field rejection, path guards and storage quotas.

An older reader ignores new sidecars and region drafts, so it cannot corrupt their
schemas. If an older app writes `draft.json` for a new canonical job during rollback,
B2 returns an explicit 409 before region draft reads/writes. Both independent files
remain intact for review. It does not silently pick a winner or automatically merge
incompatible edits. Legacy draft reads/writes remain available through their original API.
Unreadable sidecars are preserved and exposed as warnings; the original legacy result
and full text remain available. Sidecars are bounded success metadata, not B3 checkpoints.

## Workspace and export behavior

New canonical jobs display every timed and untimed region in transcript order, using
exact raw slices. Valid time buttons seek/highlight; untimed rows remain editable and
searchable with a visible timing-unavailable note and a disabled time button. The
interface explains why complete subtitles are unavailable while valid regions remain.
Existing IME protection, search, native editing, playback controls and autosave remain.
Historical jobs use the unchanged legacy workspace path.

TXT contains all currently selected text. Original canonical JSON is an explicit
structured download. Edited JSON uses `persianasr-transcript-export-1.0` with immutable
`original` canonical data plus a separate `draft` (`text`, region overlays, revision).
Legacy original JSON exports retain their old schema and remain available.

SRT/VTT require complete validated alignment plus the existing backend capability,
interval ordering, bounds, positive millisecond duration and export-size checks.
The new path uses a temporary canonical projection through the existing renderer;
it never rewrites the saved recognition result. Untimed recognized text blocks
complete subtitle export even if other regions are timed. Whole-text edits without
region association also block edited subtitles. No partial subtitle export was added.

## Baseline and regression results

- Pre-change baseline: **480 Python passed, 11 deselected**; **110 JavaScript passed**.
- Final full accelerated-environment run: **521 Python passed, 11 deselected**, 32.16s.
- All five JavaScript suites: **114 passed**, zero failures.
- Reference CPU environment: **77 passed**, 3.73s (B2 regions plus A1/B1 routing/profiles/launcher).
- Repository Ruff lint passed; format check: **86 files already formatted**.
- Scoped and repository whitespace/diff checks passed.

Commands use fresh isolated basetemps, `-p no:cacheprovider` and the selected environment:

```
.venv312/Scripts/python.exe -m pytest -q -p no:cacheprovider --tb=short
node --test tests/studio_drafts.test.cjs tests/studio_workspace.test.cjs tests/studio_recorder.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs
.venv-verify/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/unit/test_transcript_regions.py tests/unit/test_auto_routing.py tests/unit/test_file_profiles.py tests/unit/test_studio_launcher.py
.venv312/Scripts/python.exe -m ruff check --no-cache src tests scripts
.venv312/Scripts/python.exe -m ruff format --check --no-cache src tests scripts
```

Default optional runtime/real-model/media-tools/GPU marker exclusions account for the
11 deselections; real GPU acceptance below was run separately. Focused tests cover
all requested alignment, coverage, repeated Persian text, Unicode, middle-chunk,
offset, persistence, editing, search, TXT/JSON, subtitle, history and A1/B1 cases.
Invariant loops exercise combinations of Unicode content and absent timings; corruption
cases reject bad IDs, code-point/UTF-16 offsets, source references, times and speaker IDs.
The first full implementation run found a legacy title regression; history now prefers
an existing legacy draft title and the unchanged legacy integration test passes.

## Native GPU acceptance — actual model output

Supported launcher, isolated `b2-acceptance` output, port 19770, `--profile turbo-gpu-strict`,
without `--live`. Actual `faster-whisper/large-v3-turbo`, CUDA, `int8_float16`, fallback false.
No weights were downloaded. These are actual model-produced results, without injected faults.

| Source | Duration | Route / chunks | Timed / untimed regions | Subtitles |
|---|---:|---|---|---|
| Existing Persian FLEURS WAV | 11.22s | short / 1 | 1 / 0 | SRT and VTT HTTP 200 |
| Existing historical recording (read only) | 122.0213s | long / 7 | 24 / 0 | SRT and VTT HTTP 200 |

Both preserved the complete recognized raw text exactly. The long result matched the
B1 acceptance raw text **and all 24 legacy segments exactly**. Its 5,857,024 source
frames were covered once; source and every chunk PCM fingerprint matched; all canonical
source identities/frame bounds and global timestamp offsets matched the chunk results.
Every chunk reported CUDA `int8_float16`. The short cold acceptance took 12.609s and
the long cold acceptance 18.078s, including load/poll/export verification; these are
local acceptance timings, not comparative benchmarks or accuracy scores.

## Controlled fault injection and browser acceptance

Separate simulated backend, `b2-fault-acceptance` store, port 19772. The interface and
exports identify simulation. These faults are **not actual model-produced failures**.

| Case | Regions preserved | Alignment | Complete subtitles |
|---|---|---|---|
| Six-second short output | timed first + untimed middle + timed last | partial | SRT/VTT HTTP 409 |
| 45-second long output, three chunks | first 0–20s + untimed middle + last 40–45s | partial | SRT/VTT HTTP 409 |

All original recognized text survived, including the invalid middle chunk. Legacy
segments remained empty with safe text/JSON output; valid regions survived in the
canonical sidecar. Browser QA edited both a timed and untimed region, saved, reloaded,
and verified identical IDs and edited values. Search found the untimed middle text.
The last valid time button sought to 40 seconds; the middle time control was disabled.
Downloaded edited TXT and JSON were read back and verified to contain all selected
text, exact stable-ID overlays and original null timing. Complete subtitle buttons
were disabled with an explicit explanation. No microphone or Live capture was started.

## Historical data and CPU rollback acceptance

After stopping the fault server, a separate copy contained its two new jobs plus a
copied real historical job. The **exact pre-B2 Studio reader** opened all three using
the unchanged legacy storage schema, ignored region files and preserved original exports.
A deliberate old-style draft write affected only a new job in this isolated copy.

The normal no-profile launcher then opened that copy on port 19771 using `.venv-verify`,
`configs/whisper-long-cpu.json`, default `openai/whisper-large-v3` / `legacy-large-cpu`,
and Live disabled. New region IDs and the browser-edited draft survived; original export
hashes were identical. The deliberate older draft write produced the expected 409 on
the new region endpoint while both files remained present. The historical source job
and its copied job remained byte-identical; no canonical migration occurred. Models
remained lazily unloaded. Fresh large-v3 CPU inference was not repeated; launcher/read
compatibility and the 77 reference tests were verified.

All owned acceptance servers were stopped and GPU memory returned to zero. Hash checks
confirm unchanged Live implementation/worklets/streaming services, B1 routing/recorder,
A1 profiles, shared legacy schemas, storage implementation and dependency locks.

## Evidence

Directory: `C:/Users/p Lenovo/.codex/visualizations/2026/11/06/01a1af83-858d-77b1-9d22-fcfb8c7321c8/`

- `b2-native-acceptance.json`, `b2-native-long-acceptance.json`: actual CUDA results.
- `b2-fault-acceptance.json`: explicit controlled simulated failures.
- `b2-browser-acceptance.json`, `b2-browser-proof.png`, `b2-browser-edited.txt/json`: UI/save/export evidence.
- `b2-b1-reader-acceptance.json`, `b2-rollback-acceptance.json`, `b2-history-before.json`: compatibility/hashes.
- `b2-baseline.log`, `b2-final-python.log`, `b2-final-js.log`, `b2-cpu-regression.log`: test results.
- `b2-before/`, `b2-scoped.diff`, `b2-changed-files.json`, `b2-frozen-audit.json`: scope snapshots.

## Known limits and recommended B3 boundary

Actual native assets were fully aligned; real model-produced invalid alignment was not
observed in this acceptance run. Invalid/ambiguous timing is established by controlled
fault injection and adapter fixtures, not by claiming an observed GPU alignment failure.
There is no WER/CER quality benchmark, word-level guarantee, new acoustic alignment,
overlap reconciliation, diarization, summarization or new microphone/very-long stress test.

Conservative unique-anchor matching can leave repeated text untimed even where a future
more sophisticated exact disambiguator could prove correspondence. No fuzzy repair is
attempted. Punctuation/ZWNJ differences stay unaligned. Canonical out-of-range timestamps
are rejected rather than clipped. Legacy results keep their safe compatibility projection;
consumers must use the explicit canonical sidecar/API to access partial timing. Existing
historical jobs are not retroactively reprocessed, and conflicting old/new drafts require
review rather than automatic merging.

Recommended B3: design a separate versioned per-chunk durable journal, bound to exact
source PCM/frame plan, model bundle/profile/config fingerprint and canonical contract
version. Define atomic chunk commit, cancellation/crash recovery, idempotent resume,
quota/error handling and immutable final promotion before implementation. Do not infer
completion from partial files or resume across changed identity/configuration. B2 adds
none of these checkpoints or resume behavior.
