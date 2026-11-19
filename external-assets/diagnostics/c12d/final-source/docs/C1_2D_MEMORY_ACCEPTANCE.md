# C1.2D — Memory acceptance and independent Persian review

Date: 2026-11-12. Repository: `D:\PersianASR`.

**Production generation remains disabled.** The host-memory failure is now characterized
more precisely, but no tested runtime adjustment materially reduced its footprint.
Selected-baseline repetitions and a fresh Studio run passed the 2 GiB gate in the current
session; one controlled experiment failed under changing host load. This is conditional
evidence, not proof that the historical/shared-desktop resource blocker is resolved.
Independent Persian review has **not occurred** and remains a blocker regardless.

## 1. Scope, identity and preservation

- Unchanged Qwen3-4B Q4_K_M, official revision
  `bc640142c66e1fdd12af0bd68f40445458f3869b`, GGUF SHA-256
  `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
- Unchanged llama.cpp b12244, source `d5bbcd1f31dba754f716a26c3a4784502a6b9ede`.
  Existing model, executable and full dependency-manifest verification runs before load.
- Same C1.2C real transcript: **24 original regions**, fingerprint
  `c212fa7a7ed09cce42dc225bbaf2a80899abe4afc26af77c481954b854b5e8fb`.
- Context 4096, output 768, reserve 128, seed 42, temperature 0, one slot, 37 requested
  CUDA layers, GPU KV, mmap, no repacking; factual pipeline and original IDs unchanged.
- No model downloads, installations, OS/pagefile/security changes, working-set trimming,
  unrelated-app termination, Live activation, diarization, UI rewrite or ASR/profile changes.
- Baseline source/docs/provider/report/worksheet are frozen under
  `external-assets/diagnostics/c12d/baseline`. The complete original CSV was read: 420
  rows across eight cases, with no reviewer name or human judgment present.
- Production defaults remain off. Optional `cache_ram_mib`/`host_buffer` controls retain
  existing behavior unless explicitly set; **neither experimental setting was selected**.

## 2. Measurement design and limits

The read-only diagnostic tool samples at a 100 ms target: system available RAM, physical
load, commitment, native child working set/private bytes/page faults, and parent process
RAM. It observes pre-load, integrity checks, actual native initialization, ready state,
three same-workload requests, idle intervals and two seconds after cleanup. The existing
200 ms GPU/native sampler remains active. No resource threshold was weakened.

Prompt/generation windows are estimated backward from each completed HTTP request using
the native reported prompt/decode durations. Transport/scheduling uncertainty applies;
these are approximate phase boundaries, not exact allocator traces. Empty sample windows
remain unknown rather than being reported as zero. Mapping/inventory snapshots and
0.5-second idle observations add diagnostic overhead equally to the matched runs.

`VirtualQueryEx`, `GetMappedFileNameW` and `QueryWorkingSetEx` count the model mapping and
its actual resident pages without touching those pages. OS process inventories capture
names/PIDs and memory, without command lines or window contents. They cannot inspect
159–163 protected/inaccessible processes in these runs. Whole-system counters include
those consumers, but attribution to a particular protected process is unavailable.

Working set, private commitment and GPU memory are **not additive RAM measurements**.
Private commitment includes pages that need not be physically resident. File mapping
size alone is not resident memory; actual resident pages were measured separately.

## 3. Matched baseline and optimization measurements

Sequence **A1, B1, C1, C2, B2, A2** controls some warm-cache/time-order effects. Every run
uses the same entire transcript and three consecutive identical requests in one owned
native process. Only one meaningful runtime variable differs from baseline:

- A: original runtime defaults.
- B: `--cache-ram 0` only.
- C: `--no-host` only.

All memory values below are **GiB**, except the GPU column. Exact bytes, raw samples,
events, per-request phase values, maps and inventories are in `memory-comparison.json`
and each run's `result.json` under `external-assets/diagnostics/c12d/`.

| Run | Setting | Available before load | Initialization min | Whole-run min | After last request | After cleanup min | Sampled native WS peak | Private peak |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 | baseline | 4.914 | 2.272 | 2.236 | 2.246 | 4.978 | 2.733 | 3.466 |
| B1 | cache disabled | 4.966 | 2.259 | 2.234 | 2.239 | 4.992 | 2.734 | 3.466 |
| C1 | host buffer bypass | 4.988 | 2.282 | 2.223 | 2.233 | 4.986 | 2.747 | 3.467 |
| C2 | host buffer bypass | 4.983 | 2.298 | 2.274 | 2.275 | 5.000 | 2.734 | 3.468 |
| B2 | cache disabled | 5.006 | 2.299 | **1.932 — fail** | 1.939 | 4.741 | 2.735 | 3.467 |
| A2 | baseline | 4.955 | 2.228 | 2.189 | 2.192 | 4.942 | 2.734 | 3.466 |

All six reported **37/37 layers** on CUDA and sampled **3063 MiB VRAM**. CPU-mapped
embedding/host operations remain; this is not a claim that the entire application is GPU-only.
The GPU acceptance ceiling remains 3584 MiB. OS lifetime working-set high-water marks,
also retained, were about 2.95 GB, slightly above some sampled peaks.

Examples of phase separation: A1's first prompt window had 2,410,151,936 bytes available;
its first generation window had 2,401,394,688. B2's last prompt/generation windows had
2,435,555,328 / 2,198,663,168 bytes respectively. Its lowest observed point occurred
**after the third response, while the child was still resident and before cleanup**:
2,074,341,376 bytes, **73,142,272 bytes (69.75 MiB) below the unchanged 2 GiB gate**.
The native child working set did not grow at that low point.

## 4. Root-cause findings

### Measured LLM/runtime contribution

1. Each ready native process retained a model mapping of **2,497,282,048 virtual bytes**,
   approximately one GGUF file, with **2,491,326,464 actually resident bytes** (2.32 GiB).
   That accounts for roughly 85% of the native working set. Offloading weights to VRAM
   did not remove their host file-page residency in this Windows runtime.
2. Native sampled working set stayed around **2.94 GB decimal** (2.73 GiB), private
   commitment around **3.72 GB decimal**. Do not sum these. Parent/orchestrator working
   set stayed around 40–42 MB, so a second parent-resident model was not observed.
3. Loaded snapshots contained **one** native llama-server process. No second LLM model or
   simultaneous GPU ASR allocation was observed. The host mapping plus GPU tensors is
   offload-related residency, not evidence of two separately loaded model processes.
4. Three identical requests did not show substantial accumulating native working-set
   growth. For A1, idle working sets after requests were 2,935,042,048;
   2,934,218,752; 2,934,398,976 bytes. Model pages remained resident until process exit;
   available RAM recovered by roughly the native footprint after cleanup.
5. Runtime help/logs confirm an 8192 MiB **cache limit**, not an 8 GiB allocation. The
   observed cache state was zero prompts/0 MiB for this workload. Disabling it did not
   reduce the resident GGUF pages or first-request footprint. Same-source repetition
   does not disprove the earlier C1.2C growth with different long-source batches; the
   one-batch-per-process production-candidate lifecycle is retained.

### Host/OS contribution and attribution limit

6. Available RAM fell in B2 while native working set remained approximately 2,935 MB
   and private bytes remained stable. Parent RAM was also stable. System commitment
   rose and the physical-load reading reached 87%. An independent host/OS component
   contributed; it cannot be honestly attributed entirely to Qwen or the cache flag.
7. Before/after inventories include individual ChatGPT, Chrome and Explorer processes
   using hundreds of MB each. These are individual process measurements, not additive
   whole-application totals. Protected processes and kernel/cache activity are not fully
   attributable from these snapshots. The exact transient consumer was **not identified**.
8. C1.2C's historical 1.52 GiB failure has no pre-load or unrelated-process snapshots.
   Its exact historical culprit therefore cannot be reconstructed. Current evidence
   supports a **combination of a substantial fixed LLM host footprint and changing
   shared-desktop/OS memory load**, rather than assuming the LLM alone caused it.
9. Neither cache disabling nor host-buffer bypass materially improved first-request RAM.
   The mean working-set peaks were about 2,935 / 2,936 / 2,943 MB for A/B/C. Small
   differences are within session noise; **no effective optimization was selected**.

No forced working-set trimming, cache clearing, pagefile changes or reinterpretation of
file-backed resident pages as “available RAM” was used to manufacture a pass.

## 5. Latency and factual regression

Mean per-request wall time was **6.102 s baseline**, **6.096 s cache-disabled**,
**6.097 s host-buffer-bypassed**. Native generation stayed around 50–52 tokens/s.
The 28–30 s diagnostic totals include loading, three requests, inspections and idle waits;
they must not be compared directly with C1.2C's single-request wall time.

All **18 native request outputs** were stable within their matched runs. Every run's
complete summary, topics, decisions, actions and 24-entry finding ledger matched the
raw C1.2C report exactly; only resource warnings were excluded from that content comparison.
No quantization, source coverage, attribution rules or evidence constraints were relaxed.
All source IDs/quotes validated. There was no unexpected CPU/GPU fallback.

The eight synthetic-case outputs in the human packet are the **frozen C1.2C native outputs**,
not falsely labelled as eight new C1.2D inference runs. This phase's matched native workload
is the same real 24-region source used for the C1.2C failure. The historical 242-region
long timing of 110.8 s was not rerun or claimed as a new C1.2D measurement.

## 6. Fresh isolated Studio acceptance

The selected original configuration was exercised again in `.test-temp/c12d-studio`,
using a fresh copy of the completed ASR job. Raw generation was `needs_review`, with
24 findings, no automatic decisions/actions, real Qwen identity, valid evidence, and
no fallback. Save/reload and restart under default-disabled configuration passed. Original
ASR files, prior reports and edits were preserved; their hashes were checked.

This run sampled **2,224,934,912 bytes available** (2.072 GiB), only **73.86 MiB** above
the threshold. Peak VRAM was 3063 MiB; working set 2,935,066,624 bytes; private memory
3,722,342,400 bytes. Loading took 6.484 s, native request 6.094 s, persistence 0.016 s.
Passing with this narrow margin does not establish robustness under other desktop load.
No new ASR transcription/accuracy claim was made; the existing completed ASR source was reused.

## 7. Independent human-review package

- `external-assets/diagnostics/c12d/human-review-package/index.html`: offline RTL Persian
  packet, nine cases, complete source excerpts, raw system summaries, topics, decisions,
  actions, owner/deadline values, claimed supporting quotes and provisional references.
- `raw-cases.json`: full underlying evidence, including all 242 long-source regions and
  raw classifier calls. A system extractive summary is distinguished from Qwen's raw labels.
- `review-responses.template.json`: separate blank fields for factual correctness, topic
  coverage, missing decisions, missing actions, unsupported claims, wrong ownership,
  wrong deadlines, Persian writing quality and evidence relevance; names/dates/independence
  and TP/FP/FN fields are also blank. All nine statuses remain `pending`.
- `manifest.json`: input provenance and hashes; agent-edited reports are not used as gold.
- [C1_2D_REVIEW_GUIDE.fa.md](C1_2D_REVIEW_GUIDE.fa.md): exact Persian instructions,
  scoring anchors, source-ID annotation rules and handling of disputed references.

Browser QA verified RTL rendering, nine case sections, **81 blank judgment cells**, and
all 242 long-source excerpts. This is document QA, **not a human factual review**.
The page is study/print material; it does not save reviewer answers or send data online.
Independent reviewers must write their own response copies; no invitation/message was
sent to anyone and no review was filled in on a person's behalf.

## 8. Tests and remaining quality issues

- Ordinary Python: **608 passed, 11 optional tests deselected**, 53.81 s.
- All six JavaScript suites: **125 passed**, zero failed.
- Existing no-download runtime tests: **7 passed**, 612 deselected, 22.99 s; PCM/resampling,
  bundled VAD and tiny randomly initialized local Whisper smoke tests, not ASR accuracy.
- Existing CPU environment: **132 passed**, 7.29 s.
- Actual local Qwen: **18 matched diagnostic completions + 1 fresh Studio completion**.
- Ruff lint/format and `git diff --check` passed; no tests/assertion thresholds were weakened.

ASR implementation, default profiles, A1/B1/B2/C1.1 flows, Live implementation, diarization,
historical transcripts and UI were not changed. Source scope is the two optional native
configuration controls, read-only diagnostic/review tooling, focused accounting/command
tests and documentation. Existing unrelated dirty work is preserved. No commit/push.

Factual acceptance still requires independent review: extractive style can be verbose,
topic selection can be poor, one coarse category can conflate multi-fact regions, implicit
commitments and distant references can be missed, global revisions/conflicts are conservative,
and ASR number/word errors remain. Reference case titles are not semantic topic gold.
Literal citation correctness and automated extraction counts are not semantic accuracy.

## 9. Recommendation and unresolved blockers

**Do not enable production.** Current selected-baseline runs demonstrate conditional
passes; no tested flag solves host footprint or establishes a stable operating envelope.
The remaining memory blocker is enough available system RAM **throughout initialization,
inference and idle-before-cleanup**, with variable unrelated/OS load, not VRAM fit alone.
The failed run missed the requirement by a measured 69.75 MiB; the final selected run
had only 73.86 MiB spare. A pre-load snapshot alone did not predict the transient failure.

Retain one batch per process and the existing model/runtime/settings. Budget the roughly
2.7–2.8 GiB resident child footprint in addition to the required 2 GiB system headroom
and a separately validated desktop-load margin. Current data are not a universal admission
guarantee. Do not close unrelated applications, change system settings or adopt lower
precision without separately justified authorization/evidence.

Independent Persian review and a representative authorized meeting sample remain explicit
blockers even if a later memory run passes. This phase prepares that review; it does not
perform or fabricate it. No future product phase was started.

Reproduce with installed assets/environments only, using fresh run/store identifiers:

```powershell
Set-Location D:\PersianASR
.venv312/Scripts/python.exe -m scripts.diagnose_meeting_memory --profile baseline --run fresh-a
.venv312/Scripts/python.exe -m scripts.diagnose_meeting_memory --profile nocache --run fresh-b
.venv312/Scripts/python.exe -m scripts.diagnose_meeting_memory --profile nohost --run fresh-c
.venv312/Scripts/python.exe -m scripts.accept_meeting_memory --candidate selected --store .test-temp/c12d-fresh
```

Existing run folders/reviewer packages are not overwritten. Diagnostics contain private
transcript/process metadata and stay outside Git tracking; no external service is used.
