# W1.1 canonical finding review

W1.1 records human decisions about individual findings in the existing Studio report history. It keeps meeting semantics separate from review. A conditional decision can be human-accepted and still carry `pending_condition` and its source-backed condition. A human edit to a machine suggestion creates a new human-authored finding while preserving the original machine finding in the earlier revision.

## Wire contract

| Route, relative to `/api/jobs/{id}` | Contract |
|---|---|
| `GET /meeting-intelligence` and `?revision=N` | W1.0 report objects retain their original format. A W1.1 response adds the derived `finding_review` map alongside the unchanged read projections. Send `X-PersianASR-Finding-Review: 1` to request the map for a W1.0 revision. |
| `PUT /meeting-intelligence-finding-review` | Supply `expected_revision`, `expected_source_fingerprint` and an ordered array of typed operations. Optional fields are `reviewer_label`, `assessed_region_ids` and `create_revision_from_reviewed`. Success appends a W1.1 revision and returns the report. |
| `PUT /meeting-intelligence` | Continues to support existing manual W1 writes. On a generated W1.0 report or a W1.1 draft, only title, meeting date, and source assessment can change through this route. Findings and related content change through review operations. A reviewed generated or W1.1 report requires the explicit new-draft path. |
| `PUT /meeting-intelligence-review` | Appends a separate content-identical approval revision. A W1.1 revision must have complete source assessment and every active finding explicitly accepted. The explicit acknowledgment, current-source checks and simulated-provider exclusion still apply. New approvals of W1.0 generated content require finding review. Historical W1.0 approvals and eligible legacy manual approval remain available. |
| `GET /meeting-intelligence-history` and `/meeting-intelligence-region?revision=N&region=…` | Historical review, canonical region ID, exact saved text and source identity remain bound to the selected report revision. |

[Report schema](../meeting-intelligence-v1.1.schema.json) · [Read schema](../meeting-intelligence-v1.1-read.schema.json) · [Finding write schema](../meeting-intelligence-v1.1-findings-write.schema.json) · [History schema](../meeting-intelligence-v1.1-history.schema.json) · [W1 review input schema](../meeting-intelligence-v1-review.schema.json)

Each W1.1 report stores a `finding_changes` array. The server assigns new IDs, timestamps and the actor kind `human` when handling explicit local review requests. Optional reviewer labels are self-attested local labels. Studio's local token does not establish a named identity.

| Operation | Input | History and active result |
|---|---|---|
| `add` | Typed finding with exact source evidence | Server allocates an ID. The active finding is human-authored and pending. |
| `replace` | Active target and typed replacement with evidence | Server allocates a different ID. The former finding is marked replaced, and the active human correction is pending with a link to it. |
| `accept` | Active, pending target | The exact finding is marked accepted. Its authorship, source, kind and semantic state stay as stored. |
| `reject` | Active target and optional reason | The finding leaves the active ledger. The rejected entry retains its original content, provenance, reason and a link to its last active revision. |

History replay verifies that event targets were active in the preceding revision, IDs are fresh, event timestamps match their revision, and the ledger after the events matches the saved facts exactly. A replacement must change the finding content. An unchanged finding retains its identity and gets no correction event. Approval carries an empty event array and requires acceptance of every active finding. Ordinary approval does not synthesize per-finding events. Metadata updates also carry an empty event array.

The existing W1 validator checks typed states, quoted text and canonical region membership against the immutable snapshot. Conditions keep their source references. Owners and due phrases apply only to commitments and must occur verbatim in qualifier evidence. The Studio can attach an exact excerpt or a complete region. The server checks the attachment again. A rejection or replacement prunes dependent quick-recap passages. Overview and topic links are pruned or remapped. A dependent relationship that would become invalid blocks the entire write unless the request contains the necessary coordinated replacements. Literal traceability and human approval address different questions. Source entailment remains the reviewer's judgment.

## History, migration and recovery

- The app uses one authoritative file per job, `meeting-intelligence.v1.json`. Its reader supports the original 1.0 envelope and the 1.1 envelope. The upgraded envelope contains the original 1.0 records and new 1.1 records. Existing report IDs, revision numbers, snapshots, fingerprints and review attestations stay available at their historical revisions.
- Ordinary reads do not migrate jobs. On the first successful finding operation against a W1.0 report, the service validates the old file, saves its exact original bytes in a SHA-256-named backup, and appends the W1.1 revision with the existing atomic replacement. The backup has no write authority. A failure during replacement leaves the old canonical file readable. Retry verifies and reuses the same backup. An older reader fails closed when it sees the new envelope on the canonical path.
- An unchanged finding carried continuously from the first generated revision retains machine authorship. Modified or newly appearing findings in a legacy AI-origin lineage have unknown authorship. Manual lineages retain their manual origin. Imported W1.0 whole-report approval never creates a historical finding acceptance.
- The Studio lock covers current-source identity, expected revision, event validation and flush-and-replace. A stale, reviewed-without-consent, or concurrently changed request returns a conflict. An invalid fact or event cannot append a partial record. A reviewed authority remains readable in history when the user explicitly creates a new draft. The legacy and controlled analysis paths refuse reviewed or migrated jobs. Ordinary generation remains disabled.
- An older installation can inspect the original backup read-only for archival recovery. Opening or editing the latest upgraded job requires the compatible application. Recovery after a lost response rereads the authoritative revision. It never writes the backup over a newer report.

[Runtime types and replay validation](../../src/persianasr/meeting_finding_review.py) · [Studio API and persistence](../../src/persianasr/studio_intelligence.py) · [Atomic file writer](../../src/persianasr/studio_storage.py) · [Contract, compatibility and integrity verdicts](W1_1_ACCEPTANCE.json) · [P1 Studio workflow](P1_HUMAN_ASSISTED_MVP.md)
