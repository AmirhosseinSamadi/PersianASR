# PersianASR W3.5 Real Local Model Qualification

**W3.5 verdict · FAIL for native canonical report delivery.** The installed model ran safely on the measured host. Zero of eight content trials produced a typed batch or a saved canonical report. Reference comparisons are developer-authored. Independent Persian review and qualification on recordings or hour-long meetings remain separate. [Acceptance record](W3_5_ACCEPTANCE.json) · [W3.4 smoke plan](W3_4_ANALYSIS_WORKER.md#w35-real-model-smoke-plan) · [Independent review protocol](../C1_2J_EVALUATION_PROTOCOL.md)

## Baseline and traceability

- The experiment uses the checked-out W3.4 worker. A mock file backend creates the **synthetic source** only. The source contains authored regions without timestamps, and a one-second test waveform supports the ordinary Studio job path. The title identifies the source as synthetic. The worker releases that backend before loading the **real** local Qwen provider. No speech recognition model runs. [Qualification runner](../../scripts/qualify_w3_5.py) · [Worker](../../src/persianasr/studio_analysis_worker.py)
- The native path is `ControlledAnalysisWorker.start` → `LlamaMeetingProvider.infer_canonical` → `OwnedLlamaServer` → typed batch receipts and W3.2 assembly → W1 validation and atomic append → W2 HTTP reread after restart. Instrumentation observes the actual calls and output without changing their arguments or results. The legacy synthesis settings remain in the pinned profile. The typed path uses its evidence-composed output contract, with recap and topics supplied empty by W3.4. [W3.3 provider flow](W3_3_CONTROLLED_INFERENCE.md) · [W3.2 adapter](W3_2_CANONICAL_ADAPTER.md) · [Resource and staging architecture](W3_ENGINE_ARCHITECTURE.md)
- The frozen fixture covers explicit approval, unconfirmed proposals, generic necessity, commitments, split conditions, supersession, unresolved conflict, unknown ownership and dates, multiple regions, unresolved questions, informal Persian, English abbreviations and a transcript-embedded instruction. The development smoke and two previously authored W3.3 cases are reported separately from the three held-out transcripts. The longer held-out input has 31 canonical regions and material findings at its end. A new job binds a new UUID and fingerprint, so the two smoke runs repeat the same authored text and settings with different bound prompts. No prompt, contract or profile tuning occurred. [Frozen qualification references](../../tests/fixtures/meeting-w3-5-qualification.fa.json) · [Supplementary controls](../../scripts/qualify_w3_5_controls.py) · [W1 worked references](../../tests/fixtures/meeting-intelligence-v1.fa.json)
- Historical C1.2B demonstrated native execution with insufficient headroom on one long run. C1.2C identified factual and long-process failure modes. C1.2D separated process working set, private commit and host pressure. They inform the measurements here and carry no new canonical delivery or semantic credit. [Engine audit](W3_ENGINE_AUDIT.md) · [C1.2B](../C1_2B_NATIVE_ACCEPTANCE.md) · [C1.2C](../C1_2C_RECOVERY.md) · [C1.2D](../C1_2D_MEMORY_ACCEPTANCE.md)

## Exact runtime configuration

| Parameter | Verified configuration |
|---|---|
| Model | `Qwen/Qwen3-4B-GGUF@bc640142c66e1fdd12af0bd68f40445458f3869b:Q4_K_M` |
| Model SHA-256 | `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |
| Runtime | Installed llama.cpp b12244 CUDA bundle, executable SHA-256 `dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6` |
| Dependency manifest SHA-256 | `8131aed42defc86549452e7a5212e42a8f0d731c2f6f644bf662d0f4790d1` |
| Host GPU | RTX 3050 Laptop GPU, 4096 MiB, NVIDIA driver 566.26 |
| Placement and cache | CUDA0, 37 layers, KV offload on, one slot, mmap and repack off, fit off, host buffer on, 0 MiB prompt RAM cache |
| Context and decoding | 4096 context, 768 output, 128 safety tokens, seed 42, temperature 0, reasoning off |
| Work and deadline | At most 32 source regions initially per fit, 128 batches, one batch per owned process, 1800 s total timeout |

The launcher resolves paths to absolute paths and verifies the model, executable, manifest and every manifest-listed dependency before native admission. The runtime verifies them again. Launch settings derive from the existing profile. Each attempt stores the resolved profile, all artifact digests and raw counters locally. [Pinned profile](../../configs/meeting-demo-profile.json) · [Runtime checks](../../src/persianasr/meeting_local.py)

## Measurement and scoring rules

The Windows owned-process sampler targets 200 ms. It reports process working set and private bytes, minimum available physical RAM and sampled whole-device GPU peak. A separate 200 ms qualification sampler records host available RAM, system commit and commit limit from Windows. The observer records pre/post GPU and memory values, layer placement and child exit. Sampling can miss transient extrema. Entry time includes integrity verification, admission and startup. The first owned health query to confirmed ready is a loading proxy. Completion HTTP time includes transport, prompt evaluation and decoding. The raw trace also records server token timings and probe counts. A candidate fit is distinct from a processed batch. A fitted batch is processed only after a response passes the typed contract and matches its owned-region receipts. [Runtime sampler](../../src/persianasr/meeting_resources.py) · [Batch fit and processing](../../src/persianasr/meeting_inference.py)

Report-level metrics match facts one-to-one by proposition, polarity, scope and effective state. A decision pending a condition must preserve the condition and its source. Strict action matching includes action, owner and deadline, with explicit unknowns and relative dates scored exactly as specified. Superseded decisions and unresolved conflicts are evaluated separately from active or conditional decisions. Open questions must remain open and refer to the same information. Unmatched delivered items are false positives. A missing expected item is a false negative, including expected findings in a case without a delivered report. A zero denominator yields N/A. Evidence integrity requires the exact source identity, region and literal quote. Semantic support requires the cited words to entail the proposition and qualifiers. These separate item-level rates are N/A when no report facts were delivered. Partial transport output supports diagnosis and does not receive report-level credit. A repeat of the same smoke text remains a separate execution and counts once in the development reference metrics. [Frozen references](../../tests/fixtures/meeting-w3-5-qualification.fa.json) · [W3 semantic protocol](W3_SEMANTIC_ACCEPTANCE_PLAN.md)

## Native observations

| Content trial | Regions | Prepared / accepted batches | Prompt tokens at completion | Output tokens and stop | Worker seconds |
|---|---:|---:|---:|---|---:|
| Development smoke | 2 | 1 / 0 | 443 | 768, limit | 21.563 |
| Development smoke repeat | 2 | 1 / 0 | 444 | 604, EOS, twice | 30.296 |
| Release readiness | 7 | 1 / 0 | 863 | 768, limit | 21.734 |
| Registration review | 9 | 1 / 0 | 1074 | 768, limit | 22.235 |
| Operations handoff | 31 | 1 / 0 | 941 | 768, limit | 22.235 |
| One-region decision control | 1 | 1 / 0 | 349 | 376, EOS, twice | 21.922 |
| W3.3 worked source 1 | 9 | 1 / 0 | 1011 | 768, limit | 22.188 |
| W3.3 worked source 2 | 13 | 1 / 0 | 910 | 768, limit | 22.437 |

Across the eight trials, all ten native completion calls returned content. Six stopped at the output ceiling. Four returned complete JSON on two trials, with one bounded same-batch retry per trial. All four failed typed validation. The 31-region input probed 31, 15 and 7 regions. The corresponding minimum empty-receipt estimates were 1619, 869 and 496 tokens. Only the seven-region batch fit. Its first response failed, so the remaining regions and late findings never reached inference. The abort is a delivery failure even though the fit guard worked. [Per-attempt parser and scoring record](../../outputs/w3_5-2026-12-01-native-02/semantic-comparison.json)

| Measurement across the eight content trials | Observation |
|---|---|
| Available physical RAM just before worker start | 5,097,783,296–5,673,873,408 bytes |
| Minimum observed available physical RAM | 4,434,333,696 bytes in owned-process samples, 4,435,234,816 bytes in the separate host samples |
| Peak child working set and private bytes | 781,959,168 bytes working set and 4,040,138,752 private bytes |
| Peak system commit and observed limit | 17,567,846,400 of 25,005,711,360 bytes |
| Whole-device GPU | 0 MiB before and after each trial, peak 3063 MiB, 37 of 37 layers observed on every launch |
| Entry including integrity and startup | 5.485–6.015 s |
| First owned health request to confirmed ready | 1.438–1.812 s, excluding hash checks and setup before the first probe |
| Completion HTTP wall time | 7.781–16.485 s across ten calls, median 15.743 s |
| Capture cadence and cleanup | 742 owned RAM samples and 741 GPU samples at an approximately 200 ms cadence. Every owned runtime exited. |

Both resource probes also stayed within the accepted RAM and GPU limits. The largest observed native output exhaustion here occurred at the fixed 768-token decoding cap, with ample 4096-token context still available. A separate native context-budget probe measured a single-region prompt at 11,524 tokens and rejected it before any completion call. The native cancellation probe accepted a worker cancellation during the completion request, confirmed child exit and reopened the preexisting **manual test baseline** at revision 1. The committed history's SHA-256 stayed unchanged. Low-RAM shutdown was covered by the existing focused tests. The native session stayed above the floor, so no low-RAM shutdown was observed. [Smoke trace](../../outputs/w3_5-2026-12-01-native-02/smoke/native-trace.json) · [Oversized context trace](../../outputs/w3_5-2026-12-01-robustness/context-rejection/native-trace.json) · [Native cancellation preservation](../../outputs/w3_5-2026-12-01-robustness/owned-child-cancellation/preservation.json)

## Persian results and error analysis

| Cohort | Decisions TP / FP / FN | Actions TP / FP / FN | Open questions TP / FP / FN | Recall for each populated class |
|---|---|---|---|---|
| Development smoke, counted once | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / 0 | 0% decisions and actions |
| Three held-out meetings | 0 / 0 / 3 | 0 / 0 / 3 | 0 / 0 / 3 | 0% for all three classes |
| Supplementary development controls | 0 / 0 / 3 | 0 / 0 / 3 | 0 / 0 / 1 | 0% for all three classes |

Precision is N/A in every cohort because zero items were delivered. The held-out cohorts missed one unresolved conflict, one historical decision and one conditional decision included in the decision totals. No committed action was available to score owner or deadline correctness. Literal reference validity, semantic evidence support and unsupported-claim rate also have zero delivered denominators. No full candidate reached the evidence ledger or W3.2 assembly, so unsupported evidence and canonical conversion failure could be examined only as risks in raw output or exercised in deterministic regression tests. The 95% release thresholds remain future targets. [Per-case reference matching and diagnostics](../../outputs/w3_5-2026-12-01-native-02/semantic-comparison.json)

1. **Output expansion caused six aborts.** The native client constrains the response with the W1-derived schema and stops at 768 generated tokens. Fitting checks only the minimal empty-receipt envelope as its output-size estimate. Actual candidates include source identity and region IDs, text, literal quotes, qualifier records and relations, and can exceed this budget even for two short regions. The runtime correctly rejected the output stopped at the cap, and that response never received a typed batch or a retry. The longer cases show the same failure before any cross-batch reconciliation. [Fit and extraction](../../src/persianasr/meeting_inference.py) · [First native truncation](../../outputs/w3_5-2026-12-01-native-02/smoke/native-trace.json)
2. **Complete JSON still failed the kind/state contract.** For the explicit approvals, the minimal source and smoke repeat returned `proposal/pending_condition`. The smoke repeat also classified «من، رها، گزارش خطاها را تا چهارشنبه تحویل می‌دهم.» as `proposal/pending_condition`, omitted the explicit owner and deadline, and returned one receipt for two owned anchors. Pydantic rejected the incompatible kinds and states before receipt checks. The model-facing schema lists kinds and states independently, while the cross-field constraint lives in the runtime validator. Repeating the same batch returned the same invalid candidate on each trial. The observations implicate extraction and how the prompt and grammar express the contract. Their contributions were not isolated. [Kind/state rule](../../src/persianasr/meeting_intelligence.py) · [Complete malformed responses](../../outputs/w3_5-2026-12-01-native-02/smoke-repeat/native-trace.json)
3. **Generic necessity was labeled a commitment in a real extraction prefix.** The source says «لازم است گزارش خطاها آماده شود. هنوز کسی مسئولیتش را قبول نکرده.» The expected interpretation is a need with no personal commitment. The model emitted `action_commitment/pending_condition` for that text before the output was cut off. It also labeled «برای انتشار عمومی هیچ تصمیمی نگرفتیم.» as an action commitment in the same response. The transport rejected the cutoff response, the adapter was never called, and no report was saved. The observed error starts in model extraction. No downstream classifier or reconciliation step produced it. [Necessity and proposal trial](../../outputs/w3_5-2026-12-01-native-02/release-readiness/native-trace.json)
4. **Conflict recognition appeared in the raw prefix, with nonrepresentable evidence and relations.** The source gives «در متن اول آمده: تصویب شد ثبت‌نام عمومی باز شود.» and «در متن دوم آمده: تصویب شد ثبت‌نام عمومی بسته بماند.» and explicitly says neither has been resolved. The first proposed fact was `disputed_decision/disputed`, with both quotations marked `contradicts`, no parent `support` reference, a condition on an incompatible state and `conflicts_with` targets that were region IDs. The cap stopped later outcomes. No canonical relationship or report was produced, and simultaneous active decisions were neither observed nor ruled out. Supersession and the transcript-embedded budget instruction occur later in that transcript. Their behavior remains unassessed. [Unresolved conflict trial](../../outputs/w3_5-2026-12-01-native-02/registration-review/native-trace.json)

## Studio and qualification verdicts

The actual Cobalt Precision Studio was opened in Chrome on the reopened smoke job. The screenshot shows its Persian synthetic label and the message «هنوز گزارشی ثبت نشده است». The browser made zero external HTTP(S) page requests. The eight content trials reopened through the W2 HTTP route with `report: null` and the current source fingerprint intact. The cancelled probe reread the existing manual record through the actual revision route. A screenshot of decisions, actions, evidence, questions or revision on a **native-generated** report was unavailable. No example, replay or manual record was substituted. [Studio screenshot](../../outputs/w3_5-2026-12-01-native-02/smoke/studio-no-report.png) · [Browser observation](../../outputs/w3_5-2026-12-01-native-02/smoke/browser-inspection.json) · [W2 read after restart](../../outputs/w3_5-2026-12-01-native-02/smoke/w2-read.json)

| Gate | Verdict | Basis |
|---|---|---|
| Native model runtime | **PASS** | Frozen executable and model verified, all ten owned processes reached ready and exited, actual Qwen completions observed. |
| Resource safety | **PASS** for measured runs | 2 GiB floor, GPU admission and peak policy preserved and observed, with 37 of 37 layers placed and no ASR overlap. Native low-memory shutdown remains unobserved. |
| Provider integration | **PARTIAL** | Actual transport, template, tokenizer and bounded recovery verified. Typed batch acceptance was zero. |
| Canonical report validity | **BLOCKED** | No complete native candidate reached W3.2 or W1 validation. |
| Atomic persistence | **PARTIAL** | Rejection and cancellation preserved committed state, including prior manual history by hash. Successful native append remains unobserved. |
| Studio read-path compatibility | **PARTIAL** | Empty native outcome and historical manual revision verified. Native generated report display remains blocked. |
| Preliminary Persian semantic quality | **FAIL** | Zero delivered findings and observed extraction errors. Independent Persian review remains pending. |
| Report completeness | **FAIL** | Zero native reports. W3.4 also leaves quick recap and topic notes empty by design. |

The initial source-preparation attempt stopped before provider invocation because the launcher expected trailing separators and the canonical builder assigns newlines to the following region. The qualification runner now ignores those boundary newlines only for fixture comparison and retains the actual snapshot unchanged. A new run root was frozen before the first native call. The 88 focused local-runtime, typed-inference and adapter tests passed. Standard Studio generation responded with HTTP 503 throughout. [Runner](../../scripts/qualify_w3_5.py) · [Acceptance record](W3_5_ACCEPTANCE.json)

## Reproduction on the target laptop

Use the existing Windows environment and pinned local assets. Run the study serially and leave the normal Studio generation configuration disabled. Use fresh directories under `outputs/`. After the first smoke, the launcher requires qualifying runtime and resource observations before the longer cases. Stop the series immediately on a runtime cleanup or resource-gate failure.

```powershell
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out outputs/w3_5-repro --case smoke
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out outputs/w3_5-repro --case smoke --attempt smoke-repeat
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out outputs/w3_5-repro --case release-readiness
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out outputs/w3_5-repro --case registration-review
.\.venv312\Scripts\python.exe scripts/qualify_w3_5.py --out outputs/w3_5-repro --case operations-handoff
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_controls.py --out outputs/w3_5-repro-controls
.\.venv312\Scripts\python.exe scripts/qualify_w3_5_robustness.py --out outputs/w3_5-repro-robustness
```

Inspect `native-trace.json`, `snapshot.json` and `w2-read.json` in each attempt. A later successful run can be opened via `scripts/qualify_w3_5.py --out outputs/w3_5-repro --serve <attempt>`, using the existing Python executable. Open the printed loopback address, select the synthetic job and choose «مرور جلسه».

To reproduce the empty browser view from this run, start standard Studio on the isolated smoke job's existing storage.

```powershell
.\.venv312\Scripts\python.exe -m persianasr studio --output outputs/w3_5-2026-12-01-native-02/smoke/studio --port 8765
```

In another PowerShell window, capture the same view to a fresh destination.

```powershell
node scripts/inspect_w3_5_studio.cjs 'C:\Program Files\Google\Chrome\Application\chrome.exe' outputs/w3_5-chrome-repro http://127.0.0.1:8765 73c343d6-079a-4277-b7f2-5d5d149eaa4a outputs/w3_5-repro-no-report.png
```

Close Studio when done so it releases exclusive ownership of the root. [Studio browser capture](../../scripts/inspect_w3_5_studio.cjs) · [W2 launch and workspace](W2_PRODUCTION_INTEGRATION.md)

## Next implementation step

Qualify a smaller **model-facing** extraction record on development fixtures. Let the host supply and verify the source identity and map short local region slots to canonical IDs. Constrain output by fact kind and make absent qualifiers compact, especially for proposals and unresolved statements. Fit batches against a measured facts-bearing response bound. Keep the W1 schema, validation, atomic commit and hardware limits. First require a real, grounded saved report from a one-region decision and a two-region decision-plus-commitment case. Then require an end-to-end multi-region conflict and necessity regression. Use a new frozen held-out set after any prompt or extraction change. [W3.2 mapping](W3_2_CANONICAL_ADAPTER.md) · [W3 semantic acceptance](W3_SEMANTIC_ACCEPTANCE_PLAN.md)
