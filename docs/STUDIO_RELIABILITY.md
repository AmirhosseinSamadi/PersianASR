# PersianASR v0.8.3 — Studio reliability preview

2026-10-23, Asia/Tehran. This milestone implements local job/draft lifecycle reliability.
**Real browser/microphone acceptance remains pending.** Software tests do not prove that a
physical microphone delivers a signal on the user's system. No model-quality improvement is claimed.

## Run the current working copy

Stop the previous Studio terminal with Ctrl+C, wait for the active model call to finish, then:

```powershell
Set-Location D:\PersianASR
.\start-studio.cmd
# Or explicitly:
.\.venv-verify\Scripts\python.exe -m persianasr studio --config configs/whisper-long-cpu.json --output outputs/studio-data --storage-limits configs/studio-storage-limits.json --port 8765
```

Open `http://127.0.0.1:8765` and reload with Ctrl+F5. The new backend requires a server restart,
not just refreshing an old page. The same output folder restores existing compatible jobs. A
per-process token changes on restart, so an old tab must reload. A filesystem ownership lock
prevents two current Studio processes sharing an output directory, even on different ports.
Do not delete `.studio.lock` while a process is running; the OS lock releases on process exit.

## Implemented behavior

| Area | Behavior |
|---|---|
| History | Jobs survive server restart; the page reattaches active work or opens recent history |
| Interrupted work | Uploading/queued/running/cancelling snapshots become interrupted; no automatic retry or false success |
| Drafts | Debounced save to a separate local file; empty text is valid; original model text and exports stay unchanged |
| Concurrent tabs | Revision conflicts return 409 and retain current typing instead of overwriting newer server text |
| Browser rescue | Pending edits are also kept in localStorage when available; reload can recover them |
| Cancellation | Queued work avoids model initialization; running work stops at the next safe boundary |
| Long audio | No next chunk after cancellation; no incomplete merged success or exports |
| Retry | Explicit unsuccessful-job retry creates a new ID using retained audio and current server config; original job stays intact |
| Storage | Persistent history/disk caps, visible usage, explicit terminal-job deletion with UI confirmation |
| Errors | Failed metadata writes remain visible as non-durable state; capacity/conflict/disconnect errors preserve existing text |
| Microphone | Exact input-device choice, actual-PCM meter and digital-silence diagnostics from the preceding fix are retained |

Cancellation is **cooperative**. It cannot forcibly stop a Torch generation or model initialization
already underway. Studio stays busy/cancelling until that call returns and its lease is released;
then it discards unfinished output and unloads the cancelled backend. New work is rejected while
this is pending. Ctrl+C shutdown also waits for the current safe boundary. There is no model
stopping-criteria integration, subprocess termination, checkpointing or mid-chunk resume.

## Storage and compatibility

`configs/studio-storage-limits.json` defines the defaults: 100 loaded history jobs, 2 GiB local
storage budget, 8 MiB per metadata/request record, 32 MiB per export, 200,000 draft characters.
New uploads reserve room for metadata/output before acceptance; final export sizes/capacity are
checked before publication. History usage includes retained failed/cancelled audio and unknown
files under the output root. Restarting does not reset storage/history limits. No automatic
retention deletion runs. Remove old terminal jobs explicitly, or review preserved corrupt/older
files locally with Studio stopped. Deletion removes that job's audio, results and draft permanently.
Active jobs cannot be deleted; the UI asks for confirmation for terminal jobs.

```text
outputs/studio-data/
  .studio.lock
  <UUID>/
    input.wav
    status.json       # studio-job-1.0, validated result/status, timestamps and optional retry_of
    draft.json        # studio-draft-1.0, text/revision/updated_at; written only after editing
    exports/          # original TXT/JSON and genuinely available SRT/chunk sidecar
```

Older compatible status files without the new defaulted fields are loaded in memory. Completed
old snapshots are not rewritten merely by inspection. Unreadable, oversized, mismatched or unsafe
records are left on disk and reported as warnings. Startup scans are bounded; excessive history
requires manual review. Resolved UUID paths, export basenames, symlink/junction rejection and
bounded readers protect the local artifact routes. These are local single-user safeguards, not
hostile filesystem isolation or a transaction/power-loss guarantee. State/draft replacement uses
a sibling temporary file, flush/fsync, then replace; incomplete work is not silently resumed.

A disk-full recovery may expose an interrupted/non-durable state in memory while preserving the
previous file. The UI's history warning should be resolved before relying on restart persistence.
Changing storage limits does not erase existing content. Existing released 0.8.2 artifacts and
its measured FLEURS results remain separate dated evidence.

## Draft details and error recovery

Original raw/display transcription is never replaced by a draft. The page sends `{text, revision}`
to `PUT /api/jobs/<id>/draft`. A successful save increments the revision; stale revisions return
409. `GET` returns the saved draft or revision 0 with null text when no draft exists. Downloaded
edited TXT/JSON uses the visible editor; original export downloads stay original and whole-text
edits still do not align subtitles.

The localStorage rescue is best effort, stores private edited text only on this browser/origin,
and is bounded. A server-saved draft is the durable source. Pending rescue uses one slot per job,
so simultaneous unsaved edits in multiple tabs can compete for that browser fallback; the server
revision check still prevents silent durable overwrites. Storage restrictions/private mode,
force-close before caching, browser-data clearing or changing origin/port can prevent rescue.
Unsaved audio recordings remain in page memory until submitted; they are not automatically archived.
Avoid closing while the page reports an unsaved draft; use the save button or edited download.

On conflict, keep/export the visible text and inspect the stored version. Restoring the saved
version requires an explicit UI confirmation; it does not invent a merge. A late restore response
cannot overwrite typing performed after the request. Saving, switching jobs and deleting during
in-flight requests are guarded against stale callbacks. If the server restarts, reload the page;
if a job was interrupted, use explicit retry after checking retained audio. Retry uses current
server settings and is not a claim of identical benchmark reproduction.

All mutating API routes retain token, Host and same-origin checks. Audio/text is never sent to an
external service. Failure messages persisted for new processing jobs are sanitized; raw exception
contents are not written to the public status/log messages. The documented Transformers risk in
[../SECURITY.md](../SECURITY.md) remains open and unchanged.

## Verification and remaining acceptance

Executed on local Windows / Python 3.12.14 with prepared environments and no downloads:

- Full Python regression suite; Studio-specific HTTP tests cover restart/legacy/corrupt history,
  draft persistence/empty edits/version conflicts, queued and running cancellation, long-chunk
  boundaries, retry/quarantine release, explicit deletion, quota/disk errors and origin/token guards.
- Node recorder/interface tests and new draft-controller tests cover WAV samples, microphone
  constraints, silence handling, editor restoration, pending text, network/cache failures,
  concurrent versions, late-response races, page cancellation and deletion confirmation.
- Ruff, package dependency checks, editable installation and wheel build/asset inspection.
- Per-file/CRC inspection of a source release excluding environments, models, datasets, private
  audio and local outputs. Only the existing generated example tone is included.

Final exact command results are recorded in the appended verification table below. Tests use
simulated devices/model backends. They establish software lifecycle contracts, not real microphone
capture, visual layout acceptance, instantaneous model interruption, cross-platform certification
or representative Persian accuracy. No new accuracy/timing benchmark was run in this milestone.
Hosted CI was not executed. The pre-existing browser navigation policy restriction was respected;
no alternate browser/file/tunnel workaround was attempted.

Remaining physical-browser checklist: input permission/denial; a spoken recording with a moving
PCM meter and audible playback; stop/limit/device-loss cleanup; returned real Whisper text; edit,
reload and restart recovery; pending cancellation display; retry/delete confirmation; keyboard and
narrow-screen interaction. The five inspected earlier user recordings were all-zero PCM; the
specific OS/device/browser cause remains unconfirmed.

## Changed implementation and next work

New `studio_storage.py` holds bounded persistence contracts, root ownership and safe artifacts;
`studio.py` handles durable lifecycle/actions; `drafts.js` handles editor autosave/rescue/conflicts.
The existing long-audio pipeline gains an optional safe-boundary callback, leaving CLI/benchmark
behavior unchanged when absent. HTML, packaging, CLI storage options, schemas, examples and CI
checks are updated. Earlier dirty v0.8.1/v0.8.2 changes are retained; no commit/tag/push is performed.

Next priority is completing the physical browser acceptance above. After that, expand legitimate
held-out Persian evaluation and classify recurring orthographic/acoustic errors before changing
models or decoding. Runtime security migration requires its own compatibility verification.


## Final verification — 2026-10-23

| Actual command/check | Result |
|---|---|
| `.venv-verify/Scripts/python.exe -m pytest -q --tb=short` | 330 passed, 9 optional deselected |
| Studio HTTP subset (included above) | 49 passed; real loopback HTTP, simulated backend |
| Bundled Node `--test tests/studio_recorder.test.cjs tests/studio_drafts.test.cjs` | 32 passed, 0 failed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed, 53 files |
| Explicit-worktree `git -c core.safecrlf=false ... diff --check` | Passed; no commit/tag/push |
| Editable install `--no-index --no-deps --no-build-isolation -e .` | 0.8.3 installed in both prepared environments |
| `python -m pip check` in both prepared environments | No broken requirements |
| Wheel build `--no-index --no-deps --no-build-isolation` and `scripts/check_wheel.py` | Passed; draft JS/storage module, recorder and model trust data included |

No unresolved final automated failure. Optional runtime/real-model/media-tool markers were not
rerun for this UI lifecycle milestone; the nine deselections are not additional passing tests.
No new real-ASR accuracy result, hosted CI, real microphone test or visual browser acceptance is
claimed. The current callback defaults preserve normal benchmark/CLI long-audio behavior, covered
by existing regressions. Dependency/security upgrades remain separate. The source ZIP is
`releases/PersianASR-v0.8.3-preview.zip` with a per-file digest manifest and adjacent SHA256.
