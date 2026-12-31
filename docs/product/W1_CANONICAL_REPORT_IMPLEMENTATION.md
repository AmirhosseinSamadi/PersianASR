# PersianASR W1 Canonical Meeting Report Foundation

W1 gives Studio an authenticated local API for manually saving, reopening, editing and reviewing a versioned Persian meeting report. This is the data foundation for the controlled single-user Windows demo. The acceptance result records the exact test scope and dispositions. [W1 acceptance result](W1_ACCEPTANCE.json) · [Release 1 work packages](RELEASE_1_ACCEPTANCE_PLAN.md#work-packages-and-dependency-order)

## Baseline

W1 started from the Windows working tree on `main` at `37e356e65f39590549fb28d7b8e41a55ebadb284`. The working tree already had 21 modified tracked paths and 89 untracked entries in normal Git status. PersianASR identifies itself as version 0.9.0. The pre-change run had 720 Python passes, two media skips and two opt-in deselections, plus 134 passes across all six Studio JavaScript files. The application baseline is the P0.4 controlled offline demo with legacy report reads and ordinary generation disabled. [P0.4 audit](../P0_4_TECHNICAL_AUDIT.md) · [Product version](../../pyproject.toml) · [Normal qualification configuration](../../configs/qualification-default.json)

## Contract and storage

- The canonical report stores meeting metadata, typed atomic facts, literal source references and qualifiers, lifecycle links, explicit provenance, presentation references and review state. Decisions, actions and open questions are derived from the ledger. Topic and recap references resolve by fact ID. Legacy uncertain findings keep their original meanings. [Report schema](../meeting-intelligence-v1.schema.json) · [Report model](../../src/persianasr/meeting_intelligence.py)
- Each history revision pairs the report with the exact existing `AnalysisInput` wire payload and digest. Admission requires a persisted canonical transcript and a compatible saved region draft. Region IDs, effective text, original intervals and transcript/draft identities come from the established preparation path. Snapshot validation checks source identity, interval order, exact code-point substrings, typed qualifiers, lifecycle relations and references on append and reopen. [History schema](../meeting-intelligence-v1-history.schema.json) · [History model](../../src/persianasr/meeting_intelligence_history.py) · [Existing source preparation](../../src/persianasr/studio_meeting.py#L23)
- Studio serializes access under its existing lock. Save checks the current fingerprint and latest revision under that lock, validates the full candidate and writes `meeting-intelligence.v1.json` through the existing bounded atomic store. Reopening validates the saved snapshots independently. Legacy generation checks intelligence protection before work and compares against the admitted report before commit. A reviewed legacy report also blocks initial W1 creation on the same job. [Studio persistence](../../src/persianasr/studio_intelligence.py) · [Atomic store](../../src/persianasr/studio_storage.py#L172) · [Legacy worker admission](../../src/persianasr/studio_meeting_service.py#L21)
- Local explicit review adds a revision with server UTC time, optional reviewer label and optional note. It requires current evidence, full structural assessment and acknowledgment of any remaining uncertainty. A material edit appends a revision with `needs_review` and clears the review metadata. Reviewed and older revisions retain their saved snapshots and states. An identical write returns the current revision. Semantic entailment, source accuracy and reviewer independence remain human acceptance questions. [Review model](../../src/persianasr/meeting_intelligence.py) · [C1.2J protocol](../C1_2J_EVALUATION_PROTOCOL.md)

## Local API

All routes are relative to `/api/jobs/{id}` and use Studio's existing authentication, Host/Origin checks and JSON handling. Successful requests return HTTP 200.

| Request | Input and result |
|---|---|
| `GET /meeting-intelligence` | Returns the latest report, its source state, current source fingerprint, derived decisions/actions/questions and deduplicated evidence index. With no report, the report, source state and views are null and the index is empty. A valid current source still supplies the fingerprint for first creation. [Read schema](../meeting-intelligence-v1-read.schema.json) |
| `GET /meeting-intelligence?revision=N` | Returns that committed positive revision. A missing revision returns 404. Any other nonempty query returns 400. Evidence numbers follow first report appearance. Evidence without qualified timing carries null endpoints. |
| `PUT /meeting-intelligence` | Send the current `expected_source_fingerprint`, `expected_revision`, overview write fields, facts and presentation write fields. Use expected revision 0 for first creation. Optional `assessed_region_ids` names the inspected source regions. Omission or null means unknown coverage, a proper subset means partial, and the complete set means complete. Optional `abstentions` records limitations. The response is the committed report. [Write schema](../meeting-intelligence-v1-write.schema.json) |
| `PUT /meeting-intelligence-review` | Send the same preconditions, `acknowledge_uncertainty: true`, and optional `reviewer_label` and `note`. The response is the separately committed reviewed revision. [Review schema](../meeting-intelligence-v1-review.schema.json) |

`current` means the fingerprints match. `stale` means they differ. `unavailable` means the current source could not be prepared. Valid old reports and their literal evidence stay readable even when the current transcript is missing or unalignable. Playback timing requires the original transcript geometry and a safely resolved retained WAV with matching size and audio metadata. If these checks cannot establish that association, citations still carry exact text. Corrupt or unsupported history returns 409 and stays on disk. Stale writes, protected generation and ineligible review return 409. Invalid payloads return 400, the byte limit returns 413, and exhausted storage returns 507. [Read and write handlers](../../src/persianasr/studio_intelligence.py)

### Bounds and decisions

- The existing Studio defaults are 8 MiB per request/record and 2 GiB total storage. The V1 caps are 1,024 history revisions, 4,096 facts or abstentions, 512 topics, six recap entries, 4,096 fact IDs per reference list, and 128 evidence references or relation links per fact or qualifier as applicable. IDs have a 128-character bound and ordinary content text and quotes have a 20,000-character bound. Source-sized lists and history copies are limited by the existing byte ceiling. Storage requirements grow with both transcript length and revision count.
- Omitted title uses the saved draft title at creation and the existing report title on edit. Explicit null clears it. Meeting date is explicitly authored metadata. Canonical duration comes from transcript frames. Deadline normalization accepts one matching calendar-labelled numeric date or a Persian month phrase. Literal relative, ambiguous and unsupported date forms keep a null normalized value. Persian years 1–3177 use the calendar break-year rules. [Date implementation](../../src/persianasr/meeting_dates.py) · [Borkowski calendar reference](https://www.astro.uni.torun.pl/~kb/Papers/EMP/PersianC-EMP.htm)
- W1 uses literal wording and typed qualifier text as a conservative stable-ID test. Even a harmless wording change can require a new fact ID. Lifecycle targets use the earliest support location, including the first exact quote offset when events share a region. A successor or answer shares an exact predecessor/answer citation with the appropriate evidence role. These rules check traceability, while semantic equivalence, absence of contradictions and modality still require review.
- Saved coverage is a verdict about the manually supplied assessment set. W1 validates its membership when saving and keeps the verdict on that revision. Reviewer labels are optional local text. History is written as one bounded file and retains no separate per-region assessment audit log.
- The approved examples use readable region aliases and synthetic digests. The fixtures bind these to canonical IDs and recompute the digest. Integration fixtures scale playback offsets and duration by four to use the existing 30-second short-job boundary. Unit round-trips use the unscaled examples and test the same evidence text and semantic classifications.

## Compatibility and unresolved release work

Legacy schema files, endpoints, reports, review histories and exports remain in place. W1 performs no bulk conversion or inherited review. A legacy reader can continue to open its sidecar and ignore the W1 sidecar. On downgrade use the ordinary generation-disabled profile so an older program cannot bypass cross-format review protection. Any later migration should explicitly verify a copy, validate its source and citations, and write a new version while retaining the original history. [Approved compatibility strategy](MEETING_CONTRACT_GAP_MATRIX.md#4-compatibility-and-migration)

The retained WAV check relies on the existing local storage trust boundary. Same-size audio replacement with identical WAV metadata requires a separate audio-content identity mechanism to detect. Long-meeting history growth, memory and commit pressure, second-machine qualification, media-tool coverage, CI selection, sensitive artifact retention, and distribution provenance remain open release work. Independent Persian semantic review remains a separate gate. See the acceptance record for the tests executed in this milestone. [P0.4 risks](../P0_4_TECHNICAL_AUDIT.md#11-critical-blockers) · [Release 1 acceptance plan](RELEASE_1_ACCEPTANCE_PLAN.md)

The next smallest milestone is W2 with a single synthetic local review workflow. Render one current and one historical V1 revision, use indexed evidence for safe seek or text navigation, send explicit edit and review actions, and verify stale-conflict recovery and Persian RTL keyboard behavior. [W2 acceptance gate](RELEASE_1_ACCEPTANCE_PLAN.md#work-packages-and-dependency-order)

## Acceptance results

**W1 PASS.** Both synthetic reports reopened from disk. The tests compared original job files and legacy history byte for byte, compared existing transcript and audio routes, and rejected wrong fingerprints, missing regions, fabricated quotes, dangling links, stale writes, malformed history and a legacy worker commit racing an explicit review. Injected replacement failure and a metadata limit rejection preserved the previous committed revision. The ordinary generation route still returned 503.

| Check | Result |
|---|---|
| W1 focused Python | 52 passed, including 29 invalid fixture mutations |
| Full feasible Python | 772 passed, two skipped, two deselected, zero blocked |
| Python skips | Actual FLAC round-trip and corrupt compressed-media checks, with FFmpeg/ffprobe missing from PATH |
| Python deselections | Opt-in CUDA load/infer/reuse and pretrained Persian recording |
| Studio JavaScript | 134 passed across all six suites |
| Static checks | Ruff lint and format under the CI scope `src tests scripts`, installed dependency consistency and Git whitespace passed. An exploratory repository-wide lint run reported existing generated diagnostics outside the CI scope. |

The Python run included the optional CPU random-weight runtime test and bundled Silero smoke test. W1 ran no pretrained Persian or CUDA acceptance workload and no native recap provider. [Machine-readable results](W1_ACCEPTANCE.json)

## Exact W1 files

- Added contract, lifecycle validation, projections, date validation and persistence. [meeting_intelligence.py](../../src/persianasr/meeting_intelligence.py) · [meeting_intelligence_history.py](../../src/persianasr/meeting_intelligence_history.py) · [meeting_dates.py](../../src/persianasr/meeting_dates.py) · [studio_intelligence.py](../../src/persianasr/studio_intelligence.py)
- Modified the Studio routing, shared quote check, legacy generation commit and worker admission. [studio.py](../../src/persianasr/studio.py) · [meeting.py](../../src/persianasr/meeting.py) · [studio_meeting.py](../../src/persianasr/studio_meeting.py) · [studio_meeting_service.py](../../src/persianasr/studio_meeting_service.py)
- Added five schema files. [Report](../meeting-intelligence-v1.schema.json) · [Read](../meeting-intelligence-v1-read.schema.json) · [Write](../meeting-intelligence-v1-write.schema.json) · [Review](../meeting-intelligence-v1-review.schema.json) · [History](../meeting-intelligence-v1-history.schema.json)
- Added two fixtures and two test files. Modified the shared fixture configuration. [Approved Persian fixtures](../../tests/fixtures/meeting-intelligence-v1.fa.json) · [Invalid fixtures](../../tests/fixtures/meeting-intelligence-v1-invalid.json) · [Unit tests](../../tests/unit/test_meeting_intelligence.py) · [Integration tests](../../tests/integration/test_studio_intelligence.py) · [Shared fixtures](../../tests/conftest.py)
- Added this implementation report and the machine-readable results. [W1 implementation](W1_CANONICAL_REPORT_IMPLEMENTATION.md) · [W1 acceptance](W1_ACCEPTANCE.json)
