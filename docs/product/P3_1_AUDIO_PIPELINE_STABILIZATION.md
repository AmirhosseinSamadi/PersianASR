# P3.1 · Integrated audio pipeline stabilization

## Disposition

The previously failing 38.52-second WAV completed the controlled Windows Studio path from upload through two durable ASR chunks, CPU diarization, Canvas review, evidence playback, speaker correction and restart. Strict CUDA recognition also completed using both installed Whisper Small and Large-v3-Turbo. Natural Persian meeting quality and sustained long-meeting capacity remain unqualified. [Acceptance](P3_1_ACCEPTANCE.json) · [Browser execution evidence](p3-1-audio/browser-acceptance.json)

## Root cause and minimal fix

The original P3 job `0566e91d-078b-4e8f-8afb-4f35768cdcc9` recorded the requested device as CPU, requested compute type as `int8`, and the initialized native model as CPU `int8_float32`, with fallback false. On the exact same WAV, a fresh pre-change Studio job `7beeba42-d6ae-4b6c-b0b7-742d0a20be03` reproduced the error **“Checkpoint actual compute type differs from requested execution”**. It occurred in inference-stage checkpoint validation for chunk 1, with **0/2** durable checkpoints and no result. Load had succeeded. Single-chunk Studio publishes the runtime's effective type without passing through this checkpoint validator. [Original P3 report](P3_SPEAKER_INTELLIGENCE_IMPLEMENTATION.md) · [Pre-change runtime receipt](p3-1-audio/cpu-before.json)

On the installed CTranslate2 **4.6.2** runtime, the CPU reported support for `float32`, `int16`, `int8` and `int8_float32`. The latter describes effective CPU INT8 execution with floating-point layers in float32. The mismatch came from comparing the requested spelling directly to the effective name. It did not involve device fallback, an unavailable compute kernel, failed initialization or incorrect Studio routing. [CTranslate2 compute type documentation](https://opennmt.net/CTranslate2/quantization.html#quantize-on-model-loading)

- The backend and checkpoint validator share one narrow compatibility rule. Exact compute types still match, and only the CTranslate2 CPU request `int8` also accepts effective `int8_float32`. An effective `float32` or `int8_float16` cannot satisfy the CPU request, and the alias does not apply on CUDA or to non-CTranslate2 checkpoints. A different device still fails validation independently.
- CPU selection checks the installed runtime's supported compute types before construction, including during an explicitly allowed recovery from CUDA. Both initial and recovery models validate their actual device and compute type before use. A failed recovery unloads any created model and propagates the error. Both shipped strict CUDA profiles keep fallback disabled and require `int8_float16`.
- `execution.json` retains `requested.compute_type`, `actual_compute_type`, the device and per-chunk evidence separately. The checkpoint's requested type and schema stay stable. Checkpoint algorithm fingerprints already bind the implementing source, so a pre-change checkpoint cannot be reused under the new implementation without passing the existing identity gate. The original failed job stays preserved. P3.1 uses a fresh import of the exact source. No report, transcript or speaker-sidecar schema changed.

[Accelerated backend](../../src/persianasr/backends/accelerated.py) · [Checkpoint validation](../../src/persianasr/checkpoints.py) · [Execution profiles](../../src/persianasr/profiles.py)

## Native and browser qualification

The replay uses the P3 authorized, locally synthesized **English** SAPI two-voice fixture, duration 38.52 seconds, 616,320 frames at 16 kHz, SHA-256 `5d897c5975852b63d3b3d2f685a5140e69bd3a158eef358b327117fb32b7d57c`. Both CPU and CUDA trials used the installed model bundles with no external model or LLM loads. The configuration used the existing segment-timestamp and 20-second chunk settings. The browser contacted loopback only. These are engineering measurements on short synthetic clips. [P3 fixture provenance](p3-speakers/synthetic-reference.json)

| Arm and scope | Chunks | Wall time and RTF | Peak process working set | Minimum available RAM | Sampled peak GPU |
|---|---:|---|---:|---:|---:|
| Before fix · CPU standalone Studio | 0/2, failed | 11.54 s to failure | 980 MiB | 3.88 GiB | 0 MiB |
| After fix · CPU Canvas upload to document | 2/2 | 14.01 s, 0.364 | 987 MiB for Studio | 3.48 GiB | 0 MiB |
| After fix · CPU diarization in Canvas | 12 turns, 2 tracks | 8.87 s including UI polling, 0.230 | 137 MiB for diarization child | 3.62 GiB | 0 MiB |
| After fix · strict CUDA Whisper Small | 2/2 | 7.06 s, 0.183 | 1,097 MiB | 3.96 GiB | 469 MiB |
| After fix · strict CUDA Whisper Large-v3-Turbo | 2/2 | 17.89 s, 0.464 | 2,360 MiB | 2.90 GiB | 1,109 MiB |

RTF is the observed wall duration divided by source duration. The ASR-only summed inference times are 8.05 seconds for the Canvas CPU run, 2.73 seconds for CUDA Small and 3.07 seconds for CUDA Turbo. The standalone post-change CPU trial finished in 10.65 seconds (RTF 0.276). The first backend load took 2.20 seconds, two cached accesses took under 0.01 ms each, and explicit unload took 0.096 seconds. Sampled resource peaks have a 200 ms target interval and capture each scoped process's working set. These are separate measures from per-model allocator or whole-system RAM usage. Every completed run stayed above 2 GiB available RAM and below 3,584 MiB sampled GPU. CUDA registry unload removed the active model. The probe still observed 85 MiB whole-device use immediately after unload, with 0 MiB observed after the Turbo process exited. [CPU after and model lifecycle](p3-1-audio/cpu-after.json) · [CUDA Small](p3-1-audio/cuda-small.json) · [CUDA Turbo](p3-1-audio/cuda-turbo.json)

### Timestamp, playback and report integrity

The actual Canvas run stored native frame ranges `[0,320000)` and `[320000,616320)`. All five canonical regions had aligned times, including the region starting at 20 seconds from chunk 2. Comparing exported chunk-local timestamps translated to the source clock with all merged segment starts and ends gave a maximum difference of approximately **7.1×10⁻¹⁵ seconds**, consistent with floating-point representation. This measures preservation of the recognizer's times, not its accuracy against human annotations.

The unchanged diarizer emitted 2 anonymous tracks, 12 turns and 0.050625 seconds of simultaneous activity. Automatic projection marked one timed region single-speaker, one ambiguous and three unknown. The ASR registry was empty after the speaker pass. Canvas opened and played exact report-bound evidence and the revision-bound speaker WAV. The measured browser `seeked` media clock for the speaker turn was within **0.001 ms** of the requested start. This is a media clock measurement. It does not measure output device latency.

The browser renamed a speaker, filtered rows, corrected an attribution, merged and split tracks, and relaunched the local Studio server. It recovered speaker revision 5 and confirmed that immutable revision 1 retained the original native turns. Reviewed report revision 4 and its W3.6 composition revision 2 survived with identical Markdown export bytes. The browser report includes local model loading state, the actual native turns, requested and effective execution types, and resource samples. [Full browser evidence](p3-1-audio/browser-acceptance.json)

### Cancellation, failure and retry

A second native CPU test used three repetitions of the existing synthetic garden sample. The 33.10-second test file uses 22,050 Hz PCM and splits at frame 441,000. The test requested cancellation after the first real chunk was persisted. The job stopped with **1/2** durable chunks, published no completed result or exports, and released the ASR model. Retry created a new job, reused exactly one committed checkpoint and completed the remaining chunk. The cancelled parent was preserved. Fault-injection regression also verifies corruption rejection, enforced strict-device selection and failure propagation without partial success. Explicit fallback was tested through injected CUDA discovery, initialization and inference failures, including CPU INT8 rejection and native handle cleanup. The successful native runs used strict profiles, with fallback false. [Native cancellation and retry](p3-1-audio/cpu-cancel-retry.json) · [Checkpoint tests](../../tests/unit/test_checkpoints.py) · [Fallback tests](../../tests/unit/test_accelerated.py)

## Regression and visual evidence

The full Python default selection passed **930 tests** in `.venv312` with `websockets==15.0.1`. The two streaming benchmark and socket modules also passed all **25 tests** on a separate rerun. The 11 opt-in tests marked `real_model`, `runtime`, `media_tools` or `gpu` were deselected under the existing configuration. Separate native CPU and CUDA probes exercised the locally installed ASR models. The updated tests cover allowed and forbidden CPU/CUDA pairs, request versus effective precision in single- and multi-chunk Studio jobs, unavailable fallback, and strict mismatch teardown. Existing P3 and W1.1/P1/W3.6 suites ran in the same default selection. All **139 JavaScript tests** passed. [Python run](p3-1-audio/python-regression.txt) · [Streaming modules rerun](p3-1-audio/websockets-regression.txt) · [JavaScript run](p3-1-audio/javascript-regression.txt)

The first post-fix browser run reached native diarization and stopped on a seek assertion because the acceptance harness had assigned a Boolean to the seek promise. The final result comes from a fresh upload and isolated Studio store after correcting the harness. [Initial browser attempt](p3-1-audio/browser-attempt.json) · [Final browser run](p3-1-audio/browser-acceptance.json)

[Evidence navigation, 1440×900](p3-1-audio/exact-evidence-1440x900.png) · [Participant inspector, 1440×900](p3-1-audio/participant-inspector-1440x900.png) · [Expanded reader, 1440×900](p3-1-audio/speaker-reader-1440x900.png) · [Reader, 390×844](p3-1-audio/speaker-reader-mobile-390x844.png) · [History after restart, 1440×900](p3-1-audio/speaker-history-after-restart-1440x900.png)

The local repro harness accepts `small-cpu`, `small-gpu-strict` or `turbo-gpu-strict` and a new receipt path. The browser harness uses the original 38.52-second fixture and a new isolated Studio store when `P3_1_CANVAS=1`. Its ordinary P3 run retains the existing shorter fixture and evidence directory. Run native qualification arms sequentially. [Native probe](../../scripts/p3_1_native_file_probe.py) · [Canvas probe](../../scripts/accept_p3_speakers.cjs)

## Remaining qualification

Authorize and independently annotate natural multi-speaker Persian recordings before measuring DER or ASR-to-speaker accuracy. The 38.52-second and 33.10-second runs exercise two-chunk integration and do not establish 30–60-minute memory, playback or reliability. Qualification of overlapping natural speech, difficult microphones, sustained memory and commit pressure, and second-machine operation remains open. Canvas identity, model selections, the frozen W3.9 verdict and the ordinary automatic extraction setting retain their approved state.
