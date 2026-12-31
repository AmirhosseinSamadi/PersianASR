# PersianASR W3.7 Controlled Architecture and Model Selection

**Architecture improvement demonstrated. Fresh qualification failed.** The selected specialized architecture saved 8/8 fresh canonical reports and improved decision precision against the paired development control. It missed one third-person commitment at candidate detection and reached 88.9% fresh action recall against the 90% gate. Ordinary production generation and W3.6 executive summaries remain disabled. [Machine-readable verdict](W3_7_ACCEPTANCE.json)

## Frozen baseline and purpose

Architecture A is the selected W3.5.3 native path, `compact_source_spans` with `focused` verification. The W3.7 runner checks the archived W3.5.3 configuration and hashes for every listed production source and configuration before opening a synthetic job. It then uses that provider path without replacement for A. B and C substitute only the extraction function inside the isolated qualification process. The worker, source identity, W1 ledger, history validation, atomic commit, reviewed-report protection and Studio readback stay on their original paths. Existing repository changes from earlier phases are outside this comparison. [W3.5.3 freeze](../../outputs/w3_5_3-2026-12-02-qualification/freeze.json) · [W3.7 baseline freeze](../../outputs/w3_7-2026-12-02-development-a/freeze.json) · [Runner](../../scripts/qualify_w3_7.py)

The installed model is Qwen3-4B Q4_K_M at the archived revision with the pinned llama.cpp b12244 CUDA runtime. The resolved profile and complete artifact hashes are saved in each attempt. All architectures use the same CUDA0, 37 requested GPU layers, 4096 context, 768 output cap, seed 42, temperature 0 and thinking disabled. The 2 GiB available RAM floor, sampled 3584 MiB GPU limit, one owned model process and ASR/LLM separation remain in force. The seeds are synthetic written Persian. ASR accuracy, untimed-to-timed alignment, long-meeting batching and production readiness are outside the measured scope. [Profile](../../configs/meeting-demo-profile.json) · [Worker observer](../../scripts/qualify_w3_5.py)

| Prior phase | Native evidence and failure boundary |
|---|---|
| W3.5 | No report in eight content trials. Six completions stopped at the token cap, and four other responses across the bounded retries had invalid type/state combinations. The original rendered prompts were absent from the archive. A later old-envelope run preserved the exact request. [W3.5](W3_5_REAL_MODEL_QUALIFICATION.md) · [Raw old-envelope request](../../outputs/w3_5_1-2026-12-02/a0-gate-a/native-trace.json) |
| W3.5.1 | Compact receipts restored both positive controls. The negative outputs still promoted necessity or a condition, and omitted a required predecessor. Exact source was available at those failures. [W3.5.1](W3_5_1_COMPACT_EXTRACTION.md) · [Negative traces](../../outputs/w3_5_1-2026-12-02-a4/negative-diagnostics.json) |
| W3.5.2 | Focused corroboration repaired certain split conditions and earlier-option references. The success was scoped to its frozen synthetic set. [W3.5.2](W3_5_2_SEMANTIC_VERIFICATION.md) · [Native qualification](../../outputs/w3_5_2-2026-12-02-qualification) |
| W3.5-R | 1/2 saved. A transliterated owner was rejected at literal validation before semantic review. A requirement typed as a question persisted with exact evidence in the other case. [W3.5-R](W3_5_R_EXTENDED_QUALIFICATION.md) · [Native owner rejection](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-qa-access/native-trace.json) · [Saved question](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/w2-revision-1.json) |
| W3.5.3 | Source references fixed exact coverage of available owner values. The selected candidate still delivered 5/6. Its authoritative failures stay archived. [W3.5.3](W3_5_3_SOURCE_GROUNDED_EXTRACTION.md) · [Frozen qualification](../../outputs/w3_5_3-2026-12-02-qualification/assessment.json) |

## Attribution of original unsupported decisions

The first six rows cover every unsupported **active** decision persisted in the W3.5.3 holdout. Each incorrect tag was present in the raw model response. Each source and its neighbors were already supplied in the same extraction batch. The current trace cannot isolate whether the model ignored context or the joint extraction input failed to direct attention to it. There was no absent source region, proposal promotion, broken relation, incorrect canonical transformation or persistence problem behind these six findings. The focused verification profile did not ask about weak adoption evidence. Canonicalization preserved the supplied type and checked the literal quote. [Raw case diagnostics](../../outputs/w3_5_3-2026-12-02-qualification/developer-diagnostic.json)

| Archived case / region | Source meaning | First unsupported step and propagation |
|---|---|---|
| Market R01 | Purpose of meeting, earlier inspection and table setup | Raw `decision` on background. The verifier ran for R02 and never checked R01. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-market/chunk-record.json) |
| Museum R01 | Purpose of visit and a readability observation | Raw `decision` on background. No targeted decision verification. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-museum/chunk-record.json) |
| Radio R01 | Production coordination and previous sound observation | Raw `decision` on background. No targeted decision verification. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-radio/chunk-record.json) |
| Seed library R01 | Existing packet and label observations | Raw `decision` on background. R02's condition was the verification target. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-seed-library/chunk-record.json) |
| Wayfinding R01 | Meeting scope and existing building layout | Raw `decision` on background. No targeted decision verification. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-wayfinding/chunk-record.json) |
| Wayfinding R06 | Recording the observations and storing the earlier map | Raw `decision` on prior state and recordkeeping. No targeted decision verification. [Trace](../../outputs/w3_5_3-2026-12-02-qualification/d1-wayfinding/chunk-record.json) |
| Market R02–03 | One adoption conditional on an electric test | The model split adoption and witness. The same-region search matched a fragment of «شرطی» and prevented selection of R03. The verifier accepted the placeholder, leaving an incomplete and a duplicate conditional finding. |
| Seed library R02–03 | One adoption conditional on a moisture test | Raw `proposal` for the adoption. Verification supported the condition, but canonical transformation had no eligible decision candidate to amend. |
| Orchard R02–03 | Morning decision replaced by afternoon decision | Raw `proposal` for the old adoption meant no eligible predecessor. The verifier returned uncertain without a target. Safe rejection occurred during reconciliation before assembly. |
| Museum and wayfinding R04 | Both are explicit unassigned requirements | Raw `question`. Exact supports did not distinguish speech-act type. Both were saved. |

The QA and paper archive regressions similarly yielded background decisions and necessity-to-question conversions. The raw `proposal` in orchard and seed library is the reverse classification error, an adopted decision mislabeled as a proposal. Track both error directions separately from condition/predecessor failures.

## Paired development design

Nine previously observed sources are paired by exact transcript and annotation. They include the QA and paper archive regressions, market, orchard and wayfinding from W3.5.3, the similar-names and conditional-commitment probes, the prior compact positive control, and the earlier replacement/conflict control. The corpus preserves rejected proposals, unassigned requirements, implicit subjects, open issues and contradictions, and includes conditions and predecessor evidence across source regions. The same scorer is used for all arms. [Frozen cases](../../outputs/w3_7-2026-12-02-development-a/cases.json)

- **A, joint generative extraction.** Existing region receipts, fact tags, native qualifiers by source reference, selective condition and replacement verification, and original reconciliation.
- **B, evidence-first classification.** The app segments literal dialogue units with stable parent region membership and conservatively offers plausible semantic candidates from explicit adoption, commitment and open-issue forms. The native model receives the full ordered context for each short meeting. It emits one label per offered unit, with explicit non-finding and uncertainty alternatives. There is a separate bounded dependency step for condition proof and prior-decision selection. Exact owner and due spans are recovered with the existing resolver, scoped to the chosen commitment. Global reconciliation withholds ambiguous dependencies and deterministically assigns historical states and source citations before the unchanged canonical validator.
- **C, task-specific extraction.** Shares B's offered units, source values and assembly. It separates evidence classification into decision, action and open-issue passes with distinct eligible labels and a short task directive. A pass with no candidate is skipped. Dependency verification is still shared, using one owned model process. The comparison isolates task specialization given the same source constraints.

The alternative adapters offer candidates conservatively. A source turn with no eligible cue remains visible in context, while its missed finding would count against detection recall. This measured slice does not qualify implicit assent without adoption markers, arbitrary reported speech or cross-meeting predecessors. A selected condition retains the literal words and polarity. Predecessors can only come from prior in-scope positive decisions with an affirmative witness judgment. A missing or ambiguous check withholds the affected finding. Positive output never earns credit just because it has an uncertainty flag. [Experimental adapters](../../scripts/w3_7_experimental.py)

The frozen scoring rule makes one-to-one matches by primary region, kind and state. A saved fact with an incorrect qualifier or missing supporting region can match type/state while failing the separate provisional support measure. Report rejection supplies all expected false negatives. Extraction candidates and terminal end-to-end matches are logged separately. Baseline A does not expose a distinct detector, so its independent detection recall is unobservable. For B/C the denominator is all required references and the numerator is a same-type opportunity on the gold primary region. Type/state counters measure the corresponding signals before reconciliation. Superseded status is expected to change at reconciliation. No mechanical acceptance score establishes Persian entailment. [Scoring and attribution](../../scripts/qualify_w3_7.py) · [Comparison](../../scripts/assess_w3_7.py)

The development selection requires at least a 15-point decision precision gain, zero unmatched active decisions, evidence and owner integrity, at least 70% decision and action recall without regression on either or on delivery. Those development controls were frozen before the first run. The separate fresh gate requires at least eight new inputs, full delivery, zero critical findings, zero unsupported active decisions or owners, no invalid evidence and at least 90% precision and recall individually for decisions and actions. Open-question results are separate. The Release 1 objectives remain unchanged.

## Development cycle 1

| Arm | Saved | Decisions TP / FP / FN | Actions TP / FP / FN | Questions TP / FP / FN | Active decision FP | Calls / output tokens | Median source-to-reopen |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | 7/9 | 9 / 6 / 4 | 9 / 0 / 3 | 5 / 5 / 3 | 5 | 13 / 983 | 10.43 s |
| B | 9/9 | 7 / 0 / 6 | 10 / 2 / 2 | 8 / 0 / 0 | 0 | 14 / 138 | 8.38 s |
| C | 9/9 | 7 / 0 / 6 | 12 / 2 / 0 | 8 / 1 / 0 | 0 | 29 / 200 | 9.73 s |

The detector offered all 33 expected findings in B/C. Joint classification recognized the expected type on 31 and the specialized passes recognized it on 33. Both alternatives reduced decision false positives and requirement promotions and submitted nine valid reports. Both lost two split conditions and two supersessions after correctly offering and typing the needed events. Their numeric dependency selector returned zero for those four valid relations. It selected the literal in-clause conditional action in the separate conditional-commitment case. B rejected two explicit named commitments at the classification gate. Specialization recovered those, at the cost of 15 additional calls and one question false positive on the dispute. Both experimental arms split the explanatory follow-on of an explicit first-person commitment into an extra action in two meetings. Exact references still passed. [Cycle 1 aggregate and resources](../../outputs/w3_7-2026-12-02-cycle-1/comparison.json) · [Gate checks](../../outputs/w3_7-2026-12-02-cycle-1/selection.json)

Neither alternative cleared the first selection gate. The observed precision and coverage gains justified one bounded second development cycle testing the deficient interface. Cycle 2 retains the same source detector, classification prompts and assembly. It substitutes D1-style explicit support judgments on each authorized claim–witness pair for numeric witness selection. Multiple supported options remain ambiguous. The original implementation and second-cycle artifacts are separate. [Cycle 1 frozen experimental source](../../outputs/w3_7-2026-12-02-development-a/frozen-experiment/scripts/w3_7_experimental.py)

## Development cycle 2 and selection

| Arm | Saved | Decisions TP / FP / FN | Actions TP / FP / FN | Questions TP / FP / FN | Conditions exact | Supersessions correct | Active decision FP |
|---|---:|---:|---:|---:|---:|---:|---:|
| A, same native control | 7/9 | 9 / 6 / 4 | 9 / 0 / 3 | 5 / 5 / 3 | 1/3 | 1/2 | 5 |
| B, joint labels plus pair checks | 9/9 | 13 / 0 / 0 | 10 / 2 / 2 | 8 / 0 / 0 | 3/3 | 2/2 | 0 |
| C, specialized labels plus pair checks | 9/9 | 13 / 0 / 0 | 12 / 2 / 0 | 8 / 1 / 0 | 3/3 | 2/2 | 0 |

| Arm | Decision P / R / F1 | Action P / R / F1 | Open-question P / R / F1 | Exact owner and due on matched actions, each | Exact / valid evidence refs |
|---|---:|---:|---:|---:|---:|
| A | 60.0 / 69.2 / 64.3% | 100 / 75.0 / 85.7% | 50.0 / 62.5 / 55.6% | 9/9 | 42/42 |
| B | 100 / 100 / 100% | 83.3 / 83.3 / 83.3% | 100 / 100 / 100% | 8/10 | 37/37 |
| C | 100 / 100 / 100% | 85.7 / 100 / 92.3% | 88.9 / 100 / 94.1% | 10/12 | 40/40 |

| Arm | Native calls (classification + verification) | Input / output tokens | Median worker s | Median source-to-reopen s | Lowest available RAM | Peak GPU |
|---|---:|---:|---:|---:|---:|---:|
| A | 9 + 4 | 16,251 / 983 | 9.61 | 10.43 | 4,745,048,064 bytes | 3063 MiB |
| B | 9 + 5 | 11,273 / 277 | 7.56 | 8.08 | 3,217,375,232 bytes | 3063 MiB |
| C | 24 + 5 | 26,239 / 339 | 8.86 | 9.37 | 4,577,071,104 bytes | 3063 MiB |

The dependency interface accounted for six restored decision findings across four meetings, including both earlier superseded decisions. The new judgments authorized the two split conditions and both actual predecessors. B/C preserved the independent dispute. C still emitted an extra open question on that dispute. Both recorded two action duplicates from follow-on detail in the QA and paper cases. The inherited value resolver declines automatic recovery when several actions occupy one region, so the duplicate receipts also caused missing owner and due fields on the correct actions. Individual exact explicit recovery including losses was 7/10 for A, 6/10 for B and 8/10 for C. No unsupported owner was assigned. All seven requirements were separately assessable on B/C and none became a formal finding. A promoted four of five assessable requirements. [Cycle 2 metrics, stage counts and resources](../../outputs/w3_7-2026-12-02-cycle-2/comparison.json)

B and C both cleared development selection. The predetermined ranking picked **C cycle 2** for its 12/12 action recall versus 10/12 from B. B was faster and more precise for questions on the paired data. Specialization increased calls and recovered offered commitments that the joint labeler omitted. Exact citations and valid persistence alone would have selected both alternatives in the first cycle, when neither could recover the required relations. [Selection record](../../outputs/w3_7-2026-12-02-cycle-2/selection.json) · [A per-case trace index](../../outputs/w3_7-2026-12-02-development-a/assessment.json) · [B per-case trace index](../../outputs/w3_7-2026-12-02-development-2-b/assessment.json) · [C per-case trace index](../../outputs/w3_7-2026-12-02-development-2-c/assessment.json)

This comparison isolates meaningful architectural causes on the measured cases. The same pinned model made fewer unsupported decisions when limited to eligible units, found more commitments under task-focused context and recognized relations when asked for structured pair support. The remaining weak classifications and missing candidate cues show model/interface and detector effects separately. Without a paired second model there is no evidence about how much error a model replacement would remove.

## Fresh qualification protocol

After freezing the development selection, eight synthetic sessions of 153–171 words and annotations were authored in separate domains. They include colloquial acceptance, explicit and third-person commitments, an unknown owner and due date, inline and separate conditions, a distractor predecessor, an unresolved contradiction, a quoted sample, rejected proposals, and direct and implicit questions. The fresh freeze verified that the engine matches the selected development experiment and includes the exact cases. The protocol, scorer and selection also have recorded hashes. The selected candidate runs once. [Fresh engine and case freeze](../../outputs/w3_7-2026-12-02-qualification/freeze.json) · [Scoring and selection hashes](../../outputs/w3_7-2026-12-02-qualification/gate-input-sha256.json) · [Reference and critical-error protocol](../../tests/fixtures/meeting-w3-7/PROTOCOL.md)

| Fresh case | Saved | Decisions TP / FP / FN | Actions TP / FP / FN | Open questions TP / FP / FN |
|---|---|---:|---:|---:|
| Astronomy | Yes | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Ceramics | Yes | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Cooperative depot | Yes | 1 / 0 / 1 | 0 / 0 / 1 | 1 / 0 / 0 |
| Film club | Yes | 3 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Robotics | Yes | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Office supplies | Yes | 1 / 0 / 0 | 2 / 0 / 0 | 1 / 0 / 0 |
| Swimming pool | Yes | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| Theatre | Yes | 2 / 0 / 0 | 1 / 0 / 0 | 1 / 1 / 0 |

| Fresh measure | TP / FP / FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Decisions | 11 / 0 / 1 | 100% | 91.7% | 95.7% |
| Actions | 8 / 0 / 1 | 100% | **88.9%** | 94.1% |
| Open questions | 8 / 1 / 0 | 88.9% | 100% | 94.1% |
| Conditions | 3 / 0 / 0 | 100% | 100% | 100% |
| Supersession | 1 / 0 / 0 | 100% | 100% | 100% |
| Provisional semantic evidence support | 27 / 1 / 2 | 96.4% | 93.1% | 94.7% |

None of the eight reports contained an unsupported active decision, unsupported owner, invalid or nonliteral fact reference, or a critical semantic error identified by developer source inspection. The validator confirmed all 30 references. The extra theatre question repeats an unresolved contradiction already represented as a disputed decision. The frozen scorer counts it as a false positive, and the independent review form allows noting ambiguity about separate representation. The detector offered 27 of 29 required findings. It did not offer the depot's colloquial collective assent or explicit third-person commitment. Their full transcript regions were visible as context, while the output grammar admitted labels only for the offered units. These omissions precede the model's classification and W1 conversion. [Per-case scores and stage attribution](../../outputs/w3_7-2026-12-02-qualification/assessment.json) · [Developer source inspection](../../outputs/w3_7-2026-12-02-qualification/developer-diagnostic.json) · [Depot raw trace](../../outputs/w3_7-2026-12-02-qualification/d1-depot/native-trace.json)

All eight matched action owners and deadlines were exact, including valid nulls. Across all opportunities, 7/8 explicit owner names and 6/7 due expressions were recovered. Both coverage losses arise from the unoffered depot commitment. All three observed conditions retained their modality and literal supporting words. The inline supplies condition includes part of the consequence in the same quote. The film pass accepted the actual prior room decision and rejected the unrelated table decision for the replacement link. All three requirement slots stayed unpromoted. [Film dependency trace](../../outputs/w3_7-2026-12-02-qualification/d1-film/chunk-record.json) · [Supplies saved revision](../../outputs/w3_7-2026-12-02-qualification/d1-supplies/w2-revision-1.json)

The eight runs submitted 23 classification calls and three dependency calls, with 26,581 input and 305 output tokens, no retries and no truncations. Median worker and source-to-reopen time were 8.36 s and 9.34 s. The minimum available RAM was 4,662,312,960 bytes (4.34 GiB) and peak GPU memory was 3063 MiB. Every worker reopened the persisted revision and validated it against the captured snapshot. The audit verified one owned process per attempt, no ASR lease overlap and child exit across the 53 native development and fresh attempts. Python contract/worker regressions passed 179/179. Ruff lint and format, and `git diff --check`, passed. [Fresh native outputs](../../outputs/w3_7-2026-12-02-qualification)

## Independent Persian review

The fresh reviewer package contains all eight full transcripts, anonymous presentations of the actual eight generated reports and evidence, blank source-first and per-report forms, and instructions for independent Persian reviewers. The paired development package contains nine transcripts, 25 actual candidate reports and two unavailable outcomes across the three compared architectures. Both ZIPs passed integrity and blinding checks. Source references, case mapping and selection details are separate coordinator files. The forms allow recording ambiguous source annotations and conflicting interpretations before adjudication. There are no independent reviewer results yet. [Fresh blinded package](../../outputs/w3_7-2026-12-02-qualification/independent-review/reviewer-blind.zip) · [Paired development package](../../outputs/w3_7-2026-12-02-development-review/reviewer-blind.zip) · [Coordinator instructions](../../outputs/w3_7-2026-12-02-qualification/independent-review/coordinator/README.md)

## Disposition

The same model moved from five unsupported active decisions and 7/9 delivery to zero unsupported active decisions and 9/9 delivery on the paired development cases. Changing only the dependency interface then increased matched decisions from 7/13 to 13/13 in both alternatives. These controlled observations implicate architecture and how it asks the model to select evidence. The two fresh omissions directly demonstrate a separate detection ceiling. A model replacement under the same detector could not recover a unit that never receives an eligible label. The data are too small to establish generalization or compare model families.

Stop development and fresh runs under W3.7. For the next product milestone, scope the feature to explicitly evidenced decisions and first-person commitments with human review, and disclose that conversational assent and reported third-person commitments can be omitted. For broader coverage, a separately approved model comparison can hold the experimental classifier, evidence and persistence fixed and measure the same offered candidates across models. A labeled-candidate diagnostic can separately estimate what detector expansion could recover. The locally installed inventory contains only the pinned Qwen model. [Alternative model feasibility and proposed benchmark](W3_7_LOCAL_MODEL_FEASIBILITY.md)

## Reproduction

With the existing installed model and Windows environment, use separate output directories and run serially. The archived results stay untouched. For the originally executed first-cycle A/B/C sources, use the archived experiment scripts together as documented in the A run freeze. Current script defaults also expose the numeric-selector cycle. The exact final study fit and raw metric records are in the comparison files above.

```powershell
foreach ($mode in @('a','b','c')) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_7.py --out "outputs/w3_7-repro-1-$mode" --mode $mode
    if ($LASTEXITCODE -ne 0) { throw 'Development run stopped' }
}
foreach ($mode in @('b','c')) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_7.py --out "outputs/w3_7-repro-2-$mode" --mode $mode --cycle 2
    if ($LASTEXITCODE -ne 0) { throw 'Development run stopped' }
}
.\.venv312\Scripts\python.exe scripts/assess_w3_7.py --a outputs/w3_7-repro-1-a --b outputs/w3_7-repro-2-b --c outputs/w3_7-repro-2-c --out outputs/w3_7-repro-comparison
```

Archived fresh artifacts are the sole qualification run for this holdout. Any further qualification needs a new, prospectively frozen corpus.
