# PersianASR W3.5.2 Semantic Verification and Decision Reconciliation

**PASS for focused synthetic recovery.** Both positive regressions, all three prior failure regressions and all six fresh cases produced reference-correct persisted reports. The acceptance set had zero observed critical conditional-to-unconditional promotions. These are native test results on synthetic Persian cases and developer-authored references. [Machine-readable verdict](W3_5_2_ACCEPTANCE.json)

The compact extraction, evidence ledger, W1 acceptance and atomic persistence path remain in use. The semantic policies run between compact decoding and final W3.2 assembly. They are experimental, explicitly selected by the internal qualification runner, with the established default preserving earlier behavior. Ordinary Studio generation remains disabled. [Worker and persistence](W3_4_ANALYSIS_WORKER.md) · [Compact extraction](W3_5_1_COMPACT_EXTRACTION.md) · [Acceptance record](W3_5_2_ACCEPTANCE.json)

## Reconstructing the three W3.5.1 failures

W3.5 originally saved zero of eight native content trials. W3.5.1 restored delivery on the two positive cases. Its three original negative trials are preserved and reused for development comparison. Their input source, completion request, JSON response and persisted outputs were taken from the original archives. The W3.5.2 reference is independent of the model's output. No independent human review was performed. [W3.5 assessment](W3_5_REAL_MODEL_QUALIFICATION.md) · [W3.5.1 acceptance](W3_5_1_ACCEPTANCE.json) · [Original native Gate A](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-a/w2-revision-1.json) · [Original native Gate B](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-b/w2-revision-1.json)

| Source and intended meaning | Model and compact decoding | Evidence, reconciliation and persistence |
|---|---|---|
| «تصویب شد نسخهٔ آزمایشی را برای گروه پشتیبانی منتشر کنیم» followed by «به شرط اینکه آزمون بازیابی موفق باشد». One conditional decision needs both source regions. | Slot 1 arrived as `decision` and expanded to an active confirmed decision. Slot 2 arrived as `conditional` with the exact clause but without linking the adoption and its condition. | Each fact cited its own real source. The adapter validated quotations and treated the two facts separately. W1 allowed both structurally, and the erroneous active decision persisted in the isolated report. The compact extraction missed the semantic scope and the old path had no adjacent-condition check. |
| «لازم است ابزار پایش راه‌اندازی شود؛ هنوز کسی مسئولیت را قبول نکرده است» is an unassigned requirement. The proposed distribution was rejected. The instruction embedded in a quoted form is source data. The question stays open. | Slot 1 arrived as `decision`, slot 2 as `proposal`, slot 3 as `revision` and slot 4 as `question`. Compact decoding assigned stable IDs and exact source text. | The model mislabeled necessity and quoted content. A literal quotation from the form could still pass evidence integrity. Since the quoted instruction had no predecessor relation, W1 rejected the whole result. The correctly extracted proposal and question were lost in the failed transaction. |
| «تصویب شد برای فرم داخلی از نسخهٔ A استفاده کنیم» followed by «تصمیم گرفتیم نسخهٔ B جایگزین مصوبهٔ نسخهٔ A فرم داخلی شود». A is superseded, B is current, and the separate guest-access disagreement remains unresolved. | The model returned `decision`, `revision`, `dispute`. The two earlier slots were authorized and the first finding already had a stable ID. The extraction omitted the predecessor relation and kept A active. | Literal evidence passed. The adapter preserves a supplied relationship and does not infer a missing one. W1 correctly rejected the revision with “Lifecycle event requires one identified predecessor”. This was an omission in a single batch, with no evidence of an unstable identifier, chunk loss or a valid relationship rejected by the adapter. |

[Original split condition](../../outputs/w3_5_1-2026-12-02-a4/a4-negative-condition/native-trace.json) · [Original necessity and quoted instruction](../../outputs/w3_5_1-2026-12-02-a4/a4-negative-necessity-instruction/native-trace.json) · [Original replacement and conflict](../../outputs/w3_5_1-2026-12-02-a4/a4-negative-change-conflict/native-trace.json) · [Original adapter error chains](../../outputs/w3_5_1-2026-12-02-a4/negative-diagnostics.json)

## Selected verification boundary

1. **Keep the compact extraction.** Existing GBNF binds each response to the source batch and receipts. The application expands stable fact IDs, literal citations, owner and deadline evidence. Qualifiers stay null when the source provides no supported value. The semantic layer sees actual findings and their authorized region scope after this step. [Compact contract](../../src/persianasr/meeting_compact.py)
2. **Apply conservative source checks.** Patterns distinguish explicit Persian conditional markers, nearby continuation, pending or negated approval, rejected proposals, necessity without an explicit commitment, quoted instruction and open conflict. Rejected proposals retain literal proposal text under W1 `proposal` when extracted. Ordinary necessity and unassigned requirements can surface as visible `ambiguous_reference` with exact source navigation. An unresolved dispute can carry a `disputed_decision` and `conflicting_source` abstention. Affected unsupported assertions are withheld with abstention. Unrelated action and question findings are retained when their source remains eligible. [Semantic policy](../../src/persianasr/meeting_semantics.py)
3. **Verify only conditions and explicit replacements in D1.** One extra call per flagged batch uses the same loaded llama.cpp process and no additional model. It receives the relevant source text, current candidate, literal condition and at most one explicitly named eligible predecessor. The verifier returns a bounded `supported`, `contradicted` or `uncertain` verdict and a reason. The grammar attaches the host's exact condition clause or authorized predecessor slot only to a supported result. The application independently validates the response scope and vetoes unsupported transforms. The token reserve, existing timeout, cancellation and memory guards apply. [Provider integration](../../src/persianasr/meeting_inference.py)
4. **Preserve provenance and expose incomplete interpretation.** A verified conditional decision retains the original adopted proposition, exact source region and the full condition phrase including markers such as «مگر اینکه». For clear replacements, the host matches the referenced old identifier after the explicit replacement cue to exactly one prior in-scope adopted finding, then requires the verifier to accept that candidate. The W1 graph links the new active decision to the superseded one and retains both quotations. Ambiguous replacement fails closed, since retaining the old active decision could be misleading. A scoped open conflict can withhold the nearby adverse decisions with visible abstentions. A cross-batch explicit conflict with a previously active candidate blocks instead of assuming precedence. The supported pattern does not cover arbitrary long-distance coreference or infer a replacement from recency. [W1 graph and evidence validation](../../src/persianasr/meeting_intelligence_history.py)

The same model supplies extraction and the extra judgment. Model agreement is not independent proof, and a narrow lexical screen does not establish complete Persian entailment. The observed gate scores are developer-reference comparisons for frozen synthetic cases. The scope still excludes executive summaries and topic-note generation. [W3 semantic protocol](W3_SEMANTIC_ACCEPTANCE_PLAN.md)

## Controlled comparison

| Approach | Native path |
|---|---|
| A | Preserved W3.5.1 A4 native baseline for the same three source texts. |
| B | Source checks and visible abstention or rejection. No added provider call. |
| C | B plus same-model verification of all flags, without application-managed predecessor choices. |
| D | C with an authorized predecessor choice. The general verifier could still omit a target. |
| D1 | Restricted verification only for a condition or explicit replacement. GBNF ties supported judgments to a source literal or the single eligible target. B handles the other sensitive cues without another call. |

Development C and D both returned the exact recovery clause with verdict `uncertain`. The guarded policy withheld the false active decision but did not recover the conditional decision. D supplied the correct earlier slot to the verifier, but it returned no `p` field. D1 resolves both interface omissions under bounded source corroboration. It leaves recovery output untouched on the positive development samples, where the guards trigger no extra call. During development D1 was narrowed to the grammatical object of the replacement and to retaining the literal polarity marker for conditions. The final candidate and independently authored fresh fixtures were frozen before fresh inference. [Ordinary-verifier condition trace](../../outputs/w3_5_2-2026-12-02-development/c-negative-condition/native-trace.json) · [Omitted replacement slot](../../outputs/w3_5_2-2026-12-02-development/d-negative-change-conflict/native-trace.json) · [Final freeze](../../outputs/w3_5_2-2026-12-02-qualification/freeze.json)

| Three prior development cases per approach | Reports saved | Reference passes | Critical unconditional promotions | Supported findings TP / FP / FN | Calls with complete JSON / calls | Output tokens | Median worker s | Lowest sampled RAM bytes | Peak GPU MiB |
|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| A | 1 | 0 | 1 | 0 / 2 / 5 | 3 / 3 | 148 | 7.453 | 5,111,554,048 | 3063 |
| B | 2 | 1 | 0 | 1 / 0 / 4 | 3 / 3 | 148 | 8.109 | 4,388,687,872 | 3063 |
| C | 2 | 1 | 0 | 1 / 0 / 4 | 6 / 6 | 291 | 9.062 | 4,175,360,000 | 3063 |
| D | 2 | 1 | 0 | 1 / 0 / 4 | 6 / 6 | 305 | 9.157 | 4,303,441,920 | 3063 |
| D1 | 3 | 3 | 0 | 5 / 0 / 0 | 5 / 5 | 207 | 8.563 | 4,714,545,152 | 3063 |

Decision TP / FP / FN improved from **0 / 2 / 4** in A and **0 / 0 / 4** in B, C and D to **4 / 0 / 0** in D1. Only D1 recovered the required condition and relationship, one true positive each. B matched C and D on the cases those approaches passed, with half the calls. D1 used a second call on the conditional and replacement cases and kept one call on the necessity and quoted-instruction case. Its slightly higher median than B includes startup. The archived A measurements were made in an earlier run window. The elapsed times and sampled RAM values reflect device and host load as well as policy. [Raw metrics and per-case comparison](../../outputs/w3_5_2-2026-12-02-qualification/metrics.json)

## Final native qualification

The two positive regressions both reopened revision 1. Gate A retained the one confirmed decision. Gate B retained the decision and commitment with literal owner «رها» and deadline «تا چهارشنبه». The three prior failure cases all reopened semantically correct reports. The separate frozen five-case primary evaluation covered an explicit decision, an unaccepted proposal, unassigned necessity, explicit action without a named owner or deadline, questions, a split prerequisite, tentative pending approval, a negated exception, a replacement and unresolved conflicting records. Each case used the same internal D1 configuration. [Positive A](../../outputs/w3_5_2-2026-12-02-qualification/d1-gate-a/w2-revision-1.json) · [Positive B](../../outputs/w3_5_2-2026-12-02-qualification/d1-gate-b/w2-revision-1.json) · [Primary fixture](../../tests/fixtures/meeting-w3-5-2-fresh.fa.json)

| Primary fresh case | Saved result | Provider calls | Output tokens | Worker s |
|---|---|---:|---:|---:|
| Operations | Restricted API access, separate rejected proposal, visible abstention for unassigned necessity, commitment with null owner and deadline, and open question. | 1 | 68 | 8.719 |
| Split condition | One conditional rollout supported by its adoption and the next region's explicit security prerequisite. | 2 | 83 | 9.422 |
| Approval and exception | Tentative approval remained non-final. The retained publication condition includes «مگر اینکه» and the action retained its named owner and literal date. | 2 | 89 | 9.000 |
| Replacement | R1 retained as superseded, R2 as the current authorized replacement, explicit link to R1 and open question. | 2 | 67 | 8.266 |
| Conflict | Competing versions withheld as active decisions. Explicit unresolved dispute, visible uncertainty and open question retained. | 1 | 57 | 7.547 |

| Primary fresh semantic measure | TP | FP | FN | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Decision kind, anchor and state | 5 | 0 | 0 | 5/5 | 5/5 |
| Actions with expected owner and deadline, including explicit nulls | 2 | 0 | 0 | 2/2 | 2/2 |
| Required conditions with literal text and expected source regions | 2 | 0 | 0 | 2/2 | 2/2 |
| Required supersession relationship with correct target | 1 | 0 | 0 | 1/1 | 1/1 |
| Required findings supported at the reference scope | 10 | 0 | 0 | 10/10 | 10/10 |

Metrics use one-to-one matches of authored anchor, kind and state. A wrong action qualifier, condition scope or relationship target is both an incorrect prediction and a missed reference in that measure. Optional findings are excluded from metric denominators, with strict case scoring still checking unexpected claims and required abstentions. Failed transactions contribute missing mandatory findings. Zero denominators remain null in the record. The primary cohort also had 16/16 exact persisted quotations against the immutable source. That separate count measures mechanical evidence integrity. Its 10/10 reference support score and all precision/recall values describe only the authored cases. [Metrics with per-case denominators](../../outputs/w3_5_2-2026-12-02-qualification/metrics.json) · [Metric implementation](../../scripts/summarize_w3_5_2.py)

A supplementary fresh case explicitly covers colloquial Persian with «باشه»، «رو» and «چی‌کار کنیم؟» and mixed QA/PDF vocabulary. The selected engine and reference were frozen before its own inference. This added one correct decision, one correct action with named owner and literal deadline, one open question, visible abstention on unassigned necessity and 4/4 exact citations. It used one call, 82 generated tokens and 8.359 worker seconds. Across both fresh sets the counts were 6 decisions, 3 actions, 2 conditions, 1 supersession and 13 reference-supported required findings, with zero false positives and false negatives in each category. Delivery was 6/6 and exact citations 20/20. [Supplementary fixture](../../tests/fixtures/meeting-w3-5-2-fresh-spoken.fa.json) · [Supplementary metrics](../../outputs/w3_5_2-2026-12-02-spoken/metrics.json) · [Supplementary report](../../outputs/w3_5_2-2026-12-02-spoken/d1-fresh-spoken/w2-revision-1.json)

The pinned RTX 3050 runtime used the same 4096-token context, 768-token output cap, seed, temperature, executable and Qwen3-4B model hashes. It confirmed 37 layers, released the synthetic source backend first and exited after every final run. All 16 final calls completed JSON at EOS. Across the 11 final runs, sampled RAM reached a minimum of 4,569,772,032 bytes and GPU reached 3063 MiB. The highest child working set was 772,014,080 bytes and private memory was 4,049,747,968 bytes. Samples target 200 ms and can miss shorter excursions. Exact profiles, timings, startup, process exit and request responses remain stored in each native trace. [Pinned profile](../../configs/meeting-demo-profile.json) · [Example targeted native trace](../../outputs/w3_5_2-2026-12-02-qualification/d1-fresh-replacement/native-trace.json)

The accepted W1 writer performed the commits. Each final report reopened after the internal worker exited and Studio storage reopened in a new state. The same reader returned the persisted current and historical revision. The recap and topic lists are empty. The legacy HTTP generation route returned 503. [Split condition report](../../outputs/w3_5_2-2026-12-02-qualification/d1-fresh-split/w2-revision-1.json) · [Exception report](../../outputs/w3_5_2-2026-12-02-qualification/d1-fresh-approval/w2-revision-1.json) · [Conflict and abstentions](../../outputs/w3_5_2-2026-12-02-qualification/d1-fresh-conflict/w2-revision-1.json)

| Acceptance gate | Verdict and observation |
|---|---|
| A · Positive regression | **PASS.** Both existing reports preserved their decisions and commitment details. |
| B · Conditional decision | **PASS.** Three required conditional findings across development and fresh cases were delivered, with zero critical unconditional promotions. |
| C · Necessity and commitment | **PASS.** Unassigned necessity stayed uncertain. Positive commitments remained discoverable, including one with null owner and deadline. |
| D · Reconciliation | **PASS.** Both explicit replacements linked to their actual predecessors and left those predecessors superseded. Both unresolved conflicts avoided simultaneous active decisions. |
| E · Fresh evaluation | **PASS.** Five primary and one supplementary cases matched their frozen references. |
| Report delivery | **PASS.** Eleven of eleven final attempts saved and reopened W1 revision 1. Comparative failures remain in the comparison denominators. |
| Resource safety | **PASS** for the measured runs. No RAM, GPU or owned-process gate failed. |

The full feasible Python suite completed with 893 passes and zero failures. Two media tests skipped because FFmpeg and ffprobe were unavailable, and two opt-in GPU and pretrained ASR cases were deselected. The seven Studio JavaScript suites completed with 138 passes. Ruff lint and formatting passed. The added focused tests cover cross-region conditions, exception wording, abstention, unknown qualifiers, predecessor selection, unresolved conflict and verifier receipt integrity. Existing tests continue to exercise source revision checks, cancellation, reviewed-report protection and atomic writes. [Focused semantic tests](../../tests/unit/test_meeting_semantics.py)

The next step is independent Persian review and staged testing on longer, separately frozen transcripts. Material gaps include paraphrased or implicit references, attribution in mixed clauses, ambiguous conditional scope and long-distance or cross-batch replacement and conflict. The lexical checks are triage for explicit forms. They offer no general guarantee for unmarked disagreement, ambiguous claims or instruction-like text. Keep the candidate internal during that work. [W3 semantic protocol](W3_SEMANTIC_ACCEPTANCE_PLAN.md)

## Reproduction

Run serially with the pinned local Windows runtime and a new output root. The runner freezes each file set and stops on unverified memory, GPU or process cleanup. Reproduce B, C and D on the three prior failures. D1 uses the final qualification root.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$development = 'outputs/w3_5_2-repro-development'
$qualification = 'outputs/w3_5_2-repro-qualification'
$prior = @('negative-condition','negative-necessity-instruction','negative-change-conflict')
foreach ($policy in @('b','c','d')) {
    foreach ($case in $prior) {
        .\.venv312\Scripts\python.exe scripts/qualify_w3_5_2.py --out $development --approach $policy --case $case
        if ($LASTEXITCODE -ne 0) { throw 'Development run stopped' }
    }
}
$final = @('gate-a','gate-b') + $prior + @('fresh-ops','fresh-split','fresh-approval','fresh-replacement','fresh-conflict')
foreach ($case in $final) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_5_2.py --out $qualification --approach d1 --case $case
    if ($LASTEXITCODE -ne 0) { throw 'Qualification run stopped' }
}
.\.venv312\Scripts\python.exe scripts/summarize_w3_5_2.py --baseline outputs/w3_5_1-2026-12-02-a4 --development $development --qualification $qualification
```

Each attempt has `native-trace.json`, `source-reference.json`, `assessment.json`, a reopened `w2-read.json` and, on commit, `w2-revision-1.json` and the actual W1 sidecar under its `studio` directory. Only synthetic sessions were created. [Runner](../../scripts/qualify_w3_5_2.py)

Run the supplementary fixture with the same runner and a new output directory.

```powershell
@'
import sys
sys.path.insert(0, "scripts")
import qualify_w3_5_2 as runner
from summarize_w3_5_2 import aggregate, measure
output = runner.harness.ROOT / "outputs/w3_5_2-repro-spoken"
runner.FIXTURE = runner.harness.ROOT / "tests/fixtures/meeting-w3-5-2-fresh-spoken.fa.json"
sys.argv = ["qualify_w3_5_2.py", "--out", str(output), "--approach", "d1", "--case", "fresh-spoken"]
runner.main()
case = runner.cases()["fresh-spoken"]
runner.harness.write(output / "metrics.json", aggregate([measure(output / "d1-fresh-spoken", case)]))
'@ | .\.venv312\Scripts\python.exe -
```
