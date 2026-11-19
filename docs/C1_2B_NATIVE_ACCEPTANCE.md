# C1.2B — Local Qwen installation and Studio acceptance

Acceptance record prepared: 2026-11-12 (client date). Repository: `D:\PersianASR`.
Native diagnostics retain their original recorded timestamps.

**Disposition: isolated technical demonstration available; production quality and resource acceptance withheld.**
The approved assets were downloaded, verified, installed, and exercised on both CPU and
the RTX 3050 Laptop GPU. Studio can generate, display, cite, edit, save, and reload a real
local-model report. Normal application defaults still disable generation. Native drafts
contained factual overstatements and awkward Persian; the displayed corrected report is
agent-edited, not independently human-approved. A valid quotation does not prove that a
claim follows from it. No external LLM API was used.

## 1. Downloaded artifacts and integrity

All four approved files passed exact size and full SHA-256 verification before execution
or extraction. No model revision, runtime version, or dependency was substituted.

| Artifact | Verified bytes | SHA-256 |
| --- | ---: | --- |
| Qwen3-4B-Q4_K_M.gguf | 2,497,280,256 | `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |
| llama-b12244-bin-win-cpu-x64.zip | 24,930,349 | `318f11fadcbc3a86541ec55d9930cc76646c6b8d2ff18798c8477e9ff0dc452a` |
| llama-b12244-bin-win-cuda-12.4-x64.zip | 288,964,428 | `16eef900b8e952a11c6c654ce9a48e7be124067bdc480acca01cfd581aa122ab` |
| cudart-llama-bin-win-cuda-12.4-x64.zip | 391,443,627 | `8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6` |

Official model: [Qwen/Qwen3-4B-GGUF at the approved revision](https://huggingface.co/Qwen/Qwen3-4B-GGUF/tree/bc640142c66e1fdd12af0bd68f40445458f3869b).
Official runtime: [ggml-org/llama.cpp b12244](https://github.com/ggml-org/llama.cpp/releases/tag/b12244).
Licenses recorded in the acquisition manifest: Apache-2.0 model, MIT llama.cpp; bundled
third-party notices also apply. These are the pinned official artifacts, not a guarantee
of independent supply-chain attestation or model quality.

Approved downloads total 3,202,618,660 bytes (about 2.98 GiB). Extracted native files total
1,316,860,986 bytes; model + retained archives + extracted runtimes total about 4.21 GiB,
before diagnostics and recovery fragments. The initial disk check exceeded the required
10 GiB reserve. Interrupted model downloads were recovered with validated byte ranges,
assembled, then checked against the complete pinned SHA-256. Partial files remain ignored
for diagnosis and are not executable model candidates.

## 2. Installation paths

All paths below are under `D:\PersianASR\external-assets\`:

```text
archives/                         three verified ZIP files
models/bc640142c66e1fdd12af0bd68f40445458f3869b/
  Qwen3-4B-Q4_K_M.gguf
runtime/cpu/                      verified CPU bundle
runtime/cuda/                     verified CUDA bundle
runtime/cuda_dlls/                verified cublas/cublasLt/cudart DLLs
diagnostics/installation.json     artifacts and all 108 installed-file hashes
diagnostics/native-logs/          native logs, raw responses and sampled resources
diagnostics/validated-provider.json
diagnostics/validation-studio.json
```

`/external-assets/` is ignored by Git; no downloaded asset is tracked. ZIP entries are
checked for traversal, absolute paths and symlinks. Existing mismatched files are
preserved and rejected rather than overwritten. No system Python, CUDA, PATH, or package
environment was modified. Dependency search paths are applied to the owned child only.

## 3. Installed identities and runtime trust

- Model revision: `bc640142c66e1fdd12af0bd68f40445458f3869b`, Q4_K_M.
- Runtime release: `b12244`, prerelease; source commit
  `d5bbcd1f31dba754f716a26c3a4784502a6b9ede`.
- Native version reports `0.9.0-dev`, build 12244, commit `d5bbcd1f3`, Clang 20.1.8.
- Both CPU and CUDA `llama-server.exe` have SHA-256
  `dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6`.
  They are identical launchers; this hash alone cannot distinguish backend DLLs.
- Therefore execution also requires the pinned installed-file manifest, SHA-256
  `8131aed42defc86549452e7a5212e42a8f0d731c2f6f644bf662d0f26d4790d1`,
  and verifies its installed bundle hashes before each native child.
- RTX 3050 Laptop: 4096 MiB VRAM; observed NVIDIA driver 566.26.

The original C1.2A manifest remains a historical **plan**, with its original untested
status. C1.2B evidence is in this document and `C1_2B_STATUS.json`.

## 4. Native CPU results

The initial 2048-context/768-output CPU attempt loaded and generated Persian but omitted
required evidence; it was rejected. The corrected strict-schema CPU probe passed JSON,
token-budget, evidence and stop validation. A later 4096-context/1536-output short probe
completed in **76.390 s**, loading **4.828 s**, analysis **70.109 s**, generation
**8.814 tokens/s**, 1030 prompt tokens and 501 generated tokens. Native placement was
0/37 GPU layers and sampled GPU memory was 0 MiB. Working-set peak was 3,185,872,896 bytes;
minimum system available memory was 2,881,392,640 bytes.

CPU evidence: `diagnostics/short-0layers-4096ctx.json`. This probe used prompt SHA
`35722031213b25f2c1e5ff8bcc9fef39db33df315b9311aaa340d7963fa46c4a`;
the final additional semantic guard was subsequently tested on GPU/real ASR, not rerun
as a final CPU performance comparison. CPU rollback remains technically available;
CPU quality is not independently approved.

Malformed JSON, missing schema fields/evidence, invalid source identities, `stop_type=limit`,
truncation, context overflow and incomplete JSON responses are rejected. Native
chat-template/tokenizer accounting includes output and safety reserves. Reasoning is
disabled for this bounded JSON task.

## 5. Native CUDA results and placement

CUDA execution was demonstrated by real inference on this machine. Partial offloading
preceded higher settings. Representative exploratory probes:

| Layers / context / KV | Sampled GPU peak MiB | Elapsed s | Generation tokens/s |
| --- | ---: | ---: | ---: |
| 8/37, 2048, CPU KV | 875 | 114.5 | 6.20 |
| 16/37, 2048, CPU KV | 1319 | 94.203 | 8.49 |
| 24/37, 2048, CPU KV | 1763 | 71.656 | 10.14 |
| 32/37, 2048, CPU KV | 2207 | 69.312 | 10.10 |
| 32/37, 2048, GPU KV | 2455 | 31.797 | 27.67 |
| 32/37, 4096, GPU KV | 2703 | 34.422 | 25.99 |
| 37/37, 2048, GPU KV | 2773 | 20.093 | 51.68 |

Prompts, output lengths and some settings changed during diagnosis. This is an
exploratory history, not a controlled speedup benchmark. Per-probe JSON records the
actual parameters and prompt hashes. The final operating profile is:

```text
context=4096; maximum output=1536; safety reserve=128
GPU layers=37; device=CUDA0; GPU KV enabled
temperature=0; seed=42; slots=1; total deadline=1800 seconds
mmap=true; repack=false; automatic fitting disabled
maximum 8 source regions per batch; halve until actual tokens fit
one batch per native process; maximum 128 batches
```

Native logs verify **37/37 reported model layers** on CUDA, with GPU KV. CPU-mapped
weights, host buffers, orchestration and tokenization remain. This is not a claim that
the entire application executes on GPU. Startup/placement logs and raw responses are
retained. The adapter fails closed if requested GPU placement cannot be established.

## 6. RAM/VRAM and ownership

Resource evidence uses a target 200 ms sampling interval: whole-device `nvidia-smi`
memory and the owned Windows child working set/private bytes, plus system available RAM.
These are sampled peaks, not exact allocator peaks; system workloads affect headroom.

The long 242-region test initially used one continuous server: 463.5 s, working set
5.864 GB, private memory 11.987 GB, only 196,771,840 available system bytes. **Rejected**.
The pinned runtime accumulated memory across requests. Disabling mmap was also rejected
for low host headroom; the current runtime uses `--load-mode none` rather than the old
unsupported `--no-mmap` option when testing that mode.

The accepted resource strategy destroys the owned child after every batch. The prior
31-batch run took 623.829 s and used 31 sequential processes: sampled GPU peak 3063 MiB,
working set 2,949,378,048 bytes, private memory 3,739,549,696 bytes, minimum system available
2,527,805,440 bytes. Loading across all children cost 181.170 s; analysis cost 442.252 s.
The final-prompt rerun is recorded separately in the evaluation summary; retained history
preserves this earlier measurement. The latest run encountered lower available host RAM
under changed desktop load; its minimum is reported independently, not replaced with the
earlier better-headroom number.

The completed **final-prompt** long rerun took **684.000 s**, with 31 batches/processes,
217.785 s loading and 465.137 s analysis. Sampled peaks: GPU **3063 MiB**, working set
**2,950,832,128 bytes**, private memory **3,738,882,048 bytes**; minimum system available
**573,304,832 bytes** (about 0.534 GiB). There was no native OOM or emergency-floor stop,
but this fails the proposed 2 GiB industrial-demo headroom criterion. Bounded child
memory does not imply adequate whole-system headroom under other desktop workloads.

Studio serializes meeting analysis with its existing file-ASR worker. It rejects active
ASR, overlapping analysis and a Live-enabled service, unloads idle ASR models on their
own worker, then starts the LLM. New file/retry operations cannot start during analysis.
GPU baseline above 512 MiB is rejected. Sampled GPU usage above 3584 MiB is rejected
before report persistence; system available RAM below 256 MiB stops the owned child.
Less than 2 GiB available adds a warning. The 256 MiB threshold is an emergency stop,
not a recommended operating headroom. Desktop contention still needs further validation.

## 7. Latency and reproducibility

For the actual 122.021-second audio, stored core ASR processing duration was **7.509 s**
(7 chunks, 24 transcript regions). Final safety-refined generation reused that completed
real ASR job; its near-zero reuse request time is not reported as transcription speed.
Local LLM loading summed **17.828 s**, analysis **38.984 s**, across 3 processes/batches.
Last-batch generation was **49.671 tokens/s**. Whole-workflow browser editing time is
excluded. Real-ASR generation sampled GPU peak 3063 MiB, working set 2,950,434,816 bytes,
private memory 3,737,972,736 bytes, minimum available RAM 2,513,530,880 bytes.

Reproduction uses the existing approved environments, without dependency installation:

```powershell
Set-Location D:\PersianASR
.venv312/Scripts/python.exe -m scripts.acquire_meeting_assets
.venv312/Scripts/python.exe -m scripts.validate_meeting_native --mode cpu
.venv312/Scripts/python.exe -m scripts.validate_meeting_native --mode eval --layers 37 --context 4096 --output 1536 --timeout 1800 --gpu-kv
.venv312/Scripts/python.exe -m scripts.report_meeting_evaluation
.venv312/Scripts/python.exe -m persianasr studio --config external-assets/diagnostics/validation-studio.json --output .test-temp/c12b-real-studio --port 18792
```

Acquisition reuses verified files and rejects mismatches. The separate range-recovery
script was used only to recover the authorized interrupted model. Rerunning evaluation
retains previous per-case JSON under history names. Raw responses and logs can contain
private transcript text; diagnostics should not be published without review.

## 8. First real-audio report

Isolated job: `1e717152-4824-4705-92c2-afcf88c687b4`.
Source audio SHA-256: `9053cbba7047109a09e06cab800833ef6c0406969e1d81f5490d58de803f7107`.
Source fingerprint: `c212fa7a7ed09cce42dc225bbaf2a80899abe4afc26af77c481954b854b5e8fb`.
ASR actual backend: faster-whisper/ctranslate2, large-v3-turbo, CUDA int8_float16,
strict GPU profile, no CPU fallback. This is existing authorized single-speaker Persian
software-test audio, **not a representative multi-speaker meeting**.

`external-assets/diagnostics/first-real-report.json` preserves the unmodified AI draft.
It overstated a capability check as confirmation. The browser edit corrected that and
the conditional next-phase statement. `external-assets/diagnostics/edited-report.json`
is saved revision 3, explicitly `edited`, with no independent human approval. Its summary:

> این ضبط برای آزمودن پردازش گفتار طولانی‌تر از ۳۰ ثانیه، به‌ویژه حدود دو دقیقه، تهیه شده است. گوینده می‌خواهد حفظ بخش‌بندی متن و زمان پردازش را با اجرای GPU بررسی کند و دربارهٔ سقف مدت و حجم ضبط صحبت می‌کند. در پایان، پرداختن به فاز بعدی را مشروط به مناسب بودن نتیجهٔ آزمون مطرح می‌کند. مصوبهٔ قطعی، مسئول کار یا موعد مشخصی در این گفتار ثبت نشده است. برخی واژه‌های متن بازشناسی‌شده مبهم‌اند و باید با صدا بازبینی شوند.

The edited report has 6 topics and no decisions/actions. It retains source evidence and
adds an explicit warning that the agent edited it. Prior quality-rejected attempts and
the original AI revision remain available; the edited artifact is not substituted into
native-model accuracy evaluation.

## 9. Evidence grounding and long sources

Schema-constrained generation binds IDs and literal quotation candidates to each input
batch. Every saved citation is checked against its original region. Owners/deadlines
must appear in quoted evidence. Unsupported values stay null. Narrow deterministic
postprocessing can recover a literal self-assigned name/weekday from an exact positive
source declaration; it is recorded in warnings and is not model-only extraction.

Pre-inference decision/action candidates require explicit source cues. Positive summary
decision assertions receive a bounded validation/repair check. These lexical controls
reduce some false positives but neither establish entailment nor cover every Persian
expression. Questions/negation spanning source regions remain a demonstrated risk.

Batching uses the native chat template and tokenizer, preserves original region IDs and
order, and refuses an indivisible region that cannot fit. Exact duplicate claims merge
evidence; different owners or text remain distinct. The earlier long test retained terminal
decision/action evidence from `r241` and `r242`. Revised/conflicting material is retained
for review with warnings. Consolidation is ordered summaries plus deterministic claim
deduplication; it does not provide reliable global conflict resolution or a polished
generative whole-meeting reduction. This is an industrial-demo readiness limitation.
The earlier long run retained both terminal decision/action evidence; the final-prompt
run regressed: it omitted the structured terminal decision and attached the purchase-stop
statement to the training-task quotation with null owner. Thus terminal extraction
acceptance is **failed** on the current prompt despite successful token-budget completion.

## 10. Evaluation and review requirements

All eight existing cases were run with the real model: short, multi_topic, no_decisions,
ambiguous, revised, asr_errors, unaligned, long. Detailed automated results, exact-value
checks, timings, resources and prompt/schema hashes are in
`external-assets/diagnostics/evaluation-summary.json`.

The final rerun completed all eight cases with schema/reference validation. Case timings
and counts are shown below; counts are not semantic accuracy scores.

| Case | Elapsed s | Decisions | Actions | Observed acceptance concern |
| --- | ---: | ---: | ---: | --- |
| short | 16.266 | 0 | 1 | Decision omitted; action text/evidence mismatch |
| multi_topic | 15.391 | 0 | 0 | Decision and action omitted |
| no_decisions | 14.078 | 0 | 0 | No structured invented decision; prose still needs review |
| ambiguous | 13.953 | 0 | 0 | Expected action omitted; null-owner check is vacuous |
| revised | 14.297 | 2 | 0 | Old/new decisions retained; supersession not resolved |
| asr_errors | 13.672 | 0 | 0 | Uncertainty retained; awkward Persian |
| unaligned | 9.718 | 0 | 0 | Expected structured decision omitted |
| long | 684.000 | 0 | 1 | Terminal decision omitted; action/evidence mismatch; low RAM headroom |

The final shorter-case rerun exposed concrete regressions: `short` omitted its
structured decision and used a release statement as action text with the report-preparation
quote; `multi_topic` omitted both its decision and action. Correct Ali/Friday field values
in the short case therefore do **not** establish a correct extracted action. The ambiguous
case returned no action, so its no-invented-owner check passes vacuously and does not
demonstrate successful ambiguous-action extraction. These failures reinforce the withheld
quality gate rather than being counted as semantic passes.

Automated structural validity is distinct from semantic quality. Literal source support,
schema acceptance, null handling, Ali/Friday recovery, ambiguous-owner handling and late
long-source evidence are measurable. Factual correctness, topic coverage, semantic
citation support, decision/action precision/recall, owner/deadline accuracy and
unsupported-claim rate require independent Persian reference review. Those scores remain
**null**, not invented percentages. Native drafts showed modality/polarity mistakes and
unnatural wording. The production semantic-quality gate remains **not passed**.

Final prompt SHA-256:
`2520bb9e1337be952e08f4a908edca578bcb256724f1467e5cfe47ad1e7a6c00`.
Historical runs used earlier prompt hashes; their results are not silently attributed
to the final prompt. Final rerun details are recorded in the machine-readable status.

## 11. Studio integration and browser evidence

Normal defaults: `meeting_generation_enabled=false`, no provider config. Only the isolated
`validation-studio.json` opts in. The UI shows actual model identity, unreviewed warnings,
progress and cancellation, source links, editable report JSON, revisioned save, and
confirmation before regeneration. Unsaved report edits block regeneration. Existing
Host/Origin/token/body protections remain in place. Owned loopback native servers use
per-process authentication; cancellation, failure and regeneration preserve prior saved
report history. Source changes during queued work invalidate generation.

Browser verification at `http://127.0.0.1:18792/` demonstrated model identity, reading,
evidence navigation, an actual editor/Save interaction, then reload of edited revision 3.
Clicking `r-03ff88258de4548b9ddb54f907324ee5` focused `segment-edit-20`. The source/history
contract revalidated afterward. API acceptance separately verified unchanged original
audio/ASR files, atomic save and readback after a restart with default CPU configuration.

Evidence under `external-assets/diagnostics/`:

- `studio-acceptance.json`: automated ASR/provider/API/edit/restart checks (revision 2).
- `browser-acceptance.json`: later actual browser edit/reload checks (revision 3).
- `browser-report.jpg`: displayed **agent-edited** Persian report, model and review status.
- `browser-acceptance.jpg`: additional Studio overview.

The browser demonstration is not a human semantic review and does not approve the raw
draft. The isolated server can remain open without a loaded LLM between requests.

## 12. Files changed for this phase

This checkout already contained substantial unrelated work. It was preserved; the list
below identifies C1.2B scope, not a claim that every dirty file belongs to this phase.

- Asset/native tooling: `scripts/acquire_meeting_assets.py`,
  `scripts/acquire_meeting_model_ranges.py`, `scripts/validate_meeting_native.py`,
  `scripts/report_meeting_evaluation.py`, `scripts/accept_meeting_studio.py`.
- Adapter/resources/service: `src/persianasr/meeting_local.py`,
  `src/persianasr/meeting_resources.py`, `src/persianasr/studio_meeting_service.py`.
- Integration/defaults: `src/persianasr/studio_meeting.py`, `studio.py`, `config.py`,
  `meeting.js`, `studio.html`, `studio.css`; `docs/app-config.schema.json`.
- Verification: `tests/unit/test_meeting_assets.py`, `test_meeting_local.py`,
  `tests/integration/test_studio.py`, `tests/studio_meeting.test.cjs`.
- Tracking/docs: `.gitignore`, this document, `docs/C1_2B_STATUS.json`.

No Live implementation, diarization, ASR backend implementation, system dependencies,
normal production configuration, historical source recordings or exports were changed
for this phase. No commit/push or later product phase was started.

## 13. Regression results

Recorded logs are under `external-assets/diagnostics/`:

- `python-regression.txt`: **588 passed, 11 deselected** in 54.31 s, full ordinary suite.
- `javascript-regression.txt`: **124 passed**, 0 failed (all six Studio suites).
- `cpu-rollback-regression.txt`: **93 passed** in existing `.venv-verify` CPU environment.
- Ruff lint passed; **104 files** passed format verification; `git diff --check` passed.

Coverage includes A1 profile selection, B1 routing, B2 regions, drafts, history, exports,
meeting schemas, native failure handling, bundle integrity, admission/cancellation and
preservation of old reports. Default pytest excludes separately marked optional native
model/media/GPU tests; actual CPU/CUDA/audio acceptance was executed by the recorded
native scripts rather than inferred from mocked unit tests.

One earlier Windows regression test sent a multi-megabyte body after declaring an
oversized Content-Length and encountered TCP reset during rejection. Its fixture now
sends only the oversized header, checking rejection before any body is read. The product
body-size protection was not weakened. The final results supersede the preserved earlier
failed run.

The final suite ran with local-loopback access needed by HTTP contract fixtures. A
restricted-network attempt could not complete those fixtures; its partial log is retained
as `python-restricted-network-attempt.txt`, not counted as the final regression result.

## 14. Remaining limitations and rejected profiles

1. Automatic factual/Persian quality is not accepted. Final synthetic extraction also
   omitted decisions/actions and mismatched action descriptions to valid quotations.
   The raw real-audio report overstates
   confirmation; browser correction demonstrates review tooling, not model correctness.
2. Eight small synthetic cases and one software-test recording do not establish real
   meeting accuracy, speaker attribution or industrial performance.
3. Literal cue filters can miss implicit commitments and do not reliably resolve distant
   negation, conditionals, revised decisions or global conflicts.
4. Long-source consolidation can be verbose and repetitive. Process recycling costs
   substantial loading time but is necessary for observed bounded memory with b12244.
5. Continuous-process and no-mmap low-headroom profiles were rejected. The final recycled
   long run also failed the proposed 2 GiB system-headroom criterion under changed load.
   Sampled memory
   measurements can miss transients; other desktop/ASR processes can consume headroom.
6. CPU is slower. These observations apply to this pinned runtime/GPU/driver, not all
   CUDA versions or other computers. The release is a prerelease.
7. GPU safety uses same-process admission plus a whole-device baseline, not a cross-process
   operating-system GPU lock. An unrelated process starting later can still contend.
8. Source recordings contain ASR errors. A summary cannot establish facts lost by ASR;
   independent review must include audio and transcript fidelity.

## 15. Exact next steps for industrial-demo readiness

1. Review the eight final-prompt outputs against independent Persian references and the
   raw real-audio draft; record factual, modality, topic, decision, action and citation
   judgments. Keep all semantic scores unset until those judgments exist.
2. Improve preservation of questions, uncertainty and conditions across region boundaries;
   require zero invented decisions/owners/deadlines and no critical polarity reversal in
   the approved demonstration set. Rerun all eight cases after any prompt/guard change.
3. Validate an authorized representative Persian meeting recording with explicit and
   revised decisions, owners, deadlines, and ambiguous speech. The existing recording
   cannot satisfy that acceptance criterion.
4. Improve global consolidation/conflict presentation, then revalidate late-source recall
   and the full long-source memory budget. Retain per-batch process recycling unless an
   alternative is proven with native measurements.
5. Repeat resource checks under realistic desktop load; require no OOM, no ASR overlap,
   verified placement, no truncation, GPU below the 3584 MiB guard and at least 2 GiB
   available system memory throughout the approved operating test. Keep CPU rollback.
6. Obtain independent Persian reviewer acceptance of the raw generated report and
   integration behavior before enabling any normal production configuration. Preserve
   visible unreviewed status, evidence links and edit history even after activation.

Phase C1.2B stops here with a working isolated reviewable pipeline and a clearly withheld
production quality gate. No future product phase is initiated.
