# B3 — durable long-file processing and recovery

Client session date: 2026-11-07. B3 implemented and verified. C1 is not started.

## 1. Failure boundaries addressed

Before B3, the sequential orchestrator kept completed chunks and B2 regions in memory.
A middle inference error, cancellation or process termination could leave the original
WAV and progress status, but no reusable recognition chunks. Retry always transcribed
the WAV again. Final result/export promotion was already conservative and remains so.

New Studio long-file jobs now persist an immutable validated checkpoint after every
successful chunk. Durable progress advances only after persistence. An explicit retry
creates a separate job and copies only fully compatible committed records before
scheduling missing chunks. The original job, checkpoints and any manual files remain.
Core/CLI callers without the explicit `journal` argument retain their existing behavior;
B3 defaults apply to Studio long-file jobs. No database or in-place resume was added.

## 2. Complete B3 file list

This list is relative to the pre-B3 working tree; earlier A1/A2/B1/B2 changes were kept.

| File | Change |
|---|---|
| `README.md` | B3 workflow/report link |
| `docs/B3_DURABLE_AUDIO.md` (new) | This report |
| `docs/studio-checkpoint-manifest.schema.json` (new) | Versioned manifest/identity reader |
| `docs/studio-chunk-checkpoint.schema.json` (new) | Committed chunk envelope |
| `docs/studio-partial-result.schema.json` (new) | Explicitly incomplete partial result |
| `src/persianasr/checkpoints.py` (new) | Immutable journal, integrity, identity, chunk/partial contracts |
| `src/persianasr/studio_checkpoints.py` (new) | Retry validation, lazy discovery, partial/recovery views |
| `src/persianasr/registry/__init__.py` | Declared model identity lookup without native loading |
| `src/persianasr/pipeline/long_audio.py` | Checkpoint commit/reuse hooks; current-attempt timing |
| `src/persianasr/studio.py` | Durable job integration, retry source, partial endpoint, error context |
| `src/persianasr/studio.html` | Minimal read-only partial/recovery panel |
| `src/persianasr/studio.js` | Durable count, current phase, blockers, partial JSON and safe retry |
| `tests/unit/test_checkpoints.py` (new) | Commit, identity, retry, cancellation, IO/quota and provenance faults |
| `tests/integration/test_studio.py` | Partial/retry/security and exact export-byte quota checks |
| `tests/studio_recorder.test.cjs` | Recovery panel, blockers, partial display and commit-phase checks |

No Live files, B1 routing/recorder, B2 contracts/editor, model defaults, dependency
locks or backend inference implementations changed. The exact frame planner, slicing
and global-time functions remain unchanged. No overlap, deduplication, diarization,
summarization or speculative quality changes were introduced.

## 3. Schema and strict identity rules

Each new long job owns `checkpoints.v1/manifest.json` and zero or more
`chunk-00000.json`, `chunk-00001.json`, etc. Filenames locate candidates; validity
comes from their complete typed contents and checksums.

| Contract | Version |
|---|---|
| Identity | `studio-checkpoint-identity-1.0` |
| Manifest | `studio-checkpoint-manifest-1.0` |
| Chunk envelope | `studio-chunk-checkpoint-1.0` |
| Retry source pointer | `studio-checkpoint-source-1.0` |
| Public summary | `studio-checkpoint-view-1.0` |
| Partial result | `studio-partial-result-1.0` |

Reusable identity includes exact source PCM SHA-256 with PCM interpretation, complete
source AudioInfo, exact integer-frame plan, canonical ModelInfo/revision, native bundle
manifest fingerprint where applicable, full resolved file configuration (including
decoding, beam, language, timestamps, device, precision, threads and chunk settings),
selected execution profile, relevant runtime/package versions, Python/platform identity,
and SHA-256 fingerprints of relevant decoding/backend/pipeline/normalization/B2/checkpoint
modules and trust anchors. Quota changes are outside inference identity, so freeing or
increasing storage does not invalidate otherwise compatible recognition.

Identity equality is strict and deliberately conservative. Changed source, model,
configuration, runtime or processing implementation refuses reuse with changed identity
field names. Full source PCM and each reused chunk PCM are revalidated. Model assets
retain existing integrity verification; declared model identity is read without loading
a native model. Strict profiles also enforce actual device and compute type at commit.
Automatic/fallback execution can finish and retain checkpoints, but is not eligible
for reuse when a fixed execution device cannot be established. It never silently
substitutes an explicit profile or CPU during recovery.

A chunk envelope includes the identity digest, original producer job UUID, exact
ChunkRecord, full local recognition result, unchanged B2 Transcript and payload SHA-256.
Validation binds transcript/result IDs, text, model, format, frame count, processing
metadata and source interval. B2 finite-time, null-untimed, coverage and region invariants
are enforced unchanged. Digests detect corruption; they are not signatures defending
against a malicious process able to rewrite all local files and checksums.

## 4. Atomic persistence and completion guarantees

Commit order:

1. Finish the active backend operation and validate its result and B2 regions.
2. Validate model identity, source interval/format and execution requirements.
3. Serialize a bounded strict envelope with a deterministic payload checksum.
4. Check storage capacity for the full temporary payload.
5. Use the existing atomic writer: write temporary bytes, flush, fsync, close, rename.
   On POSIX the containing directory is also fsynced. Existing bounded Windows
   sharing/access retries and path/symlink guards remain in force.
6. Only then acknowledge the checkpoint and update durable job progress.

Committed records are immutable. Existing final or temporary destinations are not
overwritten as a recovery shortcut. An incomplete `.tmp` is never a valid checkpoint.
There is no mutable committed-index file that could get ahead of the chunk data.
A crash between rename and progress update is recovered by validating the committed
records; legacy progress is not the authority for checkpoint availability.

Final success still requires all source chunks exactly once, valid complete assembly,
B2 validation, export checks, and final successful status promotion. Incomplete jobs
have no standard success result or complete-export files. A failure during final
promotion can leave all recognition checkpoints without marking the job successful;
retry can assemble them without new inference.

Guarantees verified here concern application process interruption on Windows and
injected write/rename failures. Windows power-loss durability, drive-controller caches,
filesystem damage and every possible instruction-level crash point were not tested.
No power-loss or arbitrary hardware-crash guarantee is claimed.

## 5. Recovery and retry

Restart uses the existing exclusive process lock and status recovery: unfinished jobs
become interrupted. It does not delete a stale lock file; the OS releases the process
handle/lock. Checkpoints are discovered lazily for the selected job, not eagerly for
every history item at startup.

Explicit retry revalidates source/config/model/runtime/algorithm identity and every
committed record. Corrupt committed files block reuse while valid neighbors remain
readable through partial inspection. Temporary files are ignored and preserved. A
missing checkpoint is work to perform, never an empty text placeholder.

Retry creates a new UUID and keeps `retry_of`. A versioned source pointer binds the
expected identity. The worker rechecks compatibility and copies committed records
atomically into the new job before native inference. Copies retain original producer
UUIDs and original execution metadata, and count against quota. Thus a child owns its
recognition data rather than depending on parent files remaining present forever.
Only missing indices are inferred; chunk order and global offsets remain deterministic.
No original draft/result is overwritten. Old unsuccessful jobs without B3 journals
retain the existing full-reprocessing retry behavior.

Model initialization and GPU failures preserve imported/committed records. Quarantined
model cleanup on retry now runs on the Studio worker, as does existing native teardown.
All-cached retry skips native model loading/inference. Per-chunk execution metadata
always describes the original work; merged processing times describe only the current
attempt and a warning identifies reuse. The public summary explicitly counts reused
chunks so retained CUDA provenance is not mistaken for newly executed GPU work.

When disk space returns after a failed metadata write, explicit checkpoint-backed
retry first persists the repaired status warning before creating the new job. Failure
to do so remains explicit. No automatic retry, deletion or silent fresh processing is used.

## 6. Separate partial-result behavior

GET `/api/jobs/<id>/partial` returns the versioned partial contract for an incomplete
checkpointed job. It contains `complete: false`, status/error, identity digest, original
audio interpretation, source verification, exact completed/missing ranges, invalid
checkpoint details, and committed chunks with local recognition/B2 transcript plus
validated globally offset regions. Offset scope is explicitly the chunk's original raw
text; this is not a fabricated full transcript spanning missing audio.

All recognized text from valid committed chunks survives, with both timed and untimed
regions. Invalid neighboring records do not erase valid records. If the current WAV
has changed or cannot be verified, data retains its original fingerprint/interpretation
and `source_verified` is false; reuse is blocked. Partial UI is read-only, shows coverage
and incomplete status, and downloads explicitly partial JSON. It exposes no normal
complete subtitle export or manual draft replacement.

The standard job result remains null until complete success. Completed jobs use their
normal B2 transcript and reject `/partial`. Existing normal subtitle endpoints continue
to require complete jobs and B2 timing eligibility. All new routes retain token/origin,
strict JSON, bounded read/write, path and quota protections.

## 7. Cooperative cancellation

Cancellation stops scheduling additional chunks. An active native call is allowed to
return at its safe boundary; its valid result is committed before cancellation is
honored. Earlier commits are never discarded. The job becomes cancelled, without a
success result/export, and explicit retry can reuse the committed data. Queued/pre-call
cancellation still prevents inference. No immediate GPU operation cancellation is claimed.
A real native failure or storage failure remains an explicit failure with retained data.

## 8. Storage, temporary files and scanning cost

Existing quotas were not raised: default Studio storage 2 GiB, 100 jobs, 8 MiB per
metadata record/checkpoint, 32 MiB per export/partial response, 25,000 files in usage
accounting, and the existing 5,000-directory bounded history scan. The supported launcher
acceptance retained 100 MiB input, 3,600 seconds, 20-second chunks and 180 chunks.
Plain AppConfig defaults and custom configured limits remain authoritative.

Each checkpoint and retry copy uses the existing capacity check including full
atomic temporary-file overhead. Existing admission still reserves eight metadata
records (64 MiB with defaults); it is not a reservation guaranteeing future output
capacity. Actual write/fsync/rename errors fail explicitly and retain earlier commits.
Partial HTTP serialization uses the exact bounded UTF-8 response representation, tested
at the byte boundary. If aggregate partial JSON exceeds the export cap, the endpoint
returns 413 and individual committed files remain on disk; no data is silently truncated.

Per-job scanning is bounded by the validated plan (up to the existing 10,000 chunk
configuration ceiling), with unexpected/link artifacts rejected. Status polling caches
verified summaries against file names, sizes and modification times. Explicit partial
reads and retry bypass that cache and perform full typed/integrity checks; retry also
checks source slices and current identity. Source/model hashing can add latency to an
explicit recovery check. There is no trust in a cached summary for reuse admission.

Orphan `.tmp` files remain visible in diagnostics, count toward storage/file limits,
and are never used or automatically deleted. Retry uses a fresh job directory. Cleanup
is the existing explicit deletion of a reviewed terminal job (including its artifacts);
B3 introduces no automatic removal of historical, checkpoint or edited data. Physical
full-disk conditions were not induced on the user's drive; deterministic quota and IO
faults verified failure handling. Long-duration/max-quota stress remains unverified.

## 9. Regression results

- Baseline: **521 Python passed, 11 deselected**; **114 JavaScript passed**.
- Final full Python: **543 passed, 11 deselected**, 48.91 seconds.
- All five JavaScript suites: **117 passed**, zero failures.
- Reference CPU focused suite: **95 passed**, 9.37 seconds.
- Ruff lint passed; format check: **89 Python files already formatted**.
- Scoped/repository whitespace and frozen-file checks passed.

Commands use selected `.venv312` / `.venv-verify` interpreters, fresh isolated basetemps
and no pytest cache. Default optional runtime/real-model/media-tools/GPU marker exclusions
account for the 11 deselections; real GPU acceptance was separate.

```
.venv312/Scripts/python.exe -m pytest -q -p no:cacheprovider --tb=short
node --test tests/studio_drafts.test.cjs tests/studio_workspace.test.cjs tests/studio_recorder.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs
.venv-verify/Scripts/python.exe -m pytest -q -p no:cacheprovider tests/unit/test_checkpoints.py tests/unit/test_transcript_regions.py tests/unit/test_auto_routing.py tests/unit/test_file_profiles.py tests/unit/test_studio_launcher.py
.venv312/Scripts/python.exe -m ruff check --no-cache src tests scripts
.venv312/Scripts/python.exe -m ruff format --check --no-cache src tests scripts
```

## 10. Actual GPU acceptance and reference parity

Isolated stores `b3-reference` and `b3-crash`, port 20770, supported launcher/preflight,
existing 122.021333-second recording read only, `turbo-gpu-strict`, no `--live`.
Actual model `faster-whisper/large-v3-turbo`, CUDA, `int8_float16`, fallback false.

| Run | Result |
|---|---|
| Uninterrupted reference | 7 durable chunks, 24 timed regions, complete SRT/VTT |
| Forced-termination parent | 2 committed chunks (0–40s), legacy progress still 1; 5 missing chunks |
| Restart and browser retry | New job reused exactly 2; executed exactly 5 new native calls; 7/7 complete |

Final raw text, all 24 legacy segments and canonical region content/timing/alignment
matched the uninterrupted reference exactly (new final result/region IDs are expected
for a distinct job). TXT and SRT bytes matched the reference. Canonical SRT/VTT were
available. All 5,857,024 source frames were covered once; every chunk's exact PCM slice
hash was checked. Every stored/native chunk reported CUDA `int8_float16`. The two copied
checkpoint files were byte-identical and the original parent files stayed unchanged.
The parent remains interrupted with no normal success result.

The reference upload-to-verified wall time was 20.187s, including cold initialization
and checkpoint/export verification. No speedup benchmark or ASR accuracy score is claimed.
No new weights or dependencies were installed.

## 11. Fault injection, process termination and browser evidence

The actual GPU test used acceptance-only wrappers outside application source: native
calls were logged without changing outputs/settings; execution paused after the second
fsynced atomic commit and before legacy progress update. The exact owned process PID
and command line/output directory were verified, then Windows forcibly terminated it
without graceful shutdown. GPU memory returned to zero. Restart reacquired the existing
lock and discovered both commits, demonstrating the tested process-crash boundary.
No lock/checkpoint deletion was used to make restart succeed.

After restart, the browser showed the parent as interrupted, two durable chunks,
completed/missing ranges and read-only partial text. Its downloaded JSON was incomplete
and contained both committed chunks. Browser Retry created a traceable child. Native
call logs proved only five new calls. Reload retained 7/7 durable chunks, two reused,
24 editable regions, strict GPU provenance and eligible subtitles. Live/microphone
capture remained disabled throughout. Screenshots and machine-readable evidence are
listed below.

Deterministic simulated tests separately cover inference failure, initialization
failure after import, failure before atomic rename with orphan temp, failure after
commit before progress, cancellation during a blocked active call, corrupt manifest,
corrupt payload/checksum, altered source/model/configuration/frame plan/algorithm,
storage exhaustion and recovery, B2 untimed middle regions, all-cached finalization
retry with zero new inference, execution provenance and worker-owned cleanup.
These simulated failures are not represented as observed native GPU hardware failures.

## 12. Historical data and CPU rollback

The exact pre-B3 B2 Studio reader opened an isolated copy containing the interrupted
parent, complete child and a copied real historical job. It ignored the new checkpoint
files, read the complete result/B2 regions, and saved a region edit only in that copy.

The ordinary no-profile launcher then opened the copy on port 20771 using `.venv-verify`,
`configs/whisper-long-cpu.json`, default `openai/whisper-large-v3` / `legacy-large-cpu`,
with Live disabled. It read the GPU partial data without loading a model, retained the
original CUDA provenance, and restored the edited region draft/revision. Strict GPU
retry under that CPU runtime was explicitly blocked with HTTP 409; no CPU substitution
or extra job occurred. All copied status files remained byte-identical. The real
historical source and copied historical job remained byte-identical without migration.
Fresh large-v3 CPU inference was not repeated; read/launcher compatibility and the
95 reference tests passed. All owned acceptance servers were stopped and GPU memory
returned to zero.

## Evidence artifacts

Directory: `C:/Users/p Lenovo/.codex/visualizations/2026/11/06/01a1af83-858d-77b1-9d22-fcfb8c7321c8/`

- `b3-native-reference.json`, `b3-reference-job.json`: uninterrupted real GPU reference.
- `b3-before-crash-state.json`, `b3-before-crash-partial.json`, `b3-process-termination.json`:
  actual commit/progress gap and forced Windows process termination.
- `b3-after-restart.json`, `b3-native-recovery.json`, `b3-recovered-job.json`: identity,
  exact reuse/new-call counts, frame hashes, parity and original-file preservation.
- `b3-crash-inference.jsonl`, `b3-restart-inference.jsonl`, commit logs: external test instrumentation.
- `b3-browser-acceptance.json`, `b3-browser-partial.json`, `b3-partial-proof.png`,
  `b3-recovered-proof.png`: real browser partial/retry/reload evidence.
- `b3-old-reader-acceptance.json`, `b3-rollback-acceptance.json`, `b3-history-before.json`:
  compatibility and historical hashes.
- `b3-baseline.log`, `b3-final-python.log`, `b3-final-js.log`, `b3-reference-tests.log`:
  regression evidence.
- `b3-before/`, `b3-scoped.diff`, `b3-changed-files.json`, `b3-frozen-audit.json`: scope evidence.

## 13. Remaining limits

Compatibility is intentionally strict: even a relevant source-code or runtime change
blocks checkpoint reuse; no upgrade/migration tool or automatic incompatible fallback
is provided. Recovery checks can stream model/source hashes and add latency. Partial
JSON is bounded rather than paginated, and large retained checkpoints/retry copies
consume quota until explicitly reviewed/deleted. The command-line/core legacy path
without a Journal remains outside Studio's durable retry workflow.

Actual OS termination was tested at one after-commit/before-progress boundary. Arbitrary
mid-native termination, machine power loss, filesystem/controller damage, real GPU OOM/
driver loss, physical disk exhaustion, and hour-long/max-chunk stress were not tested.
Injected inference/initialization/IO/quota failures cover their implemented application
contracts. Existing fixed-boundary and conservative B2 alignment limitations remain.

## 14. Recommended C1 readiness criteria

Before C1, agree on product readiness gates: repeat crash/fault tests at additional
commit/native/final-promotion boundaries; run realistic long-duration and quota stress;
verify recovery latency and retention UX; define supported runtime/model upgrade rules;
review any need for partial pagination and CLI recovery; and retain regression gates
for identity mismatch, transcript/region integrity, historical drafts, exports and
strict GPU behavior. Keep recognition quality/coverage benchmarks distinct from
reliability evidence. No C1 feature, diarization or summarization is implemented here.
