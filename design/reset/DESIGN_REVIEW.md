# PersianASR · Desktop design reset

## Review the prototypes

Each concept opens on its own, in a browser, with assets bundled locally. It uses its own review state. From the repository root in PowerShell, open any of the three entry points.

```powershell
Start-Process .\design\reset\narrative\index.html
Start-Process .\design\reset\listening\index.html
Start-Process .\design\reset\review\index.html
```

Chrome can open the files directly. If your browser requires a local origin for microphone access, run the following and open one of the local routes in a browser. The service binds to your own machine.

```powershell
python -m http.server 8792 --bind 127.0.0.1 --directory design/reset
```

[روایت](http://127.0.0.1:8792/narrative/) · [آوا](http://127.0.0.1:8792/listening/) · [سند](http://127.0.0.1:8792/review/)

All three use the same fictional library-opening meeting so a reviewer can compare interactions with the same evidence. Search for «افتتاح» with `Ctrl+K`. Use the arrows and Enter to open a result, and Escape to leave a dialog. Search also matches names and transcript phrases. «جلسهٔ تازه» provides local file input, microphone capture with permission, and a separate example processing path. The playback position, speaker filter, evidence checks, correction and export work in the browser. Review edits and finalization for the sample persist in that browser. Imported and recorded audio are session-scoped.

Speaker identities, speaker attribution, processing stages, meeting prose and suggested findings are authored demonstration data. The 55-second bundled audio uses synthetic tones to mark timing and speaker turns. Imported and recorded files play real audio. The prototypes perform no speech recognition, diarization or AI inference and have no integration with Studio records or version history. The finalized download is UTF-8 Markdown and includes the approved facts with quoted timed sources. [Sample export](examples/PersianASR-reviewed-sample.md)

## Product interface research

I examined published interface captures and product walkthroughs of the relevant desktop workflows. The conclusions describe those materials. Live sessions in the reference apps were outside this study.

- **Linear** places issue state, title and short metadata in a legible scan path. The work surface remains visually stronger than surrounding chrome, and secondary details can appear through a keyboard-driven peek. Treat the current object as the focus and keep secondary metadata close to where it is used. [Issue board and peek](https://linear.app/docs/board-layout) · [Interface refresh](https://linear.app/changelog/2026-03-12-ui-refresh)
- **Granola** opens with a sparse list of recent meetings. On the meeting page the note remains the readable object, with the transcript available where the user needs to check the source. Keep a person reading a note while they verify specific evidence. [Desktop walkthrough](https://docs.granola.ai/help-center/getting-started/granola-101) · [Transcript editing interface](https://www.granola.ai/updates/delete-parts-of-transcript)
- **Craft** gives a document its identity through scale, line length and the relationship between writing and imagery. Focus mode removes editing chrome as the reader moves into the page. Put character into the work itself and reveal controls around the task. [Focus mode](https://documents.craft.me/fegziZPWTrBfn0) · [Craft interface captures](https://noteapps.info/apps/craft)
- **Descript** connects timed script, playhead and timeline, with layers of the editor individually showable. Clicking a spoken passage can place the user directly at the relevant audio. Use time as an interaction shared by transcript, topics and evidence. [Script and timeline interface](https://help.descript.com/descript-tour/view-menu)
- **Raycast** makes search the front door and keeps results navigable with the arrow keys and Enter. Additional actions belong to the result or a context panel. Make retrieval itself a credible home screen and align mouse and keyboard paths. [Root search on Windows](https://manual.raycast.com/file-search) · [Action panel](https://manual.raycast.com/action-panel)
- **Apple Voice Memos on Mac** gives the waveform, time and playback controls a close spatial relationship. Transcript selection can play the corresponding portion. Keep the transport predictable and make jumping to the source a short action. [Voice Memos on Mac](https://support.apple.com/en-ca/guide/voice-memos/welcome/mac) · [Playback](https://support.apple.com/en-gw/guide/voice-memos/vma2c8c0a040/mac) · [Transcript interaction](https://support.apple.com/en-mide/guide/voice-memos/vm4a03609f0d/3.2/mac/26)

## ۱ · روایت · The meeting as a document

**Open → read → verify in place.** The home pairs a short recent list with the current meeting and a single editorial photograph. A meeting opens on its executive recap. A narrow, quiet index orients the reader. A source click unfolds the speaker, exact quote and audio cue directly below its claim. The user can leave that page for deeper transcript or finding review, then return to the report as a familiar document.

**Identity.** Warm paper `#F6F1E7`, ink `#27211E` and oxblood `#792D3C`. The largest Persian typography belongs to the home and meeting title. Smaller headings in transcript, review and report keep the next action visible. Short margins beside quotations, squared controls and an original monochrome library photograph set the editorial tone. The photograph appears on home so the working pages can stay typographic.

**Critique.** The hierarchy holds when moving from the recap to an exact source, and the final report feels related to the first reading pass. The large home title and photograph spend space a returning operator may prefer to use for more meetings. Supporting a large archive will require testing the scale of the recent list and the usefulness of the featured meeting. Audio-first users have an extra jump before they reach a listenable transcript.

## ۲ · آوا · The meeting as a listening session

**Open → hear → locate by time.** The home presents a recording. Opening the meeting leads to the audio and transcript. The player remains in reach on tall desktop windows while the reader moves through the transcript. Topic jumps and speaker filters support different ways to locate a passage. The exact evidence can open as an edge panel without replacing the listening surface. Recap, review and report remain one action away.

**Identity.** Near-black slate `#151B20`, elevated slate `#1D252C`, soft white `#F4F4EC` and sage `#BEE7C7`. The waveform replaces photography as the dominant visual. Mint is reserved for transport, focus and timeline cues. Compact speaker monograms repeat across transcript and evidence, with names visible beside them.

**Critique.** This is the most direct route to a quote heard in context. The waveform can consume valuable height on a laptop. The player stops sticking in shorter viewports, but a long-transcript trial is needed to validate that balance. The dark treatment makes listening coherent and gives longer reports a heavier reading surface. Search and recap are available when needed, but a manager who mostly reads may find the initial emphasis on audio misplaced.

## ۳ · سند · The meeting as a sequence of evidence decisions

**Find → compare → resolve.** Home centers title, speaker and phrase search, with a shortcut back to the remaining review. Opening the meeting goes to an unresolved filing. One suggested claim and its source occupy the work surface together. Accept and reject are explicit, and correction happens inside the claim while the excerpt stays visible. Resolving a claim moves the user to the next unresolved one. The final report is a separate reading mode.

**Identity.** Mineral gray `#EBECE6`, off-white evidence paper `#FBFBF6`, charcoal-green claim panel `#272C25` and vermilion `#B63821`. Paper and claim receive different visual weight. Status and origin use text alongside color. The queue position is functional, and the transport is reduced to a narrow strip under the active material.

**Critique.** This is the clearest comparison of an incorrect suggestion and a timestamped quote. Inline correction keeps the evidence available when it matters. The single-claim cadence can be costly across dozens of easy approvals and gives less context when a decision depends on distant parts of a transcript. It favors people accountable for a record over people arriving mainly to catch up.

## Shared interaction details

Persian runs right to left with locally bundled Vazirmatn. Transcripts use comfortable line height. Dates and interface numerals are Persian, time and product naming are directionally isolated, and unfamiliar terms are replaced with actions visible in the product. Speaker initials supplement names. Playback, speaker selection, source selection, approval, rejection and finalization have named controls and keyboard focus styles. Motion is brief and follows the browser’s reduced-motion preference. The visual QA covered desktop use and checked initial and recap widths down to 390 pixels. It did not qualify screen-reader behavior, physical microphones, complex multiparty recordings or Windows desktop packaging.

Calculated foreground-to-background contrast for the default color pairs:

| Pair | روایت | آوا | سند |
|---|---:|---:|---:|
| Body text on the page | 14.10:1 | 15.71:1 | 12.87:1 |
| Secondary text on the page | 5.84:1 | 9.04:1 | 5.58:1 |
| Primary button text on its fill | 8.92:1 | 11.50:1 | 5.64:1 |
| Evidence label on its fill | 7.79:1 | 10.05:1 | 5.80:1 |

## Browser evidence

Native Chrome captures are 2160 × 1500 pixels. Each column follows the same meeting. The report is captured after correcting «تا سه‌شنبه» to «تا دوشنبه», rejecting the unsupported Thursday opening-hours suggestion and confirming finalization.

| State | روایت | آوا | سند |
|---|---|---|---|
| Launch | [Home](screenshots/narrative-01-home.png) | [Home](screenshots/listening-01-home.png) | [Home](screenshots/review-01-home.png) |
| Find a meeting | [Search](screenshots/narrative-01b-search.png) | [Search](screenshots/listening-01b-search.png) | [Search](screenshots/review-01b-search.png) |
| Import or record | [Intake](screenshots/narrative-02-intake.png) | [Intake](screenshots/listening-02-intake.png) | [Intake](screenshots/review-02-intake.png) |
| Processing | [Progress](screenshots/narrative-03-processing.png) | [Progress](screenshots/listening-03-processing.png) | [Progress](screenshots/review-03-processing.png) |
| Meeting recap | [Recap](screenshots/narrative-04-recap.png) | [Recap](screenshots/listening-04-recap.png) | [Recap](screenshots/review-04-recap.png) |
| Source inspection | [Inline quote](screenshots/narrative-05-evidence.png) | [Evidence panel](screenshots/listening-05-evidence.png) | [Evidence](screenshots/review-05-evidence.png) |
| Transcript and speakers | [Transcript](screenshots/narrative-06-transcript.png) | [Listening surface](screenshots/listening-06-transcript.png) | [Transcript](screenshots/review-06-transcript.png) |
| Finding review | [Review list](screenshots/narrative-07-review.png) | [Review list](screenshots/listening-07-review.png) | [Claim and source](screenshots/review-07-review.png) |
| Correct a finding | [Correction](screenshots/narrative-08-correction.png) | [Correction](screenshots/listening-08-correction.png) | [Inline correction](screenshots/review-08-correction.png) |
| Final report | [Report](screenshots/narrative-09-report.png) | [Report](screenshots/listening-09-report.png) | [Report](screenshots/review-09-report.png) |

[روایت overview](screenshots/overview-narrative.jpg) · [آوا overview](screenshots/overview-listening.jpg) · [سند overview](screenshots/overview-review.jpg) · [Browser check results](BROWSER_QA.txt)

The browser checks use actual keyboard and mouse events. They cover search, progress cancellation and retry, time-linked evidence, filtering, cue playback, rejection of a mismatched deadline, acceptance of the corrected finding, exclusion of a rejected claim, a preserved decision condition, finalization, Markdown download, reload, local file import and recording through a Chrome test microphone. The page request trace is restricted to local resources. On Windows, regenerate the native captures with `node design/reset/verify.cjs` using Chrome and a current Node version. The script starts a separate temporary Chrome profile.

## Recommended direction · روایت

Approve **روایت** as the primary product direction. It lets a person understand a meeting and verify the first consequential claim without changing surfaces. Its Persian reading rhythm remains recognizable from the first recap through the exported report, and it asks the least of a reader who arrives with no prior product training. These are design judgments from the working prototypes. No user study or timed productivity comparison was performed.

During visual approval, compare the cost of the same three tasks in the working concepts: find the conditional decision, establish the correct deadline, and prepare the final report. The timing controls in آوا are a strong candidate for a subsequent design pass on the transcript. The claim-by-claim flow in سند is worth revisiting if meeting owners regularly need a dedicated review session. This handoff is the visual approval boundary. Production implementation requires the owner’s decision.
