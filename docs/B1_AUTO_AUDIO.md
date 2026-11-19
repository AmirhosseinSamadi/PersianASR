# B1 — automatic file and ordinary-recording processing

Verified locally on 2026-11-06. B1 is implemented; B2/B3 are not started.

## Result and routing

New Studio uploads, ordinary microphone recordings and omitted-mode API requests use
`auto`. The backend fully decodes and validates PCM WAV before choosing a path:
source frames <= 30 * source sample rate uses short; greater uses the existing
sequential long pipeline. Browser duration metadata is advisory. Explicit `short`
retains its 30-second rejection; explicit `long` retains long orchestration even for
short input. No automatic model substitution occurs.

Routing validates bytes, PCM structure, duration, chunk count and long-pipeline
capabilities before configuring/loading an inference model. Existing exact integer
frame planning, order, timestamp offsets, progress, cancellation and validation remain.
A rejected upload keeps the browser source for review/download; failures are explicit.
Only existing uncompressed PCM WAV input is supported. No media formats were added.

`routing-request.json` records the requested mode; `routing.json` records validated
source facts and resolved mode. These are additive metadata, not chunk checkpoints.
Persisted `studio-job-1.0` status continues to contain only `short` or `long`, including
a temporary short placeholder before auto validation. Public polling exposes the
requested/resolved distinction. Historical records without routing sidecars remain
readable and are not migrated. Retry preserves the original auto request.

## Ordinary browser recording

Removed the hidden Long Audio checkbox and the frontend's implicit 30-second cap.
The ordinary recorder still collects PCM locally, then submits a reviewed recording;
Live remains a separate, disabled experimental feature in this acceptance setup.

Before permission, the interface displays the server ceiling and says the exact
ceiling depends on the microphone sample rate. Once available, the displayed limit is:

```
maxFrames = floor(min(durationLimit * rate,
                      (availableBytes - 44) / 2,
                      max(30 * rate, floor(chunkSeconds * rate) * maxChunks)))
```

The counter follows captured PCM. A visible near-limit warning appears within the
last 10% (at least one second, at most 30 seconds). Hitting a ceiling stops capture
and preserves the resulting WAV. Stop and Cancel retain their behavior. No room in
the advertised recording budget disables recording. Model choice, source review,
editing, playback controls, history and exports remain available. Validated route,
duration and chunk count appear outside collapsed settings and in completed metadata.

## Actual limits

The supported launcher configurations used here retain their previous limits:

| Budget | Value |
|---|---:|
| Upload bytes | 104,857,600 bytes (100 MiB), WAV header included |
| Validated audio duration | 3,600 seconds |
| Long chunk size / count | 20 seconds / 180 chunks |
| Studio storage / history | 2 GiB / 100 jobs |
| Metadata / each export | 8 MiB / 32 MiB |
| Recording admission reserve | 8 metadata records = 64 MiB |

Recording bytes are the smaller of the upload limit and remaining storage after
that reserve; a full history gives zero recording budget. The budget is a snapshot,
not reserved capacity: final admission rechecks current storage and job limits.
All limits apply together. A one-hour duration ceiling does not promise one hour
of browser PCM within 100 MiB. Mono PCM16 at 48 kHz permits 1,092.266 seconds
(18m12.3s); at 16 kHz, 3,276.799 seconds (54m36.8s), before any smaller storage or
custom chunk budget. The physical browser used 48 kHz and displayed 1,092.3 seconds.
Uploaded multichannel/wider PCM can reach the byte limit sooner. Config overrides
remain authoritative; no configured limits were raised.

## Complete B1 file list

This list describes B1 relative to the pre-B1 working tree, which already contained
substantial uncommitted A1/A2 and earlier work. No earlier changes were reverted.

| File | B1 change |
|---|---|
| `README.md` | Automatic Studio workflow and report link |
| `docs/B1_AUTO_AUDIO.md` | This implementation/acceptance report |
| `src/persianasr/file_routing.py` (new) | Typed routing metadata and validated planner |
| `src/persianasr/studio.py` | Auto default, pre-load validation, metadata, recording budgets |
| `src/persianasr/studio_storage.py` | Bounded Windows atomic-replace retry |
| `src/persianasr/studio.html` | Remove long checkbox; visible route explanation |
| `src/persianasr/studio.js` | Auto submission, route display, recording budget/warning |
| `src/persianasr/recorder.js` | Exact byte/duration/chunk ceiling and warning callbacks |
| `tests/unit/test_auto_routing.py` (new) | Boundary, limits, cancellation, compatibility and IO regressions |
| `tests/integration/test_studio.py` | HTTP auto/omitted mode and validation regression |
| `tests/studio_recorder.test.cjs` | Ordinary long recording, budget/warning and auto UI regression |

Baseline testing reproduced Windows `PermissionError` (winerror 5) replacing
`execution.json`; a diagnostic rerun reproduced it after successful inference.
The storage change retries only Windows errors 5/32/33, at most five replacement
attempts (150ms total backoff). Every attempt rechecks symlink/junction guards;
quota checks, fsync and atomic replacement remain. Permanent failure retains the old
record and propagates the error. Focused tests cover transient failure, persistent
failure and guard revalidation. This does not add recovery/checkpoint semantics.

## Regression verification

- Accelerated environment: **480 passed, 11 deselected**, 36.06 seconds.
- All five JavaScript suites: **110 passed, zero failed**.
- Reference CPU environment: **40 passed**, including routing, A1 profiles and launcher.
- Ruff check on `src tests scripts`: passed; format check: **83 files already formatted**.
- Scoped whitespace/diff checks: passed.

Python command: `.venv312/Scripts/python.exe -m pytest -q -p no:cacheprovider --tb=short`
with a fresh temporary basetemp. Default markers exclude optional runtime, real-model,
media-tools and GPU suites; native GPU acceptance below was run separately.
Node command: `node --test tests/studio_drafts.test.cjs tests/studio_live_recovery.test.cjs tests/studio_live.test.cjs tests/studio_recorder.test.cjs tests/studio_workspace.test.cjs`.
Reference command uses `.venv-verify` for `test_auto_routing.py`,
`test_file_profiles.py`, `test_studio_launcher.py`.

Coverage includes 29.9/30.0/30.1 seconds, legacy short/long, explicit and omitted auto
HTTP upload, >30s recorded PCM retention, bytes/duration/chunk limits before model
loading, exact frame coverage and timestamp offsets, progress, active-chunk
cancellation, profile identity/strict fallback behavior, historical jobs/drafts and
exports. Near-limit warning and exact auto-stop behavior are deterministic JS checks.
Live tests are regressions only; no native Live service was activated.

The first restricted final test run stalled because localhost sockets were blocked;
it was stopped and rerun with local networking permitted. Earlier exploratory runs
also showed Windows connection reset/abort during rejected HTTP requests; final full
regression passed without weakening HTTP validation or security.

## Native and physical acceptance

All jobs used isolated temporary storage and the supported launcher with
`--profile turbo-gpu-strict --port 18770 --output <isolated directory>`, without `--live`.
Actual model: `faster-whisper/large-v3-turbo`; actual device/compute:
**cuda / int8_float16**; **fallback false** throughout. Existing local weights only.

| Case | Actual seconds | Auto route | Chunks | Segments | Saved exports |
|---|---:|---|---:|---:|---|
| Existing short Persian FLEURS asset | 11.22 | short | 1 | 1 | TXT, JSON, SRT |
| Existing user recording, read only | 122.0213 | long | 7 | 24 | TXT, JSON, SRT, chunks |
| Existing derived five-minute fixture | 300.00 | long | 15 | 26 | TXT, JSON, SRT, chunks |
| Physical ordinary browser microphone | 53.4907 | long | 3 | 11 | TXT, JSON, SRT, chunks |

Long jobs show contiguous complete source-frame coverage and matching source PCM
fingerprints; the physical job additionally checks every chunk fingerprint against
its exact input slice. No skipped source frames. Long alignment was valid for all
three accepted long jobs. Intermediate progress was observed in both uploaded long
cases. Browser reload preserved the physical result, route and GPU provenance.
The recorder produced 2,567,552 mono PCM16 frames at 48 kHz (5,135,148-byte WAV).

Upload-to-verified time was 9.455s for the cold short job, 7.189s for 122 seconds and
11.081s for five minutes. Five-minute inference time was 10.391s. Sampled whole-device
GPU memory peaked at 1,205 MiB on long runs (500ms samples, not exact process peak).
The five-minute asset contains derived/repeated speech; it establishes execution,
coverage and persistence, not an independent accuracy benchmark. No WER/CER score
or claim of improved recognition quality is made.

Evidence directory (outside historical project outputs):
`C:/Users/p Lenovo/.codex/visualizations/2026/11/06/01a1af83-858d-77b1-9d22-fcfb8c7321c8/`

- `b1-native-acceptance.json`: short, 122-second and five-minute jobs, execution,
  progress, hashes, exports, timings and sampled memory.
- `b1-browser-acceptance.json`: physical recording, exact coverage, all chunk hashes,
  execution, export hashes and retained draft evidence (no transcript copied).
- `b1-browser-proof.png`: browser result after reload.
- `b1-rollback-acceptance.json`: supported reference-launcher restart results.
- `b1-final-python.log`, `b1-final-js.log`, `b1-reference-tests.log`: final test output.
- `b1-frozen-audit.json`, `b1-scoped.diff`, `b1-before/`: scope evidence.

## Compatibility, rollback and scope

After gracefully stopping the GPU instance, the ordinary launcher (no profile,
no Live) reopened the same isolated store on port 18771 using `.venv-verify` and
`configs/whisper-long-cpu.json`. Default model/profile remained
`openai/whisper-large-v3` / `legacy-large-cpu`. All four jobs, validated route,
original export hashes and an isolated edited draft survived. All models were
unloaded after restart, confirming lazy loading. CPU native model inference was
not repeated; CPU launcher/read compatibility and 40 focused regressions passed.
Both acceptance servers were stopped and GPU memory returned to zero.

Hash comparisons with the pre-B1 snapshot confirm unchanged Live JS/worklets,
Studio streaming service, hybrid streaming, long-audio orchestrator, shared schemas,
accelerated backend and profiles. The shared HTML/JS changes are confined to ordinary
file/recording flow; Live markup and implementation remain preserved. Historical
jobs, drafts and benchmarks were read only. No dependencies, default model, model
weights, overlap algorithm, alignment discard policy or durable checkpoints changed.

## Remaining limits and B2 recommendation

Fixed nonoverlapping chunks can split words and lose cross-chunk context. Existing
strict alignment validation/discard behavior remains, including withholding invalid
merged alignment/subtitle output. B1 does not fabricate or estimate timestamps.
The accepted assets had valid alignment and do not prove this risk is resolved.

Unverified: full 30/60-minute physical captures, physical disk/history exhaustion,
physical near-limit warning at the default long budget, actual OOM/device-loss during
B1 native inference, fresh CPU large-v3 inference, other browser/device combinations,
and independent recognition-accuracy scoring. Automated limits, failure/profile,
stop/cancel and persistence regressions cover their implemented contracts.

Recommended B2: preserve recognized text with explicit alignment validity per chunk
and segment; expose partial/invalid timing honestly; allow safe text/JSON export while
gating subtitles to validated intervals; add real failing-alignment fixtures and
editor/recovery acceptance. Keep transcript schema evolution and compatibility
explicit. Durable resumable chunk checkpoints remain a separate B3 decision.
