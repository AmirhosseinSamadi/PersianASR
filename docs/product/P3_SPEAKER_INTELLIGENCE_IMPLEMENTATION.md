# P3 · Offline speaker intelligence implementation

## Disposition

The opt-in Windows CPU pipeline passed native runtime preflight and the controlled Canvas workflow using two locally synthesized voices. The browser exercised genuine ASR and diarization, anonymous tracks, an authorized audio seek, human correction, merge and split, history recovery and preservation of a finalized W1.1 report and W3.6 export. Natural Persian meeting qualification remains pending. Use the existing resource ceilings and opt-in launch. [Acceptance](P3_SPEAKER_INTELLIGENCE_ACCEPTANCE.json) · [Browser record](p3-speakers/browser-acceptance.json)

## Acquisition and runtime

Only the four approved binaries were transferred. All **54,674,222 bytes** matched their pinned sizes and SHA-256 values before execution. The initial WeSpeaker transfer failed at the TLS transport layer. Retrying the identical publisher URL succeeded. The two wheels were installed with no index and no dependency resolution into an isolated import directory. The base CPython 3.12 process launches with `-I -S` to avoid loading the existing environment's packages. The worker verifies the selected model graph digests and requests CPU providers explicitly. The resolver uses the unpacked FP32 segmentation graph. The packaged INT8 graph was left inside the verified publisher archive. [Approved manifest](p3-speakers/acquisition-scope.json) · [Verified receipt](p3-speakers/acquisition-receipt.json)

The extracted segmentation LICENSE gives MIT terms and the 2022 CNRS copyright. Keep that copyright and license in any redistribution. WeSpeaker's underlying VoxCeleb weights are CC BY 4.0 as declared by its model card. Attribute the authors and model, link the license, and identify the ONNX conversion. Preserve any supplied notices and confirm redistribution provenance for the precise conversion before packaging it. Sherpa and the Sherpa Core metadata identify Apache 2.0. Preserve Apache licenses, copyright, bundled third-party notices and applicable NOTICE files. Audio, wheel contents and model weights are excluded from the Studio wheel. [Segmentation card](https://huggingface.co/pyannote/segmentation-3.0) · [WeSpeaker card](https://huggingface.co/pyannote/wespeaker-voxceleb-resnet34-LM) · [Sherpa license](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.4/LICENSE)

| Preflight mode | 38.52-second fixture | Native processing | RTF | Peak worker RAM | Minimum system RAM |
|---|---|---:|---:|---:|---:|
| Automatic count | 2 tracks, 12 turns | 4.99 s | 0.129 | 136.4 MiB | 3.15 GiB |
| Fixed count of 2 | 2 tracks, 12 turns | 5.14 s | 0.134 | 136.3 MiB | 3.15 GiB |
| Cancel during native processing callback | Child exited, no complete result published | — | — | 136.8 MiB | 3.17 GiB |

These are samples from the actual native process. The first instrumentation attempt sampled the launcher stub and was rerun against the base Python PID. Peak sampled GPU usage was 0 MiB and the 2 GiB floor held. The isolated preflight used the network-restricted shell and a Python socket audit hook. The hook self-test blocked an attempted Python socket at startup, and inference recorded zero Python socket events. The browser recorded only loopback, browser blobs and local assets. A separate system-level native network trace was not captured. [Native runs, turns and resource samples](p3-speakers/native-preflight.json)

## Implementation and source integrity

- **Input and worker.** The server captures the exact full input WAV SHA-256 during native-file intake. An old job with no intake receipt is ineligible for P3 launch. On analysis, Studio takes the established exclusive inference slot, unloads ASR on its owner thread, checks the current input hash and prepares a verified scratch copy. It uses existing PCM validation and mono conversion, then runs the Sherpa child. Native cancellation and resource checks stop or terminate the child before releasing the slot. The browser's pilot is bounded to 120 seconds, and accepted end-to-end testing covers the 18-second source. [Studio worker and endpoints](../../src/persianasr/studio_speakers.py) · [Child process](../../src/persianasr/speaker_native.py)
- **Independent history.** The additive `studio-speaker-history-1.0` sidecar stores an immutable model run, meeting-local UUIDs, original-frame half-open intervals, artifact and configuration hashes and a digest-linked sequence of human edits. Compare-and-swap checks protect the current revision, audio digest and source fingerprint. Writes reuse Studio's atomic storage. Corrections can rename, merge, split, reassign a whole turn or subrange through the API, or restore unknown. A separate region annotation records human attribution without moving ASR text or timings. Older speaker revisions are selectable and read-only in Canvas. Exact archived native turns remain retrievable. [Typed contract](../../src/persianasr/speaker_attribution.py) · [Regression tests](../../tests/unit/test_speaker_attribution.py)
- **Alignment and playback.** Automatic attribution derives from intersections with existing canonical region times. It keeps insufficient coverage unknown and distinguishes successive competing speakers from simultaneous activity. Speaker-specific playback retrieves WAV bytes verified against the selected speaker revision, then validates media duration and seek range. There is no word timestamp derivation. A changed text draft makes the overlay stale until an explicit rebind, which clears prior text-specific attribution edits in the new revision. Historical revisions retain their data.
- **Canvas.** Speaker labels, accessible colors, participation durations and version history sit in the existing contextual inspector. The expanded reader adds a speaker/state filter and a collapsible speaker timeline with keyboard-operable playback controls. A timed row displays its source interval and independent attribution. The evidence inspector displays attribution only for an exact current report/source match. Speaker time is the union of attributed intervals per track. Shares use the sum of attributed speaker-seconds. Simultaneous time is displayed separately, without treating it as engagement. [Canvas speaker workspace](../../src/persianasr/canvas/speakers.js)
- **Meeting intelligence.** The optional internal `experimental_context` projection requires the exact source identity and returns anonymous IDs, attribution states and provenance. It is not wired to the frozen W3.9 benchmark or the ordinary extractor. Being attributed to an utterance says nothing about whether a speaker is its mentioned person, decision maker or action owner. Unknown names remain unknown. No persistent voice profile or matching across meetings is present. Speaker edits leave existing exports and snapshots unchanged.

## Browser and regression results

The actual Studio imported an 18-second PCM WAV assembled from locally synthesized English utterances. The `small-cpu` Persian ASR profile produced one region with visibly degraded text, which remains visible in the screenshots. The real diarizer produced **2 tracks, 8 turns and 0.6075 seconds of overlapping activity**. The lone ASR region had 70.50% voiced coverage and stayed **unknown** under the 75% threshold. Human attribution was then visibly marked. The test used the native job across successive Studio processes and restarted again after the edits. It recovered the latest speaker digest, verified original revision 1 turns, compared finalized report revision 4 and recovered identical Markdown from reviewed composition revision 2. [Browser evidence](p3-speakers/browser-acceptance.json)

The accelerated Python suite collected the WebSocket modules and recorded **914 passed, 11 deselected**. Three tests cover speaker history digest integrity, time-union statistics including overlap, interval splitting and restoring unknown. All **139** JavaScript tests passed. A separate focused rerun covered the preservation of provenance on untouched portions of a split turn. [Python results](p3-speakers/python-regression.txt) · [JavaScript results](p3-speakers/javascript-regression.txt)

| Canvas state | Actual capture |
|---|---|
| Participant inspector | [1440×900](p3-speakers/participant-inspector-1440x900.png) |
| Expanded reader and timeline | [1440×900](p3-speakers/speaker-reader-1440x900.png) |
| Reader with human correction | [390×844](p3-speakers/speaker-reader-mobile-390x844.png) |
| Historical attribution after restart alongside finalized report | [1440×900](p3-speakers/speaker-history-after-restart-1440x900.png) |

## Qualification still open

- The 38.52-second native fixture has deterministic placement metadata. Clip intervals contain internal silence, so they cannot substitute for held-out, adjudicated speech annotations. DER, speaker confusion, missed speech, false alarm, overlap accuracy, transcript attribution accuracy and seek-error distributions remain unmeasured on a qualifying corpus. Observed track counts and overlaps are native smoke measurements. [Fixture provenance](p3-speakers/synthetic-reference.json) · [Preregistered protocol](P3_SPEAKER_INTELLIGENCE_PLAN.md#qualification-and-proposed-gates)
- The integrated 38.52-second trial reached the existing multi-chunk ASR path and failed before diarization. The saved failure was “Checkpoint actual compute type differs from requested execution” on the first CPU chunk. No ASR configuration or checkpoint policy was changed. A separate test launch also hit the RAM admission check, and one later run hit the RAM floor. The successful browser continuation reopened its earlier genuine 18-second job to avoid simultaneous or repeated native load. Multi-chunk ASR, longer integrated audio, natural Persian speech, sustained memory/commit and a second-machine run remain open.
- The standalone diarizer's cancellation was exercised. The test suite did not force a live Studio diarizer out-of-memory condition, and the browser did not qualify external native network tracing, physical microphones, physical mobile devices or independently annotated multi-speaker recordings.

## Reproduce the controlled pilot

From the repository root on the prepared Windows machine, launch a separate controlled workspace with the verified local bundle. New imports in that workspace receive the speaker source receipt. In the participant inspector choose **«تفکیک گویندگان»** and optionally enter a speaker count. Use locally authorized audio within the tested short duration. Keep the existing ASR/LLM configuration and shut down other native workloads before the pilot.

```powershell
$env:PERSIANASR_SPEAKER_BUNDLE = (Resolve-Path .\outputs\p3-speakers-approved).Path
.\start-studio.cmd --profile small-cpu --output outputs/p3-user-pilot --port 8766
```

For the controlled test only, run `scripts/p3_synthesize_fixture.ps1` with both existing Windows SAPI voices installed, then run `scripts/p3_preflight.py` with the prepared Python environment. The browser runner creates an isolated job store and can resume only a marked P3 synthetic test store.

[Local isolated Canvas](http://127.0.0.1:8766/) · [Fixture generator](../../scripts/p3_synthesize_fixture.ps1) · [Native preflight runner](../../scripts/p3_preflight.py) · [Browser runner](../../scripts/accept_p3_speakers.cjs)
