# PersianASR W2.4 Production Workspace Integration

**W2.4 PASS for the controlled offline Studio.** The application opens persisted W1 reports, exposes the decision ledger as its primary review view, and saves edits and whole-report review through the existing W1 API. The default production configuration keeps AI report generation disabled. [Machine-readable acceptance](W2_ACCEPTANCE.json) · [Visual acceptance](W2_VISUAL_ACCEPTANCE.md) · [W1 baseline](W1_CANONICAL_REPORT_IMPLEMENTATION.md)

## Baseline and scope

The working tree started on `main` above commit `37e356e65f39590549fb28d7b8e41a55ebadb284` with 23 modified tracked paths and 103 untracked status entries in normal Git status. These included previous Studio and local meeting work, W1 implementation, tests and schemas, release and diagnostic artifacts, and the extracted W2.0.2 reference. Existing changes were retained. W2.4 used the approved reference HTML, CSS, behavior script, review, study and screenshots. Only the reference's two local OFL font assets and license were carried into the application. [Reference prototype](../../design/w2-reference/index.html) · [Design review](../../design/w2-reference/review.html)

The pre-change Windows baseline had **772 Python passes**, two media skips, two pretrained/native deselections and **134 JavaScript passes** across six suites. Testing used new temporary storage, generated WAVs, the approved Persian practice sample and synthetic supplemental notes. The browser runs launch ordinary production assets on a local Studio with deterministic simulated output and a Chrome fake microphone.

## Launch

From the checkout in PowerShell with the existing local Python environment:

```powershell
Set-Location D:\PersianASR
$env:PYTHONPATH = 'src'
.\.venv312\Scripts\python.exe -m persianasr studio --config configs/qualification-default.json --output outputs/studio-data --port 8765
```

Open `http://127.0.0.1:8765`, choose a completed job from **جلسه‌های من**, then select **مرور جلسه**. Use **گزارش قدیمی** for the legacy report. The workspace shows an empty state if the job has no W1 report. Use a separate output directory when evaluating with test data. [Studio CLI](../../src/persianasr/cli.py) · [Default qualification configuration](../../configs/qualification-default.json)

Reproduce the isolated acceptance run with the locally installed Chrome path. It creates two throwaway browser profiles and a temporary Studio storage directory containing only synthetic sidecars and WAVs.

```powershell
.\.venv312\Scripts\python.exe tests/browser/w2_acceptance.py --chrome 'C:\Program Files\Google\Chrome\Application\chrome.exe' --output docs/product/w2-screenshots
```

## API and component mapping

The following routes are relative to `/api/jobs/{id}`. Studio uses its existing local token and origin checks.

| Component | Contract and behavior |
|---|---|
| Meeting context, quick recap, report and ledger | `GET /meeting-intelligence` supplies overview, presentation, quality, typed views and ordered evidence. The workspace checks supported shapes and preserves unknown action metadata. A reread handles missing, corrupt or stale inputs explicitly. |
| Report history | New `GET /meeting-intelligence-history` projects newest-first revision metadata with `revision`, `source_draft_revision`, `updated_at` and `review_status` from verified history. The list opens `GET /meeting-intelligence?revision=N`. Historical selections are read-only. |
| Evidence inspector | New `GET /meeting-intelligence-region?revision=N&region=r-…` returns `source`, the selected `revision`, and `region: {id, text}` from that persisted snapshot. The client checks the full source identity and exact quote before showing the full passage. Missing revisions or region IDs return 404 and malformed queries return 400. |
| Timeline, playback and transcript | The timeline positions only timed W1 index entries. Playback uses the existing retained WAV and the media element's actual duration and position. On seek, the client checks the server's timing again. The jump into the editable transcript requires a current report, matching draft and canonical region, and exact text. Historical evidence is inspected in its saved snapshot. |
| Structured edit | `PUT /meeting-intelligence` uses the base revision and fingerprint. Current forms edit title, date, recap wording, topic headings and existing fact text. A changed fact receives a fresh opaque ID and all existing relations and presentation references are remapped. An empty job can register initial meeting metadata. Explicit assessment and existing abstentions go through W1 write fields. |
| Human review | `PUT /meeting-intelligence-review` uses the same preconditions, explicit acknowledgment and optional label or note. Review availability requires a current source, complete assessment and an eligible origin. A successful review creates a new server-confirmed revision. |
| Conflict and failure | The form retains the local text while the document is open. It can download the draft JSON and read the current server revision. Stale writes and edits whose base no longer matches remain blocked. Reload/close uses the browser's unsaved-work guard. |

The two new read projections are authenticated, read-only views over the W1 source and history. They add no persisted fields. W1 report and history schemas, atomic persistence, reviewed protection and original/edited ASR artifacts remain compatible. The original library, recording and playback workflows continue to share the same Studio. [Workspace client](../../src/persianasr/intelligence.js) · [HTTP routing](../../src/persianasr/studio.py) · [History projections](../../src/persianasr/studio_intelligence.py)

## Contract gaps and limitations

- The approved prototype's per-claim review, queue completion and undo require a separate contract. W2.4 uses whole-report review with immutable historical states. The inspector shows roles and citations, including more than one citation per fact.
- Structured editing covers wording and metadata. Fact authoring or deletion, changing typed relationships, owner or deadline authoring, and rebuilding the evidence graph beyond the existing citations require further interaction design. The client preserves these values on save. If a report had partial assessment, the existing W1 contract exposes the verdict alone. Without a new complete assessment, an edit saves coverage as unknown.
- Conflict recovery preserves a draft in memory and offers a local JSON download. It requires deliberate reapplication against the latest version and provides no automatic merge.
- The timeline uses qualified evidence intervals and original duration. Speaker identity, chapter boundaries, activity tracks and confidence are absent from W1. Audio association continues to depend on W1's retained-file and WAV metadata checks. An out-of-band replacement with identical metadata needs a stronger content identity mechanism.
- Chrome desktop and mobile emulation passed. Physical devices, screen-reader compatibility, second-host qualification, long-session resource limits, FFmpeg/ffprobe availability and independent Persian semantic review remain release work. No W3 model integration or qualification was performed.

## Verification

| Check | Final result |
|---|---|
| Python | 778 passed, zero failed, two skipped because FFmpeg and ffprobe are absent, two deselected for opt-in GPU and pretrained Persian execution |
| JavaScript | 138 passed across seven Studio suites, zero failed, skipped or cancelled |
| Browser and restart | A–L passed using actual Studio HTTP, Chrome 158, synthetic data and a fake microphone. The browser verified failed-save preservation, structured fact and title save, separate review, historical text, conflicting edits, stale source, missing audio, and keyboard dismissal with focus restored. |
| Static and packaging | Ruff lint and format for `src tests scripts`, dependency consistency, Git whitespace, offline wheel build, wheel asset inspection and the default CLI launch smoke test passed. |

The acceptance run exercised a synthetic browser recording and WAV upload, reopened five persisted revisions in a fresh Studio instance, and verified that the reviewed revision survived a subsequent edit and source change. [Browser fixture runner](../../tests/browser/w2_acceptance.py) · [Chrome scenario](../../tests/browser/w2_browser.cjs) · [HTTP integration tests](../../tests/integration/test_studio_intelligence.py)

## W2.4 files

- New workspace behavior and styling. [intelligence.js](../../src/persianasr/intelligence.js) · [intelligence.css](../../src/persianasr/intelligence.css)
- Studio shell, navigation, media and route wiring. [studio.html](../../src/persianasr/studio.html) · [studio.css](../../src/persianasr/studio.css) · [studio.js](../../src/persianasr/studio.js) · [studio.py](../../src/persianasr/studio.py) · [studio_intelligence.py](../../src/persianasr/studio_intelligence.py)
- Local font files, license and packaging checks. [Regular](../../src/persianasr/assets/Vazirmatn-Regular.woff2) · [Bold](../../src/persianasr/assets/Vazirmatn-Bold.woff2) · [OFL](../../src/persianasr/assets/Vazirmatn-OFL.txt) · [Package data](../../pyproject.toml) · [Wheel check](../../scripts/check_wheel.py)
- Browser, HTTP and JavaScript test cases. [Browser runner](../../tests/browser/w2_acceptance.py) · [Chrome test](../../tests/browser/w2_browser.cjs) · [HTTP integration tests](../../tests/integration/test_studio_intelligence.py) · [Studio unit tests](../../tests/studio_intelligence.test.cjs)
- Documentation and captures. [Visual comparison and screenshots](W2_VISUAL_ACCEPTANCE.md) · [W2 acceptance result](W2_ACCEPTANCE.json)
