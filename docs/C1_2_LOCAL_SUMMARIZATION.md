# C1.2 — local Persian meeting-analysis adapter (acceptance BLOCKED)

Date: 2026-11-10, Asia/Tehran. **C1.2 is not complete.** No real language model was
executed; no factual-quality, latency, or memory-fit acceptance is claimed. This is the
allowed adapter-contract increment when local execution is blocked. No next phase began.

## 1. Model feasibility comparison

Primary sources were checked online on the session date. None of these models is
installed locally. Multilingual capability is a reason to evaluate Persian, not proof
of Persian meeting accuracy.

| Candidate | Language / context published by author | Deployment and license | 4 GB feasibility assessment |
| --- | --- | --- | --- |
| Qwen3.5-4B | Multilingual post-trained hybrid model; 201 languages/dialects; 262,144 native context | Quantizations linked by author; Apache 2.0; requires a runtime with its newer architecture/template support | Candidate for later comparison. Installed Transformers 4.57.6 has no qwen3_5 module. Advertised context is not a laptop budget. Hybrid recurrent state, attention cache, weights and workspaces need native measurement. |
| Gemma 3 4B IT | Multilingual instruction model; over 140 languages, 128K context | Quantized llama.cpp route possible after compatibility check; custom Gemma terms and use restrictions, rather than Apache terms | Text-only use avoids vision input cost. Quantization alone does not establish full GPU fit. Windowed/global caches, runtime allocations and display usage remain. No Persian evaluation here. |
| Qwen3-4B | Multilingual instruction model; 32,768 native context, optional YaRN extension | Author-maintained GGUF repository, Apache 2.0; older established text-only architecture | Selected **provisional compatibility baseline**, not demonstrated quality winner. Start with Q4_K_M and 2K–4K total context, non-thinking template, measured before GPU promotion. |

Sources: [Qwen3.5 model card](https://huggingface.co/Qwen/Qwen3.5-4B),
[Gemma model card](https://huggingface.co/google/gemma-3-4b-it),
[Gemma terms](https://ai.google.dev/gemma/terms),
[Qwen3 model card](https://huggingface.co/Qwen/Qwen3-4B),
[official Qwen3 GGUF repository](https://huggingface.co/Qwen/Qwen3-4B-GGUF).

Memory planning is an engineering estimate, not benchmark evidence: 4 billion parameters
at exactly four bits require about 1.86 GiB just for ideal packed weights; real GGUF
includes quantization overhead and some higher-precision tensors. A conventional full
attention FP16 KV cache costs `tokens * layers * 2(K,V) * KV_heads * head_dim * 2 bytes`.
Using [Qwen3-4B's configuration](https://huggingface.co/Qwen/Qwen3-4B/raw/main/config.json) (36 layers, 8 KV heads, head dimension 128), this is about
576 MiB at 4096 tokens. This excludes weights, graph/workspaces, allocator fragmentation,
CUDA context and Windows/display reservation. Gemma's sliding/global attention and
Qwen3.5's hybrid state require their own calculations, not this formula copied blindly.
Allow several GiB host working space beyond the mapped model; measure actual peak.
There is no defensible tokens/sec or end-to-end latency estimate from parameter count
alone on this machine. CPU and GPU timings are **not measured**. The adapter has explicit
CPU mode and a deadline; GPU mode rejects until native placement verification exists.

## 2. Selected candidate and rationale

Propose author-maintained Qwen3-4B Q4_K_M as the first compatibility baseline: text-only,
explicit non-thinking template option, GGUF distribution and permissive Apache license.
It is not selected on invented Persian scores. Qwen3.5 may prove better after runtime
compatibility and matched evaluation; Gemma remains a viable comparison subject to its
terms. No weights, runtime binaries or major Python dependencies were acquired.

## 3. Exact inspected local status

- GPU: NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB total, 0 MiB used at inspection.
- RAM via Windows GlobalMemoryStatusEx: 16,952,647,680 bytes total and 4,682,203,136
  bytes available at that instant (approximately 15.8/4.4 GiB). These are host snapshots,
  not model peaks. The CIM query was restricted; the read-only native memory query worked.
- `models/`: Whisper large-v3, accelerated Small and large-v3-turbo only.
- Checked PATH: no `llama-server`, `ollama`, or `lms`; no matching runtime process.
- Checked standard Ollama/LM Studio model directories, Hugging Face cache, repository
  models and Downloads GGUF search: no usable generation asset found. This is scoped
  discovery, not proof that every drive contains no model.
- Hugging Face cache contains multilingual MiniLM encoder assets, not an instruction LLM.
- `.venv312`: Python 3.12, Transformers 4.57.6, torch 2.8.0+cpu; no llama-cpp-python.
  Existing Gemma modules do not imply installed weights. Existing ASR CUDA execution is
  through its separate accelerated runtime, not this CPU PyTorch build.

## 4. Files changed for this increment

New: `src/persianasr/meeting_local.py`, `src/persianasr/evaluation/meeting.py`,
`scripts/demo_meeting_local.py`, `configs/meeting-local.example.json`,
`examples/meeting-evaluation.fa.json`, `tests/unit/test_meeting_local.py`, this report,
and `docs/C1_2_STATUS.json`.

Extended: `src/persianasr/meeting.py` (token-aware provider dispatch and needs_review),
`src/persianasr/studio_meeting.py` (real-provider admission and review status),
`tests/unit/test_meeting.py` (resource/review contract regression), and the three
`docs/meeting-report*.schema.json` files (review enum). Existing unrelated dirty-tree
changes were retained. No Live, ASR model/backend, dependency lock, production data,
or unrelated UI change was made.

## 5. Provider implementation

`LlamaMeetingProvider` implements C1.1 inference through a separately owned local
`llama-server` child. A strict config pins absolute local executable/model paths and
SHA-256 digests, total context/output/safety tokens, seed, temperature, deadline and
batch limit. The runtime receives an explicit local file, loopback bind, fresh API key,
one slot, explicit CPU placement and bounded batch sizes. No remote endpoint option,
model-name auto-download, package installation or mock fallback exists.

Tokenization uses the same runtime's applied model template. Completion requests use a
JSON schema; outputs still pass strict JSON, schema, batch-scoped evidence and full
source checks. Invalid, truncated, oversized, unsupported or uncited output fails the
whole generation before persistence. Runtime errors identify transport, cancellation,
deadline, missing/hash-mismatched assets, context limits or runtime exit/resource issues;
raw model logs are not exposed. Process termination/kill-and-wait cleanup occurs on exit
and a watcher terminates the owned child on cancellation or total deadline. Native
runtime API/template compatibility remains unverified until a pinned binary is tested.
See the [llama.cpp server contract](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md).

## 6. Persian prompt strategy

The Persian system prompt requests concise natural Persian, literal region quotes,
conservative extraction, null unsupported owners/deadlines, separation of suggestions
from decisions, recognition-uncertainty warnings and preservation of revised/conflicting
statements. Transcript text is explicitly untrusted data, not an instruction source.
Prompt injection resistance and semantic correctness require real adversarial/human
evaluation; grammar and quoting are not proofs. Greedy seed-controlled decoding is a
reproducible baseline, not a claim of model-optimal sampling quality.

## 7. Long-meeting approach

Each candidate batch's complete applied prompt is tokenized by the model runtime;
output and safety reservations must fit the configured total. Regions retain identity,
order and null/valid original times. A single oversize region fails instead of splitting
its evidence identity. Batch count and total execution time are bounded.

Map results are validated only against their own source batches. Conservative reduction
joins batch summaries in source order and deduplicates only byte-identical complete
structured claims (including citations/owner/date). Conflicting or revised findings
remain separate. This is a loss-preserving structured hierarchical baseline, not a
model-generated global synthesis: it does not resolve supersession automatically,
restore cross-boundary context, deduplicate paraphrases, or guarantee a concise global
executive summary. Those limitations are visible in warnings and require review.

## 8. Evaluation methodology and results

Eight synthetic Persian transcript cases cover short, multi-topic, long (242 regions),
no decisions, ambiguous assignments, revised decisions, ASR errors and untimed text.
They include authored reference summaries/topics/decisions/actions and evidence IDs;
all references are marked **pending independent human review**. No private audio was
used and synthetic transcripts are not real ASR-quality evidence.

For each actual model run, save model/runtime hashes, config, report/source fingerprint,
map token counts, wall-clock timings, and a consented human-review sheet. Reviewers
atomize summaries and findings, match decisions/actions to reference claims, and label
semantic support against source quotes. Compute decision/action precision TP/(TP+FP)
and recall TP/(TP+FN), correct/total factual claims, topic coverage, owner/deadline
accuracy including justified nulls, citation semantic-support rate and unsupported
claims/total. Report source-ASR errors separately from model hallucinations. Use a second
reviewer/adjudication for ambiguous suggestions, changed decisions and contradictions.
Structural citation validity is tested separately from these human labels.

`evaluation.meeting.human_metrics` refuses unreviewed judgments, rejects impossible
counts and reports undefined zero-denominator ratios as null. Its fixture arithmetic
tests are **not model quality scores**. Actual factual correctness, topic coverage,
precision/recall, owner/date accuracy and semantic-support scores are all **not measured**.

## 9. GPU/RAM and resource coordination

Model load/inference timings and per-batch token counts are recorded only when the
adapter runs. Peak GPU/RAM fields are explicitly null; sampler/process working-set
instrumentation is still needed for acceptance. No model memory-fit claim is made.

Explicit Python generation with a real provider holds Studio admission closed and
rejects any active ASR job or loaded registry instance. It never unloads an active model
or bypasses registry ownership. The standalone demo opens an idle isolated store with
lazy unloaded ASR, owns the LLM process, and exits it before releasing admission.
This conservative guard can block generation after a normal ASR session until models
are unloaded through their existing owner or Studio is restarted. A responsive worker
scheduler/unload UX is not yet enabled. Arbitrary external processes remain outside
Studio's admission guard. GPU layers >0 currently fail closed: hardware offload cannot
be validated here and silent CPU fallback would be misleading.

## 10. Studio integration and repeatable demo

Existing authenticated GET/PUT, immutable source fingerprints, atomic history, review
editing, evidence navigation and mock protections remain. Real Python-generated reports
start at `needs_review` and retain C1.1 report structure. The review enum is extended
within schema 1.0; current readers accept historical reports, but older strict readers
will reject a new needs_review value rather than silently alter it. No stored reports
were rewritten. Studio generation stays disabled and HTTP POST remains 503 because no
real provider has passed validation. No physical browser or native demo is claimed.

After approved assets are staged and independently hashed, copy the example config,
replace placeholder paths/hashes, keep gpu_layers=0 for the first explicit CPU probe,
and copy a permitted completed-job store to an isolated directory. Then run:

```powershell
.venv312/Scripts/python.exe scripts/demo_meeting_local.py --config configs/meeting-local.approved.json --isolated-store .test-temp/c12-native-demo --job <copied-completed-job-id> --metrics .test-temp/c12-native-metrics.json
```

The script uses existing atomic report history, verifies immediate reload equality,
records config/identity/timings and leaves semantic acceptance pending. It cannot succeed
with placeholder files/hashes. A restart/readback, independently reviewed references,
peak sampling and repeat demonstration are still required for phase acceptance.

## 11. Regression tests

Baseline: 560 Python passed, 11 optional/native cases deselected, 47.17s. Focused adapter
contracts: 13 passed, including token budgets, source-scoped IDs, invalid output,
unsupported extraction, lifecycle cleanup, deadlines/cancel, missing assets, explicit
GPU rejection and human-scoring gates. One additional resource/review integration unit
test extends C1.1. Final full rerun: **574 passed, 11 deselected, 45.54s**. The first final run had
573 passed and one Windows loopback WinError 10053 in the existing busy-upload test;
the full rerun passed without weakening protections. The final streaming SHA-256
compatibility adjustment also passed all 13 adapter tests. Machine-readable outcomes
are recorded in C1_2_STATUS.json.
JavaScript: 122 passed, zero failures. Ruff lint/format checks passed (96 Python files).
No fake endpoint/tokenizer/process test is counted as native model acceptance.

## 12–14. Quality limitations, blockers and next increment

C1.2 acceptance fails gates 1, 4, 5 and 8: no real Persian report, no human factual
assessment, no model peak-memory/load evidence, and no successful native repeatable demo.
Structural/schema/persistence contracts are tested, not a substitute for those gates.

Required next action **within C1.2**: explicitly approve a pinned portable llama.cpp
Windows runtime and author-provided Qwen3-4B Q4_K_M artifact (license/hash/file selection
review before acquisition), then test tokenizer/template/schema compatibility in an
isolated process with short context and measured CPU latency/RAM. Add native peak
instrumentation and validate GPU offload/ownership before allowing GPU configuration.
Have a Persian reviewer approve/correct the synthetic references and judge real outputs.
Only after those checks should runtime configuration, responsive progress/cancel and
reviewed-report-aware regeneration be enabled in Studio. No C1.3 or additional product
phase is started. Approval is required by the user's explicit instruction: "Do not
download model weights or install major dependencies without explicit approval."
