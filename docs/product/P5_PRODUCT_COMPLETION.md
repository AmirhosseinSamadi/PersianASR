# P5 · Professional product completion

14 December 2026 · Studio 0.9.0 · Windows single-user offline pilot

**Keep the pilot. Hold 1.0.** The daily path works with a human preparing and approving findings. Ordinary extraction stays disabled. The physical microphone, natural Persian speech, independent assessment, long sessions and a clean second computer remain outside this acceptance.

## Journey and audit

| Record in docs/product | Inspected capability and P5 disposition |
|---|---|
| P2_CANVAS_ACCEPTANCE.json | Canvas opens the library, records WAV in the browser or imports WAV, polls job progress, and opens retained audio. Kept the document, cover, theme, editor, mobile reader and classic fallback. Added library organization and a publication menu. |
| P3_SPEAKER_INTELLIGENCE_ACCEPTANCE.json | Native CPU analysis requires the approved bundle. The overlay supports corrections. Speaker labels represent local tracks and manual names. They establish no identity. |
| P3_1_ACCEPTANCE.json | Preserve runtime device resolution, sequential model release and compute checks. The new browser evidence covers small CPU. Earlier Turbo and fallback evidence remains separate. |
| W1_1_ACCEPTANCE.json and P1_ACCEPTANCE.json | Human entry, replacement, rejection, coverage review and finalization depend on exact regions and the review ledger. Library naming now changes only a display alias. Canvas can separately save a new aligned text revision from the reader. |
| W3_6_ACCEPTANCE.json | Retained reviewed Markdown and digest-checked composition. New report formats consume the same authorized projection after separate composition review. |
| P4_ACCEPTANCE.json | Retained meeting-local citations, historical conversation labeling, cancellation and controlled contextual selection. Addressed lexical and temporal failures below. |
| W3_9_ACCEPTANCE.json | Neither candidate qualified for ordinary automatic extraction. Qwen3-4B remains the guarded baseline. No model selection, configuration or generation policy change. |

### Operator path

1. Open Canvas locally. In جلسه‌های من choose جلسه جدید. Record with browser permission or choose a supported WAV, preview and start transcription. Job progress and stopped/error states allow return to the library. A new attempt requires selecting the source again. Wait for processing to finish before starting speaker analysis.
2. In صدا و رونوشت check speaker tracks against playback. Correct attribution manually. Edit an aligned region only when the text itself needs correction. A new text revision can make old speaker and report views historical. Keep the prior version for evidence. Missing bundles, unaligned text and historical views limit operations.
3. Add a finding with exact evidence or review an available draft. Correct, reject or explicitly retain uncertainty, check coverage and finalize. Compose the report and separately acknowledge the rendered composition. The assistant cites this meeting. An uncertain answer requires checking its sources. Cancelling a native answer leaves earlier turns available.
4. Choose خروجی. Pick the selected revision, document type, format and optional times. For PDF choose the local Save as PDF destination, A4, standard scaling and disable extra browser headers. Review the saved file. Plain text and subtitles are transcript exports. A transcript can contain rejected proposals as speech. It carries no report approval.
5. The ellipsis beside a library row edits its name, tags, favorite and archive flag. Use بایگانی to restore. The alias never rewrites a signed-off title. History reopens former reports. Return to the current source for editing.

Canvas entry points are in src/persianasr/canvas/{app,controls,documents,speakers,assistant}.js. The existing progress, empty, retry, cancellation, busy and historical states are reused. The new forms retain invalid input with inline feedback, disable submission during writes and ignore stale navigation responses. Recovery from interrupted network delivery still requires checking the saved revision before retrying.

## Publication and storage

src/persianasr/studio.py serves authenticated local routes. src/persianasr/studio_documents.py validates inputs under the Studio lock. The new library-entry.v1.json sidecar uses optimistic revision checking and the existing atomic store. No W1.1 migration. GET /api/library?q= performs normalized AND substring matching across display title, tags and current authorized transcript, with no vectors or model. Empty query lists records. Results include date, duration where known, review freshness and status. Canvas debounces and discards late answers, filters and sorts by recency or title. Search scans records synchronously and may slow down large archives. Search terms are local URL parameters. Restrict HTTP logging and never share raw logs.

PUT /api/jobs/{job}/publication requires template, format, timestamp option, report, composition, draft and source fingerprint. Report exports re-read the reviewed composition, check its binding and digest and use the exact report snapshot. No inference runs. A stale selection never substitutes the latest content. Transcript-only current exports use report zero. Historical transcript text uses the report snapshot. Subtitles require the current fingerprint and existing verified alignment. Existing file limits apply. Export names encode job and revision numbers. These files are local copies containing sensitive data.

| Template | Projection |
|---|---|
| Formal minutes | Decisions, actions and open questions |
| Executive | Reviewed executive selection |
| Detailed | Reviewed topics, authorized contextual excerpts and details |
| Actions | Reviewed action wording with condition, owner, deadline and provenance. RTL table in Word and print |
| Complete transcript | Ordered regions, optional times, separate unreviewed label |
| Evidence | Detail and topic views, numbered quotes, exact region IDs and optional times |

DOCX uses standard-library OOXML, Windows Tahoma and a PAGE footer. No font files are copied from Windows. Browser printing uses bundled Vazirmatn with Tahoma fallback. Inspect the PDF in the target reader. Markdown, UTF-8 TXT, SRT and WebVTT remain editable text. Quote markers and timestamps supplement reviewed content. Topic and detail projections may repeat a finding. Evidence IDs can render with locale-specific digits in Word. Use the serialized source for exact machine comparison.

## Assistant reliability

P4 scored 44/48 on its own hybrid run. Case 15 missed inflected open questions. Case 31 accepted weak shared vocabulary for an unsupported banking question. Cases 33 and 34 treated request wording surrounding a time or range as required topical terms. meeting_assistant.py handles plural forms, filters request words and requires more lexical support for longer queries. It preserves reversed-range clarification and missing information abstention.

scripts/p5_questions.py verifies a pinned SHA-256 for p5-product/fresh.json. Eight new questions on the existing 985-region corpus were frozen before execution. Exact kind, reference set, fact set, literal citation containment and critical errors were checked. Four development regressions and eight fresh questions passed in questions.json. This is a small deterministic test, with no independent graders. The broader deterministic development replay first exposed a quote-wrapper regression on 44 (p4-replay.json). Removing non-topical quotation commands corrected it. The final replay (p4-final.json) has 48/48 basic matches, 45 complete, 46/49 references retrieved, 11/11 abstentions, zero invalid quote cases and zero scored critical errors. Cases 17, 19 and 47 remain incomplete. This exercise cannot replace the original native P4 verdict. No prompt tuning.

## Activation boundary

If separately approved, offer a single explicit draft request for the open authorized revision. Show local processing, uncertainty and resource requirements before consent. Reuse ControlledAnalysisWorker and the sequential resource gate, bind a unique operation to the current job, expected source and report revision, reject reviewed overwrites and require an explicit new version. Support cancel and fail closed on drift. Present resulting findings as suggestions requiring human review. Keep default off, omit background runs, retain W3.9 rejection, and require separate evidence and authorization before enabling this route.

## Distribution and acquisition

No P5 downloads, new dependencies or external services. Additional required acquisition on this pilot is **0 bytes**. Word was used for rendering validation only. A compatible local desktop browser is required for PDF. No FFmpeg or ffprobe executables were located on PATH. The supported pilot uses WAV. Keep broader media support blocked until a specific redistributable build, version, hashes, byte sizes, notices and codec coverage have been approved. No such acquisition is requested.

1. On a clean Windows x64 Python 3.12 machine follow docs/SECOND_MACHINE_TEST_GUIDE.fa.md with a newly built and checked application wheel. Check scripts/check_wheel.py including documents.js, styles, all Canvas assets and notices. Never distribute the developer checkout, caches, outputs or sample stores. Build a file manifest of relative names, SHA-256, byte sizes and licenses. Validate signatures and checksums before offline installation.
2. Stage requirements-demo-windows-py312.lock and its wheelhouse including websockets 15.0.1. Install in a fresh virtual environment with --no-index, --only-binary=:all: and --find-links wheelhouse. Install the application wheel with --no-deps, run pip check and verify isolated import. The base lock lacks both Sherpa wheels. Include the exact four P3 artifacts with hashes from p3-speakers/acquisition-scope.json, totaling 54,674,222 bytes. These include sherpa-onnx and sherpa-onnx-core 2.0.4, segmentation and WeSpeaker. Verify the approved extracted bundle and set PERSIANASR_SPEAKER_BUNDLE to that separate path. Retain the CC BY 4.0 model attribution, segmentation, Apache, third-party and font notices. Audit redistribution rights before transfer.
3. Stage the matching local small CPU cache for the demonstrated default, the Turbo bundle with persianasr-bundle.json for its qualified profile, and the pinned Qwen3-4B Q4_K_M under external-assets/models/bc640142c66e1fdd12af0bd68f40445458f3869b. Check external-assets/diagnostics/installation.json, b12244 CPU and CUDA runtime hashes, DLLs and configs/meeting-demo-profile.json. Keep Qwen3.5 experimental and outside the daily distribution. The complete transfer size awaits a clean inventory, including host driver requirements. No unpinned fetch is authorized.
4. Use the guide's isolated ordinary launch with configs/qualification-default.json, loopback and an explicit per-user writable output directory. Set HF_HUB_OFFLINE and PIP_NO_INDEX. The development start-studio.cmd and its environment selection do not constitute an installer. Verify cold launch with network disabled, missing/corrupt assets, WAV, physical input permissions, CPU and compatible NVIDIA profiles, cancellation, restart, export and recovery. Keep at least 2 GiB available RAM and GPU use at most 3584 MiB. Never overlap ASR and LLM. Fail visibly on insufficient resources.
5. Before upgrades stop workers and back up the entire per-user store including audio, drafts, speaker overlays, library sidecars, reports, compositions and assistant history. Verify copies using hashes and test restoration in isolation. Keep binaries and models separate. Roll back by restoring the matching software and intact store copy. Uninstall binaries and shortcuts only. Retain user data unless separately authorized to erase. No second-machine installation, signed package or upgrade rehearsal was completed.

## Release priorities

1. Independent Persian review and consented natural multi-speaker evaluation with reference timestamps, overlap, attribution and assistant relevance. Preserve manual review until separately approved.
2. Long-session ingestion, seeking, memory, lexical scan cost, fault recovery, multi-page tables and print checks across real machines.
3. Second-host offline installation, locked distribution inventory, notice audit, upgrade and restore, physical microphone and media compatibility.
4. Resolve remaining incomplete references and validate across unseen meetings before any broader assistant claim.

## Execution receipts and verdicts

See [P5_ACCEPTANCE.json](P5_ACCEPTANCE.json). The p5-product directory contains the following evidence.

- With P5_CANVAS=1, node scripts/accept_p2_canvas.cjs used the virtual Chromium input and a separate authored garden WAV, native small CPU transcription, browser finding replacement, coverage, finalization and composition. operator/browser-run.json records the read-only historical version and byte-identical Markdown after restart. The operator is automated. No independent human review occurred.
- With the same flag, node scripts/accept_p4_assistant.cjs and scripts/p5_canvas.cjs used the authorized 38.52-second two-voice English synthetic file. Native ASR timing was retained with five human-authored Persian overlays. Report setup, finding review, composition, speaker analysis and correction used Studio API calls from the browser. The UI exercised the native contextual answer, cancellation, stale playback protection, meeting isolation, recovery, tag error and retry, archiving, favorite, normalized search, exports and a new transcript revision. See browser-acceptance.json. The earlier browser-attempt.json records an unsuccessful export harness attempt. Waiting for the newly opened dialog and allowing successive downloads in the isolated test profile resolved the issue. No normal browser preference was changed.
- Word opened both DOCX downloads and rendered word-render.pdf and word-actions.pdf. Chromium printed the same HTML taken from the Canvas preview via CDP. The native save dialog was not automated. All six rendered pages were inspected. Right alignment and the register header were corrected. The short register leaves unused paper. The Markdown, text and timed subtitle samples were checked as text. Evidence report revision 3, composition 2, text 1 and operator report revision 5, composition 2 are distinct sessions.
- Default Python selection with .venv312 passed 944 including the seven new cases, up from 937. Eleven remain deselected by repository policy. JS passed the same 139. After the full run and browser captures a small display fix returned library_name when reopening an untitled session and used it as a fallback for new work. Existing report titles remain authoritative. Seven publication/metadata tests including the new GET assertion and 139 JS tests passed afterwards. The extra browser rerun was unavailable because automatic approval review returned HTTP 404. The pre-fix operator capture thus shows an untitled report. A pyreadline3 console destructor warning occurred after the focused pytest run with exit zero. The first operator run logged a disconnected local client during navigation. Handling closed sockets at response write avoided a second response and the final operator run was clean.
- Reproduce the deterministic checks with PYTHONPATH=src using scripts/p5_questions.py and scripts/p4_evaluate.py --receipt <new-path>. Keep original acceptance directories unchanged. Use separate synthetic stores and run native browser scripts sequentially.

| Area | Verdict |
|---|---|
| Product workflow | Pass for controlled human-assisted use, with the final alias display recheck pending |
| Export | Pass for inspected local samples, long-table qualification outstanding |
| Library | Pass on small persisted stores, scale and final alias UI pending |
| Assistant | Pass targeted scope with incomplete reference coverage |
| Deployment | Hold until second-machine qualification and distribution audit |
| Data integrity | Pass for exercised revision, rejection, conflict, preservation and isolation checks |
