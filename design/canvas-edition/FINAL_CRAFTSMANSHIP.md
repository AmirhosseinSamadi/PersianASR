# Canvas Edition · Final craftsmanship review

**Botanical edition, archived visual review.** Open the [Botanical prototype](fallback/botanical/index.html) locally in desktop Chrome. It starts with the illustrated garden meeting. For the longer example, choose «کارهای سند» → «جلسهٔ فنی آبیاری». The [Saffron & Iris review](SAFFRON_IRIS.md) covers the current edition.

## Visual assessment

**Botanical is the recommended everyday appearance.** In the side-by-side comparison, the muted canvas and warm paper keep the Persian title, summary and quoted condition legible at a glance. The inspector occupies roughly one fifth of the 1440 px window. Its small illustrated previews carry the theme choices while the main sheet carries the meeting. Craft gives more of its opening screen to the photograph. The standard Canvas cover leaves room for the start of the topic table, while immersive Sunrise gives the illustration that extra space. [Original and actual render at native resolution](screenshots/craftsmanship/reference-comparison.png)

Compact is the most useful change for laptop reading. At 1366 × 768 the illustration takes 92 px, the entire executive summary and two discussion topics are visible, and the first decision begins at y=734. It crops the mountains and tree crowns. Immersive restores those details. On a phone, the focused reader has enough width for joined Persian script and mixed-language technical terms. Its fixed transport costs roughly one additional transcript paragraph when listening. These are visual trade-offs for owner review. [Compact laptop](screenshots/craftsmanship/02-compact-1366x768.png) · [Immersive Sunrise](screenshots/craftsmanship/03-immersive-sunrise-1440x900.png) · [Mobile listening](screenshots/craftsmanship/10-listening-390x844.png)

## What changed

| Area | Behavior |
|---|---|
| Appearance | New profiles open in Botanical. An existing theme choice takes precedence. Compact is automatic on short desktop windows until the user chooses a cover size. Compact, standard, immersive, hide and local replacement are available in «ظاهر سند». |
| Long documents | The outline opens from the toolbar, indicates the current section and jumps to summary, topics, decisions, actions or questions. «بازگشت به جای قبلی» restores the previous document position, folded sections and inspector context. |
| Reading and listening | Open «صدا و رونوشت» → «خواندن رونوشت در نمای گسترده». Search text, speaker names or topics, filter by speaker and move through matches. Playable timestamps cue the bundled audio. The reader offers speed, seek and optional follow. «یافتهٔ مرتبط» returns to the finding. The toolbar can resume the transcript at the saved position. «بازگشت به سند» restores the original document context. |
| Typography and controls | Local Vazirmatn, isolated Latin runs and timestamps, deeper secondary ink, consistent focus outlines and quieter scrollbars. The expanded sheet is at most 860 px wide, with a 690 px text measure. The dark inspector is lighter than the dark sheet. Mobile controls use a 44 px target and the inspector can be dismissed from its header or backdrop. [Design tokens](tokens.css) · [Responsive styles](workspace.css) |

## Functional acceptance

The four-viewport Chrome interaction suite and the existing review regression suite passed. Browser checks exercised inspector opening and dismissal, cover changes, outline navigation, transcript search including zero results, speaker filtering, synchronized playback, cited text without audio, two-way position restoration, evidence and inline correction. The regression also exercised hiding and replacing the cover, reopening saved preferences, findings review, immutable local snapshots and Markdown export. No uncaught browser exception or external HTTP(S) page request was observed. [Viewport measurements](qa/craftsmanship-results.json) · [Interaction run](qa/final-polish.txt) · [Regression run](qa/final-regression.txt)

The touch-emulated 390 × 844 check measured 22 visible reader buttons, selects and search controls at 44 × 44 CSS px or larger. It also checked the audio seek target. The document and transcript fit horizontally at all four sizes. Verification used desktop Chrome with viewport and touch emulation. Physical phones, mobile keyboards and other browser engines still need hands-on qualification.

The synthetic technical meeting spans 52 minutes on its authored timeline. Its edited transcript has 65 turns and 1,758 whitespace-delimited words across six topics and six speakers. Its 36 linked findings include 12 decisions, 18 actions and six open questions. Three decisions carry explicit conditions. The fixture mixes reviewed and pending findings. Six short reconstructed audio excerpts are playable. Other turns have text and an authored meeting timestamp. Speaker assignments are simulated and labeled in the interface. [Fixture](technical-fixture.js) · [Measured counts](qa/craftsmanship-results.json)

## Individual full-resolution screenshots

The default and compact laptop captures intentionally show the same framing because compact is the fresh-profile laptop default.

| State | Laptop | Desktop | Wide desktop | Phone |
|---|---|---|---|---|
| Botanical opening document | [1366 × 768](screenshots/craftsmanship/01-document-1366x768.png) | [1440 × 900](screenshots/craftsmanship/01-document-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/01-document-1920x1080.png) | [390 × 844](screenshots/craftsmanship/01-document-390x844.png) |
| Compact cover | [1366 × 768](screenshots/craftsmanship/02-compact-1366x768.png) | [1440 × 900](screenshots/craftsmanship/02-compact-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/02-compact-1920x1080.png) | [390 × 844](screenshots/craftsmanship/02-compact-390x844.png) |
| Immersive Sunrise | [1366 × 768](screenshots/craftsmanship/03-immersive-sunrise-1366x768.png) | [1440 × 900](screenshots/craftsmanship/03-immersive-sunrise-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/03-immersive-sunrise-1920x1080.png) | [390 × 844](screenshots/craftsmanship/03-immersive-sunrise-390x844.png) |
| Midnight with dark paper | [1366 × 768](screenshots/craftsmanship/04-dark-1366x768.png) | [1440 × 900](screenshots/craftsmanship/04-dark-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/04-dark-1920x1080.png) | [390 × 844](screenshots/craftsmanship/04-dark-390x844.png) |
| Document outline | [1366 × 768](screenshots/craftsmanship/05-outline-1366x768.png) | [1440 × 900](screenshots/craftsmanship/05-outline-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/05-outline-1920x1080.png) | [390 × 844](screenshots/craftsmanship/05-outline-390x844.png) |
| Two-source evidence | [1366 × 768](screenshots/craftsmanship/06-evidence-1366x768.png) | [1440 × 900](screenshots/craftsmanship/06-evidence-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/06-evidence-1920x1080.png) | [390 × 844](screenshots/craftsmanship/06-evidence-390x844.png) |
| Inline deadline correction | [1366 × 768](screenshots/craftsmanship/07-inline-review-1366x768.png) | [1440 × 900](screenshots/craftsmanship/07-inline-review-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/07-inline-review-1920x1080.png) | [390 × 844](screenshots/craftsmanship/07-inline-review-390x844.png) |
| Technical meeting decisions | [1366 × 768](screenshots/craftsmanship/08-long-meeting-1366x768.png) | [1440 × 900](screenshots/craftsmanship/08-long-meeting-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/08-long-meeting-1920x1080.png) | [390 × 844](screenshots/craftsmanship/08-long-meeting-390x844.png) |
| Expanded technical transcript | [1366 × 768](screenshots/craftsmanship/09-transcript-1366x768.png) | [1440 × 900](screenshots/craftsmanship/09-transcript-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/09-transcript-1920x1080.png) | [390 × 844](screenshots/craftsmanship/09-transcript-390x844.png) |
| Focused listening with a speaker selected | [1366 × 768](screenshots/craftsmanship/10-listening-1366x768.png) | [1440 × 900](screenshots/craftsmanship/10-listening-1440x900.png) | [1920 × 1080](screenshots/craftsmanship/10-listening-1920x1080.png) | [390 × 844](screenshots/craftsmanship/10-listening-390x844.png) |

The refinement is confined to the Canvas Edition design prototype. Production Studio integration is a separate decision following visual approval.

