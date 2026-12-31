# P2 · Saffron & Iris in PersianASR Studio

## Run the integrated application

From the repository root on the prepared Windows machine, run `.\start-studio.cmd --profile small-cpu` and open [Studio](http://127.0.0.1:8765/). Keep the launcher open while processing. Existing records use the launcher's configured store. For an empty personal workspace, pass an explicit new directory with `--output`. The [classic interface](http://127.0.0.1:8765/classic) operates on the same store. The acceptance harness uses a separate temporary directory.

Choose **جلسهٔ جدید**, select a PCM WAV or record with the microphone, then choose **شروع رونویسی**. When the document opens, use **صدا و رونوشت** to check the source. The plus beside decisions, actions or questions opens an evidence-backed finding editor. Select a region and attach the exact supporting passage. Review each pending finding, assess source coverage, then finalize the report. **ترکیب گزارش** creates a composition of the reviewed findings. Review that composition before downloading the Persian Markdown report. **تاریخچه** opens earlier versions.

## Feature-to-backend mapping

The page at `/` is served by [Studio](../../src/persianasr/studio.py). [Canvas](../../src/persianasr/canvas/) contains the packaged interface. All job routes below are under `/api/jobs/{job_id}`.

| Surface | Real operation and boundary |
|---|---|
| First launch, library, search, sort, filter | `GET /api/info` supplies persisted titles, status, timestamps and readiness. Filtering and Persian title ordering operate on returned records. The empty state opens intake. Mock jobs are excluded. |
| Local import and recording | Browser file selection or [StudioRecorder](../../src/persianasr/recorder.js) with its local AudioWorklet. The captured WAV can be previewed before submission. The server advertises capacity and available profiles. |
| Progress, cancellation, retry | `POST /api/jobs?profile=…&mode=auto` or the explicit backend supported by the server. Poll the returned job. Chunk counts, terminal states, cancellation and retry come from Studio. No timer estimates completion. |
| Meeting document and outline | `GET /meeting-intelligence` with the finding-review header. The document groups effective facts and retains review state, conditions, owners and deadlines. The outline navigates within the current document. |
| Audio and transcript | Job detail supplies the validated transcript, `/region-draft` supplies saved region edits, and authenticated `/audio` supplies retained bytes. Expanded reading, search and playback follow available intervals. Whole-text edits without verified alignment have a text-only view. |
| Names and participants | The library title is a revision-checked region-draft write. The report title belongs to a report revision. Speaker identity, speaking intervals, statistics and editing participant aliases are unavailable. |
| Evidence and corrections | The existing [review client](../../src/persianasr/intelligence.js) and [intelligence service](../../src/persianasr/studio_intelligence.py) bind editor writes to the expected revision and source fingerprint. Exact quotes resolve through `/meeting-intelligence-region` against the requested report revision. Playback also checks authorized timing and retained audio. |
| Finding and report review | Add, replace, accept and reject use the existing W1.1 findings endpoint. Provider provenance and human changes remain separately inspectable. Coverage and review are explicit. A further edit to a finalized finding requires consent to create another revision. |
| Composition, review and export | The existing [W3.6 service](../../src/persianasr/studio_reviewed_summary.py) composes from the eligible finalized report. It checks source, report and summary revisions. A draft composition requires its own review. Export retrieves server-rendered Markdown for the chosen reviewed composition. |
| History and recovery | The report history endpoint, stored snapshots and composition versions are shared with classic Studio. Historical views disable writes and can open their own evidence. A changed source or report requires a fresh eligible composition. |
| Personalization | Local appearance preferences use a distinct browser storage key. They never enter a transcript or report write. Five printed canvases, three illustrated covers, uploaded images, light/dark, three accents, cover visibility and size, document measure, title, metadata and type size come from the approved design. Cover suggestions are optional. |
| Recovery paths | The classic interface remains available for legacy draft reconciliation, transcript authoring and specialized tools. The original [Botanical design fallback](../../design/canvas-edition/fallback/botanical/index.html) remains a standalone demonstration. |

## Visual reference

The approved [Saffron & Iris design](../../design/canvas-edition/SAFFRON_IRIS.md) supplies the eight image files, original typography, proportions, toolbar and inspector. The approved token sheet, workspace stylesheet and all eight JPEGs match the integrated copies byte for byte. Canvas-specific styling adapts real review forms, history and status messages. The package excludes the prototype transcript, authored speaker roles, sample recording and simulated timeline. Captures for P2 are from the locally served application.

## Acceptance on 10 December 2026

| Dimension | Verdict in the offline, single-user scope | Observation |
|---|---|---|
| Visual fidelity | Pass · engineering visual review | At 1440 × 900 the paper, cover crop, toolbar height, inspector width and Persian title baseline align with the approved reference. Review controls use more vertical space below the summary. At 390 × 844 the inspector yields to the document. No horizontal overflow was measured in the captured states. Owner approval of the integrated build is pending. |
| Functional | Pass · bounded browser workflow | Chrome captured a WAV through its virtual microphone. A separate 11.03-second synthesized speech file was imported and transcribed by the installed faster-whisper/small CPU backend. Five real ASR regions were returned. The browser played the retained audio, fetched a cited passage, replaced a finding, accepted it, assessed coverage, finalized the report and downloaded the reviewed composition. |
| Integration | Pass · checkout and package contents | All observed HTTP requests were loopback. The run had zero uncaught browser exceptions. The classic interface opened on the same backend. An isolated offline wheel build passed the Studio asset checker, including Canvas and the legacy frontend. The browser run used the checkout. |
| Data integrity | Pass · exercised records and regression scope | After closing the first server, a new Studio process opened the same isolated store. Reviewed report revision 5, reviewed composition revision 2 and a read-only historical report were recovered. The exported text matched the earlier UTF-8 download byte for byte. |

[Browser evidence and resource samples](p2-canvas/browser-run.json) · [Actual exported report](p2-canvas/reviewed-report.fa.md) · [Machine-readable verdict](P2_CANVAS_ACCEPTANCE.json)

**Screenshots.** [Laptop, 1366 × 768](p2-canvas/document-1366x768.png) · [Desktop, 1440 × 900](p2-canvas/document-1440x900.png) · [Wide desktop, 1920 × 1080](p2-canvas/document-1920x1080.png) · [Mobile, 390 × 844](p2-canvas/document-390x844.png) · [Approved and integrated, side by side](p2-canvas/visual-comparison.png) · [Evidence](p2-canvas/evidence-1440x900.png) · [Inline review](p2-canvas/inline-review-1440x900.png) · [Dark appearance](p2-canvas/dark-1440x900.png) · [Historical report](p2-canvas/history-1440x900.png) · [After restart](p2-canvas/recovered-report-1440x900.png).

**Regression.** The default Python selection passed 886 tests with 2 skipped and 11 deselected. The JavaScript suite passed 139 tests. Separate service tests cover conflicting writes, rejected findings, atomic save failure and summary invalidation. The native browser test exercises a single short recording and automated review acknowledgements. [Python results](p2-canvas/python-regression.txt) · [JavaScript results](p2-canvas/js-regression.txt)

**Resources and diagnostics.** The accepted CPU run recorded a minimum of 2.78 GiB available system RAM and a sampled whole-device reading of 0 MiB GPU use. No LLM ran. Earlier attempts timed out, including one that crossed the RAM floor. The revised test runner checks memory during execution and uses a file signal for shutdown. On navigation away from the classic fallback, some outstanding GET responses logged a Windows client disconnect. The download and restart checks had already completed. Both the synthetic transcript and the unusual wording of the sample question are preserved in the exported fixture. No Persian accuracy or independent editorial verdict was assigned.

To reproduce, use the installed CPU profile and local Chrome on this Windows machine and run `node scripts/accept_p2_canvas.cjs`. The harness creates a new temporary store, uses only the authored design WAV, verifies the downloaded file and closes both servers. The checked-in acceptance evidence is under [p2-canvas](p2-canvas/).

## Speaker diarization readiness


[Transcript regions](../../src/persianasr/transcript.py) preserve canonical IDs, raw spans and optional validated times. The current schema fixes speaker identity to unknown. Existing timestamps authorize a source passage, not a speaker. A separate, versioned attribution sidecar would need to bind the audio identity and transcript fingerprint to intervals, represent overlaps and unknown labels, and retain the distinction between an acoustic cluster and a human-confirmed name. Add human correction and stale-attribution behavior before exposing speaker navigation or analytics. Historical reports must continue to resolve their own authorized sources. Qualify natural Persian audio, consent, attribution errors, memory and duration on the intended machines before activation. Any canonical schema extension needs separate approval.

## Remaining capability gaps and release boundaries

| Area | Remaining work |
|---|---|
| Natural Persian meeting quality | W4/W5 recorded zero authorized natural recordings. Obtain consented recordings, independent Persian review and evidence-entailment measurements. An automated browser reviewer exercises controls only. |
| Experimental extraction | Keep Qwen3-4B guarded C1 cycle 2 and the installed Qwen3.5 candidate within their existing qualification boundary. P2 introduces no ordinary extraction action. Candidate detection and semantic qualification remain open. |
| Input and playback | File intake supports the backend's PCM WAV contract. Test physical microphones, capture interruptions and long recordings on representative devices. Verify retained-audio memory use and large-job latency before broader rollout. |
| Portability and distribution | Verify a second Windows machine, licensed dependency inventory and FFmpeg/ffprobe coverage. Select all required runtime and browser suites explicitly for CI. Keep recordings and private working stores out of distribution artifacts. |
| Review and activation | Obtain owner visual sign-off on the integrated screens, then run a consented user pilot. Independent review, real meeting quality and multi-user operation require separate evidence. |
