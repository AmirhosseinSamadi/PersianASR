# PersianASR live protocol 1.0

Discover `streaming.url` through the existing token-protected `GET /api/info`.
The optional service binds an ephemeral 127.0.0.1 port in the same process. Its
path is `/api/v1/transcription/stream`. It accepts only the exact HTTP Studio
Origin (`http://127.0.0.1:<http-port>`) and exact WebSocket Host. Queries are
rejected. Authentication secrets never appear in URLs or operational logs.
This companion port preserves the existing stdlib HTTP framework and routes.

## Start and events

Within five seconds of upgrade, send this text frame:

```json
{"version":"1.0","type":"session.start","token":"<current Studio token>","sample_rate":16000,"format":"pcm_s16le"}
```

Only these five keys are accepted. Duplicate JSON keys, nonfinite numbers, unknown
options, wrong types and unsupported rates are rejected. The model warms once at
service startup; no microphone audio is accepted until `session.ready`.

Every server message includes version, type, session_id, monotonic integer sequence
(starts at 1 for each connection), and ISO UTC event_at. session.ready adds job_id,
sample_rate, frame_samples=1600, queue_capacity, simulated and actual execution
device/precision/warnings. Clients must preserve simulated labeling.

| Message | Additional fields / behavior |
| --- | --- |
| transcript.partial | segment_id=null, text, audio_start/end, capture_end_ms; replace tentative display |
| transcript.final | stable segment_id, raw_text, normalized text, audio_start/end, capture_end_ms, policy |
| session.metrics | processed_audio_seconds, queue_depth, rejected_frames, inference_seconds |
| session.error | code, recoverable=false, rejected_frames; terminal input error, confirmed text stays valid |
| session.completed | job_id or null, cancelled, audio_seconds, processed_audio_seconds, inference_seconds/calls, accepted_frames, rejected_frames, peak_queue_depth, execution, reason |

Final IDs are unique within a session and are merged idempotently. Confirmed
segments are persisted before emission and never rewritten. A partial may be empty
to clear the tentative display. Offsets are seconds on the session audio sample
clock, independent of event_at. capture_end_ms echoes the browser's monotonic
capture clock mapped to the event's audio_end, so the browser can measure rendering
latency without synchronizing clocks with the server. Whole-utterance legacy
adapters retain tentative text until an endpoint rather than inventing word times.

## Binary PCM frames

All multibyte values use little-endian order:

| Offset | Type | Meaning |
| --- | --- | --- |
| 0 | uint32 | Audio frame sequence, starts at zero |
| 4 | uint64 | Offset of first PCM sample, starts at zero |
| 12 | float64 | Capture time of the frame's last sample, browser performance clock, milliseconds |
| 20 | int16[] | Mono signed PCM, 16kHz; 1–1600 samples |

Full transport frames are 100ms. The final frame may be shorter. The next offset
must equal the exact prior offset plus sample count; no duplicate/gapped/out-of-order
frame is accepted. Capture time must be finite, monotonic and consistent with the
sample count within 5ms. Maximum binary payload is 3220 bytes. Text frames are
capped at 4096 bytes. Fragmentation/control framing is handled by the pinned
websockets library. Compression is disabled.

## Control and lifecycle

Once ready, every control frame has exactly these keys:

```json
{"version":"1.0","type":"session.stop","session_id":"<ready session UUID>"}
```

Types: session.stop, session.cancel, session.ping. Pause/resume is intentionally
unsupported; sending it produces unsupported_control. The browser sends ping every
two seconds; it gets session.metrics. Idle input timeout is 15 seconds, authentication
deadline five seconds, session duration defaults to 1800 seconds plus a bounded
transport grace period. The server admits at most two upgraded connections and
one active Studio job. Live sessions and file jobs share the same active slot and
single executor. Quotas include full-session PCM, bounded context, transcript
characters, job history, metadata/export/storage bytes and duration.

Normal sequence: start → ready → audio / partial / final / metrics → stop input →
drain every accepted frame → final hypothesis → persisted exports → completed.
The worklet flushes before the browser sends stop. Cancel explicitly abandons
pending speech; existing confirmed segments remain in live.json. An empty stop
completes with job_id=null; silence with samples can produce a valid empty result.

On audio_backpressure, send a terminal error immediately, stop accepting inference
work, count further binary frames as rejected, service connection traffic while
draining accepted frames, then publish the accepted subset with an early-end warning.
No rejected speech is represented as successfully transcribed. Other protocol errors
also drain accepted frames when possible. Native inference cannot be interrupted;
shutdown/cancellation occurs at safe boundaries. A storage/model failure produces
an explicit failure rather than a partial success result.

On disconnect, accepted frames drain and can finalize to history. Browser text and
the latest local rescue remain available. Failed native/persistence processing
retains prior confirmed segments in live.json. There is **no resume/replay handshake**
and no lossless reconnect guarantee. Start a new session after reconnecting; inspect
the old UUID in history. Never retransmit old frames into a new session as recovery.

Error codes include authentication_failed, invalid_start, invalid_message,
invalid_control, unsupported_control, studio_busy, history_limit, storage_quota,
session_audio_quota, session_duration_exceeded, invalid_audio_frame,
out_of_order_audio, invalid_capture_timestamp, capture_clock_drift,
audio_backpressure, transcript_quota, export_quota, unstable_context_limit,
unstable_committed_prefix, invalid_model_timestamps, slow_client, input_timeout
and local_processing_failed. recoverable=false means recovery requires a new
session or environment repair; it does not revoke previously confirmed segments.

## Optional measurement fields

With `streaming.measure_timings=true`, transcript events can contain a `timing`
object with server receive, worker start, inference start/finish, stabilization,
persistence and send stamps, context/trigger/speech endpoints and commitment
conflict counts. Completed sessions include VAD/context diagnostics. A terminal
error can include accepted/rejected frame counts, processed duration and peak queue.
These are additive diagnostic fields, not a new delivery/resumption guarantee.

Server phase stamps share the server monotonic clock. Capture stamps belong to
the capture client; absolute browser/server stamps must not be subtracted without
clock alignment. The Python replay uses a shared host clock; frontend receipt-to-
animation-frame delay uses only its browser clock. Neither proves physical paint
duration. Failed-recognizer cleanup retains accepted queued PCM where storage
permits, leaves the job failed and does not send a successful completion event.

## Optional hybrid utterance records

With `streaming.policy=hybrid_utterance_finalization`, existing transcript event
types gain `utterance_id`, `revision`, `finalization_state` and `source_inference`.
Finals also carry integer `start_sample`/`end_sample`, sample rate, record schema
version and finalization reason. `segment_id` equals the stable utterance UUID.
Preview revisions can replace only the same unfinalized utterance; finalized IDs
are immutable. A stale preview must not overwrite a newer preview or a final.

Final inference owns the complete disjoint audio core. Source metadata identifies
the exact decode region and PCM digest; it is not a transcript-overlap heuristic.
Identical repeated persistence of a final ID is idempotent; changed content for an
existing ID fails with `immutable_final_revision`. Journal persistence precedes
delivery and the coverage ledger is saved separately as `coverage.json`.

Completed hybrid sessions add `coverage`: received/accounted/unaccounted sample
counts and a disjoint ledger of finalized-utterance and VAD non-speech regions.
These are sample ownership classifications, not a guarantee of perfect VAD or WER.
New terminal errors include `hybrid_boundary_unresolved` (bounded continuous speech
without a safe VAD split), `hybrid_coverage_error` and `immutable_final_revision`.
They do not silently discard accepted PCM or convert a failed session to success.
See [Phase 5 measurements and limitations](V0.9.0_HYBRID_STREAMING_PHASE5.md).


## Phase7: explicit saved-audio recovery

An unresolved hybrid boundary remains a failed/closed live session. Its
`session.error` now carries `recoverable: true`, the `job_id`, and
`recovery: "reprocess_saved_audio"`. This means the accepted input WAV can be
reprocessed as a separate job; it does not mean resume-in-place, automatic CPU
fallback, automatic retry, or a successful completion. Existing committed finals
are retained and immutable. Subsequent rejected traffic is not counted as accepted
speech. The Phase7 continuous-segmentation prototype was rejected and is not part
of the active recognizer; see `V0.9.0_CONTINUOUS_STREAMING_PHASE7.md`.


## A2 optional events and execution truth

The explicit --live launch with a file profile re-resolves the live model on the
shared worker at each session start, so file model switching cannot change its
device policy. session.ready.execution includes canonical model identity and
actual native device/precision. Existing protocol version 1.0 framing/auth remains.

- session.deferred: code=hybrid_boundary_unresolved, start_sample, sample_rate,
  recovery=finalize_after_stop. It is nonterminal; capture continues within quotas.
  Clear provisional text, retain finals, and disclose post-stop finalization.
- session.unaligned: code=deferred_alignment_unavailable, raw_text, start_sample,
  end_sample. Diagnostic text is retained; this is followed by an explicit failure,
  not a timestamped final or successful complete transcript.
- Deferred transcript.final records retain standard IDs, revision, actual segment
  audio_start/end, capture_end_ms and source_inference provenance. The independent
  source_audio_start_sample/end_sample define decoded core ownership, not speech times.
- session.completed additionally reports saved_audio_seconds. For hybrid sessions,
  processed_audio_seconds is finalized/accounted input; cancellation may leave a
  saved but unprocessed suffix. coverage.json reports those ranges explicitly.

There is no lossless reconnect promise. Cancel retains accepted PCM, and its HTTP
job cancellation action remains available while a deferred core is running.
