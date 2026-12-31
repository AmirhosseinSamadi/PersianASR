# W3.6 reviewed meeting synthesis plan

W3.6 begins after P1 application acceptance. Its smallest slice renders an evidence-composed executive summary and detailed report from one approved W1.1 revision. Generation is an explicit user action. This milestone defines the plan only.

## Input and eligibility

Resolve the exact selected report revision, report ID, source fingerprint and saved snapshot. Require a reviewed W1.1 revision, replay its finding events, and take only findings that are both active and individually accepted in that revision. Accepted findings retain machine or human attribution, and corrected findings refer to the human replacement. Exclude rejected and replaced originals, pending findings, and unrelated evidence. Legacy whole-report approval is historical and supplies no eligible per-finding review state. A historical generated summary visibly identifies its source revision and freshness.

## Report sections

| Section | Source and behavior |
|---|---|
| Executive Summary | Brief Persian account of the accepted conclusions and next steps, with supporting citations per statement. Explicitly identify unresolved conditions or material open questions. An empty eligible finding set produces an empty state. |
| Detailed Meeting Report | Source-ordered, typed account preserving modality, accepted qualifiers and provenance. Cite exact authorized regions and display uncertainty where the approved material contains it. |
| Topic Notes | Use approved fact references from existing topics. Show eligible findings outside those topics separately. Topic headings never serve as evidence or create new claims. |
| Decision Overview | Present confirmed, conditional, disputed and historical decisions using existing semantic states. Changes, cancellations or conflicts retain their authorized relationships and are clearly labeled. |
| Action Item Overview | Include accepted commitments with their exact supported owners, deadlines and conditions. Render unavailable values as unknown. Do not promote requests, suggestions or predictions into commitments. |
| Unresolved Questions | Include accepted open questions. Keep resolved questions and any answers under historical or detailed context as appropriate. |

## Delivery order

1. Implement a deterministic selector and typed composition. Bind each output segment to one or more eligible finding IDs and authorized literal evidence. Preserve conditions, chronology and qualifiers. Keep original recap prose out of the eligible claim set.
2. Render the six sections in Cobalt Precision using existing report and evidence navigation patterns. Handle empty sections and older revisions explicitly. A stale source enables historical viewing and disables current-source jumps. A missing WAV leaves exact text available.
3. If persistence is needed, version the derivative separately against its report revision and fingerprint. An update creates a new derivative. A user confirms the result before it is exported as reviewed. An existing newer report or derivative cannot be overwritten by a stale session.
4. Verify with synthetic fixtures and eligible archived content. Test rejection, replacement, contradictory evidence, conditional decisions, rejected responsibility, unknown dates, answered questions, stale fingerprints, fabricated references and preservation across restart. Gate on zero unsupported published claims in the frozen scope and human source verification of the composed text. Structural validation alone demonstrates traceability.

The implementation starts with deterministic rendering and uses the existing offline Studio. A later model-based composer would need separate approval and semantic evidence before use. The W3.9 benchmark verdict and native resource limits continue to apply. [W1.1 review contract](W1_1_CANONICAL_CONTRACT.md) · [P1 workflow](P1_HUMAN_ASSISTED_MVP.md)
