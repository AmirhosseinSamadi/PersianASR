# W6.1.1 · Speaker alignment and resource reliability

Studio 0.9.0 · Windows single-user offline pilot · 16 December 2026

[Decision record](W6_1_1_ACCEPTANCE.json) · [W6.1 baseline](W6_1_LONG_MEETING_STABILIZATION.md) · [Baseline measurements](W6_1_ACCEPTANCE.json) · [Original hour](w61/cpu-60.json) · [Original source audit](w61/audit.json)

## Why the original hour produced one definite label

scripts/w611_audit.py checks hashes of the retained synthetic transcript, history and WAV, and verifies the sample rate, frame count and contiguous ASR chunks. The [300-row audit](w611/audit-cpu-60.json) reports every original frame interval, speaker intersections, uncovered and simultaneous frame counts, signed first and last boundary distances, raw decision, rejected reason and alternate projection. Rows are indexed in original transcript order. No meeting text was needed.

The same 12 kHz clock covers 43,200,000 frames. Original chunk offset error was zero for this run. 240 regions lasted 10 seconds, 60 lasted 20 seconds. Mean duration was 12 seconds. The 1,080 speaker intervals lasted 1.670–3.493 seconds, averaging 2.410 seconds. The first interval began 1.0266 seconds inside region 0 and the last ended 0.28275 seconds before its end. Union coverage ranged from 70.198% to 75.263%, mean 72.291% across regions. Uncovered time totaled 997.149 seconds. It includes silence, possible missed speech and subsecond timing offsets. No overlapping speaker frames were detected. Overlap recall cannot be inferred. No actual word timestamps existed in the chunk receipts. The accelerated backend supports opt-in word timing in other configurations.

| Old decision | Count | Explanation |
|---|---:|---|
| Definite | 1 | At least 75% covered and one track |
| Unknown with one intersecting track | 239 | Under 75% union coverage |
| Unknown with two intersecting tracks | 60 | Under 75% union coverage, also mixed |
| Other rejections | 0 | All 300 had valid timing |

The old rule tests simultaneous duration against max(100 ms, 10% of width), then requires 75% union, 80% leading share and a 20 percentage point lead. Replaying only the derived computation on the same bytes yields 240 single and 60 ambiguous. That is a coverage comparison, with no word-level truth. Synthetic clips include long exact zero edges. Merging short turns inside coarse ASR regions and treating those edges as missing evidence obscured usable timing. Real pauses, unrecognized speakers and missed interruptions remain possible. Native completion and a specified two-cluster request cannot establish speaker count accuracy.

## Implementation and safety

- In src/persianasr/studio_speakers.py new runs bind pcm-edges-v1 into settings_digest. Existing runs keep legacy interpretation. The read path verifies the bound WAV hash and audio geometry and uses the existing source fingerprint, revision and manual overlay. Historical reports, canonical text, offsets, identifiers, times and edits remain unchanged. No schema fields were added. An old meeting needs an explicit new analysis to obtain the new projection.
- In src/persianasr/speaker_attribution.py use half-open frame intersections. Count simultaneous support once for union. An explicit manual region assignment wins. Preserve overlap. Multiple intersecting IDs use the existing ambiguous state even when one dominates. A cleared turn blocks automatic single attribution. Ignore only contiguous exact PCM silence of at least 100 ms at a region edge, across all channels, using bounded two-second reads and unsigned 8-bit midpoint when applicable. Keep all interior gaps and nonzero noise. Require at least half the original interval covered, at least 300 ms retained when trimmed and at least 75% union recomputed within that span. A sole track then accounts for all detected support. Raw coverage stays in the existing response. No word allocation or timing changes.
- Canvas shows participating tracks alongside the ambiguous state. A track filter indicates presence. The assistant's speaker-specific lookup in meeting_assistant.py admits only single attribution. Neither a voice cluster nor presence establishes an identity, responsibility or decision. The W3.9 rejection, ordinary extraction restriction and reviewed-report protections remain in place.

## Controlled evaluation

[Protocol](w611/protocol.md) and [fixture hashes](w611/freeze.json) precede scoring. scripts/w611_freeze.py writes once. scripts/w611_audit.py verifies the hashes. [Development](w611/audit-development.json) uses 18 hand-authored cases and [evaluation](w611/audit-evaluation.json) uses 24. They share scenario templates and differ in geometry. These are engineering checks with small denominators, not an independent corpus. The offset case near the hour tests absolute indexing. W6.1 repeated slots test distant continuity.

| Frozen metric | Legacy | New |
|---|---:|---:|
| Eligible single precision | 7/7 | 12/12 |
| Eligible recall and coverage | 7/12 | 12/12 |
| Precision over all definite claims | 7/10 | 12/12 |
| Incorrect definite claims | 3 | 0 |

All six mixed, rapid, gapped or conflicting cases are ambiguous, the simultaneous case is overlap and five insufficient cases are unknown. Legacy incorrect claims were evaluation-13, evaluation-15 and evaluation-24, with counterparts development-7, development-9 and development-18. Neither set has new incorrect definite claims. The 95% precision and 90% coverage thresholds pass on eligible controlled singles. Independent interval scoring on explicitly constructed input errors yields 5,877 ms missed, 727 ms extra and 387 ms confused per 100,063 reference speaker-ms (6.99% DER). This measures injected turn errors, not Sherpa. Native DER remains unscored because clip placements include pauses and lack voiced annotations.

## Resource diagnosis

The [first W6.1 denial](w61/fresh.log) and [retry](w61/retry.log) had 3,207,479,296 and 3,202,691,072 available bytes against 3,356,416,336 required. Both occurred before ASR allocation. A new [15-minute attempt](w611/live15a.json) had 3,405,094,912 against 3,413,043,288 required. No chunks ran. The first two integrated five-minute controls succeeded. Available RAM varied between processes. These observations cannot establish a leak.

A sequential no-weight probe observed 37,273,600 bytes Studio working set after imports, 225,280,000 after Small CPU readiness and 409,493,504 after Small CUDA readiness. CUDA checks load runtime DLLs for process lifetime. src/persianasr/profiles.py and profile_probe.py now run both CUDA checks in a short-lived Windows child for CPU-first Studio startup. An unavailable child falls back to original checks. Actual CUDA load still checks device, libraries and compute type. Neither GPU nor model fallback was requested. This trades startup time for lower resident memory.

The existing physical admission reserve stays at 2 GiB plus 1,152 MiB plus twice WAV bytes for PCM buffers. meeting_resources.py additionally checks measured Windows commit capacity for the incremental allocation when available. Canvas gives a Persian shortfall and retry message. The earlier guard estimates are conservative relative to measured incremental parent usage. Native temporary allocations and competing processes can still consume remaining headroom. There is no guarantee against transient peaks between samples. No user applications were terminated or system settings altered.

## Next natural Persian qualification

[Authorization manifest](W4_W5_AUDIO_MANIFEST.json) lists no admitted case. No new authorization accompanied W6.1.1. Leave [review forms](W4_W5_PERSIAN_REVIEW_PACKET.fa.md) blank. Do not select files by name or location.

1. Obtain participant consent covering local ASR, anonymous speaker analysis, report review, retention, access, deletion date and withdrawal. Assign pseudonymous IDs and hash original audio. Keep mappings and private audio outside distribution, screenshots and repository evidence. No cross-meeting profiles.
2. Stage 5–10 minutes with two speakers, 15–30 minutes with three or more and 30–60 minutes with natural interruptions, distance, different accents, terminology, code-switching, numbers, noise and overlap. Respect the byte and duration limits. Freeze inputs, scoring rules and thresholds before runs. Gate advancement on resources and independent review.
3. Two fluent Persian reviewers independently transcribe verbatim with false starts, hesitations, names and uncertainty marked. Annotate voiced onset/end per anonymous speaker, simultaneous speech on separate tracks, silence and unintelligible intervals. Adjudicate disagreements before exposing system output. Retain both references and an audit log. Never infer identity from a voice.
4. Report raw and normalized WER/CER with a published normalization map for Persian letters, digits, spaces and نیم‌فاصله. Report named entity and number errors. Score native DER with one global optimal speaker mapping per recording, no collar, overlap included, plus a separate 250 ms collar analysis. Split missed, false and confused speaker time. Measure count error, switches, overlap recall, single precision, recall, coverage and ambiguous/unknown rates. Compare reference turns with native turns and reference transcript regions with native ASR separately.
5. Blindly review every decision, action, owner, date, qualifier, question, quote and assistant citation against authorized sources. Record unsupported claims, omissions, abstentions, correction time and usefulness. Separate reviewed from unreviewed output. Disabled generation stays unscored. Stop on unauthorized evidence, revision loss, unsafe attribution or resource breach. Require consented independent results and remaining W6 gates before RC consideration.

## Native browser measurements

scripts/w611_live.py and w611_live.cjs opened actual local Canvas in headless Chrome and selected the original hash-bound synthetic WAV via file input. Each used a fresh process, empty isolated store, Small CPU (faster-whisper/small, effective int8_float32, beam 1), then Sherpa ONNX 2.0.4 CPU, two requested clusters. No simultaneous inference. As in W6.1, the accelerated harness disables unused Torch and TF integrations and runs offline. Timing covers startup, web intake, ASR, release, speaker processing, rendered label checks, capture and shutdown. Sampling is approximate. The English DAVID/ZIRA voices repeat, with a Persian ASR profile. The repetitive text visible in screenshots is unreliable and unsuitable for content evaluation. The original hour uses 12 kHz PCM16 to fit the 100 MiB limit, shorter files 16 kHz. No new model or dependency was acquired.

| Receipt | Chunks | Wall s | Single / ambiguous | Studio peak MiB | Sherpa peak MiB | Min free MiB | Min observed commit headroom MiB | Chrome WS sum peak MiB | GPU MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [5 control A](w611/live5a.json) | 15 | 115.14 | 35 / 5 | 1080 | 237 | 3092 | 4036 | 1905 | 0 |
| [5 control B](w611/live5b.json) | 15 | 93.78 | 35 / 5 | 962 | 237 | 2564 | 3383 | 1899 | 0 |
| [15 denied](w611/live15a.json) | 0 | 7.69 | unrun | 450 | — | 3217 | 4273 | 1887 | 0 |
| [5 A](w611/live5c.json) | 15 | 94.77 | 35 / 5 | 785 | 237 | 2989 | 3784 | 1903 | 0 |
| [5 B](w611/live5d.json) | 15 | 93.45 | 35 / 5 | 894 | 237 | 2993 | 3923 | 1971 | 0 |
| [15](w611/live15b.json) | 45 | 236.64 | 105 / 15 | 843 | 389 | 2884 | 3822 | 1965 | 81 |
| [30](w611/live30a.json) | 90 | 455.14 | 210 / 30 | 854 | 615 | 2928 | 3862 | 1967 | 68 |
| [60](w611/live60a.json) | 180 | 992.91 | 240 / 60 | 915 | 1125 | 2850 | 3699 | 1930 | 81 |

The first controls include the alignment change before CUDA isolation. Final scoring rechecked all successful receipts after strengthening silence handling for long silent regions. Totals matched. Before isolation the two five-minute runs measured about 430–431 MiB just before the first load, 692–693 after it and 458–459 after close. After isolation they recorded 252, 516 and 281 MiB. The registry was empty on completion. Parent peak and separate worker peak are not simultaneous. Chrome figures sum all visible chrome.exe working sets at stage transitions, include unrelated windows and may double count shared pages. They are not dedicated browser cost. GPU measures the entire device. Physical RAM and device samples target 200 ms. Commit and Chrome samples are at stage changes, sparse during native work. The probe's own transient child peak is not isolated. Inputs were 9.2, 27.5, 54.9 and 82.4 MiB. Receipts contain source hashes, per-chunk configuration and stage measurements. Strict CUDA profiles reported ready, but CUDA ASR was not benchmarked. One successful hour cannot establish reliability under arbitrary external load. If refused, save work, free at least the displayed deficit, then retry with the same model. Keep the 2 GiB and 3584 MiB gates.

[Fresh hour audit](w611/audit-live60a.json) confirms 180 contiguous chunks, 1,080 turns and the same projection counts as the retained source. All 360 central windows matched after one global label permutation. Only 60 literal midpoint probes hit. No overlap was detected at the artificial mixes. No unsupported word-level subdivision was attempted.

## Canvas, recovery and reproducibility

[Browser receipt](w611/canvas-live60a/browser-run.json) covers a separate verified copy of the fresh hour. 300 rows rendered in 94 ms. Filtering by track returned 180 rows including co-presence, while [ambiguous filtering](w611/canvas-live60a/mixed-1440x900.png) returned 60 rows with both chips. [Timeline](w611/canvas-live60a/timeline-1440x900.png) seek returned 3594.05175 s for that exact target. [Report evidence](w611/canvas-live60a/evidence-1440x900.png) started at 3580 s. A manual correction persisted at speaker revision 2. [Speaker retrieval](w611/canvas-live60a/speaker-query-1440x900.png) returned two single-speaker citations for the requested ordinal. The operator tested a synthetic question, historical read-only access and [reopening after restart](w611/canvas-live60a/recovered-report-1440x900.png). Report revision 5, summary revision 2 and identical Markdown bytes survived. No independent human review or automatic semantic extraction is claimed.

[Cancellation](w611/recovery.json) used scripts/w61_recovery.run in a new two-minute store with output redirected to w611. One ASR checkpoint survived and was reused once. Six contiguous chunks completed. Cancelling native speaker work published no partial history. Restarting global analysis and reopening the committed history passed. Late-hour interruption remains untested.

Reproduce with .venv312 from the project root and existing W6.1 approved synthetic stores. Use a unique tag per process, for example scripts/w611_live.py live5e. Repeat five minutes, then use live15c, live30b and live60b only after each preceding pass. Use W611_CASE with a successful fresh tag for node scripts/accept_p2_canvas.cjs. Run scripts/w611_audit.py on an isolated copy with the original freeze files. Keep prior receipts read-only. The first 15-minute refusal was retained. No finalized source history was modified.

## Reproducing the earlier Chrome case and failures

A separate [fresh garden run](w611/garden/browser-run.json) with W611_GARDEN=1 exercised the original 11.032 s WAV in Chrome. Small CPU loaded with int8_float32, ASR completed, and review, export and restart passed. The first server reached 727,519,232 bytes peak working set with 3,231,449,088 bytes minimum free. The two earlier W6.1 refusals remain valid. No attempt was made to hold the machine at the same low free memory during inference.

- The first extra suite inherited USE_TORCH=0 from the accelerated harness and failed its random-weight runtime test. The [standard environment rerun](w611/extra-standard.txt) passed. The accelerated environment flags apply only to the synthetic runner.
- In two default runs the client observed WinError 10053 while reading the expected 409 on a second upload. The handler could close with unread PCM after rejecting a busy request. Studio now sends the conflict, closes the write side and discards only an already validated upload body in at most 64 KiB blocks with a 250 ms total deadline. No worker or queued job is created. [Both loopback tests](w611/loopback.txt) passed, including a multi-block request. The native timings above precede this change to the rejected-request path.
- In a later [run](w611/python-final.txt), two mocked compute-type tests hit the real preflight with 3,186,618,368 and 3,174,985,728 bytes available against 3,355,571,288 needed. These were genuine denials before a simulated load. The hardware-free test now supplies deterministic RAM and commit readings and in-process fake runtime readiness. It checks both admission and refusal for short and long paths, including zero calls to the fake model on denial. [Four cases](w611/cpu-guards.txt) passed. No native run uses these mocks. Available RAM at a later time can still prevent admission.

## Updated release gates

| Area | W6.1.1 verdict | Remaining evidence |
|---|---|---|
| Alignment | Pass on controlled cases | Independently annotated Persian timing, interruptions and nonzero room noise |
| Attribution safety | Pass in tested scope | Missed turns, native overlap and count estimation remain open |
| Resource reliability | Pass under measured CPU conditions | Repeat across workloads, machines, commit pressure and CUDA execution. No guaranteed start under memory pressure |
| Long integration | Pass for a fresh synthetic hour | Varied authorized sessions, larger stores and late interruption |
| Historical integrity | Pass in tested scope | Retain migration, crash and archive testing |
| RC1 | HOLD | Independent Persian review, W3.9 semantic restrictions, package and dependency provenance, second Windows machine, physical audio devices and real codecs remain open |

No release tag, public distribution, new models, cloud dependencies, automatic extraction activation or product redesign.

## Final regression inventory

The standard .venv312 environment with websockets 15.0.1 and offline flags ran [975 default Python passes](w611/python-verified.txt), [7 additional passes and 4 skips](w611/extra-verified.txt) and [139 JS passes](w611/js.txt). Run python -B -m pytest -q, then python -B -m pytest -q -rs -m "real_model or runtime or media_tools or gpu", and node --test tests/*.test.cjs. The 11 deselected by default are exactly the complementary selection. Two audio-dependent tests lacked authorized Persian input and two codec tests lacked FFmpeg/ffprobe. There were 1,121 successes against the 1,102 W6.1 reference. The 19 additions cover 16 alignment and resource cases, one busy-upload case and two explicit memory refusals. Focused or repeated runs are counted only once. All 51 W6.1 evidence hashes were rechecked.
