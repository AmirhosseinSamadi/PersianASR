# C1.2G — Final memory feasibility decision

Date: 2026-11-12. Repository: `D:\PersianASR`.

**B — Conditionally feasible on the current hardware with the tested runtime settings.**
The unchanged Qwen3-4B Q4_K_M can satisfy the existing 2 GiB available-physical-RAM
requirement with **`mmap=false` and `cache_ram_mib=0`**, one owned inference worker,
the existing bounded context and no concurrent GPU ASR model. Six repeated diagnostic
workloads and fresh Studio generation passed. The original D/F runtime defaults remain
unreliable under the observed shared-desktop load; they must not be treated as accepted.

This is a memory feasibility decision, not production or Persian-quality acceptance.
Production generation remains disabled. The optimized configuration exists only under
`external-assets/diagnostics/c12g/selected/provider.json`; no production profile, provider,
UI, ASR, Live, extraction or synthesis implementation was changed. No new model, runtime,
dependency, operating-system setting or pagefile configuration was installed or changed.

## 1. Evidence, identity and actual configuration comparison

Read C1.2D and C1.2F reports/status, provider configurations, native logs/RAM samples,
acceptance records, frozen inputs and original outputs. Historical evidence was preserved.
`preservation-manifest.json` records 182 source/configuration/historical artifact hashes.

Unchanged assets:

- Qwen/Qwen3-4B-GGUF revision `bc640142c66e1fdd12af0bd68f40445458f3869b`, Q4_K_M.
- GGUF SHA-256: `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
- llama.cpp b12244 / `d5bbcd1f31dba754f716a26c3a4784502a6b9ede`.
- Server SHA-256: `dfd23267c514f055ec7a0357175d47d79af79bfced21be0e969e08e8de24d1f6`.
- Installation-manifest SHA-256:
  `8131aed42defc86549452e7a5212e42a8f0d731c2f6f644bf662d0f26d4790d1`.
- Physical RAM: **16,952,647,680 bytes**; RTX 3050 Laptop GPU: **4096 MiB**, driver 566.26.
  Every owned native load checks model, runtime and dependency hashes.

After validating old configurations with their defaults, the only effective behavioral
difference between D and F is enabling synthesis; diagnostic output directories also
differ. See `historical-config-diff.json`. Both use 4096 context tokens, 128 reserve,
768 classification-output tokens, seed 42, temperature 0, CUDA0, 37 requested layers,
GPU KV offload, one slot, batch 128/microbatch 64, no repack, mmap and host buffers.
Both leave the server's host prompt-cache limit at its default. F adds up to four calls
with a 1024-token synthesis / 512-token audit output budget; the real source uses two
different synthesis prompts after classification. The real 24-region source fingerprint
is identical: `c212fa7a7ed09cce42dc225bbaf2a80899abe4afc26af77c481954b854b5e8fb`.

## 2. Why 2.07 GiB became 0.69 GiB

Paired historical native samples, not post-cleanup readings:

| Historical Studio observation | C1.2D | C1.2F |
|---|---:|---:|
| Available RAM at first native sample | 5,211,533,312 | 4,671,193,088 |
| Minimum available RAM | 2,224,934,912 | 739,082,240 |
| Child working set at that minimum | 2,935,001,088 | 3,675,680,768 |
| Child private bytes at that minimum | 3,707,109,376 | 4,448,788,480 |

All values are exact bytes. The available-RAM drop is **1,485,852,672 bytes (1.384 GiB)**.
The paired child-working-set increase is **740,679,680 bytes (0.690 GiB)**. Subtracting
that observed increase leaves an arithmetic residual of **745,172,992 bytes (0.694 GiB)**.
This is not exact per-process accounting: shared pages, kernel/cache and observation timing
prevent assigning that residual to one application. The initial native samples already
show **540,340,224 bytes (0.503 GiB)** less headroom in F while the child is only a few MB.
The exact historical application behind the remainder cannot be reconstructed because
F's Studio run did not capture full unrelated-process inventories.

The extra native allocation is now identified more specifically than in C1.2F:

1. F's retained native log records **one saved prompt / 302.650 MiB**, then **two saved
   prompts / 705.434 MiB** when moving from classification to synthesis and repair.
   This closely matches the measured child working-set/private-byte increase.
2. The server saves idle-slot KV states on a new task. The request's `cache_prompt=false`
   does **not** disable this separate server-level host prompt cache. Its 8192 MiB limit
   is not an 8 GiB initial allocation; the observed two-state allocation is about 705 MiB.
3. D repeatedly used the same classification prompt and recorded zero cached prompts.
   D's earlier cache experiment therefore did not exercise F's different-prompt behavior.
4. G's cache-only experiment removes about 0.69 GiB of retained child working set and
   private commitment, with all native outputs unchanged. This independently confirms
   the log-based attribution. Cache disabling alone still fails physical-RAM acceptance.

A substantial second cost predates F: with mmap, **2,491,326,464 GGUF-mapped bytes** are
resident in each native process, despite 37/37 GPU layer offload. This is not a second
resident llama.cpp instance. It is host file-page residency while tensors also occupy
GPU memory. Parent working set is only around 40 MiB.

The diagnosis is therefore **retained host model mappings + F's saved prompt states +
changing shared Windows load**, rather than a different model, larger context, ASR/LLM
GPU overlap or model duplication.

## 3. Controlled measurement design

Diagnostic tooling only: `scripts/investigate_meeting_feasibility.py` and
`scripts/accept_meeting_feasibility.py`, using existing adapters and read-only Windows APIs.

Sequence:

- D1, A1, M1, M2, A2, D2: extraction-only control and an A/M/M/A comparison.
- C1, U1, U2, C2, M3: cache-only control and a C/U/U/C comparison of loading method
  with host prompt caching disabled; M3 checks the cache-enabled non-mapped condition again.
- U-long1/U-long2: full 242-region workload, eight sequential owned children per run.
- U-topic1/U-topic2: source with no decisions that invokes both synthesis and audit.
- Fresh isolated Studio generation/edit/persistence/restart using U settings.

| Label | Difference from F defaults |
|---|---|
| D | Synthesis disabled; reproduces D's extraction workload |
| A | F defaults, unchanged |
| M | `mmap=false` only; adapter emits the supported `--load-mode none` |
| C | `cache_ram_mib=0` only; adapter emits `--cache-ram 0` |
| U | M plus cache disabling; versus M only cache changes, versus C only loading changes |

Every contrast keeps model identity, quantization, source, context, budgets, batch sizes,
GPU layer count, extraction rules and quality guards fixed. No output budget or source
coverage was reduced. Disabling the host prompt cache does not disable the active GPU KV
cache; the current 4096-token attention context remains available.

Isolation means one owned LLM and no ASR inference or competing test suite during native
measurement. Unrelated desktop applications stayed open; none was terminated or forcibly
trimmed. This is a shared desktop, not a clean-boot or artificially emptied machine.
Order reversal, inventories and direct child/map measurements control some confounding,
but Windows load and commitment limits are not stationary. Cold-boot and multi-day stress
were not performed. Integrity checking reads the GGUF before every normal owned load.

System/parent/child counters use a 100 ms target; the existing native/VRAM sampler uses
200 ms. Final gates use the lower minimum from both samplers. Counters include:

- Physical total/available/load and system commit usage/limit/availability.
- Child and parent working sets, private bytes and page-fault counts.
- Read-only GGUF virtual mapping and resident-page queries at ready and before cleanup.
- Inventories before load, ready, each response and after cleanup; names/PIDs only.
- Whole-device GPU VRAM, actual layer placement and owned process lifecycle.

Checkpoints include initialization, model-ready, prompt evaluation, generation, each
response, idle while the child remains resident, immediately before cleanup and afterwards.
Prompt/decode windows are estimated backward from HTTP completion using native timings;
they have transport/scheduling uncertainty. Empty sampled windows remain unknown. Full
run gates include initialization and live idle periods; **cleanup recovery is not a pass**.
Working set, private commitment, mapped bytes and VRAM are nonadditive measurements.

## 4. Results and model-versus-host attribution

Exact per-run bytes, checkpoint minima, timings, maps, inventories and output hashes are
in `external-assets/diagnostics/c12g/experiment-summary.json` and each run's `result.json`.
The generated tables at the end of this report show every run.

All 15 diagnostic workloads completed. D and A failed both repetitions; C failed both.
M passed three repetitions. U passed two real-source, two full long-source and two audit
workloads, and then passed fresh Studio generation. No inference silently fell back to CPU.
Every native child confirmed **37/37** GPU layers and **3063 MiB** peak device VRAM, below
the unchanged 3584 MiB ceiling. There was one resident llama-server at a time; long cases
used eight sequential children. No owned instance remained after cleanup.

M eliminates the GGUF mapping: ready/before-cleanup resident GGUF-mapped bytes are zero.
CPU model weights still exist in a private host allocation; zero mapped GGUF pages does
not mean zero host model memory. The log identifies a **304.28 MiB `CUDA_Host` model
buffer**. Replacing the
roughly 2.32 GiB whole-file residency with this private CPU buffer saves about **2.02 GiB
of child working set**. No working-set trimming or accounting reinterpretation caused it.
Global Windows available-RAM counters show the actual improvement throughout inference.

The matched C1→U1 pair is particularly informative: preload available RAM differs by only
about 0.040 GiB, while the observed physical-RAM minimum rises by about 2.015 GiB. All
native request outputs match exactly. U avoids both the mapped-file residency and the
otherwise unnecessary saved prompt states. Its child working-set peaks are roughly
0.72 GiB, compared with roughly 3.43 GiB for A.

Host load also changes independently. Between C1 and C2, preload available RAM rises by
582,844,416 bytes while native footprint stays effectively stable. Same-PID inventories
show working-set reductions in individual Gemini, ChatGPT, Photos and Chrome processes;
several have nearly unchanged private commitment. This is consistent with Windows
working-set redistribution, not proof of deallocation or an agent closing applications.
Do not add shared working sets into a fictitious exact whole-system total. Roughly 160
protected/inaccessible processes limit attribution; whole-system counters still include them.

### Commitment and OS pressure still limit reliability

U retains about **3.76–3.78 GiB private commitment**, although only about 0.72 GiB is in
its sampled working set. Those values must not be added. M alone increases private
commitment because the CPU weights move from a file mapping to private memory; saved
prompt states still consume about 705 MiB. Some M/A runs leave very little free commitment.

Windows automatically grew and shrank the observed commit limit during trials. A separate
read-only query confirms a system-managed pagefile. No pagefile or OS setting was changed
by this phase. Minimum free commitment in U's repeated diagnostics was as low as about
0.258 GiB, even with plenty of physical headroom. There were no allocation failures, but
this is not an unrestricted operating margin. The separate OS paging-counter snapshot was
taken after Studio native inference, during regression tests; it is not a matched inference
average and is not used to blame the model for pagefile activity. Page-input counts can
include mapped-file hard faults as well as paging.

## 5. The six F fallbacks were not RAM fallbacks

`c12f-fallback-classification.json` preserves the per-case classification.

| Case | Direct reason synthesis was rejected |
|---|---|
| short | Self-commitment changed into determining/delegating a task |
| ambiguous | Unsupported ownership/assignment wording and duplicate topics |
| asr_errors | New quantities, missing ambiguous alternatives/uncertainty and attribution issues |
| long | Lost personal-doer attribution and incomplete topic coverage |
| multi_topic | Lost temporary qualifier, attribution errors and incomplete topic coverage |
| real_asr | Duplicate/incomplete topics and sentences, lost uncertainty/alternatives, corrupted script |

All synthesis calls in the final F suite completed; the final six cases did not fail for
context/output limits, timeout, CUDA failure or the emergency RAM stop. They failed
model-quality/validation checks. The separate 2 GiB resource warning did not select
their fallbacks. Earlier F pilots had other errors; they are not substituted for final-suite
evidence. With U, real-ASR and long-case RAM passes while the same quality fallbacks remain.
Memory optimization therefore does not resolve F's factual/style/coverage acceptance.

## 6. Regression and persistence

All 15 diagnostic runs have exactly the same decisions, actions and finding ledger as
the preserved source baseline. Every native request's parsed raw output matches its F
counterpart, including rejected candidates and audits; extraction-only controls match
the classifier counterpart. For the three representative F cases, final content hashes
excluding resource warnings match F exactly. All source IDs/quotes validate. The long
cases classify all 242 regions and preserve r241/r242 and their original references.

Fresh Studio acceptance in `.test-temp/c12g-studio` confirms real pinned-model generation,
`needs_review`, API editing, revision 2, source fingerprints, save/readback, history and
restart under default-disabled configuration. Its raw unedited content matches F except
resource warnings. ASR source/audio/checkpoint/export hashes remain identical to the
original completed job. Existing human/agent edits and historical reports were not replaced.
No agent edit is treated as a reference answer and no human review was performed.

The final ordinary Python suite, JavaScript suite, native no-download runtime smoke,
lint/format and preservation checks are recorded below and in `C1_2G_STATUS.json`.
ASR behavior is supported by existing regression checks and unchanged files; no new
pretrained ASR accuracy or GPU-ASR acceptance claim is made. Native smoke tests use
PCM/resampling, a tiny random-weight CPU Whisper model and bundled Silero silence.

## 7. Operating limitations and engineering decision

Adopt **B**, with these explicit limits:

1. The demonstrated memory candidate is `mmap=false`, `cache_ram_mib=0`, otherwise the
   same pinned runtime/model and 4096-token configuration. Defaults were not promoted.
2. Preserve one LLM child at a time, one slot, bounded source batches, lifecycle cleanup
   and existing GPU/ASR exclusion. Do not keep multiple loaded workers or enable parallel
   ASR/LLM GPU use based on these measurements.
3. Stay within the measured workload envelope. The repeated U probes started with about
   4.16–4.71 GiB physical RAM available. Do not infer success under arbitrary additional
   Windows load, cold-boot conditions or future larger/unique contexts.
4. For a later admission policy, budget at least **4 GiB physical headroom and 5 GiB free
   system commitment before loading**, and continue checking actual initialized/prompt/
   decode/live-idle minima against the unchanged **2 GiB** requirement. These conservative
   admission budgets are recommendations, not newly implemented/validated thresholds and
   not replacements for continuous acceptance. Commit exhaustion needs separate handling.
5. Production remains blocked by independent Persian review and F's semantic/style/topic
   failures even where RAM now passes. Memory feasibility is not full product readiness.

**Recommended next engineering decision:** retain the current model and pinned runtime;
use U as the candidate for a separately authorized minimal configuration/admission
validation. There is no evidence that a model switch is required merely to meet physical
RAM on this hardware. Do not spend the next effort tuning extraction thresholds or
discarding transcript regions to manufacture a pass. Keep production disabled until
quality and resource acceptance both pass. No subsequent phase was started.

### Alternatives if these operating limits cannot be maintained

- Run the same pinned model on a dedicated local worker or a host with more physical RAM
  and sufficient commitment, keeping ASR/LLM scheduling exclusive. A 24–32 GB host is a
  capacity-planning option, not a tested hardware-compatibility or purchasing guarantee.
- An extractive/reviewer-first workflow avoids neural prose inference but retains the
  quotation/readability limitations; it is not a substitute claim of summary quality.
- A smaller local candidate is **Qwen3-1.7B**. Its official base card specifies 1.7B
  parameters and Apache-2.0; the llama.cpp publisher lists a Q4_K_M GGUF at about **1.28 GB**
  (about 1.19 GiB of file payload). This should reduce weight residency/VRAM compared with
  the current roughly 2.5 GB file, but total host/runtime/KV memory does not scale directly
  with parameter count. Persian meeting quality and compatibility here are untested.
  [Official model card](https://huggingface.co/Qwen/Qwen3-1.7B),
  [publisher's GGUF listing](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF/tree/main).
- **Qwen3-0.6B** is a more aggressive memory option. The official card specifies 0.6B
  parameters and Apache-2.0; the publisher's Q8_0 GGUF is about **805 MB** (about 0.75 GiB
  file payload). Expect lower weight-memory demand; reduced capacity may weaken Persian
  attribution, negation and topic coverage. That quality tradeoff is an engineering
  hypothesis, not measured Persian performance. Do not equate a smaller weight file with
  the same runtime footprint or accept it without the original and separate adversarial
  review sets. [Official model card](https://huggingface.co/Qwen/Qwen3-0.6B),
  [publisher's GGUF listing](https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF/tree/main).

Alternative metadata was read from primary sources only. No alternative weights were
downloaded, installed, quantized or executed. No external LLM API was used.

For scale only, both smaller models' official configurations specify 28 layers, eight KV
heads and head dimension 128. A 4096-token F16 K+V cache computes to **448 MiB**:
`28 × 2 × 8 × 128 × 4096 × 2 bytes`. Adding rounded GGUF payload to this gives illustrative
planning sums of about **1.63 GiB for 1.7B Q4_K_M** or **1.19 GiB for 0.6B Q8_0**, before
backend/driver/scratch allocations, CPU/GPU placement and retained prompt states. These
are calculations, **not measured RAM/VRAM usage or a CUDA compatibility claim**. Actual
host commitment/residency must be benchmarked separately.
[1.7B configuration](https://huggingface.co/Qwen/Qwen3-1.7B/raw/main/config.json),
[0.6B configuration](https://huggingface.co/Qwen/Qwen3-0.6B/raw/main/config.json).

## 8. Reproduction and evidence boundaries

Use existing assets and fresh identifiers; prior run directories are never reused:

```powershell
Set-Location D:\PersianASR
.venv312/Scripts/python.exe -m scripts.investigate_meeting_feasibility --run fresh-default --profile baseline
.venv312/Scripts/python.exe -m scripts.investigate_meeting_feasibility --run fresh-unmapped --profile unmapped
.venv312/Scripts/python.exe -m scripts.investigate_meeting_feasibility --run fresh-nocache --profile nocache
.venv312/Scripts/python.exe -m scripts.investigate_meeting_feasibility --run fresh-combined --profile unmapped_nocache
.venv312/Scripts/python.exe -m scripts.investigate_meeting_feasibility --run fresh-long --profile unmapped_nocache --case long
```

Keep experiments sequential. Completed inference does not imply resource acceptance;
inspect actual checkpoint minima and both samplers. Raw inventories contain local process
metadata and transcripts and remain in ignored local diagnostics. There was no upload,
unrelated-app termination, forced memory trimming, reboot, OS/security/pagefile change,
resource-threshold weakening, production activation, commit or push.

## 9. Exact run results

All table memory values are GiB (2^30 bytes), rounded to three decimals; exact bytes are in the JSON. The gate uses the lower observed system minimum from the 100/200 ms samplers. After-cleanup values are recovery observations only.

| Run / profile / case | Before load | Init min | Whole-analysis min | Live before cleanup | After cleanup min | Gate |
|---|---:|---:|---:|---:|---:|---|
| d1 / extract_only / real_asr | 3.586 | 0.968 | 0.968 | 1.011 | 3.718 | FAIL |
| a1 / baseline / real_asr | 3.726 | 1.078 | 0.428 | 0.543 | 3.942 | FAIL |
| m1 / unmapped / real_asr | 3.943 | 3.232 | 2.490 | 2.519 | 4.009 | PASS |
| m2 / unmapped / real_asr | 4.023 | 3.208 | 2.599 | 2.602 | 4.013 | PASS |
| a2 / baseline / real_asr | 4.021 | 1.321 | 0.670 | 0.715 | 4.087 | FAIL |
| d2 / extract_only / real_asr | 4.123 | 1.344 | 1.306 | 1.314 | 4.081 | FAIL |
| c1 / nocache / real_asr | 4.122 | 1.430 | 1.355 | 1.383 | 4.154 | FAIL |
| u1 / unmapped_nocache / real_asr | 4.164 | 3.382 | 3.370 | 3.479 | 4.146 | PASS |
| u2 / unmapped_nocache / real_asr | 4.187 | 3.439 | 3.345 | 3.981 | 4.671 | PASS |
| c2 / nocache / real_asr | 4.665 | 2.000 | 1.807 | 1.924 | 4.637 | FAIL |
| m3 / unmapped / real_asr | 4.647 | 3.911 | 3.224 | 3.227 | 4.638 | PASS |
| u-long1 / unmapped_nocache / long | 4.655 | 3.886 | 3.837 | 3.892 | 4.688 | PASS |
| u-long2 / unmapped_nocache / long | 4.708 | 3.829 | 3.783 | 3.916 | 4.568 | PASS |
| u-topic1 / unmapped_nocache / no_decisions | 4.660 | 3.657 | 3.588 | 3.604 | 4.378 | PASS |
| u-topic2 / unmapped_nocache / no_decisions | 4.465 | 3.496 | 3.496 | 3.677 | 4.439 | PASS |

| Run | Child WS peak | Child private peak | Free commit min | GGUF-mapped resident max | Saved prompt cache MiB | Total diagnostic seconds |
|---|---:|---:|---:|---:|---:|---:|
| d1 | 2.734 | 3.467 | 0.682 | 2.320 | 0.000 | 17.016 |
| a1 | 3.431 | 4.155 | 0.090 | 2.320 | 705.434 | 53.529 |
| m1 | 1.403 | 4.438 | 0.246 | 0.000 | 705.434 | 47.437 |
| m2 | 1.403 | 4.446 | 0.232 | 0.000 | 705.434 | 47.479 |
| a2 | 3.433 | 4.153 | 0.503 | 2.320 | 705.434 | 48.014 |
| d2 | 2.734 | 3.466 | 1.123 | 2.320 | 0.000 | 15.029 |
| c1 | 2.740 | 3.467 | 1.110 | 2.320 | 0.000 | 47.774 |
| u1 | 0.721 | 3.762 | 0.806 | 0.000 | 0.000 | 46.798 |
| u2 | 0.716 | 3.762 | 0.732 | 0.000 | 0.000 | 46.855 |
| c2 | 2.741 | 3.467 | 0.996 | 2.320 | 0.000 | 48.273 |
| m3 | 1.403 | 4.440 | 0.139 | 0.000 | 705.434 | 46.697 |
| u-long1 | 0.717 | 3.768 | 0.843 | 0.000 | 0.000 | 116.347 |
| u-long2 | 0.716 | 3.766 | 0.624 | 0.000 | 0.000 | 119.896 |
| u-topic1 | 0.722 | 3.763 | 0.258 | 0.000 | 0.000 | 14.302 |
| u-topic2 | 0.723 | 3.777 | 0.607 | 0.000 | 0.000 | 14.107 |

### Actual request checkpoint minima

| Run | Model ready | Prompt evaluation | Token generation | Response checkpoint |
|---|---:|---:|---:|---:|
| d1 | 1.168 | 1.135 | 0.990 | 1.011 |
| a1 | 1.077 | 0.428 | 0.482 | 0.544 |
| m1 | 3.273 | 2.575 | 2.490 | 2.520 |
| m2 | 3.258 | 2.615 | 2.599 | 2.601 |
| a2 | 1.318 | 0.670 | 0.679 | 0.715 |
| d2 | 1.331 | 1.306 | 1.306 | 1.317 |
| c1 | 1.430 | 1.382 | 1.355 | 1.381 |
| u1 | 3.417 | 3.386 | 3.370 | 3.432 |
| u2 | 3.452 | 3.417 | 3.345 | 3.435 |
| c2 | 1.998 | 1.926 | 1.818 | 1.924 |
| m3 | 3.908 | 3.236 | 3.224 | 3.232 |
| u-long1 | 3.884 | 3.868 | 3.837 | 3.889 |
| u-long2 | 3.808 | 3.783 | 3.814 | 3.922 |
| u-topic1 | 3.657 | 3.594 | 3.588 | 3.593 |
| u-topic2 | 3.558 | 3.532 | 3.516 | 3.534 |

Studio U: **3.405 GiB** minimum available RAM during actual generation/persistence, versus 3.406 GiB in the native-only sampler. Child working-set peak 0.715 GiB; private peak 3.762 GiB; provider time 46.407 s; device VRAM 3063 MiB. Generation, save/reload, revision 2 and restart passed.

Native evidence: **55 diagnostic completions + 3 Studio completions**, using 29 + 1 sequential owned processes, never concurrent. All raw outputs match their F counterpart. Timing includes equal read-only map/inventory work and 0.5 s live-idle checks; do not interpret differences against historical F as a controlled speedup.

### Completed regression checks

- Python: **643 passed, 11 deselected, 50.14 s**.
- JavaScript: **126 passed, zero failures**.
- Native no-download runtime smoke: **7 passed, 647 deselected, 9.26 s**.
- Ruff lint, formatting of both new diagnostic tools, and `git diff --check`: passed.
- All **182** preservation hashes and fresh Studio ASR-file hashes: verified after testing.
- Final cleanup: no llama-server process, 0 MiB device VRAM; production defaults still disabled.

**Disposition:** B for the measured optimized configuration; the old defaults remain unaccepted. No production promotion and no subsequent development phase.

