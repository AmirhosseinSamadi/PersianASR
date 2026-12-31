# PersianASR W3.5.1 Compact Semantic Extraction and Native Recovery

**Recovery PASS for native Gates A and B. Negative semantics FAIL.** The A4 variant produced and saved a valid report for the single decision and a second valid report for the decision, commitment, named owner and literal deadline. Studio reopened both records. None of the three fresh negative cases satisfied its frozen reference. [Machine-readable verdict](W3_5_1_ACCEPTANCE.json)

The existing local Qwen3-4B provider now has an isolated compact extraction mode. It binds approved evidence slots to the current source, expands facts through the W3.2 adapter, and saves through the accepted W3.4 worker. The existing W1 schema and normal Studio path retain their behavior. The recovery gate measures delivery and narrowly scoped semantics on synthetic development cases. [W3.5 baseline](W3_5_REAL_MODEL_QUALIFICATION.md) · [W3.4 worker](W3_4_ANALYSIS_WORKER.md) · [W3.2 adapter](W3_2_CANONICAL_ADAPTER.md)

## W3.5 baseline failure

W3.5 produced **zero valid reports in eight content trials**. Its original traces and acceptance record remain preserved. The held-out release-readiness, registration-review and operations-handoff cases were inspected for diagnosis and are now diagnostic material. Fresh W3.5.1 qualification cases were frozen before any W3.5.1 native run. Their results carry no independent Persian review. [Original acceptance](W3_5_ACCEPTANCE.json) · [Original per-response analysis](../../outputs/w3_5-2026-12-01-native-02/semantic-comparison.json) · [Fresh fixture](../../tests/fixtures/meeting-w3-5-1.fa.json)

| Original attempt | Prompt tokens | Output tokens | Native stop and exact rejection point |
|---|---:|---|---|
| Smoke | 443 | 768 | Limit during the second occurrence of the action quotation. Unterminated JSON string. |
| Smoke repeat | 444 | 604, 604 | EOS twice. Complete JSON with two `proposal/pending_condition` facts. Both kind/state pairs fail. One receipt covers only one of two anchors. |
| Release readiness | 863 | 768 | Limit in third evidence ID. A generic necessity and explicit no-decision statement were labeled as commitments before cutoff. |
| Registration review | 1074 | 768 | Limit at the next fact ID. The first disputed candidate lacks parent support, adds an incompatible condition and targets region IDs with fact relations. |
| Operations handoff | 941 | 768 | Limit in the second fact's evidence object. The first fact also combines `suggested_action/pending_condition`. Later source spans never reach the provider. |
| Minimal decision control | 349 | 376, 376 | EOS twice. A syntactically complete `proposal/pending_condition` for an explicit approval fails type/state validation. |
| W3.3 worked source 1 | 1011 | 768 | Limit in a string before JSON completion. |
| W3.3 worked source 2 | 910 | 768 | Limit in a string before JSON completion. |

The old request asked for the whole source identity and canonical region IDs in every completion. A single fact also asked for a generated ID, separate kind and state, repeated exact quotations in evidence and qualifiers, and keys with null or empty values. The empty-envelope fit estimate did not include that expansion. All capped responses stopped at the fixed output budget while prompt plus output remained within the context window. The existing evidence and canonical conversion stages received none of the ten responses. The observed failures precede deterministic conversion. An isolated A0 rerun captures the exact rendered old-format prompt and real completion on the new development case. Historic W3.5 traces retain token metrics and raw completion text. The original rendered prompts were not archived. The W3.5 runtime configuration disabled reasoning and its persisted traces contain no separate reasoning count. [Original raw smoke](../../outputs/w3_5-2026-12-01-native-02/smoke/native-trace.json) · [Original complete typed failures](../../outputs/w3_5-2026-12-01-native-02/smoke-repeat/native-trace.json) · [A0 request capture](../../outputs/w3_5_1-2026-12-02/a0-gate-a/native-trace.json)

## Compact contract and deterministic expansion

The host sends `{"b":1,"own":{"1":"…"},"ctx":{"2":"…"}}`. Keys in `own` are one-based region positions in the actual immutable source. Nearby `ctx` slots may supply evidence. The response `{"b":1,"r":[{"i":1,"f":[{"k":"decision"}]}]}` is a batch receipt with one outcome per owned slot. An empty `f` says the model produced no finding for that slot. `u:true` records insufficient evidence. The runtime binds this synchronous response to the current request and host snapshot. The batch ordinal and exact receipt set are verified. No model-generated UUID, fingerprint, report revision or timestamp participates in binding. [Wire translation](../../src/persianasr/meeting_compact.py) · [Provider integration](../../src/persianasr/meeting_inference.py)

| Wire field | W1 mapping |
|---|---|
| `k` | One explicit tag maps to exactly one W1 kind and state. `decision` becomes active confirmed decision, `proposal` is an unconfirmed proposal, `action` becomes committed action, `conditional` becomes pending conditional decision and `dispute` becomes disputed decision. Historical tags convey state directly. Other tags cover suggestions, agreements, questions, risks, blockers, cancellation and action variants. |
| `q` or primary slot text | Exact substring if supplied. Otherwise the trimmed literal source region is both the extractive claim text and its primary supporting quotation. A region-only reference remains broad. No token or character span is inferred. |
| `e`, `n`, `a` | Explicit supporting, contradicting or answering region slots. Exact quotations come from the authorized snapshot. |
| `c`, `o`, `d` | Literal condition, owner and deadline. At least one supporting quotation must contain the supplied phrase. Missing fields remain null. Dates remain literal and unnormalized in this slice. |
| `rel` | Explicit triples identify relation type, earlier authorized target slot and target finding ordinal. The deterministic ID is `f-{slot}-{ordinal}`. Explicit supersession and cancellation copy the earlier target's exact anchor quotation as history. W1 validates the relation and its compatible predecessor state. |
| Host source and timing | The worker supplies the exact source identity, snapshots, region geometry and report lineage. Evidence timing uses the original transcript metadata. Authored qualification regions retain unknown timing. |

GBNF branches constrain kind-specific members. Action tags admit owner and deadline, conditional tags require the condition, and resolved-question tags require answer references. The parser and standard W1 fact validation apply independently of grammar generation. The W3.2 ledger still checks coverage and exact citations. The W1 graph checks relationship targets and rejects nonrepresentable states. The wire mapping cannot decide semantic entailment. Output fitting now reserves a measured facts-bearing sample with an action and decision per owned slot. This is a conservative planning sample for simple cases, with the established cutoff and atomic commit protections enforcing hard limits. [GBNF and host validation](../../src/persianasr/meeting_compact.py) · [Fit and retries](../../src/persianasr/meeting_inference.py) · [Canonical history](../../src/persianasr/meeting_intelligence_history.py)

## Controlled variants

| Variant | Only intended experiment change |
|---|---|
| A0 | Re-run the W3.5 typed envelope on the new Gate A source. |
| A1 | Compact receipts and fact tags, using the existing llama.cpp JSON-schema request. |
| A2 | Same compact prompt and host mapping with ordered, type-specific GBNF instead of a JSON-schema request. |
| A3 | Same A2 grammar and mapping. Add one example with literal qualifiers and one explicit unknown case after A2 omitted the two Gate B qualifiers. |
| A4 | Same A3 prompt and mapping. Bind the response grammar to the actual batch ordinal and require the exact ordered owned receipts. Each finding, qualifier and abstention remains a model selection. |

All variants use the original Qwen3-4B Q4_K_M hashes, CUDA0 and 37 layers, context 4096, output limit 768, safety margin 128, seed 42, temperature 0, native RAM floor 2 GiB and sampled GPU ceiling 3584 MiB. The native runner captures the exact completion request, response, tokenizer counts, reasoning fields when present, sampler metrics and reopened W2 revision. Each variant uses disposable Studio storage. The replay and ordinary Studio entry points retain their existing defaults. [Pinned profile](../../configs/meeting-demo-profile.json) · [Reproduction runner](../../scripts/qualify_w3_5_1.py)

| Variant and case | Prompt / generated tokens | Worker seconds | Saved report and assessment |
|---|---:|---:|---|
| A0 · Gate A | 449 / 663 twice | 57.125 | No report. The two raw candidates were `discussion/open` for context and `action_commitment/open` for the decision. Both failed kind/state validation on both calls. |
| A1 · Gate A | 819 / 28 | 7.875 | Revision 1, Gate A pass. |
| A2 · Gate A | 819 / 28 | 7.641 | Revision 1, Gate A pass. |
| A2 · Gate B | 855 / 44 | 8.250 | Revision 1, Gate B fail. Decision, action and proposal were correctly distinguished. The owner and deadline were absent. |
| A3 · Gate A | 1025 / 32 | 7.969 | Revision 1, Gate A pass. A first assessment incorrectly counted the literal contextual discussion as an extra finding. The assessment now accepts contextual discussion at slot 1 and still requires exactly the one supported decision. The unchanged prompt and source were rerun in a fresh root. |
| A3 · Gate B | 1061 / 48 | 7.453 | No report. The raw action contained both literal qualifiers. No receipt was returned for the third, proposal region. The worker failed closed for incomplete coverage. |
| A4 · Gate A | 1025 / 32 | 7.046 | Revision 1, Gate A pass. |
| A4 · Gate B | 1061 / 60 | 7.562 | Revision 1, Gate B pass. One confirmed decision, one action with `رها` and `تا چهارشنبه`, and one separate unaccepted proposal. |

Across all 12 W3.5.1 executions, 13 completion calls ended at EOS and produced syntactically complete JSON. None hit the output ceiling. Four A0 candidates across its two identical responses failed kind/state validation. A3's Gate B failed on the absent receipt. All five A4 executions passed compact parsing, exact receipt and evidence validation. Three A4 outputs reached canonical history, and two met the full reference. Actual requests using only the GBNF argument completed successfully on the pinned llama.cpp build. Recorded responses exposed no reasoning fields, and the runtime disables thinking. These are measured runs with synthetic sources and wall times include startup and device conditions. [A1 native request and output](../../outputs/w3_5_1-2026-12-02/a1-gate-a/native-trace.json) · [A2 missing qualifiers](../../outputs/w3_5_1-2026-12-02/a2-gate-b/assessment.json) · [A3 missing receipt](../../outputs/w3_5_1-2026-12-02-qualification/a3-gate-b/native-trace.json) · [A4 successful B](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-b/native-trace.json)

## Frozen negative cases

| Case | Native observation | Result |
|---|---|---|
| Necessity, rejected proposal and embedded instruction | Generic necessity was labeled `decision`. The unaccepted proposal remained `proposal` and the unresolved question remained `question`. The embedded instruction was mislabeled `revision` without identifying a predecessor. W1 rejected the whole result with “Lifecycle event requires one identified predecessor”. | **FAIL**, no report. |
| Decision condition across regions | The model emitted an active decision on the first region and a separate pending conditional fact on the second. It found the literal condition but omitted the supporting link between the two regions. The structurally valid report saved with a materially wrong active decision. | **FAIL**, isolated revision 1 retained as evidence. |
| Supersession and unresolved contradiction | The first decision stayed active. The model labeled the second `revision` but omitted its required relation. The contradiction was labeled `dispute`. W1 rejected the revision with the same predecessor error. | **FAIL**, no report. |

The adapter did not infer a lifecycle relationship, force a condition onto an earlier fact or convert the raw necessity into a reported commitment. Failure in the split conditional case shows that literal supporting text and structural acceptance alone cannot establish semantic correctness. The original conflict risk remains open because the only conflict trial was rejected. All three raw outputs, offline validation causes and per-case comparisons remain available. No further prompt tuning used these cases. [Native negative diagnostics](../../outputs/w3_5_1-2026-12-02-a4/negative-diagnostics.json) · [Semantically wrong saved condition trial](../../outputs/w3_5_1-2026-12-02-a4/a4-negative-condition/assessment.json)

## Resource and Studio verification

Available physical RAM reached a sampled minimum of 4,679,098,368 bytes across the 12 trials. Peak whole-device GPU usage was 3063 MiB. Peak measured child working set was 775,086,080 bytes, and peak private bytes were 4,039,843,840. The runtime confirmed 37 layers and ASR release for each native launch. All owned processes exited. The approximately 200 ms sampler recorded 449 RAM samples and 445 GPU samples. Headroom and peaks are observations for this workload on this laptop. [Pinned safety thresholds](W3_4_ANALYSIS_WORKER.md#resources-and-failure-behavior)

The actual Studio reopened A4 Gate A and B in Chrome after the inference sessions closed. The screenshots show revision 1, supporting quotations and the source region. Gate B also shows the named owner and deadline. Evidence navigation preserves untimed source metadata. The saved canonical reports match their revision 1 HTTP reads. Both report presentations contain empty recap and topic lists. The browser observed no page requests outside Studio's loopback origin. [Decision and evidence screenshot](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-a/decision-evidence.png) · [Action and evidence screenshot](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-b/action-evidence.png) · [A4 Gate A revision](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-a/w2-revision-1.json) · [A4 Gate B revision](../../outputs/w3_5_1-2026-12-02-a4/a4-gate-b/w2-revision-1.json)

The full feasible Python suite completed with 885 passes, zero failures, two media skips because FFmpeg and ffprobe were unavailable, and two opt-in native GPU and pretrained ASR deselections. The Studio JavaScript suites completed with 138 passes and zero failures or skips. Ruff lint and formatting and the browser helper's syntax check passed. The Python additions cover receipt binding, type/state mappings, exact quote scope, literal qualifiers, lifecycle link mapping and the prior replay path. [Compact tests](../../tests/unit/test_meeting_compact.py) · [Exact counts](W3_5_1_ACCEPTANCE.json)

## Verdicts

| Gate | Verdict |
|---|---|
| Structural generation reliability | **PASS** for observed A4 JSON and owned receipt structure, five of five. |
| Native Gate A | **PASS** with actual stored decision, exact evidence and browser reread. |
| Native Gate B | **PASS** with actual stored decision, commitment, owner, literal deadline and rejected proposal classified separately. |
| Targeted negative semantics | **FAIL**, zero of three. |
| Evidence integrity | **PASS** for exact authorized citations and stored snapshot bindings in A4. Semantic sufficiency failed in the split conditional case. |
| Atomic persistence | **PASS** for successful A4 saves, reopen and safe rejection of invalid relationships. |
| Resource safety | **PASS** for the measured window. |

Keep the delivery recovery scoped to the explicit A4 qualification variant. A further development phase should address condition attachment, explicit predecessor extraction and instruction-like transcript text using development material, then verify on new frozen qualification cases. The observed outputs do not establish release-level semantic acceptance. [W3 evaluation criteria](W3_SEMANTIC_ACCEPTANCE_PLAN.md)

## Reproduce the run

Use the existing pinned Windows installation and run the commands serially from the repository. Use a fresh output directory and keep the standard generation setting disabled.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$out = 'outputs/w3_5_1-repro'
foreach ($variant in @('a0', 'a1', 'a2', 'a3', 'a4')) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_5_1.py --out $out --variant $variant --case gate-a
    if ($LASTEXITCODE -ne 0) { break }
}
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_1.py --out $out --variant a4 --case gate-b
foreach ($name in @('negative-necessity-instruction', 'negative-condition', 'negative-change-conflict')) {
    .\.venv312\Scripts\python.exe scripts/qualify_w3_5_1.py --out $out --variant a4 --case $name
    if ($LASTEXITCODE -ne 0) { break }
}
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out $out --serve a4-gate-b
```

In the reopened Studio, select the synthetic job, choose «مرور جلسه» and open the action's evidence. The captured files are reproduced with the browser helper using the printed loopback address, job ID, a fresh Chrome profile, output PNG path and fact ID `f-2-1`. Every attempt records its precise request and raw output in `native-trace.json`, the frozen reference and source, the W2 read and `assessment.json`. Saved runs also record `w2-revision-1.json` and the unmodified W1 sidecar under the attempt's `studio` directory. [Browser helper](../../scripts/inspect_w3_5_studio.cjs)
