# A2 — experimental live transcription recovery

## Supported startup

```bat
start-studio.cmd --profile turbo-gpu-strict --live --port 8766 --output outputs/studio-live-a2
```

`--live` requires an explicit accelerated profile. It uses the selected A1 runtime
and profile; the default command and A1 file-only profiles remain unchanged.
Small GPU and explicit Small CPU profiles also support this experimental path.
Strict GPU profiles never silently fall back. No installation or download occurs.
Preflight validates pinned WebSockets/ONNX, exercises bundled Silero on silence,
checks CUDA/compute/DLL readiness and verifies the selected local model bundle.

File-profile resolution uses a separate immutable view with streaming disabled;
it never mutates the live configuration. File and live sessions share one active
slot, worker and registry. Every live start re-resolves the configured fingerprint
on that worker, including after a file job switches models. Only one accelerated
model is resident. Actual session.ready model/device/native precision are displayed.
Availability reflects missing/quarantined models; cached execution is not shown
when a different model instance has replaced the live instance.

## Incremental flow and controls

Explicit Start -> backend ready -> microphone permission -> AudioWorklet mono PCM16
16kHz -> sequenced WebSocket frames -> persisted input WAV -> Silero VAD -> rolling
provisional hypotheses -> immutable committed finals persisted before delivery.
Provisional text is separate from committed user-editable text. Revisions and final
IDs prevent repeated delivery from appending duplicate text.

Stop flushes the worklet, drains accepted frames and finishes inference/persistence.
Cancel releases capture, uses the existing cancellation API (also during post-stop
processing), and preserves accepted audio and existing final records. A native call
cannot be interrupted; cancellation is checked between deferred cores. Accepted
queued audio is retained even when it is no longer scheduled for recognition.
Cancelled sessions never claim a complete transcript. Disconnect drains accepted
audio where possible; there is no seamless reconnect/replay handshake.

## Bounded boundary recovery

The default hybrid policy needs a >=128ms VAD-negative gap before its 24-second
window ends. Existing profiles retain their original failure behavior unless
`streaming.defer_on_boundary` is explicitly enabled. The A2 --live path enables it.

When no safe gap exists, `session.deferred` retains prior finals, clears tentative
text, and discloses that finalization is deferred. Capture continues within existing
duration, byte, storage, queue and transcript budgets. Inference RAM is cleared;
unresolved PCM remains in the session WAV, not an ever-growing inference buffer.

After Stop seals the WAV, only the unowned suffix is read in <=20-second cores.
It is decoded by the same worker/backend. Final timestamps come from valid backend
segments, never from the arbitrary core boundaries. Core coverage is tracked
separately from subtitle intervals. Repeated phrases are not string-deduplicated.
This preserves ownership, not perfect ASR recognition at boundaries.

Missing/invalid segment alignment retains raw text in `unaligned.json`, emits an
explicit error and keeps the job incomplete/failed. It does not fabricate timing or
publish a misleading partial-success transcript. Accepted audio, prior finals and
coverage remain available for explicit recovery as a separate file job. Deferred
results warn that post-stop fixed-core processing can affect boundary words.

Persisted files keep existing schemas: status.json, input.wav, live.json and
coverage.json, with bounded deferred.json / unaligned.json diagnostic sidecars.
No Transcript V2, historical migration, long-file algorithm or B-phase work is included.

## Acceptance — 2026-11-06

Physical browser microphone, actual AudioWorklet/WebSocket/Silero/Turbo CUDA path:

- 62.5413125 seconds; 1,000,661 saved/received/accounted samples.
- First provisional rendered at 6659.67ms from capture start; first final at 8384.47ms.
- Pre-Stop metrics: 49 text-event latency observations, zero rejected frames and
  zero duplicate segment events. These are one session's scoped measurements.
- 15 committed timestamped segments persisted. Browser reload reopened them,
  original audio playback controls and subtitle exports.
- Device cuda; native compute int8_float16; canonical faster-whisper/large-v3-turbo.
- Coverage complete, zero unaccounted samples, no processing warning for this session.
- The user spoke naturally with VAD-detected pauses. It did not trigger deferral.
- Recognition errors were visible; no scored accuracy or production quality is claimed.

Existing 30s continuous-voiced fixture with real Silero: completed, 19 provisional
events and two finals, exact retained PCM and full coverage; VAD found endpoints.

Forced branch: existing 30s continuous-forced fixture, actual Turbo CUDA, injected
always-positive VAD. 22 partials, one deferred event, three final segments, complete
480,000-sample coverage, no duplicate finals, ordered timestamps and verified
persistence. Post-stop finalization measured 1781ms in this one replay. This is a
fault-isolation test, not independent natural gapless microphone acceptance.
An initial harness postprocessing failure exposed a missing capture_end_ms field;
the event contract was corrected and the native replay rerun successfully. Both
isolated runs were preserved; no earlier benchmark artifacts were overwritten.

Small CPU file transcription succeeded while live was enabled, with segments and
TXT/JSON/SRT. A subsequent live start restored Turbo CUDA correctly. Real socket
cancellation retained all ten accepted PCM frames and produced cancelled status.

Browser Cancel recheck was blocked by an in-app browser automation stall at a
new-session confirmation. Its button/API behavior is covered by JS tests and
native socket cancellation, but that additional physical-browser case is unverified.
Physical permission denial and browser resource exhaustion were not forced;
simulated permission/lifecycle and socket backpressure regressions cover those paths.

## Remaining limits and rollback

Continuous low-latency finalization is not solved. Deferred cores can split words;
model accuracy must be assessed independently. Large deferred suffixes can exceed
the client's finalization wait; inspect saved history instead of assuming completion.
VAD-labelled non-speech is still retained in WAV; accounting is not proof that VAD
or recognition is correct. No forced alignment is invented for uncertain text.

Rollback is normal shutdown and the same A1 command without --live, or the ordinary
CPU launcher without profile overrides. Historical jobs/drafts remain unchanged.
Use a separate output directory for experiments and preserve failed-session audio.


## Final regression and changed files

459 Python tests passed, 11 optional/native cases deselected; 107 JavaScript tests
passed. Ruff lint, formatting and Git whitespace checks passed. The CPU reference
environment passed 33 focused compatibility tests. Normal CPU startup reopened the
four isolated A2 jobs with live disabled and unchanged status records. No dependencies,
models, historical transcripts or historical benchmark results were modified.

Files changed in A2:

- README.md; docs/LIVE_A2.md; docs/WEBSOCKET_PROTOCOL.md
- src/persianasr/config.py; profiles.py; cli.py; studio_launcher.py
- src/persianasr/studio.py; studio_stream.py; hybrid_streaming.py
- src/persianasr/live.js; live-ui.js; studio.html
- tests/unit/test_hybrid_streaming.py; tests/unit/test_file_profiles.py
- tests/integration/test_stream_socket.py
- tests/studio_live.test.cjs; tests/studio_live_recovery.test.cjs

Next recommendations: reference-scored comparison of provisional and committed
speech, endpoint/context tuning on held-out microphone recordings, physical
permission-denial/cancel/failure QA, and longer deferred-duration experiments.
No subsequent phase was implemented.

