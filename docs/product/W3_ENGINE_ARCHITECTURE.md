# PersianASR W3 Engine Architecture

W3 should produce a versioned Persian report from a grounded ledger using the existing local runtime and W1 storage. The first candidate uses deterministic evidence-composed presentation. An experimental prose route can be compared separately after the typed ledger is stable. These are proposed implementation interfaces. [Current engine audit](W3_ENGINE_AUDIT.md) · [Canonical contract](MEETING_INTELLIGENCE_STANDARD_V1.md)

```mermaid
flowchart TD
    J["Completed Studio job and saved region draft"] --> A["A · Bind canonical snapshot and plan bounded batches"]
    A --> B["B · Extract typed candidates from local context"]
    P["Pinned local provider · exclusive worker"] --> B
    B --> C["C · Verify source references and record abstentions"]
    C --> D["D · Reconcile candidates across batches"]
    D --> E["E · Compose recap and topic notes from the ledger"]
    E --> F["F · Assemble and validate W1 report and history record"]
    A --> G["Recheck source, history, resources and cancellation"]
    F --> G
    G -->|"Atomic append"| W["W1 history and W2 review workspace"]
    G -->|"Failed or cancelled"| X["Attempt status · prior report preserved"]
    B -. "Incomplete extraction or runtime failure" .-> X
```

## Stage interfaces

Use strict internal types and keep stage boundaries within the existing modules wherever practical. Preserve W1's persisted schema and public save/review contract.

### A · Prepare source and batches

Capture one immutable snapshot from the completed job and saved region draft using W1's canonical admission. Retain original IDs, exact text and nullable timestamps. Capture expected latest canonical and legacy history baselines. `AnalysisInput.fingerprint` remains the authority for the effective source. [W1 admission](../../src/persianasr/studio_intelligence.py#L99) · [Existing preparation](../../src/persianasr/studio_meeting.py#L23)

Plan batches deterministically in source order with the actual applied-template tokenizer. Account for the prompt, escaped payload, nearby context, structured output and safety reserve. Preserve a bijection from compact provider slots to canonical IDs. A batch records its owned anchors and authorized context IDs. Context that appears in more than one batch does not count as processed through that appearance. Record per-anchor planned, processed, unprocessed and disposition states. If an anchor and required context cannot fit, fail explicitly and record the unprocessed remainder in diagnostic counts. Preserve the full source text even when a subspan is cited. [Batch packing](../../src/persianasr/meeting_facts.py#L355) · [Native template and tokenizer](../../src/persianasr/meeting_local.py#L366)

### B · Extract typed candidates

Keep model-facing output small. Allow zero or multiple candidates per owned anchor and preserve why no fact was returned. Candidates carry a controlled label and proposed slot/span references. Distinguish discussion, proposal, agreement, explicit approval, conditional approval, revision, cancellation, dispute, commitment, suggestion and open/resolved questions. Retain material contextual facts, risks and blockers. A rejected proposal retains its proposal meaning and explicit rejection evidence. Use an active negative decision only when the meeting explicitly decided against something or decided to stop. Require evidence for attribution, trigger and relations. Model confidence cannot establish a fact. [W1 lifecycle semantics](MEETING_INTELLIGENCE_STANDARD_V1.md#lifecycle-and-classification) · [Current classifier](../../src/persianasr/meeting_facts.py#L18)

### C · Ground and account for evidence

Validate strict JSON, the exact response key set, authorized IDs, evidence roles, spans and qualifiers. Map slots to canonical IDs server-side. Quotes must be exact nonblank substrings at the referenced regions. Preserve spelling, punctuation and code points. A split commitment can cite several regions. Owner, condition and deadline must belong to the same act and carry dedicated evidence. Relative deadlines can retain verbatim wording with null normalized date. Use the existing calendar validation for qualifying absolute dates. Record each anchor once with facts, no material finding or abstention. Lexical agreement and literal matching provide signals and source traceability. Human evidence support assesses entailment. [Quote verifier](../../src/persianasr/meeting.py#L209) · [Calendar validation](../../src/persianasr/meeting_dates.py#L65) · [W1 grounding](../../src/persianasr/meeting_intelligence_history.py#L99)

### D · Reconcile globally

Process the fully accounted ledger in source order. Merge exact duplicates after matching kind, polarity, scope, actors, due phrases and conditions. Union provenance. Allow paraphrase merging only when actor, scope and commitment equivalence are clear. Keep different owner or deadline alternatives until evidence resolves them. Require explicit, uniquely referenced revision or cancellation and retain predecessor state and links. A later statement alone cannot supersede an approval. Record unresolved conflicting approvals under a supported disputed finding or abstention. An explicit deadline change can update the active qualifier only when it refers to the same action. Preserve the old due wording in evidence-backed notes. W1 has no action-to-action replacement relation. Resolve a question only using a compatible grounded answer fact. Represent several actors using one literal owner phrase or separate clearly scoped commitments. Ambiguous ownership stays unknown. [Current reconciler](../../src/persianasr/meeting_facts.py#L166) · [W1 relation invariants](../../src/persianasr/meeting_intelligence_history.py#L27)

### E · Compose from grounded facts

Produce up to six recap lines with deterministic labels, supported extracts and fact IDs. Generate topic-based detailed notes from the same ledger. Preserve material conditions, unresolved issues, cancellations, limitations and questions in the ledger and relevant notes even when recap compression omits them. Project typed lists through W1. Use supported abstention codes and keep reason details in bounded diagnostics as appropriate. Any later prose attempt uses a distinct mode and cannot alter the ledger. [Evidence composer](../../src/persianasr/meeting_facts.py#L274) · [Experimental synthesis](../../src/persianasr/meeting_synthesis.py#L612) · [Derived W1 views](../../src/persianasr/meeting_intelligence_history.py#L258)

### F · Assemble, validate and commit

Create an `IntelligenceReport` with `SourceIdentity`, a new lineage, the next monotonic revision, server timestamps, immutable provider identity and actual generation mode. Generated reports begin at `needs_review`. Preserve the current metadata and duration authorities and derive evidence/navigation from the saved record. Add a narrow internal generated commit through the existing history model and atomic store. Leave the manual save endpoint's input unchanged. Under the lock, check run completion, coverage, resources, cancellation, current snapshot and both report baselines. Reject reviewed replacement across formats and preserve existing versions. Explicit human review later binds to the exact saved report and source. Simulated output is for fixtures and qualification. [W1 provenance](../../src/persianasr/meeting_intelligence.py#L242) · [Canonical history](../../src/persianasr/meeting_intelligence_history.py#L160) · [W1 store](../../src/persianasr/studio_intelligence.py#L174)

## Failure and recovery

| Event | Transition and preservation |
|---|---|
| Invalid, nonconforming or truncated extraction | Reject the batch before admitting any of its candidates. If a bounded same-batch retry is implemented, validate all expected anchors again. On exhaustion fail the attempt with a stable reason. |
| Missing reference, changed quote or unsupported claim | Reject the invalid envelope or reference. A validly formed candidate lacking semantic support is abstained or rejected with a reason and accounted anchor. Preserve the distinction between literal validity and independent human evidence support. |
| Context overflow or incomplete chunk processing | Record unprocessed counts and bounded failure information. No partial source run becomes a historical or current report. Source/config-bound resume would require a separately designed contract. |
| Optional prose rejection with complete extraction | Allow a distinct evidence-composed result only after a complete grounded extraction, successful cleanup and qualified resources. Record prose rejection separately. Fail if no trustworthy complete report can be formed. |
| Disagreement, unclear owner/date or ASR corruption | Preserve conflict and uncertainty with evidence. Use W1 disputed states, null qualifiers and abstentions. Keep unidentified speakers and unavailable timestamps unknown. |
| Low or missing RAM, GPU gate failure, timeout, cancellation, process exit, transport failure or failed cleanup | Stop the owned process and mark failed or cancelled. Use explicit error categories. No retry/fallback bypasses a resource or runtime failure. |
| Source edit, concurrent history edit or reviewed report | Reject before commit when the captured fingerprint or either history baseline differs, or reviewed protection applies. A new explicit attempt captures the new baseline. |
| Validation, quota or replace failure | Preserve the previous report and review status. Check cancellation before the write under the commit boundary. Report committed only after the atomic append succeeds. |

Status runs from queued to running, then failed, cancelled or committed. A complete generated report is a saved draft pending human review. An incomplete attempt can retain counts, reason and intentionally retained isolated diagnostics. It cannot appear in W1 report history or W2's success view. The W2 manual recovery draft remains a human editing feature. The first slice has no generated preview or resume API. [Current worker states](../../src/persianasr/studio_meeting_service.py#L51) · [Atomic store](../../src/persianasr/studio_storage.py#L172)

## Trust boundary

Treat transcripts as untrusted data throughout. Only trusted application code chooses prompt roles, output schema, command arguments, executable, model, host, credentials, paths, timeout and policy. Use the authenticated loopback adapter and pinned artifacts. Provide no tool dispatch, model-controlled file/URL/command inputs or externally supplied prompt roles. Preserve original evidence in storage. Verify how the real applied template and tokenizer treat unexpected role-marker text using synthetic cases. Operational isolation and schema/evidence checks enforce the boundary alongside prompt guidance. [Local HTTP and process](../../src/persianasr/meeting_local.py#L128) · [Template](../../src/persianasr/meeting_local.py#L366)

Default diagnostics stay off. Return allowlisted counts, progress, resource measurements and stable reasons in Studio status. The current opt-in path passes provider metrics that can carry raw labels, draft/audit content and validation records, and optional diagnostic files retain raw materials. Constrain the new path before native Studio integration. Keep authorized qualification material local, bounded, isolated and private. [Current provider metrics](../../src/persianasr/meeting_facts.py#L462) · [Studio worker status](../../src/persianasr/studio_meeting_service.py#L72)
