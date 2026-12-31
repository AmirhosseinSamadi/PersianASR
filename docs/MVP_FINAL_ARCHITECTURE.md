# PersianASR local meeting MVP

Studio now supports a controlled file-based demonstration from a Persian WAV through an editable, evidence-linked report. The report can survive a rejected prose candidate. Independent factual evaluation and the native RAM gate still prevent production release.

## Runtime and ownership

| Layer | Entry point | Responsibility |
|---|---|---|
| Development startup | `scripts/demo_meeting_mvp.py` | Create a new store beneath outputs, validate the pinned I/G profile and serve the existing Studio on loopback. The normal configuration disables generation. |
| File transcription | `studio.py`, transcription pipeline, Faster Whisper backend and model registry | Validate PCM WAV, select short or long processing, checkpoint long jobs, expose progress and preserve original audio and results. The demonstrated profile requested strict Turbo CUDA. |
| Transcript | `studio_transcript.py`, `transcript.py`, `workspace.js`, `drafts.js` | Stable region IDs, original timing, correction sidecar, versioned writes, playback, search and draft recovery. Whole-text edits without region alignment block evidence-based analysis. |
| Admission | `studio_meeting_service.py`, `meeting_local.py`, `meeting_resources.py` | A single analysis worker releases ASR before loading the owned llama.cpp process. The existing scoped profile uses Qwen3-4B Q4_K_M, context 4096, mmap off, RAM cache off, one slot, 37 GPU layers, a 2 GiB RAM floor and 3584 MiB VRAM ceiling. |
| Extraction | `meeting_facts.py` | Classify bounded batches of source IDs, compare with extraction rules, reconcile explicit replacements and retain prior decisions and ambiguous findings. Current decisions, action owners and dates come from the same ledger. |
| Prose | `meeting_synthesis.py`, `meeting.py` | Bounded JSON generation, coverage, numbers, uncertainty and decision-state checks, then a local audit. Invalid and incomplete candidates stay in diagnostics. verify checks identity, exact source references and explicit owner/date evidence. |
| Report composition | `meeting_facts.compose_from_evidence` | After prose rejection, verify the ledger covers every source region. Enumerate the extracted current decisions and actions. Quote up to two examples in each decision, cancellation and action category. For discussion, retain the opening context and prioritize up to two more passages using the existing unit ranking. Group only consecutive source regions for a discussion quotation. The full topic lists, decisions, actions and findings remain available. |
| Storage and editing | `studio_storage.py`, `studio_meeting.py`, `meeting.js` | Filesystem job stores and atomic versioned JSON sidecars. Writes check revision and source fingerprint. Changing the summary clears its old sentence citations. Generating a new report cannot replace a reviewed report. Provenance is read from the first revision of the same report ID. |
| User interface | `studio.html`, `studio.css`, `studio.js` | Persian RTL meeting library, new-meeting flow, transcript/audio view and report view. Disclosure controls expose supporting passages and detailed diagnostics. Reviewers can edit prose, topics, decisions, owners and dates in labeled fields. The advanced structured editor uses the same save endpoint. |

## What changed and why

C1.2I recovered decision history in the model projection. C1.2J supplied an offline independent evaluation protocol. C1.3A and B connected the Studio workflow and exposed provenance. C1.3C established that the 24-region demo fits the input context, but one prose attempt exhausted its output budget and the next lost uncertainty, six topic units and numerical alternatives. Increasing retry instructions did not resolve that failure.

The new presentation runs after the existing synthesis outcome. It adds no model calls or factual repair guesses. If suitable source passages are unavailable or the verified ledger is incomplete, it retains the conservative fallback. Invalid source references fail verification. Template counts describe extraction results. A quoted estimate, cancellation or disagreement retains its original wording. Readers can inspect the full lists even when the compact overview omits examples.

| Stored state | Interpretation |
|---|---|
| draft | Model prose passed automatic checks. Human review remains open. |
| evidence_composed | Prose failed. The report contains a deterministic inventory and source passages. |
| fallback_needs_review / extractive | Conservative fallback or earlier direct extraction, displayed with its own origin. |
| edited_needs_review | User content changed. The original generated revision remains in history. |
| reviewed | A user explicitly recorded review. Independent evaluation uses separate records. |

The report editor keeps unfinished text in the same browser tab when session storage is available. Recovery checks report ID, revision and source fingerprint. A mismatched older edit is offered as a read-only copy. The explicit save writes the durable revision; a browser checkbox alone cannot establish independent review.

## Delivery and recovery

The pre-change checkpoint covers source, tests, configs, scripts and docs. An individual file can be inspected or extracted from the ZIP into a separate directory. Historical data stays outside this checkpoint. The protected-file check covers 9,207 prior JSON, JSONL, CSV, Markdown, text and HTML artifacts under evaluation, outputs and diagnostics. All matched the pre-change hashes. The demo audio was hashed separately. See the [checkpoint](../external-assets/diagnostics/mvp-final/before.zip) and [machine-readable status](MVP_FINAL_STATUS.json).

Processing status during analysis lives in the server process. Restart recovers committed reports and transcript revisions. The interrupted analysis-stage history, independent authentication of reviewers, representative multi-speaker quality and unconditional shared-host resource feasibility remain open. [QA report](MVP_FINAL_QA_REPORT.md) · [Persian demo guide](MVP_DEMO_GUIDE.fa.md)
