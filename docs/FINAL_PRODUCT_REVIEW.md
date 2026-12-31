# PersianASR controlled-demo release

**Decision.** The installed Windows machine completed a fresh offline audio-to-report demonstration and recovered the edited session after a server restart. The packaged Studio also started from an extracted copy. This delivery is suitable for a supervised research demonstration. Production generation stays disabled. Independent factual review and reliable memory headroom under representative desktop loads remain release blockers.

## What works

| User journey | Implementation and acceptance evidence |
|---|---|
| Library and upload | The existing loopback Studio serves the Persian library, search, sort, profile availability, file preview and PCM WAV validation. The redesign makes saved meetings visible earlier on all three target viewports. |
| Transcription and correction | The strict Faster Whisper CUDA profile produced 24 ordered, timestamped regions. The audio file matched its input hash. Correcting text created a separate draft. The 18 original job artifacts checked before report generation matched after editing and restart. |
| Report and provenance | The existing single-worker service releases ASR, extracts the evidence ledger, reconciles decisions and actions, then validates the proposed prose. The reader keeps its origin, quotations and review status. Invalid prose uses the existing evidence composer or conservative fallback. |
| Evidence and persistence | A summary citation selected the expected transcript field. Saving an edit created revision 2. A later transcript correction invalidated further review/save against the old source. Both revisions and the correction survived restart under the ordinary disabled configuration. |

The [architecture](MVP_FINAL_ARCHITECTURE.md), [design system](FINAL_DESIGN_SYSTEM.md), [visual QA and screenshots](FINAL_VISUAL_QA.md) and [Persian demonstration guide](FINAL_DEMO_GUIDE.fa.md) describe the implementation and reproducible workflow.

## Changes in this delivery

- `studio.html` and `studio.css` replace the oversized library banner with a compact title, count and upload action. Cards show the title, transcription state, duration and last change. The mobile library now shows both test sessions in the first viewport.
- `studio.js` normalizes Arabic/Persian keyboard variants, diacritics, spaces and half-spaces for search. Untitled sessions use their displayed name for search and title sort. Failed refreshes preserve cached records and show recovery instructions in the library. Loading, no results and empty storage are distinct states.
- The browser walkthrough exposed a completed job lighting up the review step in a fresh meeting, and playback continuing after the player was hidden. The input step follows the new session and hidden players pause. File rejection only mentions retaining an earlier selection when one exists.
- On the authenticated WAV path, the browser uses the response Blob directly. In `studio.py`, listing unedited sessions skips reading the entire transcript. Legacy saved drafts retain precedence. Region draft validation still checks its source once when a saved region draft exists. These changes remove avoidable work without changing llama.cpp allocation or the memory threshold.
- Added regression coverage in `tests/studio_recorder.test.cjs` and `tests/integration/test_studio.py`. No model, synthesis prompt, validation rule, decision reconciliation, ASR architecture or production configuration was changed.

## Native report and quality regression

The new 122.021 s recording run used the same input bytes as the prior long demonstration. Strict CUDA ASR took 12.476 s, with no CPU fallback. Local report analysis took 58.672 s, including 9.047 s of reported load time. The model placed 37/37 layers on the GPU. Studio produced 13 topic groups, zero extracted current decisions and zero extracted actions. The saved source matched the original text and IDs for all 24 regions.

**The model's prose failed validation.** The first attempt hit the output/context limit. The next removed explicit uncertainty in sentences 4 and 5, missed topic units g0, g1, g14, g17, g8 and g9, and omitted the alternatives 100, 3600 and 6 associated with g9. Studio displayed an evidence-composed report with a pending-review label. After an explicit test edit it displayed edited provenance and retained the original revision. [Exact diagnostics and resource measurements](FINAL_ACCEPTANCE_STATUS.json)

| Suite | Cases | Accepted model drafts | Evidence-composed reports |
|---|---:|---:|---:|
| Original | 9 | 6 | 3 |
| Previous held-out | 10 | 8 | 2 |
| Decision consistency | 7 | 3 | 4 |
| Additional targeted cases | 4 | 0 | 4 |
| **Total** | **30** | **17** | **13** |

Fresh sequential native runs took 830.313 s in total (previous run 851.844 s). All 30 matched the comparison baseline's raw synthesis/audit calls and extraction. All 17 previously accepted texts survived. All 390 source regions appeared in both ledger and topic references. Four targeted decision/action reference sets matched mechanically. The 30 final display comparisons matched the preceding MVP for source, summary, findings, topics, decisions, actions and sentence evidence. Eight earlier native artifacts predated that delivery's final deterministic passage selection, so 22/30 match if compared before its documented display replay. No case used the plain fallback. These counts measure validator and reference behavior. Both independent reviewers have 0/30 submissions. [Per-case comparison](../external-assets/diagnostics/final-product/evaluation/comparison.json) · [Independent review progress](../external-assets/diagnostics/final-product/evaluation/human-evaluation.json)

## RAM investigation

Available physical RAM was sampled while each child was resident, at a 200 ms target. GPU readings cover the entire device. The table pairs the initial and lowest available samples in the affected child cycle. Growth and residual refer to the **previous** failed cycle. The residual is the available-memory decrease less that child's working-set growth. It includes other memory activity and reclaiming effects. It cannot identify a particular Windows process.

| Matched workload | Previous start → minimum GiB | Fresh start → minimum GiB | Previous child growth / residual MiB | Previous minimum time from first sample |
|---|---:|---:|---:|---:|
| Open assignment | 2.743 → 1.681 | 3.806 → 2.858 | 629 / 458 | 3.484 s of 11.2 s |
| Owner notes | 2.754 → 1.843 | 4.069 → 2.928 | 625 / 308 | 3.063 s of 16.3 s |
| Real ASR fixture | 3.862 → 1.803 | 3.952 → 2.852 | 728 / 1,381 | 54.625 s of 55.0 s |
| Integrated long WAV | 2.843 → 1.991 | 3.885 → 3.012 | 629 / 243 | 2.843 s of 53.4 s |

The earlier violations include both startup-period pressure and a late floor crossing. For the real ASR fixture, the child grew about 728 MiB in both runs. The arithmetic residual fell from 1,381 to 399 MiB. For the integrated WAV, the new run started with about 1.04 GiB more available. The observations support a combination of runtime demand and changing system headroom. They do not establish exact allocation ownership or a particular offending application. The earlier [Windows feasibility investigation](C1_2G_MEMORY_FEASIBILITY.md) records the larger historical variation.

All fresh suite cases met the unchanged 2 GiB floor and 3,584 MiB ceiling. Across 38 sampled child cycles, minimum available RAM was **3,061,776,384 bytes (2.852 GiB)**; peak whole-device VRAM was **3,063 MiB**. Maximum child working set was 783,302,656 bytes and maximum private bytes were 4,054,896,640. The Studio run reached **3,233,742,848 bytes (3.012 GiB)** and **3,148 MiB** VRAM. Its peak working set/private bytes were 772,251,648 / 4,038,348,800. A private commitment is distinct from resident physical RAM. The new Studio minimum occurred 4.5 s into the sampled child lifetime.

The deployed profile kept mmap off, RAM cache at zero, context at 4,096, 37 GPU layers and a single LLM slot. The Studio observer saw the speech model loaded during ASR and no loaded ASR backend during model loading, extraction and synthesis. Model tests and the single-worker admission path also cover exclusion. Sampling does not establish continuous responsiveness. An earlier Studio request logged a client connection abort during testing. The final report and reads succeeded. A single favorable repeat cannot establish reliable headroom across changing desktop loads. **Resource classification remains B, conditionally feasible.** [Exact paired samples](../external-assets/diagnostics/final-product/pressure.json) · [Observed stages](../external-assets/diagnostics/final-product/demo-stages.json)

## Test and package evidence

- Python **721 passed, 3 skipped**. The installed CUDA ASR smoke test ran. Two compressed-media integration tests lacked FFmpeg/ffprobe on PATH; a separate legacy CPU Whisper test requires an explicitly supplied consented fixture. JavaScript **134 passed**. Ruff lint/format and dependency consistency passed. [Python log](../external-assets/diagnostics/final-product/python.txt) · [JavaScript log](../external-assets/diagnostics/final-product/javascript.txt)
- Verified the existing preservation manifest across **9,207 historical files**. No hash changed. The fresh store, monitoring, screenshots and review package have separate paths. [Preservation record](../external-assets/diagnostics/final-product/preservation.json)
- The [local release](../releases/PersianASR-controlled-demo.zip) includes source, configurations, reviewer forms, screenshots and results. It uses this machine's existing offline installation. The extraction test imported the packaged code, prepared a fresh demo directory, opened its loopback page, verified an empty library and strict ASR availability, and byte-compared the served JS/CSS against the extracted files. Native generation was exercised in the working tree. The [checksum](../releases/PersianASR-controlled-demo.zip.sha256) covers the delivery archive. [Package smoke result](../external-assets/diagnostics/final-product/package-smoke.json)

To repeat from the installed repository, choose unused output paths and run native workloads sequentially. For the interactive run and restart use the [Persian guide](FINAL_DEMO_GUIDE.fa.md).

```powershell
Set-Location D:\PersianASR
$env:HF_HUB_OFFLINE='1'
$env:PERSIANASR_GPU_AUDIO=(Resolve-Path external-assets/diagnostics/mvp-final/short-check.wav).Path
& .\.venv312\Scripts\python.exe -m pytest -q -rs -o addopts= --basetemp=.test-temp/product-repeat
node --test (Get-ChildItem tests/studio*.test.cjs).FullName
& .\.venv312\Scripts\python.exe -m scripts.validate_report_blocker --run product-repeat
& .\.venv312\Scripts\python.exe -m scripts.evaluate_mvp_delivery --native external-assets/diagnostics/c13c/product-repeat --output external-assets/diagnostics/product-repeat-review
```

## Before a wider release

1. Obtain two independent Persian assessments, adjudicate critical errors, and evaluate consented real meetings against reviewed transcripts and decisions. The current fixture suite cannot establish industrial meeting accuracy.
2. Repeat the integrated long workload across controlled host-load conditions and record per-process memory around floor crossings. Retain the current generation gate until resource reliability is demonstrated.
3. Exercise a clean second installation and physical-device accessibility, including keyboard, screen reader and microphone recovery. Continue using evidence-composed reports whenever free prose fails validation.
