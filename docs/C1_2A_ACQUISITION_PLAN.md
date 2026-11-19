# C1.2A — pinned acquisition and validation plan

Prepared 2026-11-10 (Asia/Tehran). PLAN ONLY. No weights, archives, dependencies,
installation, inference or production configuration changes were performed. Only official
metadata/source/license text and existing repository files were read. No CUDA or quality
acceptance is claimed. C1.2 remains incomplete.

## Pinned acquisition manifest

Model repository: `Qwen/Qwen3-4B-GGUF`, official Qwen organization.
Revision: `bc640142c66e1fdd12af0bd68f40445458f3869b`.
Single artifact: `Qwen3-4B-Q4_K_M.gguf`, **2,497,280,256 bytes** (2.497 GB / 2.326 GiB).
SHA-256: `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5`.
This is the file-content SHA-256, not its Git blob ID or Xet hash.
[Official file and hash](https://huggingface.co/Qwen/Qwen3-4B-GGUF/blob/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf),
[official API metadata](https://huggingface.co/api/models/Qwen/Qwen3-4B-GGUF?blobs=true).
Model license: Apache-2.0; retain pinned LICENSE and notices when redistributing.
No separate tokenizer, projector, Python Transformers model or additional quantization
is planned; the GGUF supplies model/tokenizer/template metadata.

Runtime: **llama.cpp b12244**, source commit
`d5bbcd1f31dba754f716a26c3a4784502a6b9ede`.
Published 2026-11-10 07:25:25 UTC, 10:55:25 Tehran. It is a pre-release build, pinned
for reproducibility rather than described as production stable. License: MIT; retain
its LICENSE plus bundled component notices, including NVIDIA redistributable terms.
[Release](https://github.com/ggml-org/llama.cpp/releases/tag/b12244),
[release API with asset sizes and digests](https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/b12244),
[pinned runtime license](https://github.com/ggml-org/llama.cpp/blob/b12244/LICENSE).

| Role | Exact Windows x64 asset | Bytes | Published SHA-256 |
| --- | --- | ---: | --- |
| CPU reference | `llama-b12244-bin-win-cpu-x64.zip` | 24,930,349 | `318f11fadcbc3a86541ec55d9930cc76646c6b8d2ff18798c8477e9ff0dc452a` |
| GPU candidate | `llama-b12244-bin-win-cuda-12.4-x64.zip` | 288,964,428 | `16eef900b8e952a11c6c654ce9a48e7be124067bdc480acca01cfd581aa122ab` |
| GPU companion libraries | `cudart-llama-bin-win-cuda-12.4-x64.zip` | 391,443,627 | `8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6` |

Download base for all three archives:
`https://github.com/ggml-org/llama.cpp/releases/download/b12244/`.
The manifest fixes exact URLs; do not substitute latest, CUDA 13, ARM64, winget or pip.
CPU-only acquisition totals **2,522,210,605 bytes**. All planned artifacts total
**3,202,618,660 bytes**, excluding small license/metadata files. Reserve **10 GiB free
on D:** for retained archives, extracted runtimes, model, temporary downloads and logs.
This is a conservative allocation, not a measured extracted size. Inspect ZIP central
directories after approval to determine exact expanded sizes before extraction.

## Compatibility assessment — source-supported, native validation pending

The pinned runtime's source contract provides the adapter's local server interfaces:
health, applied chat template, tokenizer and schema-constrained completion. Source
inspection found applied-template requests passed through the chat-parameter parser;
request-level non-thinking template arguments are therefore a reasonable candidate.
[Server source](https://github.com/ggml-org/llama.cpp/blob/b12244/tools/server/server-context.cpp).
The official model repository explicitly supplies GGUF for llama.cpp. These establish
source-level plausibility, not a tested executable/model combination.

Read-only local observation: RTX 3050 Laptop GPU, 4096 MiB, driver **566.26**, reported
0 MiB device use during this session. CUDA 12.4 is preferred over CUDA 13 to avoid an
unnecessary driver upgrade. The observed driver exceeds the 551.61 driver shipped with
CUDA 12.4 GA, which supports the candidate choice; native kernels/DLL loading must still
be tested. [NVIDIA CUDA 12.4 release notes](https://docs.nvidia.com/cuda/archive/12.4.0/cuda-toolkit-release-notes/index.html).
No CUDA toolkit, PyTorch replacement, Visual Studio or Python LLM package is needed in
the proposed portable-binary route unless a specific missing prerequisite is discovered;
stop and request separate approval for any prerequisite installation.

Existing adapter review found four acceptance prerequisites, to address in a separately
authorized validation change, **not implemented by this plan**:

1. It rejects all gpu_layers >0; GPU testing must first use an isolated native probe.
2. It discards native stdout/stderr and leaves peak-memory fields null. Capture native
   load/offload diagnostics and sample memory before claiming GPU placement or fit.
3. It checks the older `stopped_limit` field. The pinned API documents `stop_type=limit`;
   add a rejection for that value and a regression before accepting provider reports.
4. Explicitly disable automatic memory fitting and pin device/template policy in the
   validated launcher. Verify tokenization of special/BOS tokens matches the exact
   submitted prompt, so the reported token budget reflects actual runtime accounting.

The CPU archive is the initial provider target. Do not call this version an exactly
validated runtime until the native smoke tests below pass.

## Directory layout

All new locations are separate from Whisper assets and normal Studio data:

```text
D:\PersianASR\
  downloads\c12a\                    # verified archives, metadata, licenses
  models\meeting\Qwen3-4B-GGUF\bc640142c66e1fdd12af0bd68f40445458f3869b\
    Qwen3-4B-Q4_K_M.gguf
    LICENSE
  runtimes\llama.cpp\b12244\
    cpu\                            # CPU bundle, isolated from CUDA libraries
    cuda12.4\                        # CUDA bundle plus approved companion DLLs
    manifests\                       # every extracted EXE/DLL SHA-256 and relative path
  .test-temp\c12a-validation\
    configs\                        # validation-only LocalLLMConfig JSON
    store\                          # isolated copied/synthetic completed ASR jobs
    logs\                           # native diagnostics, timing and resource samples
    reports\                        # review sheets, metrics, source fingerprints
```

Do not assume ZIP internal folders. Inventory entries first, reject absolute/traversal
paths, then extract each bundle into a fresh destination. Stage CUDA companion DLLs
separately; place needed DLLs adjacent to the CUDA executable only after comparing any
colliding filenames. Keep CPU/CUDA ggml libraries separate; do not modify global PATH,
Windows system DLLs, existing ASR environments or NVIDIA drivers.

## Proposed acquisition commands — DO NOT RUN until explicitly approved

Run from a PowerShell session in `D:\PersianASR`. The following fetches only the chosen
model and CPU archive; the final loop is an optional separately approved GPU extension.
It does not execute any downloaded program. Never promote a partial/mismatched file.

```powershell
$ErrorActionPreference = 'Stop'
$c12Root = 'D:\PersianASR'
$c12Downloads = Join-Path $c12Root 'downloads\c12a'
$c12Revision = 'bc640142c66e1fdd12af0bd68f40445458f3869b'
$c12ModelDir = Join-Path $c12Root "models\meeting\Qwen3-4B-GGUF\$c12Revision"
New-Item -ItemType Directory -Force -Path $c12Downloads,$c12ModelDir | Out-Null

function Get-C12Verified {
    param([string]$Url,[string]$Destination,[long]$Bytes,[string]$Sha256)
    if (-not (Test-Path -LiteralPath $Destination)) {
        $c12Partial = $Destination + '.partial'
        & curl.exe --fail --location --retry 3 --continue-at - --output $c12Partial $Url
        if ($LASTEXITCODE -ne 0) { throw 'Download failed; partial retained' }
        if ((Get-Item -LiteralPath $c12Partial).Length -ne $Bytes) { throw 'Size mismatch' }
        if ((Get-FileHash -LiteralPath $c12Partial -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Sha256) {
            throw 'Hash mismatch; do not extract or execute'
        }
        Move-Item -LiteralPath $c12Partial -Destination $Destination
    }
    if ((Get-Item -LiteralPath $Destination).Length -ne $Bytes -or
        (Get-FileHash -LiteralPath $Destination -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Sha256) {
        throw 'Existing artifact differs from pinned manifest'
    }
}

Get-C12Verified `
  "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/$c12Revision/Qwen3-4B-Q4_K_M.gguf" `
  (Join-Path $c12ModelDir 'Qwen3-4B-Q4_K_M.gguf') `
  2497280256 '7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5'

$c12Release = 'https://github.com/ggml-org/llama.cpp/releases/download/b12244'
Get-C12Verified "$c12Release/llama-b12244-bin-win-cpu-x64.zip" `
  (Join-Path $c12Downloads 'llama-b12244-bin-win-cpu-x64.zip') `
  24930349 '318f11fadcbc3a86541ec55d9930cc76646c6b8d2ff18798c8477e9ff0dc452a'

# OPTIONAL GPU acquisition, only if included in the explicit approval:
Get-C12Verified "$c12Release/llama-b12244-bin-win-cuda-12.4-x64.zip" `
  (Join-Path $c12Downloads 'llama-b12244-bin-win-cuda-12.4-x64.zip') `
  288964428 '16eef900b8e952a11c6c654ce9a48e7be124067bdc480acca01cfd581aa122ab'
Get-C12Verified "$c12Release/cudart-llama-bin-win-cuda-12.4-x64.zip" `
  (Join-Path $c12Downloads 'cudart-llama-bin-win-cuda-12.4-x64.zip') `
  391443627 '8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6'
```

If a server does not support resuming, stop and resolve the partial locally rather than
blindly append/reuse it. Preserve pinned licenses and JSON metadata alongside downloads.
Published hashes verify correspondence with the publisher metadata, not an independent
guarantee of safety. GitHub provides release attestation links; verify available build
provenance if tooling is already present, otherwise record verification as pending.
Do not confuse a signed source commit with a signature on the downloaded ZIP.

After ZIP inventory/path checks, proposed CPU extraction and inventory:

```powershell
$c12CpuDir = Join-Path $c12Root 'runtimes\llama.cpp\b12244\cpu'
if (Test-Path -LiteralPath $c12CpuDir) { throw 'Use a fresh extraction directory' }
Expand-Archive -LiteralPath (Join-Path $c12Downloads 'llama-b12244-bin-win-cpu-x64.zip') `
  -DestinationPath $c12CpuDir
$c12Servers = @(Get-ChildItem -LiteralPath $c12CpuDir -Recurse -File -Filter llama-server.exe)
if ($c12Servers.Count -ne 1) { throw 'Unexpected bundle layout; inspect before proceeding' }
$c12Server = $c12Servers[0].FullName
$c12ExeHash = (Get-FileHash -LiteralPath $c12Server -Algorithm SHA256).Hash.ToLowerInvariant()
Get-ChildItem -LiteralPath $c12CpuDir -Recurse -File |
  Get-FileHash -Algorithm SHA256 |
  Export-Csv -NoTypeInformation -LiteralPath (Join-Path $c12Downloads 'cpu-extracted-sha256.csv')
```

The adapter's runtime_sha256 must be **the extracted llama-server.exe hash**, measured
only after verifying the ZIP. Its value is not available before downloading/extracting;
never enter the archive hash in that field. Record all EXE/DLL hashes, release commit,
asset URLs and sizes; rerun full bundle checks before each accepted demo.

## Initial inference settings and provider connection — future validation only

Proposed CPU validation config (write only under `.test-temp/c12a-validation/configs/`):

```json
{
  "executable": "<absolute verified CPU llama-server.exe path>",
  "model_file": "D:/PersianASR/models/meeting/Qwen3-4B-GGUF/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf",
  "model_id": "Qwen/Qwen3-4B-GGUF@bc640142c66e1fdd12af0bd68f40445458f3869b:Q4_K_M",
  "model_sha256": "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
  "runtime_sha256": "<verified extracted executable SHA-256>",
  "context_tokens": 2048,
  "output_tokens": 768,
  "safety_tokens": 128,
  "gpu_layers": 0,
  "temperature": 0.0,
  "seed": 42,
  "timeout_seconds": 600.0,
  "max_batches": 32
}
```

Thus the full applied prompt is limited to **1152 actual model tokens**, including the
system prompt, region IDs and source fingerprint. No character/token substitution.
If the fixed prompt plus one region cannot fit, fail explicitly; test 3072 context with
unchanged output reserve only as a separately measured profile. No unlimited context,
auto batch growth, automatic CPU/GPU switching or automatic retries changing settings.
Temperature 0 is a repeatable engineering baseline, not a quality recommendation for
all Qwen tasks. Disable thinking and verify the rendered prompt really does so.

After approval, first run `llama-server.exe --version` and `--help` (no model), then an
isolated loopback probe with its absolute executable, local model and a fresh API key:

```powershell
# FUTURE model-loading command; approval for inference is required separately.
$c12ProbeKey = [guid]::NewGuid().ToString('N')
& $c12Server --model (Join-Path $c12ModelDir 'Qwen3-4B-Q4_K_M.gguf') `
  --host 127.0.0.1 --port 18790 --api-key $c12ProbeKey `
  --device none --n-gpu-layers 0 --no-kv-offload --no-op-offload --fit off `
  --ctx-size 2048 --parallel 1 --batch-size 128 --ubatch-size 64 `
  --jinja --chat-template-kwargs '{"enable_thinking":false}'
```

Use a fresh validation session and clear/inventory inherited LLAMA_ARG_* environment
settings before launching. Retain stdout/stderr in that isolated session. Confirm CPU
placement in startup logs. Stop this probe before using the adapter: the provider starts
its own private process and does not connect to an already-running server.

Validate `/health`, `/apply-template`, `/tokenize`, then a tiny schema-constrained
`/completion`. Check actual prompt accounting, non-thinking rendering, legal stop_type,
no context truncation and no extra prose. Use the existing C1.2 Pydantic schema verbatim.
[Pinned server API](https://github.com/ggml-org/llama.cpp/blob/b12244/tools/server/README.md).
After addressing the stop-type/launcher diagnostic prerequisites above and passing probes,
point validation LocalLLMConfig at the verified CPU executable. Run the existing
`scripts/demo_meeting_local.py` with `--config`, `--isolated-store`, `--job`, `--metrics`.
It injects LlamaMeetingProvider through Python and existing atomic report persistence.
Never change HTTP POST readiness, production config or the disabled Studio button in
this acquisition/validation plan. No external inference endpoint is used.

## ASR ownership, offload and measurement procedure

Before every native test: stop accepting ASR input, allow any running job to finish or
cancel through its normal lifecycle, then close the owning Studio instance gracefully.
Verify its process exits and GPU usage returns to the recorded idle baseline. Do not
kill active inference, delete locks or unload a backend from another thread. Use a
separate isolated copied/synthetic completed-job store; never open production storage
under a second owner. The provider also rejects active/loaded registry instances, but
that guard alone cannot detect a separate ASR process. Check both process state and
GPU occupancy; low occupancy alone does not prove exclusive ownership.

CPU first, then separately authorized GPU probe using the CUDA executable and validated
companion DLL layout. Keep same model/context/output/batch and use `--fit off`. Start
with **8 GPU layers**, then 12, 16, 20 in separate clean processes only while the preceding
profile passes. Use the device name actually returned by `--list-devices`; do not guess
its identifier. Initially keep KV on CPU with `--no-kv-offload` to reduce VRAM, recording
that deliberate split. Native startup logs must show the requested layer count and
placement. Unrequested fallback, altered context or offload count is a failed profile.
Do not enable GPU in the provider until explicit placement verification and regression
coverage are implemented. No adapter bypass is authorized by this plan.

Before load, throughout prompt/generation, and until after exit, sample at **200 ms**:

```powershell
# FUTURE measurement commands; run alongside the separately approved test.
nvidia-smi --query-gpu=timestamp,index,name,driver_version,memory.total,memory.used,utilization.gpu `
  --format=csv --loop-ms=200
nvidia-smi --query-compute-apps=pid,process_name,used_gpu_memory --format=csv
```

Write timestamped samples to validation logs with PowerShell redirection. WDDM process
memory may be unavailable: record N/A and use whole-device sampled peak and idle delta,
clearly labeled. Also sample llama-server process working set and private bytes, plus
system available RAM/commit every 200 ms via Get-Process/Windows counters. Record PID,
start/end time, exit code, source/report fingerprint, native timings, prompt/output token
counts, runtime hashes and exact settings. Stop sampling after the child exits. Process
working set, committed/private RAM and memory-mapped model bytes are different measures;
do not add them as independent model allocations.

Measure cold process start-to-health, warm prompt evaluation, decoding tokens/sec and
full request/report-save latency. Repeat three clean process runs and three within-process
requests; record filesystem-cache condition rather than claiming every restart is a
cold disk load. A 200 ms peak is a sampled bound, not an exact allocator peak. Include
laptop power mode/thermal conditions. No latency numbers are forecast as measured results.

Proposed operating gates (acceptance targets, not benchmarks): total GPU used <=3584 MiB
(512 MiB headroom), host available RAM >=2 GiB, no sustained paging or driver reset.
Abort/disqualify a profile crossing these limits. Sampling can miss spikes, so OOM also
fails even if recorded samples are lower. Roll back to the previous measured profile,
then explicit CPU mode; never silently continue with a different device.

## First Persian quality test and acceptance/failure criteria

Before model evaluation, a Persian-speaking human reviews the existing eight synthetic
reference cases in `examples/meeting-evaluation.fa.json`; their current status is pending.
Correct reference topics and ambiguous task policy before freezing the reference hash.
Do not describe these as independently reviewed until the review actually occurs.

First smoke meeting uses the existing short fixture, with null original timestamps:

- r1: «تصمیم گرفتیم نسخهٔ آزمایشی شنبه منتشر شود.»
- r2: «علی گفت من گزارش آزمون را تا جمعه آماده می‌کنم.»

Expected: Persian summary; decision to publish Saturday; task preparing test report;
owner علی, deadline جمعه; exact supporting quotes and IDs. Do not normalize these relative
weekdays to dates. Follow with no-decisions, ambiguous-owner, revised/conflicting
 decisions, ASR-error and untimed cases, then multi-topic and long 242-region stress.
The long fixture exercises batching, not independent acoustic or summary-quality realism.

Structural acceptance: pinned bytes/hashes; runtime reports intended build; native load
succeeds; actual model/template/tokenizer and schema endpoints pass; zero foreign IDs,
quote mismatches, invalid JSON, unsupported extracted claims, silent truncation or
mock fallback; cancellation/deadline releases child resources; original transcript
hashes unchanged; report saved/reloaded after a new store owner with review-needed status.

Semantic acceptance: human sentence/claim-level review against frozen references,
separate structural citation checks from semantic entailment. First smoke must recover
both explicit findings, owner and deadline correctly. Across all eight cases require no
invented participant/deadline/commitment, no suggestion promoted to confirmed decision,
and preserved revised/conflicting outcomes. Record fact correctness, topic coverage,
decision/action precision/recall, owner/deadline and citation support counts, unsupported
claim rate, all denominators and adjudications. Missing valid findings are reported and
must be reviewed; require >=0.90 decision/action precision and >=0.80 recall as provisional
human-approved demo gates, not scientifically validated thresholds. Undefined ratios
remain null. If reviewers disagree, no quality acceptance until adjudicated.

Latency gate proposed for this industrial demo: first two-region report <=600 seconds
CPU technical ceiling, with <=120 seconds as the desired interactive demo target;
label CPU as slow fallback if it misses the target. Long case <=1800 seconds under a
separately recorded timeout profile. Passing structural tests or CPU ceiling alone does
not establish a usable demonstration. All gates need actual observations.

Failure: any hash/build mismatch; missing/incompatible DLL; model load/tokenizer/template
failure; output/context limit; semantic fabrication; unexplained offload; resource/latency
limit; crashed/unreleased child or ASR overlap. Preserve diagnostics and old reports;
do not change quantization, runtime tag, model, driver or context silently.

## Risks, fallback options and stopping point

- New pre-release runtime/API drift: pinned native probes and stop_type check required.
  If it fails, propose a separately pinned older release with new metadata, not latest.
- 4 GB VRAM plus KV/workspaces may not fit desired layers. Use measured partial offload
  or explicit CPU. Shared GPU memory/paging is not equivalent to successful VRAM fit.
- Host RAM snapshot from C1.2 showed only about 4.4 GiB available; remeasure after closing
  ASR. Quantization file size is not the runtime RAM requirement.
- Small token budget can omit context or reject a long region. Preserve the failure;
  evaluate an explicitly larger budget with measurement, never split identity silently.
- Grammar-valid JSON is not a factual guarantee; injection, ASR errors, non-thinking
  rendering and cross-batch supersession require human review.
- CPU latency may be unsuitable. Report the measured limitation. A smaller model/new
  quantization or driver/runtime change needs a new explicit acquisition decision.

Stop here. Acquisition and inference commands above are proposals, not executed work.
Installation approval and inference approval must be explicit before their respective
steps. No real report generation or production configuration is enabled by this plan.
