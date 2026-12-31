# PersianASR W3.2 Deterministic Canonical Adapter

The adapter converts complete, typed evidence outcomes into an in-memory W1 `IntelligenceRecord`. It reuses the existing source identity, evidence and report validators. The transformation runs on synthetic fixtures without an inference runtime or a Studio write path. Production generation remains disabled. [W3.1 plan](W3_IMPLEMENTATION_PLAN.md) · [Acceptance result](W3_2_ACCEPTANCE.json)

## Inputs and outputs

| Input | Rule |
|---|---|
| `AnalysisInput` | The caller supplies the authoritative snapshot obtained from the existing canonical preparation boundary. The adapter validates it as W1 `Snapshot` and recomputes `SourceIdentity`. IDs, exact region text, timestamps, original transcript digest and draft revision are preserved. A legacy reconstructed transcript is the caller's responsibility to exclude when applying the canonical admission rules. |
| `EvidenceExtraction` | The internal result contains the captured W1 `SourceIdentity`, one or more batches of per-region outcomes, and a W1 `PresentationWrite`. Each batch declares its owned outcomes and permitted context IDs. Each outcome accounts for one anchor with zero or more W1 `Fact` values, a W1 abstention, both, or an explicit empty disposition for a processed region. The adapter requires ownership exactly once for every source region. A context reference alone earns no coverage. |
| `Overview` | The caller supplies trusted meeting metadata and any existing context fact references. Explicit nulls remain null. A date comes from explicit meeting metadata. Duration comes from verified audio metadata when available. The adapter neither consults a clock for the meeting date nor derives duration from the final timestamp. |
| Provider, report identity and time | The caller supplies the actual `ProviderIdentity`, report UUID, revision and UTC creation time. The output is a new report with the supplied time in both timestamp fields and review status `needs_review`. The test provider is labeled simulated. |
| Output | Returns the existing `IntelligenceRecord(source_snapshot, report)`. W1 `IntelligenceReport` and record validation apply to every successful assembly. No successful result comes from a failed or incomplete extraction. The adapter returns the record before any persistence or concurrency decision. |

The internal fixture shape reuses canonical types and adds batch ownership. It does not expand the published W1 schema. When consuming JSON, use `EvidenceExtraction.from_json` to reuse strict parsing, including rejection of duplicate JSON keys. [Adapter types and assembly](../../src/persianasr/meeting_adapter.py) · [Source types](../../src/persianasr/meeting.py#L16) · [W1 types](../../src/persianasr/meeting_intelligence.py) · [Canonical admission](../../src/persianasr/studio_intelligence.py#L99)

## Mapping and preservation

| Material | W1 projection |
|---|---|
| Grounded findings | Preserve fact IDs, text, types, states, relations and qualifiers. The adapter sorts facts by the earliest support region and then ID, and citations by region position, quote and role. W1 validates predecessor, cancellation and answer relationships. An explicit conflict between two active decisions fails assembly. |
| Evidence | Each fact cites its owned anchor as support. All references must be within the batch's owned or allowed context IDs, then match the exact snapshot substring. W1 validates qualifier references as members of the parent's evidence set. Canonical read projections continue to derive timestamps from the saved snapshot and audio checks. |
| Decisions, actions and questions | W1 derives current, conditional, historical, unresolved, committed and open views from the ledger. A conditional trigger survives as a qualifier, and a resolved question keeps its answering relation. Nullable owner and deadline stay unknown when absent. Literal due wording, including relative dates, is preserved with the supplied normalized date or null. |
| Executive recap | Preserve supplied recap lines only when they equal the cited fact text joined with newlines in declared order. If a condition is absent from its fact wording, the condition text must also appear as the next line. A missing recap remains empty. The adapter neither writes new prose nor turns a previous free-prose summary into evidence-composed output. |
| Detailed notes and topics | Preserve supplied topic titles and their linked facts with canonical source ordering. Missing topic headings remain absent. Facts remain available in the report ledger even when they have no topic. |
| Quality | Explicit, grounded region-level abstentions survive with their W1 codes and IDs. An anchor can be fully processed and still carry an abstention. A reported `incomplete_coverage` status or absent owned anchor blocks assembly. Empty reports require at least one grounded fact or explicit abstention to avoid returning a contentless success. |

The two Persian fixtures reuse the source text, semantic facts, relations and topic headings of the approved W1 examples. They use separate explicit batch boundaries and evidence-composed recap lines made from supplied fact wording. They exercise split approval and revision, conditional state, cancellation, disputed evidence, an open and a resolved question, untimed evidence, nullable qualifiers and a grounded abstention. Fixed IDs and times make replay deterministic. [Positive fixtures](../../tests/fixtures/meeting-adapter-positive.fa.json) · [Approved examples](PERSIAN_SEMANTIC_EXAMPLES.md) · [Projection logic](../../src/persianasr/meeting_intelligence_history.py#L258)

### Existing legacy extraction

`from_legacy` accepts the actual `AnalysisContent` / `FactFinding` types and returns the same internal extraction input used by the assembler. Because bare `AnalysisContent` has no source identity or processed-region receipt, the caller supplies both explicitly. The bridge verifies legacy references and conservatively projects supported extractive discussion, proposal, completion or explicit no-decision findings. Completion and no-decision text retain their literal wording as discussion. Legacy topic and recap claims require exact finding matches. A summary needs an exact sequence of those evidenced lines. Legacy rule/classifier annotations remain in the original input and have no W1 fields.

Legacy decision/task, tentative/uncertain, supersession and unresolved findings need an independently typed outcome. Free-prose or fallback variants, unlinked prose, general warning strings and persisted legacy `MeetingReport` migration fail explicitly. A mismatched legacy report identity fails before the migration check. The existing evidence-first provider usually emits information such as boilerplate warnings, legacy lifecycle labels or recap composition that this restricted bridge rejects. W3.2 therefore does not route that provider's complete output directly to W1. The typed fixtures exercise the richer path expected of the future extraction seam. [Legacy types](../../src/persianasr/meeting.py#L88) · [Current legacy composer](../../src/persianasr/meeting_facts.py#L203) · [Bridge](../../src/persianasr/meeting_adapter.py#L249)

## Failure behavior

| Code | Examples |
|---|---|
| `malformed_extraction` | Invalid JSON/shape, omitted required nullable key, incompatible fact state, repeated fact ID or a batch that declares an anchor as its own context. |
| `source_mismatch` | Invalid canonical snapshot, changed source fingerprint or draft revision, foreign transcript or batch source ID. |
| `incomplete_coverage` | Missing or multiply owned region, or a reported incomplete extraction. |
| `invalid_evidence` | Wrong literal quote, unsupported anchor association, or a citation or abstention outside batch scope. |
| `missing_content` | A report references a missing fact, or the request has no grounded facts or abstentions. |
| `unsupported_mapping` | The input is outside the supported legacy or composed presentation rules, or the assembled report violates W1 invariants such as its lifecycle or temporal constraints. |

The typed exception supplies a stable code and a bounded message. There are no file writes on either success or failure. The integration test alone seeds the synthetic canonical sidecar with the existing atomic store. It restarts Studio, reads through the same endpoint as the W2 workspace, verifies timed and untimed evidence, then changes the source and proves the historical endpoint still returns the original region. It also checks that legacy POST generation returns 503 under default configuration. [Studio integration test](../../tests/integration/test_studio_meeting_adapter.py) · [Production read path](../../src/persianasr/studio_intelligence.py#L126)

## Acceptance results

**W3.2 · PASS for structural adaptation.**

| Check | Result |
|---|---|
| Focused W3.2 Python | 40 passed, zero failed, skipped or deselected. Includes both Persian fixtures, 22 invalid fixture variants and one Studio integration test. |
| Full feasible Python | 818 passed, zero failed, two skipped and two deselected. Both media tests skipped because FFmpeg and ffprobe were unavailable. The opt-in GPU and pretrained Persian tests were deselected. |
| Studio JavaScript | 138 passed in seven suites, zero failed, skipped or cancelled. |
| Static checks | CI-scope Ruff lint and format, installed dependency consistency and Git whitespace checks passed. |

The integration test uses a short synthetic WAV and a simulated transcription backend. It exercises the production HTTP read contract. This phase used no browser rerun or native meeting inference. [Unit tests](../../tests/unit/test_meeting_adapter.py) · [Negative fixtures](../../tests/fixtures/meeting-adapter-negative.json) · [Exact test results](W3_2_ACCEPTANCE.json)

## Remaining work

Structural acceptance verifies exact provenance and valid typed relationships. The adapter trusts a typed upstream classification. It cannot detect an unlabeled semantic contradiction, establish whether a commitment was actually made, attribute an implicit speaker, or prove that correctly quoted text entails a proposition. Independent Persian review, native runtime performance and resource qualification remain separate gates. [Semantic acceptance plan](W3_SEMANTIC_ACCEPTANCE_PLAN.md)

The smallest next task is W3.3's fake-server replay of the existing local provider boundary. Feed compact structured responses with explicit owned-anchor coverage and verify that a missing slot, foreign context reference, truncated JSON or resource failure returns no canonical record. Native qualification with the pinned adapter follows that deterministic path, with the current memory floor and production disablement in force. [W3 implementation sequence](W3_IMPLEMENTATION_PLAN.md)
