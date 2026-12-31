# Local MVP acceptance record · 19 November 2026

**Decision.** Use Studio for a supervised local demonstration. Both fresh audio runs produced a usable, editable report with source links. The free-form candidate failed on both. Production generation remains disabled. The long run missed the existing RAM gate by 9,588,736 bytes (9.14 MiB).

## Comparative evaluation

Thirty cases ran sequentially through the installed native Qwen provider. The sprint subsequently adjusted how discussion excerpts are selected and ordered. The final deterministic selection was replayed on those same native ledgers, with no inference during replay. Both fresh Studio demonstrations exercised the final selection in the normal provider path. Resource and latency figures below refer to the actual native runs.

| Evaluation set | Cases | C1.3C accepted prose | Current accepted prose | Current composed report after rejection | Plain fallback displayed |
|---|---:|---:|---:|---:|---:|
| Original | 9 | 6 | 6 | 3 | 0 |
| Previous held-out | 10 | 8 | 8 | 2 | 0 |
| Revision, cancellation and consistency | 7 | 3 | 3 | 4 | 0 |
| C1.3C additional Persian cases | 4 | 0 | 0 | 4 | 0 |

All 30 native synthesis and audit raw-call sequences matched C1.3C. All findings, extracted decisions, actions and supersession links matched. The 17 previously accepted summaries retained their text. All 390 source regions remained in the ledger and linked topic records, including the 242-region long case. The four additional cases matched all four pre-existing source-linked mechanical expectations, including ambiguous assignments and negative instructions. These fixtures predate this sprint.

The final reports preserved the complete decision/action lists; the compact composed overview quotes selected examples. The remaining 13 prose rejections are still recorded. Across candidate attempts, the machine audit assigned 95 supported, seven contradicted and six insufficient labels. Some attempts failed earlier checks without reaching audit. Human unsupported-claim frequency, semantic topic coverage and decision/action precision and recall remain unscored. Each case’s raw comparison, rejection strings, coverage and memory checks are available in the [case-level comparison](../external-assets/diagnostics/mvp-final/evaluation/comparison.json).

| Workload | Wall time | Minimum available system RAM | Peak device VRAM | Result |
|---|---:|---:|---:|---|
| C1.3C 30-case reference | 748.625 s summed | 5.146 GiB | 3063 MiB | 30 resource passes |
| Sprint 30-case run | 851.844 s summed | 1.681 GiB | 3063 MiB | 27 passes. real_asr, owner_notes and open_assignment missed RAM |
| Fresh 122.021 s WAV | ASR core 12.945 s, analysis 58.500 s | 2,137,894,912 bytes (1.991 GiB) during analysis | 3148 MiB | Report saved, RAM failed |
| Fresh 18 s excerpt | ASR core 1.003 s, analysis 28.703 s | 2,616,651,776 bytes (2.437 GiB) during analysis | 3156 MiB | Report saved, sampled resource gates passed |

Both inputs came from the same authorized software-test monologue. The shorter input exercises the short route and a saved correction. This is a path-length comparison, not evidence from two independent meetings. The pinned configuration and 37/37 GPU placement were retained. ASR core timing excludes upload and model loading. RAM/VRAM values are sampled, and shared Windows load varied. The measurements do not isolate a performance penalty from the composer.

## Native workflow and browser verification

* **Long file.** Seven durable chunks produced 24 regions. The first prose proposal reached the 1024-token output limit. The second lost explicit uncertainty in sentences 4 and 5, omitted units g0, g1, g14, g17, g8 and g9, and dropped the alternatives/limits 100, 3600 and 6. The composed report counted zero extracted current decisions and actions, retained 13 discussion units and quoted the uncertain limits as spoken. The actual decision about the software remains open.
* **Short file.** Four regions survived. The tested correction changed «پردازش های» to «پردازش‌های» in the region draft. The first prose attempt dropped uncertainty and repeated sentences. The second introduced unsupported numerical values and dropped a condition. The report quoted the saved corrected wording. The original ASR transcript remained available.
* **Source and storage.** Seeking to the second timestamp started audio at 7.56 s. Searching «پردازنده» returned exactly one of 24 regions. A citation in the long report focused segment-edit-14, containing the matching 100-megabyte quote. The editor rejected a blank summary. A storage-test note was explicitly saved as revision 2 with edited status. All 19 pre-report long-job artifacts matched their hashes after editing and restart. Both uploaded WAVs matched their input hashes. The agent did not record human review.
* **Restart.** The ordinary disabled configuration reopened the same data directory. The library recovered both titles. The long report retained revision 2, the test note and its composed origin. The short report retained the corrected source wording. The disabled endpoint returned HTTP 503 on generation. [Restart evidence](../external-assets/diagnostics/mvp-final/disabled-restart.json)
* **Visual checks.** Inspected the real library, upload, transcript and report on desktop (1440×900 CSS pixels) and phone (390×844). Checked RTL labels, mixed-script transcript, search/no results, duration sorting, invalid file selection, native progress, disclosure controls, invalid summary feedback, explicit save and unavailable generation. Verified the mobile source jump by the focused editor ID and quote. The viewports had no measured page-width overflow. Fixed an extra results panel on the upload screen, reserved space for media metadata, moved advanced controls below the main action, and separated the report reader and transcript workspace. During the short upload an immediate click after selection did not submit; after the preview settled, retry created exactly one job. The underlying cause of that intermittent timing issue is unconfirmed.
* **Operational limits.** The read-only status observer timed out twice during model activity. Its stage transitions and the server's model-exclusion contract support sequential execution, but polling does not establish uninterrupted UI responsiveness. A stopped server recovers committed documents. In-flight analysis progress is process-local. Physical mobile keyboard, live microphone, screen reader operation, and every OS-specific media control were outside the observed browser checks. [Stage log](../external-assets/diagnostics/mvp-final/demo-stages.json)

[Desktop library](../external-assets/diagnostics/mvp-final/screens/library-desktop.jpg) · [Mobile library](../external-assets/diagnostics/mvp-final/screens/library-mobile.jpg) · [Mobile upload](../external-assets/diagnostics/mvp-final/screens/upload-mobile.jpg) · [Transcript](../external-assets/diagnostics/mvp-final/screens/transcript-desktop.jpg) · [Recovered report](../external-assets/diagnostics/mvp-final/screens/recovered-report-desktop.jpg) · [Mobile editor](../external-assets/diagnostics/mvp-final/screens/editor-mobile.jpg)

## Test and review record

720 Python tests passed. This included native CUDA ASR reuse/unload and available optional runtime checks. Three skipped: two compressed-media tests required FFmpeg/ffprobe on PATH and the separate large CPU Whisper test had no explicitly supplied consented reference recording. 133 JavaScript tests passed. Static lint, formatting and dependency consistency checks passed. Review of the changes found risks around stale sentence evidence, late job responses, and losing an unfinished edit. The implementation now invalidates outdated summary citations, checks request identity on UI updates, recovers same-revision text in the same tab and preserves stale cached content for copying. Tests cover cancellation history, incomplete-ledger fallback, review opt-in, editing structured claims, invalid input and revision-bound recovery. This engineering review was performed by the implementing agent. [Python log](../external-assets/diagnostics/mvp-final/python-all.txt) · [JavaScript log](../external-assets/diagnostics/mvp-final/javascript-final.txt)

Reproduce from the repository root with the existing installed environment. Use fresh output and temporary directories. Run native ASR and LLM tests sequentially. The GPU test example uses the 18-second local excerpt created for this delivery.

```powershell
$env:HF_HUB_OFFLINE='1'
$env:PERSIANASR_GPU_AUDIO=(Resolve-Path 'external-assets/diagnostics/mvp-final/short-check.wav').Path
& .\.venv312\Scripts\python.exe -m pytest -q -rs -o addopts= --basetemp=.test-temp/mvp-repeat
node --test tests/studio*.test.cjs
& .\.venv312\Scripts\python.exe -m ruff check src tests scripts
& .\.venv312\Scripts\python.exe -m ruff format --check src tests scripts
& .\.venv312\Scripts\python.exe -m pip check
& .\.venv312\Scripts\python.exe -m scripts.validate_report_blocker --run mvp-repeat
& .\.venv312\Scripts\python.exe -m scripts.evaluate_mvp_delivery --native external-assets/diagnostics/c13c/mvp-repeat --output external-assets/diagnostics/mvp-repeat-review
```

## Pilot requirements

1. Two independent Persian-speaking reviewers should complete the offline source-first forms separately, followed by adjudication. The new 30-case package uses the existing J review tools, includes raw model attempts and preserves distinct coordinator labels for accepted prose and composed reports. Both records are blank, with 0/30 submissions each. [Review status](../external-assets/diagnostics/mvp-final/evaluation/human-evaluation.json) · [Review protocol](C1_2J_EVALUATION_PROTOCOL.md)
2. Run consented multi-speaker meetings with independent audio references, including negation, noisy dates and owners, and compare source fidelity with end-to-end correctness. Quoted ASR errors remain possible throughout the report. Speaker identification is unavailable.
3. Re-establish the RAM floor under representative desktop loads and exercise interruption/recovery plus physical-device accessibility. Keep ordinary generation disabled until resource and independent factual acceptance both pass. [Demo commands](MVP_DEMO_GUIDE.fa.md) · [Architecture](MVP_FINAL_ARCHITECTURE.md)
