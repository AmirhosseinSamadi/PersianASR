# PersianASR W3.8 Candidate Coverage and Classification Decoupling

**Guarded C1 improved development coverage while preserving precision. Fresh qualification failed.** The selected candidate delivered all 12 reports and reached 100% decision and action precision. Two third-person commitments were still outside the candidate inventory, leaving action recall at 88.9% against the 90% gate. [Machine-readable verdict](W3_8_ACCEPTANCE.json)

## Frozen C0 and failure attribution

The control is W3.7 Architecture C cycle 2. It uses task-specific labels, the W3.7 candidate inventory, focused condition and predecessor judgments, literal owner and due resolution, and the original worker and W1 validator. The W3.8 runner verifies the W3.7 selected configuration and every archived production and experiment hash before opening a synthetic job. C0 dispatches to the original extractor directly. C1, C2 and the oracle are process-local experimental entry points. The existing production route, W1 contracts, reviewed-report protection and W2 are untouched. [C0 freeze](../../outputs/w3_7-2026-12-02-qualification/freeze.json) · [W3.7 comparison](W3_7_ARCHITECTURE_COMPARISON.md) · [W3.7 verdict](W3_7_ACCEPTANCE.json) · [Local model inventory](W3_7_LOCAL_MODEL_FEASIBILITY.md)

The failed W3.7 qualification remains the baseline record. It delivered 8/8 reports, had 100% decision and action precision, 91.7% decision recall, 88.9% action recall, 30/30 exact citations and median source-to-readback time 9.34 seconds. The W3.7 holdout cases used below are now development material. [Archived W3.7 scores](../../outputs/w3_7-2026-12-02-qualification/assessment.json)

| Stage in the archived depot run | R02 collective acceptance | R04 third-person commitment |
|---|---|---|
| Segmentation | U04 retained the immediately preceding suggestion. U05 retained «همه با همین گزینه موافقیم ... از این پس» and its operative statement. U06 recorded no opposition. | U09 retained «پیمانه آشکارا پذیرفت که ...» and the due phrase. U10 retained the separate person «پیمان». |
| Candidate detection | The adoption matchers did not offer U05. The only decision target was U07, the unrelated explicit «قرار شد». | The first-person cue inventory did not offer U09. The action pass had zero targets and was skipped. |
| Context and native classification | U04–U06 were authorized and visible in the decision request. Its grammar only admitted a label for U07, which the model selected as a decision. | U09–U10 were visible as background in the decision and question passes. The model had no action output slot. |
| Verification and reconciliation | No condition or predecessor pass was triggered for the two classified findings. U05 never reached reconciliation. | U09 never reached verification, qualifier resolution or reconciliation. |
| W1 conversion and readback | Conversion succeeded. R03 decision and R05 question saved at revision 1. | Neither the commitment nor its qualifiers could be rejected by final validation because no action candidate arrived. |

These are positive candidate-generation omissions. The source and neighbors were intact. No relevant classifier label was removed after native output, and validation rejected neither finding. [Annotated depot source](../../outputs/w3_7-2026-12-02-qualification/d1-depot/source-reference.json) · [Raw requests and replies](../../outputs/w3_7-2026-12-02-qualification/d1-depot/chunk-record.json) · [Existing detector](../../scripts/w3_7_experimental.py) · [Reopened report](../../outputs/w3_7-2026-12-02-qualification/d1-depot/w2-revision-1.json)

## Ground-truth-assisted diagnostic

The oracle added ten explicitly sourced unit–task targets to three development cases. Six refer to known negatives, including an unaccepted suggestion, general necessity, tentative agreement, forecast, unaccepted assignment and a resolved dispute. Four refer to observed or adapted genuine conversational decisions and third-person commitments. The diagnostic runner replaced the offered-list function only. It sent the original full meeting context and existing task prompts, schema, native decoder and C0 reconciliation. Expected labels were available to the scorer only. The oracle judgments are measured on exact unit quotes. Its stored synthetic reports are excluded from native end-to-end comparison and qualification. [Candidate annotations](../../tests/fixtures/meeting-w3-8/development-controls.fa.json) · [Native oracle outputs](../../outputs/w3_8-2026-12-02-oracle)

The classifier accepted **4/4** valid targets and promoted **6/6** negatives. It used neither `none` nor `uncertain` on those negatives. In particular, it called both the initial depot suggestion and the later adoption decisions, and labeled a forecast and an unaccepted assignment as commitments. The recovered labels confirm that the original targets can be classified when offered; the negative results show that eligible candidates cannot safely be treated as facts. This is measured behavior of the pinned model and constrained interface together. A model-only effect would require the same offered list, prompts and grammar on a second model. [Oracle item-by-item results](../../outputs/w3_8-2026-12-02-oracle/assessment.json) · [Proposed comparable local-model study](W3_7_LOCAL_MODEL_FEASIBILITY.md)

## Paired development design

The three arms use eight identical development inputs. Six are observed W3.7 qualification cases covering explicit decisions, named and unnamed commitments, conditional decisions and actions, earlier supersession, open questions, a rejected proposal and an unresolved dispute. The two disclosed controlled adaptations add a collective decision across separate source regions and contrast it with tentative assent, a third-person prediction, a delegation without acceptance, a rejected proposal and explicit resolution of an earlier disagreement. Gold cases and exact annotations are frozen before the comparison. [Development adaptations and oracle criteria](../../tests/fixtures/meeting-w3-8/development-controls.fa.json)

| Arm | Candidate coverage and shared boundaries |
|---|---|
| C0 | Unchanged W3.7 task-specific Architecture C. The prior explicit adoption, commitment and question cues determine which units reach the classifier. |
| C1 | Keep baseline candidates. Add explicit collective assent tied to an operational choice, and bounded third-person responsibility language. For direct reference to «همین پیشنهاد» or equivalent, require one literal preceding proposal within three units and two source-region boundaries. The native classifier receives all source units. An accepted anaphoric decision can cite that exact proposal as additional support. |
| C2 | Offer every eligible bounded short-meeting unit across the three tasks. Keep the existing question, condition and lifecycle branches and compact uncertainty outcomes. Partition offers into at most 18 units per block and keep the whole short-meeting context in every pass. |

Both alternatives extend the existing source-value inventory for literal explicit third-person undertakings. The resolver still checks original authorization, quote uniqueness, role and original offsets. A name from a neighboring statement, a pronoun alone, an unaccepted assignment or an unconfirmed prediction supplies no owner. Explicit deadlines remain literal. Existing selective verification still handles conditions and supersession, with the original canonical evidence ledger and history validation. [Experimental candidate paths](../../scripts/w3_8_candidates.py) · [Native comparison runner](../../scripts/qualify_w3_8.py)

Candidate recall measures required findings whose task was offered at the reference primary region. Candidate burden counts unmatched unit–task offers, including extra offers at an already matched slot. These are conservative workload proxies when several units in a region concern one finding. Classification precision and recall use task type at the primary region before persistence. Their recall denominator includes only available candidates. Oracle discrimination is measured on exact units separately. End-to-end metrics additionally require exact canonical state, count all references from rejected reports as false negatives, and assess literal and supporting evidence separately. A same-region match does not establish semantic entailment.

Development selection requires at least one additional covered decision and action candidate, and at least one additional persisted correct decision and action. Both precisions must be at least 90% and at least C0's measured values. Delivery must be preserved, with zero unsupported active decisions, unmatched committed actions, critical findings, unsupported owners or invalid references. If both alternatives qualify, prefer fewer unmatched candidate offers, then fewer calls and lower readback latency. The fresh rules retain 12/12 delivery, zero critical semantics or unsupported active decisions, owners or invalid evidence, and separate decision/action precision and recall of at least 90%. The existing 95% release-quality objectives remain in force. [Frozen rule implementation](../../scripts/qualify_w3_8.py) · [Gate evaluator](../../scripts/assess_w3_8.py)

## Development cycle 1

| Arm | Covered D / A / Q | Unit–task offers | Unmatched offers | Classification precision D / A / Q | Classification recall given offer D / A / Q |
|---|---:|---:|---:|---:|---:|
| C0 | 10/12 · 6/8 · 8/8 | 25 | 1 | 100 · 100 · 88.9% | 100 · 100 · 100% |
| C1 | 12/12 · 8/8 · 8/8 | 31 | 3 | 100 · 80 · 88.9% | 100 · 100 · 100% |
| C2 | 12/12 · 8/8 · 8/8 | 327 | 299 | 11.5 · 7.5 · 8.3% | 100 · 100 · 75% |

| Arm | Saved | Decisions TP / FP / FN | Actions TP / FP / FN | Open questions TP / FP / FN | Unmatched active decisions | Unmatched committed actions |
|---|---:|---:|---:|---:|---:|---:|
| C0 | 8/8 | 10 / 0 / 2 | 6 / 0 / 2 | 8 / 1 / 0 | 0 | 0 |
| C1 | 8/8 | 12 / 0 / 0 | 8 / 2 / 0 | 8 / 1 / 0 | 0 | 2 |
| C2 | 8/8 | 9 / 88 / 3 | 8 / 99 / 0 | 6 / 66 / 2 | 87 | 98 |

| Arm | Calls (classification + verification) | Input / output tokens | Median source-to-readback | Lowest available RAM | Peak GPU | Exact evidence references |
|---|---:|---:|---:|---:|---:|---:|
| C0 | 20 + 2 | 21,684 / 245 | 9.26 s | 4,855,701,504 bytes | 3063 MiB | 26/26 |
| C1 | 24 + 2 | 24,927 / 273 | 9.86 s | 4,899,684,352 bytes | 3063 MiB | 34/34 |
| C2 | 24 + 2 | 28,347 / 1021 | 11.28 s | 4,932,063,232 bytes | 3063 MiB | 278/278 |

C1 recovered the two decision and two action misses, including cross-region proposal evidence and exact owner and due phrases. The two critical action false positives were the counterfactual forecast and unaccepted delegation. C2's exhaustive candidate offers reproduced the oracle's positive-label tendency at much higher volume. It had 31 pretagged critical errors, lost the supersession and did markedly worse at keeping questions. Valid storage and exact quotations coexisted with large semantic error counts. For C2, `unmatched` means the finding did not match a frozen required reference. Some may be duplicates or ambiguous and remain available for independent adjudication. [First cycle comparison](../../outputs/w3_8-2026-12-02-cycle-1/comparison.json) · [Failure checks](../../outputs/w3_8-2026-12-02-cycle-1/selection.json) · [Forecast and delegation report](../../outputs/w3_8-2026-12-02-development-c1/c1-depot-counterfactual/w2-revision-1.json)

Cycle 2 repeats only C1 on all eight paired inputs. The candidate generator, task prompts, native configuration, qualifier inventory and canonical validators stay fixed. A new action label must have a literal undertaking in the selected turn if C0 offered no action there. Forecast and assignment opportunities remain in the native diagnostic list, so classifier errors are still measurable. If the classifier accepts an action without the required witness, assembly records an abstention using the existing W1 contract. C2's results and the exact first-cycle scripts remain archived. [Cycle 1 source archive](../../outputs/w3_8-2026-12-02-development-c0/frozen-experiment/scripts/w3_8_candidates.py) · [Guard source](../../scripts/w3_8_candidates.py)

## Development cycle 2 and selection

| Case | C0 D / A / Q TP–FP–FN | Selected C1 D / A / Q TP–FP–FN |
|---|---|---|
| Depot | 1–0–1 · 0–0–1 · 1–0–0 | 2–0–0 · 1–0–0 · 1–0–0 |
| Film | 3–0–0 · 1–0–0 · 1–0–0 | 3–0–0 · 1–0–0 · 1–0–0 |
| Robotics | 1–0–0 · 1–0–0 · 1–0–0 | 1–0–0 · 1–0–0 · 1–0–0 |
| Supplies | 1–0–0 · 2–0–0 · 1–0–0 | 1–0–0 · 2–0–0 · 1–0–0 |
| Theatre | 2–0–0 · 1–0–0 · 1–1–0 | 2–0–0 · 1–0–0 · 1–1–0 |
| Swim | 1–0–0 · 1–0–0 · 1–0–0 | 1–0–0 · 1–0–0 · 1–0–0 |
| Depot dialogue adaptation | 0–0–1 · 0–0–1 · 1–0–0 | 1–0–0 · 1–0–0 · 1–0–0 |
| Depot counterfactual | 1–0–0 · 0–0–0 · 1–0–0 | 1–0–0 · 0–0–0 · 1–0–0 |

Guarded C1 saved 8/8 and reached 12/12 decisions and 8/8 actions with no false positives in either class. Both C1 cycles had identical native requests and parsed replies across all eight cases. In cycle 2 the forecast and assignment still received positive native labels, then both were withheld at assembly. The guard changed persistence, and native action classification precision stayed 80%. All eight matched owner and deadline fields were exact, including nulls. Both conditions and the sole supersession and conflict were preserved. All 32 stored quotes were literal. The theatre dispute still got a separate extra question. [Guarded report](../../outputs/w3_8-2026-12-02-development-2-c1/c1-depot-counterfactual/w2-revision-1.json) · [Paired end-to-end and stage scores](../../outputs/w3_8-2026-12-02-cycle-2/comparison.json)

Guarded C1 used 24 classification and 2 verification calls, 24,927 input and 273 output tokens. This is four more calls than C0 on the paired data. Median readback was 8.79 s with minimum sampled RAM 5,146,255,360 bytes and peak GPU 3063 MiB. The added guard needed no inference. Median timing differed between identical native C1 trials and does not establish a speed advantage. C1 cycle 2 was selected. [Selection record](../../outputs/w3_8-2026-12-02-cycle-2/selection.json) · [Per-case measures](../../outputs/w3_8-2026-12-02-development-2-c1/assessment.json)

## Fresh corpus and execution

The new holdout contains 12 short Persian synthetic meetings of 89–110 words. It was authored after development selection and frozen before inference. It has 16 required decisions, 18 action commitments and 12 open questions. Decision references include four conversational agreements, two conditional decisions, one unresolved conflict, one revised decision and its superseded predecessor. Actions split evenly between nine first-person and nine third-person commitments. The sources include two unaccepted assignments, two predictions without acceptance, two unassigned requirements, one explicitly rejected proposal and a resolved disagreement. They also include clear and implicit acceptance, similar names, missing qualifiers and split evidence. Synthetic text seeding excludes ASR error measurement. [Frozen cases](../../outputs/w3_8-2026-12-02-qualification/cases.json) · [Frozen final engine, cases and criteria](../../outputs/w3_8-2026-12-02-qualification/freeze.json) · [Scoring protocol](../../tests/fixtures/meeting-w3-8/PROTOCOL.md)

| Fresh case | Decisions TP / FP / FN | Actions TP / FP / FN | Open questions TP / FP / FN | Source-to-readback |
|---|---:|---:|---:|---:|
| Bindery | 1 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 | 9.63 s |
| Bulletin | 1 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 | 8.51 s |
| Bus stop | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 8.53 s |
| Canteen | 1 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 | 11.19 s |
| Choir | 2 / 0 / 0 | 1 / 0 / 0 | 1 / 1 / 0 | 8.83 s |
| Cycle track | 1 / 0 / 1 | 1 / 0 / 0 | 1 / 0 / 0 | 8.38 s |
| Language club | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 9.34 s |
| Recycling | 3 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 10.82 s |
| Repair desk | 1 / 0 / 0 | 1 / 0 / 1 | 1 / 0 / 0 | 8.51 s |
| Reservoir visit | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 | 10.01 s |
| Stamp association | 1 / 0 / 0 | 1 / 0 / 1 | 1 / 0 / 0 | 8.53 s |
| Textile group | 1 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 | 8.70 s |

| Fresh class | Candidate coverage | Offers / unmatched | Conditional classifier P / R | End-to-end TP / FP / FN | End-to-end P / R / F1 |
|---|---:|---:|---:|---:|---:|
| Decisions | 15/16 | 15 / 0 | 100 / 100% | 15 / 0 / 1 | 100 / 93.8 / 96.8% |
| Actions | 16/18 | 20 / 4 | 80 / 100% | 16 / 0 / 2 | 100 / **88.9** / 94.1% |
| Open questions | 12/12 | 13 / 1 | 92.3 / 100% | 12 / 1 / 0 | 92.3 / 100 / 96.0% |

The three misses occur at candidate detection. The cycle track wording records an operational collective choice through absence of objection and adoption into practice. The repair case says «مسئولیت ... را قبول کرد» and the stamp case says «وعده داد که». Each clause was in the authorized prompt context. None received a task target. The classifier recovered every offered gold finding at the primary-slot level. It also assigned four false-positive action labels to the two forecasts and two unaccepted assignments. The guard withheld all four as visible abstentions before W1. The standalone extra choir question restates a disputed decision and is scored as a duplicate open-question false positive. The original conflict remains unresolved. [Fresh per-case stage and report results](../../outputs/w3_8-2026-12-02-qualification/assessment.json) · [Developer source audit](../../outputs/w3_8-2026-12-02-qualification/developer-diagnostic.json)

All nine first-person commitments, seven of nine third-person commitments and three of four conversational decisions were recovered. Both conditional decisions and the conditional action retained their conditions. The sole supersession links the replacement to the actual earlier decision and leaves the unrelated guidance decision current. All 16 matched owners and deadlines were exact, including nulls. Across all explicit opportunities 14/16 owners and 14/16 due expressions were recovered. All 49 saved fact references were authorized and literal. Developer inspection found zero unsupported active decisions, critical semantic errors or unsupported owners. The provisional semantic-evidence score is 43 TP, 1 FP and 3 FN. [Supersession readback](../../outputs/w3_8-2026-12-02-qualification/d1-recycling/w2-revision-1.json) · [Forecast abstention readback](../../outputs/w3_8-2026-12-02-qualification/d1-bus/w2-revision-1.json)

All 12 reports were atomically saved and reopened through Studio against the captured source snapshots. Fresh inference used 36 task calls and three selective verification calls, 31,098 input and 396 output tokens, with zero retries and truncations. Median worker and source-to-readback times were 8.09 s and 8.77 s. The least sampled host RAM available was 5,183,660,032 bytes (4.83 GiB), with a 3063 MiB peak GPU footprint. The 47 native attempts used the pinned Qwen3-4B Q4_K_M and existing llama.cpp CUDA profile, 4096 context, 768 output cap, seed 42, temperature 0, and thinking disabled. The audit verified one owned process per attempt, no ASR overlap, enforcement of the 2 GiB floor and the 3584 MiB guard, and cleanup. [Pinned profile](../../configs/meeting-demo-profile.json) · [Sample native trace](../../outputs/w3_8-2026-12-02-qualification/d1-canteen/native-trace.json)

## Review and regressions

Both blind ZIPs passed integrity and blinding checks. The fresh package contains all 12 complete synthetic sources, anonymized presentations of the 12 actual saved reports and evidence, and blank source-first and per-report forms. The separate development packet presents three arms for each of the eight paired cases. Reviewers can identify missing findings independently of the model's candidate list and record disagreements through the existing coordinator process. Independent human Persian review remains pending. [Fresh blinded packet](../../outputs/w3_8-2026-12-02-qualification/independent-review/reviewer-blind.zip) · [Paired development packet](../../outputs/w3_8-2026-12-02-development-review/reviewer-blind.zip) · [Coordinator notes](../../outputs/w3_8-2026-12-02-qualification/independent-review/coordinator/README.md)

183 focused candidate, canonical-contract and worker tests passed. The added tests cover neighboring acceptance proof with exact region identity, literal role and due recovery, guarded rejection of forecast or unaccepted assignment, and bounded classification with complete meeting context. Lint, format, Git whitespace and all 54 selected freeze hashes passed. [Focused tests](../../tests/unit/test_w3_8_candidates.py)

## Verdict and next step

**FAIL at the focused fresh gate.** Decisions and action precision cleared the gate, and fresh action recall was 16/18 against the required 90%. The W3.7 failed record remains preserved. The fresh results show a detector coverage ceiling for some explicit third-person forms alongside the unchanged classifier's low rejection quality on offered negatives. Both limits matter. W1 validity and correct source values alone cannot address either.

Stop after the two controlled cycles and the single fresh run. The next comparison should freeze identical source-backed oracle candidate lists and negatives, task grammar, reconciliation, and worker settings, then compare the pinned model and one separately approved local alternative. Score positive recovery and negative rejection on exact units before the host guard, then measure end-to-end effects separately. This isolates classifier discrimination independently of how candidates are generated. A narrower product path is a human-assisted MVP where a Persian reviewer can add missing source-backed candidates and confirm the draft. Ordinary generation stays disabled and W3.6 stays outside this phase. [Local model feasibility and proposed comparison](W3_7_LOCAL_MODEL_FEASIBILITY.md)

## Reproduction

Use the existing pinned Windows installation and new isolated output directories. Run the oracle and each development arm serially. The default cycle reproduces the first-cycle behavior. The final CLI accepts `--cycle 2` for guarded C1. The fresh archive is the only counted run for these held-out cases.

```powershell
.\.venv312\Scripts\python.exe scripts/qualify_w3_8.py --out outputs/w3_8-repro-oracle --mode oracle --phase oracle
foreach ($mode in @('c0','c1','c2')) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_8.py --out "outputs/w3_8-repro-$mode" --mode $mode
    if ($LASTEXITCODE -ne 0) { throw 'Development run stopped' }
}
.\.venv312\Scripts\python.exe scripts/qualify_w3_8.py --out outputs/w3_8-repro-guarded-c1 --mode c1 --cycle 2
.\.venv312\Scripts\python.exe scripts/assess_w3_8.py --c0 outputs/w3_8-repro-c0 --c1 outputs/w3_8-repro-guarded-c1 --c2 outputs/w3_8-repro-c2 --out outputs/w3_8-repro-comparison
```
