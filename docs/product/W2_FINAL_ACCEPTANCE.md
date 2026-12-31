# PersianASR W2.5 Final Integrated Acceptance

**Verdict · PASS for the single-user, offline Windows Studio scope.** The tested build loaded a persisted W1 report from the actual local service, handled the required source and save failures, and reopened the reviewed history from disk. This gate covers the backend-connected product workflow using deterministic synthetic speech results. AI report generation stays disabled. There are no remaining blockers within this W2 scope. [Machine-readable result](W2_FINAL_ACCEPTANCE.json)

## Evidence review

The intake working tree was based on `37e356e65f39590549fb28d7b8e41a55ebadb284` with 25 modified tracked entries and 108 untracked entries in normal Git status. The W2.4 record accurately described its synthetic run. Its screenshots and results are historical evidence from the earlier milestone. The W2.5 run used the current checkout, then ran the expanded journey against a newly built wheel. The W2.4 invalid-save scenario used input validation. W2.5 additionally faults the atomic file replacement itself and checks the committed revision and editor. W2.4 package checks covered asset presence and checkout startup. W2.5 separately started the packaged CLI and ran the full browser journey against modules and assets from that wheel. [W2.4 implementation](W2_PRODUCTION_INTEGRATION.md) · [W2.4 results](W2_ACCEPTANCE.json) · [W2.4 visual record](W2_VISUAL_ACCEPTANCE.md)

The audit used the published W1 report/read/write/history contracts, the shipped JavaScript and CSS, the current tests, and the approved W2.0.2 visual and interaction reference. W2.5 changed the client and browser harness only. No canonical schema or persistence change was needed. [W1 standard](MEETING_INTELLIGENCE_STANDARD_V1.md) · [W1 implementation](W1_CANONICAL_REPORT_IMPLEMENTATION.md) · [W2.0.2 review](../../design/w2-reference/review.html)

## Product journey and failure handling

| Criterion | Verified outcome |
|---|---|
| Studio, audio and transcript | Opened the real Studio in Chrome. In a temporary data directory, uploaded a generated PCM WAV and used Chrome's fake microphone to record and preview an additional WAV. A deterministic mock backend supplied the Persian transcript. |
| Report and executive recap | Opened a pre-seeded canonical report saved by the real W1 API. Read the executive recap, detailed report, decision ledger, action items and open questions. An action with absent owner and deadline showed both as unknown. A new job with no report showed the empty state. |
| Evidence and media | Opened a decision with three citations, inspected exact source text and source revision, and moved to the matching current transcript region. Verified an audio seek to 7.5 seconds with the associated WAV. An untimed region retained text and disabled seeking. A separate missing-WAV launch retained historical text and disabled seeking. |
| Save, review and history | Tested explicit title and fact edits, canonical fact-ID remapping, page reload, independent whole-report review and read-only historical browsing. Restart reopened all five revisions, including the reviewed fourth revision, after the transcript changed. |
| Invalid source and evidence | Updated the synthetic transcript and verified that the stale report continued to show the saved evidence and withheld the jump to the current transcript. Injected a mismatched historical source fingerprint and verified that the inspector withheld the unverified quotation and passage. Tested a dropped evidence-index entry and an unsupported report response, both rejected by the client. The backend tests also reject fabricated quotes and malformed sidecars. |
| Conflict and failed persistence | A competing save produced a conflict. The verified server revision and the local draft both survived. An injected error at the real atomic replace point returned a save error, left the previous revision intact and kept the edit in the form. Server input-validation failure was also checked. |
| Interrupted navigation and local edits | Delayed a transcript-draft read, then navigated away. The completed read now honors the later destination. Tested that pane navigation preserves unsaved input, unloading requests a confirmation, and a malformed report keeps the draft export action available. |
| Keyboard | Opened the responsive evidence drawer, selected a different citation and pressed Escape. Focus returned to the originating citation. Captures were made at all six specified viewport sizes. |

The mismatched historical response and malformed envelopes were isolated browser-side fault injections. The failed file replacement exercised the actual Studio storage write and response path on synthetic storage. The successful journey exercised the actual Studio HTTP handlers, persisted JSON and original WAV association. [Browser scenarios](../../tests/browser/w2_browser.cjs) · [Wheel-backed fixture runner](../../tests/browser/w2_acceptance.py) · [Backend integrity tests](../../tests/integration/test_studio_intelligence.py)

## Acceptance fixes

- A delayed report-open operation could override a later transcript selection. The Studio now invalidates older pane requests when the user navigates and closes the evidence inspector when leaving the workspace. A regression test reproduced the original failure. [Studio navigation](../../src/persianasr/studio.js)
- The evidence inspector displayed a quotation while its snapshot lookup was pending or had failed. It now shows the quote only after the exact region, literal quote and full snapshot identity match. Revalidation for a transcript jump or seek also compares the same snapshot identity. Missing and extraneous citation-index entries fail the read. [Evidence validation and inspector](../../src/persianasr/intelligence.js)
- An unsuccessful report refresh hid the recovery controls for in-memory edits. The error view now keeps the JSON draft download available. [Error and draft handling](../../src/persianasr/intelligence.js)

## Visual acceptance

The desktop captures retain the navy shell, decision-first workspace and evidence panel. At 1920 px the main workspace uses roughly 1680 px, compared with the reference frame of 1456 px. Secondary labels and controls remain legible at 1440 and 1366 px, and executive recap is a dedicated menu item. The narrow layouts retain the ledger and use a bottom drawer. At 320 px the extra production session navigation and review controls make the first ledger row require scrolling. The long Persian report, mixed-script PDF label, exact quotes and untimed citations wrap inside the viewport. No horizontal overflow was detected for any capture. [Desktop reference](../../design/w2-reference/screenshots/studio-1920x1080.png) · [Mobile reference](../../design/w2-reference/screenshots/drawer-390x844.png)

| Screen | Current wheel evidence |
|---|---|
| Wide desktop | [1920 × 1080](w2-final-screenshots/studio-1920x1080.png) · [1440 × 900](w2-final-screenshots/studio-1440x900.png) · [1366 × 768](w2-final-screenshots/studio-1366x768.png) |
| Tablet and mobile emulation | [1024 × 768](w2-final-screenshots/studio-1024x768.png) · [390 × 844](w2-final-screenshots/studio-390x844.png) · [320 × 720](w2-final-screenshots/studio-320x720.png) |
| Recap, reading and evidence | [Quick recap](w2-final-screenshots/recap-1920x1080.png) · [Long report on mobile](w2-final-screenshots/report-long-scroll-320x720.png) · [Evidence drawer](w2-final-screenshots/drawer-390x844.png) · [Timeline](w2-final-screenshots/timeline-1920x1080.png) |
| History and errors | [History](w2-final-screenshots/history-1920x1080.png) · [Stale source](w2-final-screenshots/stale-1920x1080.png) · [Missing audio](w2-final-screenshots/missing-audio-stale-1920x1080.png) · [Conflict](w2-final-screenshots/conflict-1920x1080.png) · [Invalid report](w2-final-screenshots/invalid-report-1920x1080.png) |

## Offline package and launch

Built `persianasr-0.9.0-py3-none-any.whl` from this working tree in temporary staging with `pip wheel --no-cache-dir --no-deps --no-build-isolation --no-index`. The archive check located both workspace assets, both Vazirmatn fonts, their OFL license and the existing Studio modules. The packaged CLI started with the ordinary qualification configuration on a temporary port. A package-extraction test confirmed the application imported from the wheel rather than the source tree. Chrome observed zero external page HTTP(S) requests in both the regular and missing-audio runs. This verifies the application's core request path. The test used existing local Python dependencies and did not qualify a clean offline machine or browser background traffic. [Wheel check](../../scripts/check_wheel.py) · [Default configuration](../../configs/qualification-default.json)

Launch from the checkout using existing local dependencies and an empty, isolated output folder.

```powershell
Set-Location D:\PersianASR
$env:PYTHONPATH = 'src'
.\.venv312\Scripts\python.exe -m persianasr studio --config configs/qualification-default.json --output outputs/w2-local-check --port 8765
```

For an existing offline installation with this wheel on its Python environment, remove a checkout `PYTHONPATH` override and run the installed entry point with the same ordinary configuration.

```powershell
Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
python -m persianasr studio --config D:\PersianASR\configs\qualification-default.json --output D:\PersianASR\outputs\w2-local-check --port 8765
```

Open `http://127.0.0.1:8765`. Use **جلسه‌های من** to open a completed job and select **مرور جلسه**. The isolated directory starts empty. To reproduce the pre-seeded report, use the test runner with a local wheel path and the standard Chrome installation.

```powershell
.\.venv312\Scripts\python.exe tests/browser/w2_acceptance.py --chrome 'C:\Program Files\Google\Chrome\Application\chrome.exe' --wheel $wheel --output $captures
```

## Contract limits and W3 readiness

The complete post-fix Python run recorded **778 passed, zero failed, two skipped and two deselected**. Both skips reflect unavailable FFmpeg and ffprobe. Both deselections are opt-in pretrained Persian and CUDA tests. All seven Studio JavaScript suites recorded **138 passed, zero failed or skipped**. The expanded packaged-browser run passed the 12 product scenarios and the added failure checks. Ruff, dependency consistency, Git whitespace and package checks also passed. [Exact counts and selections](W2_FINAL_ACCEPTANCE.json)

| Limit | Disposition |
|---|---|
| Per-claim review, adding facts, editing relations and changing evidence | Outside W2. Review is explicitly report-level, and editing is limited to supported wording, title, date, topic and recap fields. Historical revisions are read-only. |
| Conflict recovery | The application retains the in-page draft and can export it. Reconciling content with the latest server revision remains a manual operation. |
| Media identity | The W1 trust boundary uses canonical transcript geometry and retained WAV metadata. Same-metadata file replacement outside the app remains outside W2's supported storage workflow. |
| Physical devices and assistive technology | Later accessibility and deployment qualification. This run used desktop Chrome with mobile emulation and keyboard tests. |
| GPU, real pretrained Persian inference and independent semantic scoring | Later W3 and release gates. The report journey used synthetic Persian fixtures and disabled generation. |
| Hour-scale meetings, second host, compressed-media tools, distribution dependencies | Later release qualification. The test confirms the controlled local workflow for the tested fixture and package. Enterprise deployment and competitive parity are unevaluated. |

**W3 readiness.** The accepted W1 contract and W2 workspace provide a stable surface for a separately authorized evidence-composed provider. W3 still needs separate runtime, resource, evidence and quality checks before any production generation decision. This work stops at the W2 acceptance gate. [Release acceptance stages](RELEASE_1_ACCEPTANCE_PLAN.md)
