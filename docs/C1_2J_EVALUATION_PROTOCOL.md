# C1.2J — Independent Persian quality evaluation

Date: 2026-11-16. Repository: `D:\PersianASR`.

**Workflow prepared; independent human evaluation is pending. Production generation remains
disabled.** No ASR/LLM inference code, model, runtime, resource threshold, Live, diarization,
historical transcript, report or prior review response is changed by this phase. No model
inference, new recording collection, cloud service or dependency installation is required.

## 1. Frozen evidence and scope

The selected data are C1.2I's **final scoped** outputs, not its rejected broader candidate,
baseline outputs or agent-edited Studio persistence reports. Read I's report/status, source
fixtures, `baseline/cases.json`, final scoped native outputs and latest reviewer package.
The 26 cases comprise nine original, ten previous held-out and seven decision-consistency
cases. All **354 transcript regions**, including the 242-region long case, remain intact.

Automatic provenance is **17 accepted model drafts / 9 conservative outputs**. Those labels
are not human accuracy judgments. A conservative report is included in output-quality review
but cannot become evidence of successful LLM summarization merely by receiving a good rating.
The set contains 25 synthetic/paraphrased cases and one historical single-speaker software-test
ASR transcript. It is not a representative sample of real multi-person meetings. No audio is
distributed with this fixed 26-case review.

The package builder copies every selected original native-result JSON byte-for-byte into
`coordinator/originals/` and records SHA-256 hashes. Original source wording and model text are
unchanged. Reviewer IDs and region IDs are presentation aliases; the reversible mapping is
coordinator-only. Final displayed summary text is separately retained verbatim. Omitted
automatic warnings/status fields remain available in the original archive, not in reviewer
judgments. The complete eight-dimension rubric and response schema are versioned independently
of the inference pipeline.

## 2. Files and offline operation

Package root: `external-assets/diagnostics/c12j/package/`.

| Location | Purpose |
|---|---|
| `reviewer-A/index.html` | Self-contained Persian interface for reviewer A |
| `reviewer-B/index.html` | Separate interface and record for reviewer B |
| `adjudicator/index.html` | Initially blank human resolution form |
| Each role's `response.blank.json` | Blank, assigned record; no ratings, matches, claims or errors filled |
| `response.schema.json` | JSON Schema 2020-12 for machine-readable responses |
| `راهنمای-داوری.fa.md` | Persian instructions copied into each role folder |
| `coordinator/dataset.json` | Frozen blinded presentation and case digests |
| `coordinator/case-map.json` | Original identities, aliases and automatic output groups; do not distribute |
| `coordinator/originals/` | Original unedited native records, including raw rejected output |
| `coordinator/manifest.json` | Dataset, mapping and source-file integrity metadata |

Give each reviewer **only their own role folder**. Keep coordinator files, existing I
annotations and the other reviewer's records separate until independent review is locked.
Open `index.html` directly in a current browser. All scripts/styles/data are embedded; there
are no fonts, libraries, analytics, remote schema lookups, inference calls or network requests.
CSP disallows connections and form submission. The `$schema` URL is an identifier, not a fetch.
Reviewers do not need Python or a running server. Browser storage is optional; JSON export is
the durable record. Download names include role and time; keep successive files rather than
overwriting records. Import verifies the package, dataset, case hashes, role and schema.

The optional loopback server used for software QA is not required for distribution. No HTTP
endpoint receives judgments; even when opened over localhost the interface exports a local file.

## 3. Independence, blinding and order

Recruit at least **two distinct Persian-speaking people** who did not develop/tune the system
or write its reference answers. Names, language competence and independence attestations are
blank until entered by the reviewers. Assigned role IDs A/B are administrative labels, not
proof of independence. The coordinator must verify identities and conflicts; software can
reject duplicate names but cannot authenticate independence.

Cases use opaque shared IDs and different reproducible display orders for A/B. Reviewers first
read the entire transcript and create their own current-decision, action and topic references.
An explicit source-first confirmation reveals the report. References are locked during report
review; reopening them records that they were revised after exposure. No agent-authored
reference annotations, automatic acceptance labels, model audit verdicts or expected answers
are supplied to reviewers.

The final report is clearly labeled **unedited automatic-path output**, while captured raw
model attempts are a separate view available only after the case's initial human submission.
Raw viewing and reopening after viewing are recorded. Export a primary response before opening
raw attempts; keep any corrected version separately. The coordinator should retain both and
identify which version is used for the primary analysis before unblinding groups.

Blinding is practical, not absolute: a conservative quotation or an incomplete raw proposal
may reveal its likely mechanism. No claim of cryptographic or complete double blinding is made.
Agreement and group comparisons must state the raw-exposure/reopening counts. Reviewers work
independently and do not discuss scored cases until both records are locked. Practice with
separate unscored examples, never use this benchmark's machine answers as training gold.

## 4. Human dimensions and scale

Use [the Persian reviewer guide](C1_2J_REVIEWER_GUIDE.fa.md). Each case has eight independent
ratings: factual correctness; topic coverage; decision correctness; action correctness; owner
and deadline correctness; evidence relevance; completeness; Persian readability/coherence.

Common anchored scale:

- **5:** no material error in this dimension.
- **4:** minor correction; meaning and important information remain sound.
- **3:** substantial revision needed.
- **2:** major defects affecting trust or use.
- **1:** unusable/unreliable in this dimension.
- **Cannot assess:** null score with an explicit human reason, never zero or silently correct.

Coverage asks whether independently identified topics appear. Completeness asks whether material
decisions, actions, conditions, uncertainty and required detail survive. Readability is separate
from truth. Missing speaker identity in an undiarized source is not permission to guess an owner.
An empty decision list is correct when the source has no current decisions; it is not automatically
an error. A faithfully quoted unresolved source contradiction is not itself a fabricated conclusion.

Record each specific error with source/output locations, a description, category and severity:

- **Critical:** fabricated current decision, materially wrong owner, unsupported/wrong deadline,
  contradictory conclusion that changes the meeting outcome. These types cannot be downgraded
  by a high average score. A typographic name correction that does not change identity belongs
  in the appropriate minor-writing category, not a material wrong-owner finding.
- **Major:** other material unsupported statements, important omissions or evidence failures
  requiring substantial correction.
- **Minor:** limited wording, formatting or repetition issues without material meaning change.

The reviewer chooses the findings. The software checks consistency and required fields; it does
not infer errors or assign ratings. Empty error inventories require explicit confirmation before
they can count as zero human-observed errors. Count an underlying error once and list all affected
locations; do not double-count the same defect simply because it appears in multiple sections.

## 5. Reference and matching rules

Each reviewer independently lists **current** approved decisions and explicit future actions,
with source IDs. Canceled approvals remain history; conditional, tentative, unapproved and
unresolved alternatives must not be treated as unconditional consensus. For actions, a blank
owner/deadline means the reviewer has confirmed it is not specified. Reference topics carry
human-selected essential/secondary importance. No reference text or count is prefilled.

Report anchors E/T/D/A identify displayed locations, not semantic claims. Match each report
decision/action to at most one human reference. A reference cannot give two output items credit.
An action is correct only when its work, owner and deadline agree, including correctly unknown
values; a material owner/deadline error must also have a critical error entry. Incorrect and
uncertain classifications require explanations. Absence of a report item matching a human
reference is a missing item, even if no automatic item row exists.

Reviewers manually inventory all unique factual propositions across the entire displayed report.
Split multi-fact sentences and count repeated meanings only once, even across summary and tables.
Every claim has a report location and a supported/unsupported/uncertain judgment. Supported claims
need source references; unsupported/uncertain claims need explanations. Identical duplicated claim
text is rejected, but semantic deduplication remains a human responsibility. An empty inventory
requires an explicit explanation and confirmation.

## 6. Analysis definitions and missing-data handling

`scripts/analyze_meeting_independent_review.py` validates schema plus dataset/role/case identity,
one-to-one matches, source/output references, source-first confirmation, timestamps, severity
rules and submission completeness. Incomplete saved forms are allowed, but only submitted cases
contribute judgments. It never edits response files or fills missing judgments.

For each reviewer separately, using their own source references:

- **Decision/action precision:** TP / (TP + FP); recall: TP / (TP + FN). TP is a correct one-to-one
  match, FP an incorrect output item, FN an unmatched reference when item judgments are resolved.
  Micro counts aggregate eligible cases; zero denominators are null, not perfect scores. Any
  unresolved item makes that primary precision/recall null; known counts remain visible.
- **Unsupported frequency:** unsupported unique claims / all inventoried unique claims.
  If any support is uncertain, the primary rate is null and bounds are reported: U/N through
  (U + uncertain)/N. No claims yields null. Denominators from different reviewers are not pooled.
- **Topic coverage:** human essential topics have weight 2, secondary topics weight 1; yes/partial/no
  receive 1/0.5/0. Uncertainty makes the primary coverage null with bounds. Essential full coverage
  is separately reported; partial does not satisfy full essential coverage.
- **Critical errors:** count human-confirmed events per reviewer or adjudicator, with category/severity
  breakdown. No completed records means null, not zero. Do not add A/B counts as if they were unique events.
- **Agreement:** exact agreement and quadratic-weighted Cohen's kappa for 1–5 ratings; nominal Cohen's
  kappa for shared decision/action item verdicts and critical-error presence. At least **10 paired
  assessed observations** are required for each statistic; counts and reasons remain visible below
  that threshold. Cannot-assess ratings are excluded pairwise with denominators disclosed. Constant
  identical marginals yield undefined kappa, not fabricated 1.0; exact agreement can still be 100%.

Independent reference IDs/wording may differ. The script does not invent semantic agreement between
those inventories; they require human alignment. Ratings are ordinal; means are descriptive convenience,
not interval-scale proof. Report denominators and distributions with small samples. Related paraphrases
are not statistically independent observations; no population accuracy or significance is claimed.

Accepted-draft versus conservative-output human comparisons are released **only after both reviewers
have submitted all 26 cases**. They remain separate per reviewer (and later adjudication), with automatic
labels kept as provenance. The groups contain different cases and difficulties; differences are
descriptive, not causal evidence about the fallback mechanism. A good conservative report is not a
successful model-generated summary. Automatic I metrics and human metrics occupy separate output fields.

## 7. Disagreement resolution

After both independent records are locked, the coordinator runs analysis and shares the disagreement
queue plus the source and two records with a third named Persian-speaking adjudicator independent of
development. The queue flags rating differences and critical-presence differences; **all cases** still
require reference alignment/confirmation, including cases with identical ratings. The software does not
average A/B into a reference or copy their answers into the adjudicator's blank form.

The adjudicator records source-based final references, item/claim judgments, ratings and a written
resolution rationale for each case. Preserve A/B originals, primary exports, corrections and the
adjudicated record separately. A confirmed error in this frozen report remains an error; discussion
does not repair the report. Any later corrected report requires a new frozen evaluation, not alteration
of historical outputs. Self-attestation and names are not a substitute for coordinator verification.

## 8. Running and collecting reviews

From `D:\PersianASR`, with the existing environment only:

```powershell
# Rebuild only into a NEW directory; existing packages are refused.
.venv312/Scripts/python.exe -m scripts.prepare_meeting_independent_review --output external-assets/diagnostics/c12j/package-repeat-unique

# Current pending state from the untouched blank A/B forms:
.venv312/Scripts/python.exe -m scripts.analyze_meeting_independent_review --package external-assets/diagnostics/c12j/package --reviewer-a external-assets/diagnostics/c12j/package/reviewer-A/response.blank.json --reviewer-b external-assets/diagnostics/c12j/package/reviewer-B/response.blank.json --output external-assets/diagnostics/c12j/pending-repeat-unique.json

# After ACTUAL reviewers return files, retain them under new names, then:
.venv312/Scripts/python.exe -m scripts.analyze_meeting_independent_review --package external-assets/diagnostics/c12j/package --reviewer-a path/to/real-A.json --reviewer-b path/to/real-B.json --output path/to/new-analysis.json

# After actual human adjudication, add:
# --adjudication path/to/real-adjudication.json
```

Output paths must be new; analysis refuses overwriting files. A/B files cannot be swapped, mixed with
another package, duplicated or replaced by synthetic software-test records. Keep coordinator-only
outputs out of reviewer folders. Read the JSON Schema plus cross-field validation requirements in
this protocol; the schema alone cannot express source binding, one-to-one matches or independence.
No analysis command contacts a model or changes production configuration.

## 9. Proposed preregistered human acceptance criteria

These are **recommended evaluation thresholds**, documented before real judgments, not a claim of
user approval or current passing quality. The script reports an advisory gate; it never enables production.

1. Two independent complete 26-case records, verified identities/roles, and complete human adjudication
   with source-based references and rationales. Resolve ambiguity; do not fill it with AI judgments.
2. Zero adjudicated critical errors; no material fabricated decision, wrong owner, unsupported deadline
   or contradictory conclusion. Scores cannot compensate for critical errors.
3. Adjudicated micro decision and action precision **and** recall each at least **0.95**; undefined or
   uncertain denominators remain pending, never treated as passing.
4. Unsupported unique-claim frequency at most **0.01**, essential-topic full coverage **1.00**, weighted
   coverage at least **0.90**, and each dimension in each case at least **4/5**. Cannot-assess remains a
   blocker rather than being silently scored.
5. Each rating dimension has sufficient paired judgments and weighted kappa at least **0.60**, or exact
   100% agreement with explicitly undefined constant-marginal kappa. Agreement is not truth; independent
   source adjudication remains required.

These conditions do not waive existing technical gates. C1.2I still has conservative fallbacks, including
long/real-ASR synthesis and conditional/conflict cases. Human approval of fallback text does not establish
model-synthesis acceptance. Production needs its existing native-generation, factual, reviewed-report,
ASR exclusion and resource requirements, including **minimum 2 GiB available physical RAM**, unchanged.
This phase does not repeat inference or upgrade G's conditional memory finding to unconditional feasibility.

## 10. Separate protocol for consented real Persian meetings

Prepare and run this later only with participants' informed authorization and an agreed local custodian:

1. **Consent and handling:** record who authorized recording, transcription, report generation and
   evaluation; permitted reviewers/use, storage/access, retention and withdrawal procedure. Use local
   pseudonymous meeting IDs, keep the identity/consent key separate, and do not place sensitive audio
   or personal details in Git or reviewer filenames. No new audio is collected in J.
2. **Sampling:** cover relevant dialects, speaking rates, room/microphone conditions, meeting lengths,
   number of speakers and overlap. Predeclare selection and exclusions. Keep a held-out real-meeting set
   independent of prompt tuning. One historical software monologue cannot stand in for this population.
3. **Audio quality:** record duration, channels, sample rate, clipping/dropouts, background noise,
   reverberation, overlap and subjective intelligibility with timestamps. Do not invent SNR values.
   Flag unintelligible spans; retain original audio and any derived copy separately with hashes.
4. **Reference transcript:** two humans listen independently, retain negation, conditions, numbers,
   names/deadlines and uncertainty, then adjudicate disagreements against the audio. Keep verbatim and
   any normalized transcript separately; document Persian/Arabic character, diacritic, numeral and ZWNJ
   normalization before scoring. Never use ASR output or agent-edited reports as the reference.
5. **ASR errors:** align reference versus ASR and record substitutions, deletions and insertions, with
   special tags for decisions, owners, deadlines, negation and amounts. If reporting WER, use
   (substitutions + deletions + insertions) / reference-word count under the declared tokenization;
   declare CER normalization similarly. Preserve raw/normalized scores and unscorable spans separately.
6. **Multi-speaker limits:** diarization is **not implemented**. Do not infer named owners from voices,
   turn order or confidence. Human time/speaker labels, if consented and sufficiently certain, are
   separate reference annotations, not claimed software output. Overlap and unknown identity stay explicit.
7. **Meeting truth:** humans annotate current/superseded/canceled/conditional decisions and actions from
   audio plus adjudicated reference, with quotes/timestamps, explicit owners/deadlines and uncertainty.
   A later proposal is not a replacement without evidence; contradictory statements require conservative treatment.
8. **Report evaluation:** freeze ASR transcript, report, raw proposals and evidence. Run the same two-person
   independent review and adjudication. Score report fidelity to ASR **and** end-to-end fidelity to the
   human audio reference separately. A faithful summary of an ASR error is a source-fidelity success but
   can still be an end-to-end failure; attribute the stage rather than hiding it in one score.
9. **Technical record:** retain consented source fingerprints, software/model versions, parameters,
   source coverage, runtime/resource evidence, failure reasons and report revisions. ASR and LLM remain
   mutually exclusive under existing limits. Do not enable Live, diarization or production as part of evaluation.

## 11. Current status and validation

Software checks passed: **698 Python regression tests**, **126 JavaScript
regressions**, **26 focused evaluation-contract tests**, JavaScript syntax and Ruff. Optional
real-model/runtime/GPU/media tests were excluded; no checkpoints or native inference were loaded.
The arithmetic/record fixtures are explicitly synthetic software tests, not human judgments.

Browser QA used a separate two-case synthetic package: source-first entry, incomplete-submission
rejection, eight-dimension entry, item/reference matching, locking, JSON export/import, explicit
browser-store restore and wrong-reviewer rejection passed. The exported test record was validated
and normal human analysis rejected it. The screenshot is labeled a synthetic software test. The
tool's URL policy blocked direct `file://` preview; no alternate browser, policy change or indirect
workaround was attempted. Direct-file opening therefore remains unverified in this tool session;
the self-contained real packages were checked statically and do not use fetch or external assets.

Verified **745 existing file hashes with zero changes**, plus 19 earlier historical review artifacts.
All 26 archived native results are byte-identical to I, and all 354 source regions are preserved.
Each A/B/adjudication template has 26 pending cases and 208 null dimension scores; reference,
claim and error inventories remain empty. Three role-specific zip files contain only the four
offline reviewer files, not coordinator metadata. Existing source reports and review responses
were not overwritten. Raw checks/logs are under `external-assets/diagnostics/c12j/`.

Current analysis: `analysis-pending-final-release.json` reports A **0/26**, B **0/26**, no adjudicated
record, null human quality metrics and no accepted-versus-fallback human comparison. The
automatic 17/9 provenance count is stored separately from human results. Production is disabled.

All real reviewer slots are pending. No real submitted judgments, human precision/recall,
unsupported-claim frequency, topic-coverage score, critical-error count or agreement result exists yet.
The prepared package and software tests are not human validation. No subsequent development phase is started.
