# Windows distribution and second-host runbook

Status on 14 December 2026 · engineering staging only. No signed installer, offline dependency wheelhouse certification, public distribution or second-PC pass.

## Hardware and staging

Use Windows x64, CPython 3.12 x64 (developer interpreter 3.12.14), current desktop Chrome or Edge, local writable NTFS, audio output and optional microphone. Test the actual CPU instruction set with CTranslate2. Start with small-cpu. CUDA paths need a compatible NVIDIA driver, the pinned CUDA 12 user libraries, cuDNN and the correct llama.cpp b12244 directory. The reference GPU is RTX 3050 4 GiB. Keep GPU consumption at or below 3584 MiB and available system RAM at or above 2 GiB during processing. These are operating guards, not minimum machine specifications. Require headroom for Windows, browser, model allocation and commit. W6 saw a memory stop even after preflight. No supported RAM minimum or sustained long-meeting capacity is certified. Keep one model workload active. Do not silently downgrade strict profiles.

For the engineering build use the prepared environment and run `.venv312\Scripts\python.exe -B scripts\w6_inventory.py` from the root with .test-temp present. It copies only packaging inputs into fresh private folders, fixes the build timestamp, checks two wheels, validates assets and hashes the approved models and runtime. [Inventory](w6/inventory.json) lists paths, sizes, digests and 37 base pins with installed metadata. The 0.9.0 wheel in dist predates this build and is only 131,972 bytes. Never identify a distribution by filename alone. The verified engineering wheel is 4,507,798 bytes. Its SHA-256 is `98cc2946f801775b7ea47c7bfb1092ed3619604b43c673fabd5e6405e6e2b596`. Do not reuse the development version for published packages.

| Required staging group | Measured bytes |
|---|---:|
| Small CT2 with manifest | 486,212,961 |
| Turbo CT2 with manifest | 1,621,666,699 |
| Qwen3-4B Q4_K_M | 2,497,280,256 |
| Two unpacked speaker models | 32,523,502 |
| Four model groups subtotal | 4,637,683,418 |
| External runtime files and installation manifest | 1,316,881,360 |
| Sherpa Python and core wheels | 21,185,189 |
| Listed groups before application wheel | 5,975,749,967 |
| Optional separate reference Whisper large-v3 including manifest | 3,089,040,817 |
| Experimental Qwen3.5 excluded | 2,740,937,888 |

These are uncompressed file totals for the specified allowlist, not installed disk capacity. The optional reference model was checked against independent project hashes in [reference.json](w6/reference.json). Base wheelhouse, interpreter, prerequisites, signed installer, notices, extracted libraries, working space and user data are extra. Their final combined size is unknown. P3 acquisition archives total 54,674,222 bytes including wheels. Do not double count archives and unpacked models.

- **External models preferred.** Deliver an independently versioned application kit. The operator supplies approved assets offline under the exact relative model and external-assets paths. Verify before enabling each profile. Missing prerequisites should leave a clear unavailable state. Never include a developer cache or private meeting store.
- **Inclusive option pending clearance.** Add only inventoried model and native files under the expected paths, preserving license files, model cards, configs and attribution. Exclude experimental Qwen3.5, all generated meeting folders and the optional reference stack unless separately requested. Sign the release manifest independently, cover every staged file and check available space for side-by-side upgrade. Checksums against local manifests establish consistency only.

## Clean installation procedure for another computer

Obtain approved media with a verified signed manifest, app wheel, all base wheels and two Sherpa wheels, audited notices, configuration files, model manifests, runtime and model directories. Place the two approved ONNX files under speakers. Preserve the relative layout in inventory.json for external-assets and models. Copy configs including meeting-demo-profile.json byte-for-byte. The assistant checks its pinned profile digest. Keep the 37-package lock and supplementary wheels together. Check the target has Windows runtime prerequisites and the correct Python and GPU driver. Disconnect network before installation. Use a fresh non-admin directory, and stop on every nonzero exit. These steps are a procedure awaiting execution.

```powershell
$ErrorActionPreference='Stop'
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:PIP_NO_INDEX='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONPATH=''
py -3.12 -m venv .venv
if ($LASTEXITCODE) { throw 'Python setup failed' }
$python=(Resolve-Path .venv\Scripts\python.exe).Path
& $python -m pip install --no-index --only-binary=:all: --find-links wheelhouse -r requirements-demo-windows-py312.lock sherpa-onnx==2.0.4 sherpa-onnx-core==2.0.4
if ($LASTEXITCODE) { throw 'Dependency failure' }
& $python -m pip install --no-index --no-deps app\persianasr-0.9.0-py3-none-any.whl
if ($LASTEXITCODE) { throw 'Application failure' }
& $python -m pip check
if ($LASTEXITCODE) { throw 'Broken environment' }
$env:PERSIANASR_SPEAKER_BUNDLE=(Resolve-Path speakers).Path
$env:PERSIANASR_PYTHON=$python
$data=Join-Path $env:LOCALAPPDATA 'PersianASR\trial-w6'
& $python -I -B -m persianasr.studio_launcher --profile small-cpu --output $data --port 18768
```

Open http://127.0.0.1:18768. Keep the kit root as working directory. Checkout start-studio.cmd normally starts .venv-verify and dispatches an explicit profile to .venv312 unless PERSIANASR_PYTHON overrides it. The standalone kit explicitly selects its own interpreter. configs/qualification-default.json selects strict Turbo by default. Never assume that profile works on a CPU-only host. Launcher preflight checks Python, packages, pip consistency and model directory. Also verify all model hashes, the Sherpa overlay, output permissions, free space and audio permissions. Ordinary generation must remain disabled.

## Acceptance and recovery

Record host ID without personal data, OS build, CPU, RAM and commit, driver, GPU, browser, kit digest and exact failure stage. Test empty first launch, unavailable/mismatched asset handling with a disposable copy, physical microphone, authorized short PCM WAV, native ASR, CPU diarization on a file of at most 120 seconds, playback, speaker correction, finding and composition review, assistant citations and cancellation, local PDF and DOCX and restart. Compare immutable report hash, historical source, audio timestamps and conversation boundaries. Repeat cold and warm runs. Record resource minima/maxima and recovery. No FFmpeg or ffprobe on the pilot PATH. Keep standalone compressed-file workflows unqualified. PyAV does not certify external tool availability.

Stop jobs and close Studio before backup. Make a fresh restricted copy of the entire data directory, including status, audio, transcript revisions, overlays, reviewed summaries, conversation, library metadata and exports. Keep separately downloaded files under equivalent controls. Compare relative filenames, sizes and SHA-256 on both copies. Verify restoration on another copy with the matching software, original models and a distinct port. Browser preferences and custom covers may need separate handling. Never delete an active lock, merge live stores or test rollback in the original. Install upgrades side by side, run the restore and smoke checks, retain old software and a verified pre-upgrade copy. Uninstall only the application binaries, virtual environment and shortcuts after verifying separation. Preserve data, backups, user-supplied models and shared drivers. Reinstall and prove the same reviewed report and audio remain usable. A second operator must sign the host receipt before lifting this gate.

## Third-party notice inventory

[Installed dependency metadata and notice paths](w6/inventory.json) are a working inventory. Ship actual license texts and bundled subcomponent notices with approved media. Missing clearance blocks redistribution.

| Component | Evidence and action |
|---|---|
| Vazirmatn | Ship src/persianasr/assets/Vazirmatn-OFL.txt with both WOFF2 assets. Use system Tahoma only. Do not redistribute Windows fonts or Word. |
| Whisper and CT2 | Turbo MODEL_CARD.md declares MIT. Verify the small conversion, OpenAI reference, tokenizer and dependency notices for the exact revisions. Include CTranslate2 and faster-whisper notices. |
| Qwen and llama.cpp | Qwen3 installation manifest declares Apache-2.0. Retain the license and any notices. Audit llama.cpp MIT, ggml and each bundled DLL. Qwen3.5 is excluded. |
| Speaker analysis | See p3-speakers/acquisition-scope.json. Include segmentation MIT text, WeSpeaker VoxCeleb CC BY 4.0 attribution, source and modification statement, Sherpa Apache 2.0 and all third-party notices. Review underlying voice/model terms before distribution. |
| Runtime | NVIDIA wheel metadata declares proprietary terms. Review actual redistributable DLL lists and driver terms. Audit Python PSF, NumPy/SciPy bundled libraries, ONNX Runtime, PyAV bundled codecs, MPL components, and any future FFmpeg build separately. |
| Product assets | Establish rights for artwork, icons, app code and bundled examples. Exclude recordings and evaluation records. No legal or redistribution sign-off has been issued. |
