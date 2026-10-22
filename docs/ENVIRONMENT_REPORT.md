# Environment assessment

Assessed 2026-10-20 (Asia/Tehran). This is an observed development snapshot, not an inference benchmark.

This table preserves the initial M0 environment. For the subsequently installed optional CPU runtime,
see `MILESTONE_2_PROGRESS.md` and `environment-m2.snapshot.json`; no model checkpoint was downloaded.

0.4 recheck: FFmpeg/ffprobe remain absent. Native WAV inspection/preparation uses the previously
installed NumPy/SciPy; compressed-codec integration remains unverified. See `AUDIO_PREPARATION.md`.

| Item | Observed configuration |
| --- | --- |
| OS | Windows 11, kernel 10.0.26200, AMD64 |
| CPU | Intel Core i7-11370H @ 3.30 GHz (registry); 8 logical CPUs |
| Physical cores | Unknown: CIM access denied |
| RAM | 16,952,647,680 bytes, approximately 15.79 GiB (GlobalMemoryStatusEx) |
| Disk | C: approximately 37.1 GiB free after setup; D: approximately 232.3 GiB at initial inspection |
| Default Python | 3.9.12; below the project's declared minimum of 3.10 |
| Selected Python | Bundled CPython 3.12.14, isolated `.venv312`, successfully executed |
| Existing PyTorch | Default Python reports 2.8.0+cpu; CUDA build is None, CUDA availability False |
| Project PyTorch | Deliberately not installed; unnecessary for M1 |
| GPU / VRAM / driver | Unknown; nvidia-smi exists but refuses access under current permissions |
| CUDA toolkit | Unknown; GPU acceleration is not validated |
| FFmpeg / ffprobe | Not found on PATH |
| Git | 2.52.0.windows.1; initialized a new local repository on main |
| Docker | Not found on PATH |
| Existing source files | None; only work/ and outputs/ existed |

## Execution decision

**Mode B: local CPU.** Build/test the foundation without GPU libraries or model downloads.
Do not infer the absence of physical NVIDIA hardware from the permission failure. The default
Python's CPU-only Torch installation cannot establish GPU feasibility.

Core: Pydantic 2.12.3. Development: pytest 8.4.2 and Ruff 0.14.1. Build: setuptools 80.9.0
and wheel 0.45.1. The complete tested environment is recorded in requirements-dev.lock.
Compatibility was executed on Python 3.12.14; other declared versions need CI validation.

Initial Python 3.9 venv creation failed because its launcher could not start the base interpreter.
The bundled Python with `venv --copies` produced a working 3.12 interpreter, but ensurepip failed.
The base interpreter's pip `--python` option installed packaging tools into the isolated environment.
Network permission was granted for small Python packages and public metadata, not model weights.
Windows sandbox temporary directories also denied file operations. Setting TEMP and TMP to a
workspace work/ directory fixed pip and pytest; no administrator elevation was used.

## Strategy and limitations

PCM WAV decoding uses the standard-library wave module. Compressed codecs, float WAV,
WAVE_FORMAT_EXTENSIBLE compatibility, resampling, VAD, and long-audio segmentation are deferred.
The source is bounded to 100 MiB / one hour by default. PCM bytes are retained in memory;
this is a bounded foundation, not a streaming long-recording implementation.

No real ASR was executed. Large-v3 feasibility and latency remain unmeasured. Before M2,
inspect usable GPU memory/driver access or explicitly select a CPU experiment; request approval
for a named checkpoint download. If large-v3 is infeasible, propose a separately named lightweight
integration-test model. Mode C remains an optional future adapter/deployment choice, requiring
explicit permission before private audio transmission or paid compute.

Reproduce current project inspection: `.venv312\Scripts\persianasr.exe doctor`.
`--probe-torch` additionally imports Torch only if present; neither command downloads anything.
