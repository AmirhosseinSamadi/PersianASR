# Streaming architecture and extension points

An optional VAD-based hybrid policy now isolates rolling previews from immutable
whole-utterance finals. Its sample ledger, controlled overlap, limitations and
actual ten-clip/five-/thirty-minute CUDA measurements are documented in
[Phase 5](V0.9.0_HYBRID_STREAMING_PHASE5.md). The legacy/default policy below remains.

Phase 3 measured CUDA live replay, exposed prefix-commitment failures and retained
experimental status. See the [actual results](V0.9.0_GPU_STREAMING_PHASE3.md).

The default application remains the existing upload/record → job → immutable result
→ revisioned draft/export workflow. Live capture is optional and uses the same
registry, execution slot, storage owner lock, history and exporters.

```mermaid
flowchart LR
    Mic[Explicit microphone click] --> Worklet[Mono capture and stateful low-pass resampling]
    Worklet --> PCM[100 ms PCM16 frames with sample counters]
    PCM --> WS[Authenticated loopback WebSocket]
    WS --> Queue[Bounded 32-frame queue]
    Queue --> VAD[CPU Silero v6 recurrent VAD]
    VAD --> Context[Bounded evolving audio context]
    Context --> Engine[Shared local ASR model / one inference worker]
    Engine --> Agreement[Word prefix agreement and endpointing]
    Agreement --> Journal[Persist immutable final IDs]
    Journal --> UI[Tentative display and separate editable confirmed text]
    Journal --> Store[Existing Studio results / drafts / exports]
```

## Audio and scheduling

live-worklet.js uses its continuous input/output sample counters and a 65-tap
windowed-sinc FIR bank to downsample without aliasing. It retains filter history
across render blocks, emits exact 16kHz sample counts, and zero-pads only the filter
flush. Original recording/WAV capture is unchanged. No MediaRecorder containers
are interpreted as PCM. The worklet's AudioContext clock is mapped once to the
browser performance clock; subsequent transport and render timings share it.

FrameValidator enforces sequencing, offsets, capture-clock consistency, sizes and
duration. The websocket library's own queue is bounded, application input queue is
bounded, and output events are bounded. Overload produces a terminal input error
immediately; pending accepted speech drains. There is no unbounded executor queue:
one consumer submits and awaits each operation on the existing single-worker pool.
Complete input WAV is written to disk within the pre-reserved session/storage budget;
only short PCM context, VAD state and bounded text metadata remain in memory.

SileroVAD uses the pinned faster-whisper bundled ONNX v6 session on CPU. Hidden and
cell state plus 64-sample context belong to each live session, on 512-sample windows.
Default threshold .5, minimum speech 160ms, minimum silence 600ms, pre-padding 320ms,
post-padding 160ms. The effective pre-buffer is at least minimum speech duration.
These options are validated; context_seconds (6–12, default 10) also bounds the
maximum evolving utterance window. VAD schedules inference rather than stripping
silence after transcription. Probability decisions, not PCM amplitudes, drive it.
Silence/soft speech/noise still need representative acoustic acceptance recordings.

## Incremental text and trimming

Initially, after 800ms of additional speech context, rerun bounded Whisper decoding with
Persian selected, beam 1, temperature zero, no previous-text conditioning. A
two-hypothesis common whole-word prefix can be committed, excluding the newest word.
NFC keys ignore punctuation changes but preserve repeated words and ZWNJ. Raw text
and normalized display text are distinct. Subsequent hypotheses must agree with
the fixed prefix; conflicts remain tentative, or fail explicitly at finalization.
No string-overlap guessing is used to merge unrelated chunk hypotheses.

With adaptive_scheduling enabled (default), the next interval is at least the
configured minimum and grows to 1.5 times the preceding inference call duration,
capped at half the maximum context. This coalesces tentative updates when a CPU
cannot keep up with 800ms repetition. It discards no input samples. Endpoint and
stop inference still finalize all accepted audio. Fixed scheduling can be selected
for controlled comparisons; initial CPU replay overloaded its queue, while the
adaptive replay completed. See the measured benchmark report for latency limits.

At the context limit, word-timestamp engines trim only samples already covered by
confirmed words. Every uncertain suffix sample stays in the next window; offsets
advance by the exact trim count and the local hypothesis state resets. If no safe
trim point exists, unstable_context_limit stops the session explicitly. Endpoint
or stop inference confirms remaining words. Segment-only legacy adapters keep
the whole hypothesis tentative and use bounded disjoint utterance endpoints;
their boundary accuracy/latency is a diagnostic trade-off, not native streaming.

Final segments have monotonically increasing identifiers and audio intervals.
No silent edits to committed phrases are allowed. A final journal write precedes
delivery. Manual changes in the live editor are preserved while new phrases append;
partial events never update that editor. On completion, live edits save through the
existing revision-checked draft API. Older editor/history workflows remain separate.

## Lifecycle and recovery

The optional service warms its single model at startup; ready follows successful
initialization. ModelRegistry resource-group locks serialize accelerated leases,
unloads and switches, even if global concurrency is raised. CPU fallback is explicit
configuration, warned and recorded in actual result metadata. Strict GPU benchmark
configuration forbids it. Windows DLL preflight avoids known fatal shim failures.

Stop waits for the worklet tail, then queue drain, final inference, export persistence
and completion. Cancel is explicitly lossy for pending input. Disconnect can still
drain accepted input and save a result. Errors preserve confirmed journal entries.
If the recognizer fails, its remaining accepted queue is saved as PCM after the
worker stops; the job remains failed and missing speech is not presented as a
successful transcript. Model cleanup is submitted behind queued work on the same
inference worker before shutting down the executor. Reversing that order caused
a reproduced native CUDA process-exit crash on Windows.
Reconnect starts a new session; it never claims lossless resumption. Page teardown
closes tracks, nodes, ports, timers, context and socket. A permission request racing
with cancellation stops tracks immediately if they arrive later.

Extension points: ASRBackend/ModelRegistry for future local engines; SileroVAD's
probability interface for other detectors; Agreement for alternate stability policies;
versioned transport contracts; existing draft/export APIs. Diarization and LLM
summaries are excluded from this milestone.

Optional `streaming.measure_timings` (default false) adds phase timestamps and
session VAD/context diagnostics without changing decoding or commitment defaults.
The paced replay runner records separate partial/final latency, endpoint timing,
queue observations, PCM digest, structural timestamp and persistence checks, plus
sampled combined client/server process RAM. The browser separately measures local
receipt-to-animation-frame callback delay with bounded retention; actual physical
capture/render acceptance must still be performed.

## Research and attribution

The stability policy was independently implemented from the idea described by
[Whisper-Streaming / LocalAgreement](https://github.com/ufal/whisper_streaming)
and its associated work. [SimulStreaming](https://github.com/ufal/SimulStreaming)
uses a more involved simultaneous-decoding approach; this implementation does not
claim to implement its decoder. No source code was copied from either project.
faster-whisper and its bundled Silero model retain their upstream MIT licensing;
websockets uses BSD licensing. The FIR implementation is original project code.
