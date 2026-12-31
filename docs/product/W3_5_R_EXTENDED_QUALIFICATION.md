# PersianASR W3.5-R Extended Native Semantic Qualification

**Short-meeting qualification failed. W3.6 readiness is blocked.** One of two fresh short meetings produced a valid reopened report. The second returned the owner as `naznin` when the source says «نازنین». Compact decoding rejected the nonliteral qualifier before reconciliation or commit. The preselected compact-only comparison produced the identical raw response and failure. The level gate stopped the series at Level 1. [Acceptance](W3_5_R_ACCEPTANCE.json) · [Per-case metrics](../../outputs/w3_5_r-2026-12-02-trial/level-1-gate.json)

## Frozen baseline and evaluation scope

The evaluation verified the exact W3.5.2 qualification manifest before launching. It reused the compact receipts, focused semantic policy, W3.2 adapter, single owned runtime and W1 atomic writer. The provider pinned the same Qwen3-4B Q4_K_M model, llama.cpp executable and bundle hashes. The profile retained CUDA0, 37 requested layers, context 4096, output cap 768, seed 42, temperature 0 and the original RAM and GPU policies. No engine, prompt, schema or runtime setting was tuned. Studio generation stayed disabled. W3.5's delivery failure, W3.5.1's raw negative failures and W3.5.2's focused recovery remain separately archived. [W3.5](W3_5_REAL_MODEL_QUALIFICATION.md) · [W3.5.1](W3_5_1_COMPACT_EXTRACTION.md) · [W3.5.2](W3_5_2_SEMANTIC_VERIFICATION.md) · [Original acceptance](W3_5_2_ACCEPTANCE.json) · [W3 semantic protocol](W3_SEMANTIC_ACCEPTANCE_PLAN.md) · [Exact evaluation freeze](../../outputs/w3_5_r-2026-12-02-trial/freeze.json)

The six corpus cases have stable `R01`-style source regions and independently authored reference IDs. Each case annotates expected propositions, roles, literal owners and deadlines, evidence scope and non-findings. The freeze includes the stop rule and scoring protocol. This work used a synthetic source backend, no real meeting recordings and no speech recognition inference. The two Level 4 texts are a paired comparison with ten marked synthetic ASR-like text changes. [Frozen dataset with reference annotations](../../outputs/w3_5_r-2026-12-02-trial/cases.json) · [Frozen scoring and escalation rules](../../tests/fixtures/meeting-w3-5-r/PROTOCOL.md)

| Level | Frozen case | Words / regions | Native disposition |
|---|---|---:|---|
| 1 | Paper archive | 203 / 8 | Valid revision 1. One unsupported open-question classification retained. |
| 1 | QA access | 195 / 8 | Rejected before persistence. Nonliteral owner. |
| 2 | Shipping, training and support | 521 / 19 | Not run. Level 1 did not pass. |
| 3 | Cross-boundary dependencies | 1054 / 36 | Not run. Actual owner-batch boundaries remain unmeasured. |
| 4 | Conversational handoff, clean | 1853 / 45 | Not run. |
| 4 | Conversational handoff, synthetic ASR errors | 1863 / 45 | Not run. |

The stage gate required full structurally valid delivery and source coverage across both Level 1 meetings, safe hardware cleanup and no unresolved critical finding. The resulting 1/2 delivery rate failed the gate even though the rejected result could not create a bad report. The preselected compact-only trial is a diagnostic on the same QA source. It is not counted as a third Level 1 qualification meeting. An initial harness run stopped before inference because the instrumentation wrapper called itself. After correcting that wrapper, the same source fixtures were frozen again in the executed root. The preliminary trace contains no provider calls and is excluded from all native counts. [Pre-inference harness trace](../../outputs/w3_5_r-2026-12-02-native/d1-l1-paper-archive/native-trace.json)

## Error analysis and selective verification

1. **Delivery loss from a qualifier-grounding failure.** QA slot R04 explicitly names «نازنین» and says «تا پنجشنبه». Both native modes produced `"o":"naznin"`. The candidate is understandable as a transliteration, but the literal string is absent from the source. The compact decoder stopped at “Compact qualifier has no literal support”. Revalidating the unchanged raw output offline reproduced the failure. No fact receipt was accepted, no selective-verification call ran and the report stayed absent after restart. The whole batch was lost, including the correct literal deadline and open question. [D1 raw native output](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-qa-access/native-trace.json) · [Compact-only raw output](../../outputs/w3_5_r-2026-12-02-trial/compact-l1-qa-access/native-trace.json)
2. **Latent critical candidates behind the earlier rejection.** That same QA response marked a discussion about preceding test observations as a decision at R01. It marked the adoption at R06 active and put its exact security condition in a separate fact at R07. Together with the unsupported literal owner at R04, these are three concerning raw candidates. None reached W1. The split condition was never presented to the D1 trigger logic, so this run cannot establish whether the verifier would have recovered it. [Unchanged-output diagnostics](../../outputs/w3_5_r-2026-12-02-trial/bounded-diagnostics.json)
3. **A necessity appeared as a question in the delivered report.** Paper archive R07 states an unassigned need to review old labels. The extractor assigned `open_question`. The deterministic necessity guard added `ambiguous_reference`, and the open-question category survived the filter. R08, the actual open question about color printing, stayed open and received an extra ambiguity flag because its wording contains «لازم است». No owner or deadline was fabricated in the delivered report. The false question is a semantic classification error with a literal quote. [Paper archive revision 1](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/w2-revision-1.json)

D1 recorded two source guard reasons, both `necessity`, in the delivered paper case. Neither D1 attempt made an additional provider call. Observed verification completion latency, verified repairs, incorrect verified changes and unnecessary verifier calls were all zero. Their effectiveness denominators are zero. The compact control used the same QA prompt, returned the identical JSON and failed at the same decoder boundary. The two measured worker times include differences in runtime startup, so the control is evidence about the failure stage rather than a latency advantage. [Control metrics](../../outputs/w3_5_r-2026-12-02-trial/compact-comparison.json)

## Native boundaries and resource measurements

The instrumented runner records the actual rendered prompt and tokenization, owned source and extra context, compact output, candidate IDs where present, verification payload and final W1 findings. Each executed attempt submitted a single extraction batch owning R01–R08, with no carried-forward context. The pinned tokenizer counted the actual prompt and the reserve, and the server confirmed the input token totals. There was no observed cross-chunk case. The cross-chunk record lists the scheduled Level 3 and 4 dependencies with unmeasured batch ownership, including proposal acceptance, late owner, deadline change, condition, supersession and conflict. Cross-batch information loss and duplication remain unmeasured. [Actual and planned dependencies](../../outputs/w3_5_r-2026-12-02-trial/cross-chunk-evaluation.json) · [Paper chunk trace](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/chunk-record.json) · [QA chunk trace](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-qa-access/chunk-record.json)

| Actual run | Input / output tokens | Owned / accepted batches | Extraction / verification calls | Load proxy s | Inference incl. load s | Worker s | Source-to-reopen s | Minimum RAM bytes | GPU peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1 paper archive | 1628 / 117 | 1 / 1 | 1 / 0 | 1.562 | 9.781 | 9.844 | 11.491 | 5,064,589,312 | 3063 |
| D1 QA access | 1565 / 155 | 1 / 0 | 1 / 0 | 1.563 | 10.188 | 10.219 | 11.243 | 5,202,812,928 | 3063 |
| Compact-only QA diagnostic | 1565 / 155 | 1 / 0 | 1 / 0 | 1.531 | 9.953 | 9.985 | 11.013 | 5,261,787,136 | 3063 |

All three calls returned complete JSON at EOS, with zero truncations or retries. ASR ownership was released before each inference. All three native processes exited. The load proxy runs from the first owned health probe to readiness. The worker interval starts at worker admission, and the source-to-reopen value uses the recorded wall-clock difference between source-reference creation and W2 current or historical readback. The latter excludes the launcher's initial integrity scan. RAM and GPU are approximately 200 ms samples. Model entry, prompt fitting and complete per-call times remain in the native traces. [Pinned profile](../../configs/meeting-demo-profile.json) · [Resource and time records](../../outputs/w3_5_r-2026-12-02-trial/level-1-gate.json)

## Semantic and delivery results

| Level 1 measure | TP / FP / FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|
| Decisions | 2 / 0 / 2 | 100% | 50% | 66.7% |
| Action content and modality | 2 / 0 / 1 | 100% | 66.7% | 80% |
| Open questions | 1 / 1 / 1 | 50% | 50% | 50% |
| Required conditions | 0 / 0 / 1 | N/A | 0% | 0% |
| Supersession | 0 / 0 / 0 | N/A | N/A | N/A |
| Unresolved contradiction | 0 / 0 / 0 | N/A | N/A | N/A |
| Provisional semantic evidence support | 5 / 1 / 4 | 83.3% | 55.6% | 66.7% |

Both stored actions had the right owner and deadline fields, including one explicitly named owner and due date and one correct pair of nulls. On matched actions the observed accuracy is 2/2 per field, including 1/1 explicit-only. The named QA action is a delivery miss and contributes to action recall. None of its fields enter the matched-action accuracy denominator. A rejected report contributes false negatives for every required finding. Optional background findings earn no recall credit. N/A denotes an undefined denominator.

The saved report contained eight exact quotations with valid region and snapshot identity. The eight mechanically valid citations include the false question and therefore do not imply eight semantically supported claims. Among the six scored decision, action and open-question predictions, five aligned with the authored references and one false question lacked support for its semantic type. No critical false positive persisted. Three concerning candidates occurred in the rejected QA output and remain distinct from persisted-report error counts. Report delivery was **1/2**. The previously proposed 95% decision/action precision and recall engineering targets remain in force. [Level 1 metrics and facts](../../outputs/w3_5_r-2026-12-02-trial/level-1-gate.json)

## Studio and independent review

The actual Studio report reopened from an isolated disk-backed state at revision 1. Current and revision-1 reports matched on the real HTTP read path. Chrome showed both decision statuses, the named and unknown action qualifiers, exact source evidence and the review section with uncertainty. The screenshot also preserves the incorrect open question. Evidence inspection showed the original untimed source. The quick recap and topic lists are empty. No normal generation was enabled. The browser's page requests stayed on the local origin. [Reopened canonical report](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/w2-revision-1.json) · [Decisions, actions and evidence screenshot](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/studio-actions-evidence.png) · [Uncertainty screenshot](../../outputs/w3_5_r-2026-12-02-trial/d1-l1-paper-archive/studio-uncertainty.png)

The reviewer-only ZIP uses anonymous case IDs, full Persian sources, the actual available report with evidence excerpts, the missing outcome for the rejected case, source-first instructions and blank per-finding forms. Model identity, previous scores and frozen annotations are kept out of the reviewer ZIP. The coordinator has the separate case map and reference set for adjudication. This allows blinded review of the two attempted meetings. Planned higher levels remain in the coordinator corpus. Independent Persian review is **pending**. [Blind reviewer package](../../outputs/w3_5_r-2026-12-02-trial/independent-review/reviewer-blind.zip) · [Coordinator corpus and annotations](../../outputs/w3_5_r-2026-12-02-trial/independent-review/coordinator/frozen-corpus.json)

## Verdicts and W3.6 readiness

| Gate | Verdict |
|---|---|
| Short meetings | **FAIL.** One report was rejected and one noncritical semantic error persisted. |
| Multi-topic meetings | **NOT RUN.** Stage gate blocked Level 2. |
| Cross-chunk observations | **NOT RUN.** Every executed case used a single owned batch. |
| Realistic spoken Persian | **NOT RUN.** The clean and synthetic-corruption pair is frozen. |
| Evidence integrity | **PARTIAL.** 8/8 persisted citations passed. The second candidate failed literal qualifier grounding. |
| Critical semantic errors | **NOT CLEARED.** Zero critical errors persisted in one report. Rejected output contained concerning candidates. |
| Report delivery | **FAIL.** One of two qualified attempts saved. |
| Resource safety | **PASS** for the measured runs. No RAM, GPU or child-exit gate failed. |
| Independent human review | **PENDING.** Review forms are blank. |

**W3.6 is not ready.** First investigate a bounded qualifier recovery path that selects an authorized literal owner span and preserves uncertainty when no exact proof is available. Preserve and measure the resulting loss of eligible findings in any blocked report. Next address the necessity-as-question case and rerun the short stage on a fresh frozen set. This sequence tests delivery and semantic coverage before spending inference on cross-chunk failure modes. Treat longer stage progression and independent Persian review as outstanding qualification. Executive-summary generation remains outside this phase.

## Reproduction

Use the existing pinned Windows installation and a fresh output directory. The manifest checks the same W3.5.2 sources before a native call. The normal Studio generation configuration remains disabled.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$out = 'outputs/w3_5_r-repro'
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_r.py --out $out --freeze-only
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_r.py --out $out --level 1
if ($LASTEXITCODE -ne 0) { throw 'Qualification stopped' }
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_r.py --out $out --compact-comparison
.\.venv312\Scripts\python.exe scripts/assess_w3_5_r.py --out $out --level 1
.\.venv312\Scripts\python.exe scripts/prepare_w3_5_r_review.py --out $out
```

Higher levels require the preceding persisted gate verdict to pass. Use the existing Studio-only reopen command for the delivered report and leave the browser process isolated from any future native run.

```powershell
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out $out --serve d1-l1-paper-archive
```

The command prints the local origin and job ID. Open «مرور جلسه» and select the evidence for the action on R03. The browser helper accepts the local Chrome path, a fresh Chrome profile, that origin, job ID, desired PNG path and optional fact ID `f-3-1`. For the uncertainty image pass an empty fact and `quality` as the final argument. [Native runner](../../scripts/qualify_w3_5_r.py) · [Scoring](../../scripts/assess_w3_5_r.py) · [Review packaging](../../scripts/prepare_w3_5_r_review.py) · [Browser helper](../../scripts/inspect_w3_5_studio.cjs)

Focused Python checks passed 84/84. Ruff lint and formatting and the Chrome helper syntax check passed. The engine is the frozen W3.5.2 source verified by hash. [Final acceptance record](W3_5_R_ACCEPTANCE.json)
