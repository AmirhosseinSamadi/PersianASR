# PersianASR Studio · Canvas Edition — Saffron & Iris

[Open Saffron & Iris](index.html) · [Visual review and actual screenshots](SAFFRON_IRIS.md) · [Open the Botanical fallback](fallback/botanical/index.html)

The prototype opens directly on **بازطراحی باغ‌راه نارون**, a fictional landscape design meeting. Use «کارهای سند» → «جلسهٔ فنی آبیاری» to open the [52-minute technical fixture](index.html?meeting=technical). Both use the same document, inspector and focused transcript reader. Each meeting has its own local review history.

## Run locally

Open `index.html` in a current desktop Chrome browser. From PowerShell:

```powershell
Start-Process 'D:\PersianASR\design\canvas-edition\index.html'
```

All runtime files reside in this directory. The font, backgrounds, cover, audio and icons work offline. The supplied reference is used only in the design handoff. The prototype keeps this example’s preferences, document and finalized versions in this browser’s local storage. Use the same browser and file path to reopen your work. A separate browser profile starts with the original fixture.

## Try the meeting

1. **Personalize the page.** A fresh profile opens in رؤیای زعفران (Saffron Dream). In «ظاهر سند» choose a canvas, light or dark paper, and an interaction accent. Under «تغییر تصویر…» select one of three illustrated covers or use an image from the device. Cover size, visibility and document width can be adjusted independently.
2. **Trace the decision.** Open «تصمیم‌ها». The eastern-route decision has **two** sources, one for the choice and a later one for the condition about old trees. Select the timestamp beside the finding to inspect both. «شنیدن از» plays the exact excerpt and stops at its boundary. The audio inspector also supports scrubbing, speed changes, speaker filtering and a return to the document.
3. **Correct a deadline.** In «اقدام‌ها», click «ارسال نقشهٔ مسیر شرقی». The suggestion says Tuesday and Kian’s source says Monday. Choose «اصلاح», enter «دوشنبه» and save. The action returns to pending review and is identified as human-edited. Approve it separately.
4. **Review a false decision.** Click «نورپردازی ورودی تصویب شد.» The speaker suggested reviewing the lighting after a visit. Reject the unsupported decision. Its review status remains available in the working draft.
5. **Add an omission.** Use the plus beside a finding section, enter the missing decision, action or question, and select a source. New findings retain human authorship and require review. Owners and deadlines can remain blank. The editor checks entered deadlines and conditions against the attached wording, and owners against the source speaker or source text.
6. **Finalize and revisit.** «نهایی‌کردن گزارش» lists unresolved reviews. Once they are resolved, read the composed summary and confirm the review. Finalization stores a read-only snapshot. «کارهای سند» opens history and offers an explicit new working version. «خروجی» downloads UTF-8 Markdown with approved findings and named, timestamped quotations. A manually edited summary is shown for confirmation before sealing.
7. **Navigate by keyboard.** Use Tab and Shift+Tab between controls, Enter or Space on buttons, arrow keys on native selects and the audio slider, and Ctrl+K to search. Enter opens the first search result. Escape closes the active popover, exits editing or collapses the inspector. Use the chrome arrows to revisit inspector contexts.

The [silent demonstration](interaction-tour.mp4) records an actual Chrome session changing the canvas, checking both sources, filtering the transcript, correcting the deadline, rejecting the lighting suggestion and creating the first historical version. Sound is available inside the clickable prototype.

The outline button jumps to any of the five document sections. Reopen it and select «بازگشت به جای قبلی» to return. In «صدا و رونوشت», choose «خواندن رونوشت در نمای گسترده» for a searchable, speaker-filtered reading space. «بازگشت به سند» restores the originating document position.

## Starting-point captures

The table and video document the earlier Botanical direction. Its [craftsmanship record](FINAL_CRAFTSMANSHIP.md) remains available. The [current visual review](SAFFRON_IRIS.md) presents Saffron & Iris.

| Product state | Full-resolution capture |
|---|---|
| Default document and appearance inspector | [1440 × 900](screenshots/01-workspace-1440x900.png) · [1366 × 768](screenshots/workspace-1366x768.png) · [1920 × 1080](screenshots/workspace-1920x1080.png) |
| Botanical canvas | [Alternative canvas](screenshots/02-botanical.png) |
| Decision and conditional evidence | [Evidence inspector](screenshots/03-decision-evidence.png) |
| Excerpt playing against its transcript | [Audio and transcript](screenshots/04-audio-transcript.png) |
| Inline action correction and speaker’s words | [Correction](screenshots/05-inline-correction.png) |
| Dark document on the Midnight canvas | [Dark appearance](screenshots/06-dark.png) |
| Mobile | [390 × 844 reading view](screenshots/07-mobile-390x844.png) · [Mobile inspector](screenshots/mobile-inspector.png) |

## Implementation and assets

| File | Responsibility |
|---|---|
| [tokens.css](tokens.css) | Named light/dark surface, ink, accent and semantic colors, focus, typography, spacing, control dimensions, radii, elevation, motion and canvas sources |
| [workspace.css](workspace.css) | Desktop chrome, sheet, responsive reading layout, inspector, miniature previews, native controls and document editing states |
| [components.js](components.js) | SVG icon set and renderers for toolbar, document sections, findings, inline forms, participants, transport and inspectors |
| [workspace.js](workspace.js) | Context history, search, preferences, local images, audio cueing, edit provenance, report snapshots and approved-only finding export |
| [fixture.js](fixture.js), [timing.js](timing.js) and [technical-fixture.js](technical-fixture.js) | Two fictional meetings, authored source relationships, narration and excerpt timing |
| [reader.js](reader.js) and [clip-data.js](clip-data.js) | Expanded transcript, speaker and keyword navigation, synchronized audio and return to the document |
| [qa/browser.cjs](qa/browser.cjs) | Local browser verification, viewport captures and optional demonstration recording |
| [qa/compare.ps1](qa/compare.ps1) | Composes the supplied reference and the actual desktop render at their native pixel sizes |

**Typography.** Locally bundled Vazirmatn Regular and Bold are licensed under SIL Open Font License 1.1. The accompanying license identifies the Vazirmatn Project Authors. RTL text uses Persian punctuation and directional isolation for times. Desktop body text defaults to 16 px with 1.95 line spacing, the title is 31 px at the main desktop size, section headings are 20 px, and the inspector uses a compact 12–14 px scale. [Font license](assets/Vazirmatn-OFL.txt)

**Artwork.** Each new canvas and cover was generated individually for this prototype and saved locally. The inspector previews the actual image. [Artwork and prompt record](assets/SAFFRON_IRIS_ART.md) · [Original Craft reference](qa/craft-reference.jpg)

**Audio and intelligence.** The 32-minute meeting is a fictional setting. The playable fixture is an 11.03-second excerpt reel with five authored utterances. Local Windows speech synthesis rendered the phonetic narration, and the timeline follows the resulting file. Speaker identities, assignments, times, findings and the initial recap are prepared sample data. The user can change display names locally. Playback, seeking and review state changes are real browser interactions. Automated diarization, automatic speaker identification, ASR and model inference are simulated or outside this prototype. The lexically checked editor does not establish semantic correctness.

## Verification and scope

The Chrome checks exercised the requested four viewport sizes, themes, persisted appearance, local cover import, speaker names, keyboard search, multi-source evidence, excerpt playback, correction, rejection, human additions, finalization, new versions and export. The page request trace contained no external HTTP(S) requests. A test compared the downloaded text with the corrected deadline and checked that the rejected lighting claim was absent. [Browser results](qa/browser-results.txt)

Run `node design/canvas-edition/qa/browser.cjs identity` for the five canvases, computed contrast checks, accent persistence and fallback. Use `polish` for four-viewport interaction and layout measurements and `regression` for the established review and export flows. Run from the repository root with recent Node and Chrome. The optional `CHROME` environment variable selects a browser executable. The prototype itself requires only a browser.

This is a single-tab offline design prototype with two synthetic meetings. Its local snapshots demonstrate review behavior. Production storage, concurrency and audit guarantees belong to the separate Studio implementation. The next decision is product-owner visual approval.

