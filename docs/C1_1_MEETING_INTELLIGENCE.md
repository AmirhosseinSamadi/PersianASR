# C1.1 — Meeting Intelligence MVP foundation

Date: 2026-11-10 (Asia/Tehran). Scope stops at C1.1.

## Outcome and provider status

Completed the provider-neutral analysis, evidence, persistence, API, and minimal Studio
review slice. **Real Persian meeting summarization remains blocked:** the inspected
`models/` directory contains Whisper large-v3, accelerated Small, and accelerated
large-v3-turbo speech-recognition assets, not a configured validated meeting-analysis
model. No models were downloaded, dependencies upgraded, or external paid APIs added.

Production POST generation fails closed with HTTP 503, and Studio's generation button
is disabled. `MockAnalysisProvider` is available only through explicit Python injection
for foundation tests. HTTP requests cannot select it. Its identity has `simulated=true`;
the UI prominently labels simulated output. It performs no real summarization.

## Inspection, compatibility, and existing work

Read CORE_RECOVERY_A1.md, B1_AUTO_AUDIO.md, B2_TRANSCRIPT_REGIONS.md and
B3_DURABLE_AUDIO.md; inspected regions, completed-job publication, storage, bounded
HTTP handling, draft overlays, frontend playback/evidence identities and packaging.
The initial tree contained extensive tracked modifications and untracked A1–B3 files.
Those were retained; this report lists only this increment's changes below.

B3 is already implemented in this checkout. Its documented unfinished readiness work
includes additional crash/promotion-boundary fault tests, realistic long-duration and
quota stress, upgrade/reuse policy, retention/recovery latency review, partial pagination
and CLI recovery decisions. C1.1 does not require partial checkpoint consumption and
does not implement any of those items. Only completed jobs are accepted.
No Live implementation, ASR inference path, model default, timestamp contract,
diarization, B3 recovery behavior, original export, or original transcript was changed.

Historical completed jobs without a canonical sidecar are projected in memory using
the existing validated B2 transcript builder; no migration or transcript write occurs.
Edited whole-text drafts without canonical region correspondence return an explicit
409 rather than manufacturing evidence. Legacy/canonical draft ambiguity retains the
existing B2 conflict behavior. A saved region overlay supplies exact edited region text;
the source fingerprint includes original transcript identity/content, ordered effective
regions, job identity and saved draft revision. Unsaved browser transcript edits are
not part of generation.

## Files changed by C1.1

New:

- `src/persianasr/meeting.py`: strict immutable contracts, provider protocol, test mock,
  preparation types, character-budget chunking, JSON parsing and evidence verification.
- `src/persianasr/studio_meeting.py`: completed-job preparation, source identity,
  report generation/read/update and atomic version-history persistence.
- `src/persianasr/meeting.js`: small report rendering and structured manual review UI.
- `tests/unit/test_meeting.py`: 15 foundation/failure/persistence tests.
- `tests/studio_meeting.test.cjs`: 5 deterministic DOM/event UI tests.
- `docs/meeting-report.schema.json`, `docs/meeting-report-write.schema.json`,
  `docs/meeting-report-history.schema.json`: generated Pydantic JSON Schemas.
- `docs/C1_1_ACCEPTANCE.json`: isolated existing-job acceptance evidence, no transcript text.
- `docs/C1_1_MEETING_INTELLIGENCE.md`: this report.

Existing files extended:

- `src/persianasr/studio.py`: asset and authenticated report API routes.
- `src/persianasr/studio.html`: Meeting Summary section and script loading.
- `src/persianasr/studio.js`: completed-job report loading and region navigation callback.
- `pyproject.toml`: package the new JavaScript asset; no dependency changes.
- `tests/integration/test_studio.py`: 2 meeting HTTP/security/size tests appended.

## Report schema and analysis boundary

`persianasr-meeting-report-1.0` contains report UUID, source job/transcript UUIDs,
SHA-256 source fingerprint, saved source draft revision, generation/update times,
processing status (`completed`, synchronous generation), provider/model/revision and
simulation identity, executive summary, topics, decisions, action items, warnings,
limitations, report revision, and review status (`unreviewed`, `edited`, `reviewed`).

Topics, decisions and actions carry `text`, `support` (`referenced` or `unsupported`),
and `evidence: [{region_id, quote}]`. Referenced claims require evidence; unsupported
claims must have none. Action `responsible_person` and `due_date` default to null.
A non-null owner or deadline must literally occur in its cited quote. Dates are source
expressions, not normalized/inferred calendar dates. Review does not relabel evidence
as semantically verified. Executive summary is free prose requiring human review.

The pipeline separates immutable source preparation, chunking, provider inference,
strict bounded JSON parsing (including duplicate-key rejection), schema validation,
reference/quotation checks, and persistence. Provider output cannot control report IDs,
source provenance, revision metadata or provider identity.

Chunk budgets are configurable **serialized character budgets**, not token estimates.
Chunks preserve complete regions and order, including nullable original times. A single
oversize region fails explicitly. The provider receives source and ordered chunks for
future map/reduce; this increment does not implement a model-specific prompt, tokenizer,
map/reduce inference, or quality evaluation. A real adapter must reserve prompt/output
space and enforce its actual tokenizer limits.

Evidence is validated against the exact source snapshot on generation, manual save,
and reload. Unknown/foreign IDs, missing quotes, inconsistent support, source identity
mismatches and stale revisions are rejected. Valid references and matching quotes do
**not** establish entailment, attribution, or summary accuracy; human review is required.

## Persistence and API/UI

`meeting-report.v1.json` is separate from ASR results. It contains an append-only logical
history of report versions and their exact analysis-source snapshots. Each update uses
the existing quota-bounded, fsynced, atomic replacement, Windows retry and link/path guards.
Writing the entire history as one atomic record prevents a partially committed
history/current-pointer pair. Generation appends a new report UUID; manual edits preserve
its UUID, provider and generation time. Every commit advances the job-local revision.
Regeneration preserves earlier reports and manual edits. Old source snapshots remain
readable even when a later source changes; current reads flag stale reports.

The existing default 8 MiB metadata limit bounds the entire history. Reaching record or
storage limits rejects the new write and preserves previous versions. No pruning,
automatic history truncation, migration, or separate history-browser UI is implemented.

Routes under `/api/jobs/<id>/meeting-report`:

| Method | Behavior |
| --- | --- |
| GET | Latest report or null, source fingerprint, source-changed flag, version count and inference blocker |
| POST | Empty body/no query; currently 503 until a validated real adapter is configured |
| PUT | Bounded strict JSON `ReportWrite`; optimistic revision/fingerprint and evidence checks |

The routes reuse session-token, Host/Origin, request-size, strict JSON, path and quota
protections. HTTP clients cannot supply a provider or invoke the test mock.

Studio renders summary, topics, decisions, actions, null owner/date labels, evidence
buttons, provider identity, warnings/limitations and review status. Evidence buttons
select/focus the original transcript region, including canonical untimed regions, without guessing
playback times. Historical evidence uses an exact matching original segment or unique
whole-text selection; ambiguous historical selection is explicitly reported and the
source quote stays visible. Stale source disables editing and evidence navigation. Provider text is
rendered using textContent. Structured JSON review allows editing all content and review
status while preserving source and revision identity; conflicts preserve the local editor.
Generation remains disabled. Same-job refresh does not discard a report edit; late HTTP
responses cannot replace another selected job. Report review uses explicit save; there
is no report autosave/rescue cache or rich field editor in this increment.

## Tests and acceptance evidence

Initial baseline attempts exposed sandbox limitations: the default external temporary
directory failed with permission errors; a workspace-local rerun reached 122 passing
tests before a streaming listener startup timeout. Running with isolated workspace
basetemp and permitted loopback networking resolved these environment restrictions.
The existing suite then passed **543 tests, 11 deselected** before C1.1 tests were collected.

Full implementation run: **560 Python passed, 11 deselected, 48.40 seconds**.
JavaScript: **122 passed**, zero failures (117 existing plus 5 C1.1).
Repository Ruff lint passed and format check reported **92 files already formatted**.
Node syntax checks and Git whitespace checks passed. After adding the explicit report
limitations field, the affected **15 Python tests and 5 UI tests** were rerun and passed;
Ruff lint/format checks were repeated successfully. The final historical-evidence metadata
and navigation adjustment passed all **17 focused Python tests** and **64 affected
UI/regression tests**.

Commands:

```powershell
.venv312/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp .test-temp/c11-final --tb=short
node --test tests/studio_meeting.test.cjs tests/studio_drafts.test.cjs tests/studio_workspace.test.cjs tests/studio_recorder.test.cjs tests/studio_live.test.cjs tests/studio_live_recovery.test.cjs
.venv312/Scripts/python.exe -m ruff check --no-cache src tests scripts
.venv312/Scripts/python.exe -m ruff format --check --no-cache src tests scripts
```

Coverage includes nullable fields, foreign/invalid evidence, explicit owner/date checks,
long deterministic chunking and oversize regions, stale source/revision conflicts,
inference races, invalid and duplicate JSON, provider failure/unavailability, atomic
replacement failure, quota failure, source tampering on reload, preserved prior edits,
reopen with a second Studio owner, historical compatibility, HTTP token/origin/body
limits, safe UI rendering, stale UI, evidence selection, and local conflict retention.
Existing ASR and Live suites were regression tests; no native Live service was enabled
for product development or a Live acceptance session.

Existing-job acceptance used a read-only historical **300-second** completed
`faster-whisper/large-v3-turbo` ASR record (not simulated ASR), copied only its validated
status to `.test-temp/c11-existing-acceptance`. In-memory historical projection produced
**28 regions**. An explicitly simulated provider fixture returned a structured report
with a quote-backed topic; persistence, manual review at revision 2, second-owner reload,
evidence integrity, and unchanged source/copied status hashes were asserted.
See `C1_1_ACCEPTANCE.json` for job/report IDs, source fingerprint, paths and hash evidence.
The fixture's synthetic reference assertion is not a claim about meeting content.
This is **foundation acceptance**, not a real summarization-quality acceptance test.
No production transcript/result was written. Physical browser layout QA and real-model
summarization were not performed; UI checks use deterministic DOM/event harnesses.

## Exact next step for real Persian meeting summarization

Select and explicitly approve an already available or separately approved local,
Persian-capable instruction model and runtime that fit the target hardware. Implement an
`AnalysisProvider` adapter with exact model/runtime revision provenance, safe Persian
structured-output prompts, tokenizer-aware context/output reservation, and bounded
map/reduce or explicit context-limit failure. Validate it on consented Persian meeting
fixtures for unsupported claims, quoted evidence, null owner/date handling and long
meetings before adding configuration/readiness and wiring the production POST/UI to it.
Do not enable the deterministic mock as the production provider. No model acquisition,
new adapter, C1.2, diarization, B3 extension, or Live work is part of this change.
