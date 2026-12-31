# P1 Human-Assisted Meeting Intelligence MVP

**P1 passes for the controlled, offline, single-user Studio on isolated synthetic data.** Studio now supports individual acceptance, rejection and correction, human-authored decisions, action items and open questions, exact evidence attachment, and explicit final report approval. The W1.1 history records these operations alongside the existing report revisions. [Acceptance](P1_ACCEPTANCE.json) · [W1.1 contract and migration](W1_1_CANONICAL_CONTRACT.md)

## What changed

| Workflow | Before P1 | Current behavior |
|---|---|---|
| Review suggestions | Report-level status and exact citation inspection | Accept the precise finding or explicitly reject it. The active ledger, author and per-finding review status update after the server saves a revision. |
| Correct a mistake | Change wording through a full report save | Replace a finding with an attributed human correction. Specify supported condition, owner or deadline fields. The original, its links and its evidence remain inspectable in an earlier revision. |
| Add missed findings | W1 accepted typed data via API with no authoring controls or per-finding provenance | Add a decision, action item or open question inside the existing ledger. Attach a literal excerpt or a complete region from the authorized transcript. New findings start pending. |
| Finalize report | Whole-report review acknowledged coverage | W1.1 requires complete source assessment and explicit acceptance of all active findings. Studio asks for a separate final confirmation and records a new reviewed revision. |
| Recover history | W1 revision and evidence inspector | Earlier W1 records, source fingerprints and review attestations stay readable. Rejected and replaced findings point to their last active revision. |

Use **مرور جلسه** to open the existing decision ledger. Each finding exposes **تأیید گزاره**, **اصلاح گزاره**, **رد گزاره**, and its provenance where applicable. Add controls are available for decisions, actions and open questions. Choose a saved source region and attach the complete passage or select the exact text to attach. A new responsible party or deadline requires an exact quoted expression. The final approval action is **نهایی‌کردن گزارش**. Editing a finalized W1.1 report requires consent to create a new draft. The approved historical revision remains accessible. [Studio workspace](../../src/persianasr/intelligence.js)

The earlier audit found that a W1.0 full write could add a fact in a generated lineage while carrying only the report's AI origin. W1.1 records that addition as human-authored and requires explicit acceptance. Legacy approvals still display as historical approvals without fabricated individual events. [Pre-approval audit snapshot](../../outputs/p1-w11-2026-12-06/p1-preapproval/P1_HUMAN_ASSISTED_MVP.md) · [Original live contract probe](../../outputs/p1-2026-12-06/contract-probe.json)

## Acceptance evidence

| Requested scenario | Executed result |
|---|---|
| Accept a correct suggestion and preserve a condition | Chrome accepted an explicitly simulated AI finding and kept the decision pending its original condition. HTTP integration tests verified identical condition content and a separate accepted review state. |
| Reject an incorrect decision and inspect it | Chrome rejected the unsupported decision, removed it from the active ledger, inspected its reason, then opened the original fact and exact source evidence in historical revision 1. |
| Add an omitted conversational decision, third-person commitment and open question | Chrome created all three from literal Persian source regions. The commitment kept its evidenced owner and relative due phrase. |
| Correct a machine action and inspect provenance | Chrome refused an owner absent from the attached quote, accepted the sourced correction, and recorded a new human-authored finding linked to the original. |
| Reject fabricated or unauthorized evidence | An authenticated browser request with a fabricated quote returned 400. HTTP tests also rejected a nonexistent region and a quote copied into a different region ID. |
| Legacy migration, restart and history | Chrome opened an approved W1.0 report, explicitly started a new review draft, and showed the inherited finding still required individual acceptance. Separate tests verified equal historical records, exact byte backup, older-reader rejection of the new envelope, and recovery after an injected atomic-replace failure. |
| Stale and concurrent updates; reviewed protection | A stale browser request returned 409. Two concurrent same-base writes produced one successful commit and one conflict. The worker refused a reviewed job. Finalized revisions survived an explicit new draft and a later source edit. |
| Finalize reviewed reports | Chrome completed final approval on a separate manual report and on a copy of an eligible, unchanged native-origin W3.8 synthetic draft after correcting a decision and accepting the three active findings. Both approvals reopened in fresh Studio processes. The rehearsal left the archived W3.8 original byte-identical. |

The synthetic replay remained ineligible for final report approval under the existing rule. To exercise the eligible AI-origin path, the browser runner copied one small, documented synthetic W3.8 job to temporary storage and opened it with its genuine recorded provider identity. It ran no new model inference. This product exercise does not change the W3.8 or W3.9 semantic verdicts. [Browser harness](../../tests/browser/p1_acceptance.py) · [Replay and manual browser record](../../outputs/p1-w11-2026-12-06/browser-verified/browser-acceptance.json) · [Native-origin browser record](../../outputs/p1-w11-2026-12-06/browser-provenance/native-origin-acceptance.json)

| Regression | Result |
|---|---|
| Default Python suite | 905 passed, 11 deselected by the repository's opt-in markers. |
| All Studio JavaScript suites | 139 passed. |
| Existing Chrome W2 journey | A–L passed on the checkout. Verified atomic replacement, stale history, mobile evidence and keyboard focus recovery. |
| New Chrome P1 journeys | Replay, manual finalization, and archived native-origin finalization passed. Captures used the running local Studio with no external HTTP(S) page requests. |

### Actual Studio captures

- [Desktop finalized native-origin report with human and machine authorship](../../outputs/p1-w11-2026-12-06/browser-provenance/p1-native-origin-final-1440x900.png)
- [Mobile action authoring](../../outputs/p1-w11-2026-12-06/browser-verified/p1-mobile-authoring-390x844.png) · [Mobile exact evidence drawer](../../outputs/p1-w11-2026-12-06/browser-verified/p1-mobile-evidence-390x844.png) · [Mobile finalized report](../../outputs/p1-w11-2026-12-06/browser-provenance/p1-native-origin-final-mobile-390x844.png)
- [Rejected finding history](../../outputs/p1-w11-2026-12-06/browser-verified/p1-rejected-history-1440x900.png) · [Native finding provenance](../../outputs/p1-w11-2026-12-06/browser-provenance/p1-native-origin-provenance-1440x900.png) · [Reviewed report after restart](../../outputs/p1-w11-2026-12-06/browser-verified/p1-reopened-final-1440x900.png)

## Scope and next milestone

The controlled P1 workflow is complete. Studio saves one finding change at a time. Coordinated corrections to linked lifecycle findings use the atomic API batch. Deployment and ordinary production generation were outside this acceptance. Human evidence adjudication remains essential. Chrome covered mobile emulation. Independent Persian semantic evaluation and physical-device qualification remain separate. Qwen3-4B with guarded C1 cycle 2 remains the frozen experimental baseline, and Qwen3.5-4B remains installed separately. Both model digests were verified. Four pre-W1.1 Studio source files were preserved as exact W3.9-pinned copies. To reconstruct the frozen source layout for research, use the four copies at their original relative paths in an isolated checkout. The original freeze manifests remain in place. [Research preservation record](../../outputs/p1-w11-2026-12-06/w3_9-preservation.json) · [W3.9 verdict](W3_9_ACCEPTANCE.json)

The next milestone is the deterministic, evidence-backed W3.6 composer for the effective approved finding set. [Final W3.6 implementation plan](W3_6_IMPLEMENTATION_PLAN.md)
