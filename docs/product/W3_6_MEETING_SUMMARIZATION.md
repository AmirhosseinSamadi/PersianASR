# W3.6 reviewed meeting summarization

**Verdict · Pass for the controlled, offline, single-user Studio.** W3.6 adds **گزارش ترکیبی** to Cobalt Precision Studio. It composes a Persian executive summary, detailed report, topic notes, decision and action overviews, and unresolved questions. The workflow uses an approved W1.1 report, an explicit summary action, a separate review of the composed version, and a UTF-8 Markdown download with source citations. [Approved implementation plan](W3_6_IMPLEMENTATION_PLAN.md) · [Acceptance record](W3_6_ACCEPTANCE.json)

## What users do

1. Review the meeting findings in **مرور جلسه**. Accept or reject suggestions, correct mistakes, and finalize the canonical report.
2. Open **گزارش ترکیبی** and choose **ترکیب گزارش**. Studio displays the draft and the report, transcript and composition revision numbers.
3. Inspect the citations in the existing evidence inspector. A timed finding citation can seek matching audio. Topic excerpts show their exact source text in the same inspector and are text-only.
4. Choose **بازبینی ترکیب** after checking the content and evidence. Explicitly confirm that version, then use **دریافت گزارش فارسی**.
5. After the underlying report changes, review and finalize the new report before regenerating. Earlier drafts and reviewed compositions are accessible through the report and composition histories.

## How content is grounded

| Section | Effective input and behavior |
|---|---|
| Executive summary | Up to six approved statements, using typed Persian wording. Selects highlights across decisions, conditions, actions, open questions and relevant discussion. Conditions and uncertainty retain their original scope. |
| Detailed report | Every active accepted finding in canonical source order. The text identifies semantic state, qualifiers and authorship. Typed relationships include citations from both ends of the link. |
| Topic notes | Uses the existing authored W1.1 topic titles and approved fact membership. Uncategorized findings have a separate group. Authorized transcript excerpts are labeled **گزیدهٔ متن جلسه** and do not enter the accepted ledger. |
| Decision overview | All accepted decision records with their preserved active, conditional, disputed, superseded or cancelled status. |
| Action overview | Accepted commitments with the original condition, owner and due phrase. Missing values are shown as **نامشخص**. |
| Unresolved questions | Accepted questions whose saved state is open. Resolved questions remain available in the detailed report. |

The composer replays the finding review history for the selected approved revision. Each factual statement points to one or more accepted finding IDs and their exact source regions. Rejected and replaced findings have no path into the effective ledger. Earlier recap prose is excluded. Context selection excludes cited regions of retired and typed consequential findings, regions with abstentions, and passages marked as questions. Context is always reproduced literally from the saved authorized snapshot. An empty approved ledger produces explicit empty sections. [Composer](../../src/persianasr/meeting_reviewed_summary.py) · [Finding review contract](W1_1_CANONICAL_CONTRACT.md)

The normal Studio action composes the report deterministically. The isolated native acceptance entry point uses the existing llama.cpp chat template, context checks and constrained JSON completion to select one supplied excerpt index per bounded chunk. Each chunk has at most four excerpts and 1,000 excerpt characters. A report offers at most 96 contextual excerpts. This bound applies to context selection. The detailed report includes all approved findings. A local scope check verifies each index before resolving it to an exact source excerpt. The assembled text and evidence remain separately reviewable. [Bounded native selection](../../src/persianasr/meeting_summary_selection.py) · [Isolated runner](../../tests/browser/w36_acceptance.py)

## Revision and persistence contract

The summary is a derivative in `meeting-reviewed-summary.v1.json`. Its version records the report ID and revision, complete source identity, template version, selected source regions, method, optional native model identity, and a SHA-256 fingerprint of the composed document. The optional `review_of` points to the exact previous draft. Approval appends an identical document version with its own local timestamp. Each read and export rebinds the derivative to the exact approved report and verifies the composed document fingerprint. A future template revision must preserve the version 1 renderer for existing summaries.

| Studio endpoint | Contract |
|---|---|
| `GET /api/jobs/{id}/meeting-reviewed-summary` | Selects the current report. `?revision=N` reads that report revision and its latest composition. `?summary=N` reads a specific immutable composition. The response exposes source freshness, historical status, eligible actions, composition history and reviewable text. |
| `PUT /api/jobs/{id}/meeting-reviewed-summary` | Accepts `generate` or `review` with expected report revision, expected source fingerprint and expected summary head revision. Review requires explicit acknowledgment. The public route uses deterministic composition. |
| `GET /api/jobs/{id}/meeting-reviewed-summary-export?summary=N` | Exports a reviewed composition and its literal evidence appendix. Drafts are ineligible. A historical export identifies the saved revision. |

The Studio lock and existing bounded atomic store protect the append. A source change, newer report, or concurrent composition causes a 409 conflict for writes. A newer draft report invalidates the current composition and blocks regeneration until that report is approved. A failure during replace preserves the prior summary. W1.1 report files, schemas, worker admission and finalized history retain their existing contract. [Derivative persistence](../../src/persianasr/studio_reviewed_summary.py) · [History schema](../meeting-reviewed-summary-v1-history.schema.json) · [Write schema](../meeting-reviewed-summary-v1-write.schema.json)

## Acceptance evidence

The isolated acceptance fixture has 36 synthetic Persian regions across three authored topics. It contains an explicit rejected proposal, a conditional decision, a conditional action, known and unknown qualifiers, open questions, and a source limitation. The pinned Qwen3-4B model selected source excerpts over eight bounded chunks at the existing 4,096 context on the RTX 3050. Chrome reviewed and exported the result, added a new question through P1, finalized the new report, regenerated the derivative and reopened the older reviewed version. Restart reopened both summaries. The original approved W1.1 record and source snapshot were compared exactly with the saved artifacts. [Frozen fixture and runtime pins](../../outputs/w3_6-2026-12-07-verified/qualified-input.json) · [Native responses](../../outputs/w3_6-2026-12-07-verified/native/native-responses.json) · [Browser receipt](../../outputs/w3_6-2026-12-07-verified/browser-acceptance.json)

| Check | Result |
|---|---|
| Native inference | Qwen3-4B Q4_K_M on llama.cpp b12244 with 37/37 CUDA layers. Eight of eight completions returned valid selections and ended without truncation. 2,336 input tokens and 48 output tokens. Native completion median 320.5 ms, maximum 359 ms. |
| Resource limits | Peak sampled GPU use 3,063 MiB against a 3,584 MiB limit. Minimum observed available physical RAM 4,454,653,952 bytes (4.15 GiB) against a 2 GiB floor. Runtime used loopback with `--offline`, exited and released GPU memory. |
| Source conformance | The original and regenerated samples contained 8 and 9 approved findings respectively. All 17 finding citations and 16 contextual excerpts matched their literal source. The rejected finding was absent and both document fingerprints verified. |
| Browser | Actual checkout Studio in Chrome. Six screenshots cover desktop, mobile emulation, review, regeneration, history and restart. Zero external page requests. The browser exercised the review controls and actual downloads on the synthetic fixture. |
| Regression | 908 default Python tests passed, with 11 deselected by repository opt-in markers. All 139 Studio JavaScript tests passed. Existing W2 A–L and P1 Chrome scenarios passed. |

[Resource and cleanup record](../../outputs/w3_6-2026-12-07-verified/native/result.json) · [Synthetic source conformance audit](../../outputs/w3_6-2026-12-07-verified/source-conformance.json) · [W3.6 API and persistence tests](../../tests/integration/test_studio_reviewed_summary.py)

- [Reviewed Persian sample with native-selected excerpts](../../outputs/w3_6-2026-12-07-verified/native-reviewed-report.fa.md)
- [Regenerated reviewed Persian sample](../../outputs/w3_6-2026-12-07-verified/regenerated-reviewed-report.fa.md)
- [Desktop executive summary and evidence](../../outputs/w3_6-2026-12-07-verified/w36-executive-evidence-1440x900.png) · [Mobile source drawer](../../outputs/w3_6-2026-12-07-verified/w36-mobile-context-390x844.png) · [Historical composition](../../outputs/w3_6-2026-12-07-verified/w36-history-1440x900.png)

## Remaining release blockers

- Independent Persian review and qualification on consented real ASR transcripts remain pending. The acceptance fixture provides controlled product evidence and the W3.9 candidate selection verdict stands. [W3.9 verdict](W3_9_ACCEPTANCE.json) · [Independent review protocol](../C1_2J_EVALUATION_PROTOCOL.md)
- Real long-meeting ingestion, playback, sustained RAM and commit behavior, physical mobile devices and a second-machine offline run remain outside this gate. The native run qualifies this bounded scenario on the existing laptop. [Release acceptance plan](RELEASE_1_ACCEPTANCE_PLAN.md)
- FFmpeg/ffprobe coverage, the CI suite selection, distribution dependency provenance and sensitive artifact hygiene remain release work. Ordinary model generation still requires separate activation approval. [Technical audit](../P0_4_TECHNICAL_AUDIT.md)
