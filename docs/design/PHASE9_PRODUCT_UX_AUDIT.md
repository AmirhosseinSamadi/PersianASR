# PersianASR Studio — Phase 9A product UX audit and design architecture

**Date:** 2026-11-03, Asia/Tehran. **Status:** implementation-ready proposal; no redesign implemented.

The working Phase 8 editor is a useful foundation. The priority is to make capture,
editing and recovery understandable, then consolidate layout and components. A
visual refresh cannot resolve Phase 7's continuous-speech limitation. GPU live mode
remains experimental; production defaults, model selection and inference behavior
must remain unchanged throughout the proposed work.

## 1. Evidence, scope and confidence

Labels used throughout:

- **V — verified:** directly inspected source or current browser measurement.
- **P — probe:** reproducible isolated logic/UI-harness result, not a new real-device test.
- **H — historical:** Phase 7/8 evidence, explicitly not rerun in Phase 9A.
- **R — recommendation:** proposed behavior, dimension or visual treatment, not a current capability.

No user research, task-completion study, screen-reader certification or new
microphone/CUDA inference acceptance was performed here. This is a heuristic,
implementation and browser audit. No private microphone transcript was used.
The local browser used the existing isolated Phase 8 store, with copies of public
Persian ASR results and a clearly simulated file-workflow fixture. No recording,
upload, deletion, draft edit or inference was started during this audit.

| Evidence | Actual source and scope |
| --- | --- |
| E1 — current structure | [studio.html](../../src/persianasr/studio.html), especially `studio-navigation`, `input-panel`, `live-panel`, `review`, `history-section` |
| E2 — view/job orchestration | [studio.js](../../src/persianasr/studio.js): `enable`, `renderHistory`, `show`, `watch`, capture callbacks, export handlers; [drafts.js](../../src/persianasr/drafts.js): revision/save/rescue/restore |
| E3 — editing/time logic | [workspace.js](../../src/persianasr/workspace.js): `timing`, `stamp`, `render`, `filter`, `update`, `apply`; [exporters](../../src/persianasr/exporters/__init__.py): timing gates |
| E4 — live states/recovery | [live.js](../../src/persianasr/live.js): `session.error` branch; [live-ui.js](../../src/persianasr/live-ui.js): `liveControls`, completion and rescue; [studio_stream.py](../../src/persianasr/studio_stream.py): `info`, error recovery metadata |
| E5 — styling | [studio.css](../../src/persianasr/studio.css): root tokens, legacy rules, Phase 8 overrides, responsive/reduced-motion rules |
| E6 — fresh browser measurements | [desktop metrics](../../outputs/ux-audit-phase9a-20261103/desktop-metrics.json), [mobile editor metrics](../../outputs/ux-audit-phase9a-20261103/mobile-editor-metrics.json), [mobile recording metrics](../../outputs/ux-audit-phase9a-20261103/mobile-record-metrics.json) |
| E7 — isolated probes/calculation | [interaction probes](../../outputs/ux-audit-phase9a-20261103/interaction-probes.json), [contrast calculations](../../outputs/ux-audit-phase9a-20261103/contrast.json) |
| E8 — established acceptance | [Phase 8 report](../V0.9.0_TRANSCRIPT_WORKSPACE_PHASE8.md), [Phase 7 report](../V0.9.0_CONTINUOUS_STREAMING_PHASE7.md), existing `tests/studio_*.test.cjs` and Studio/socket integration tests |

Source line landmarks at audit time: `studio.html:20` navigation, `:40` live,
`:55` session title, `:56` original audio, `:58` segment workspace, `:60` save status;
`studio.js:79` history, `:128` watch, `:227` new-input action;
`workspace.js:25` time formatter; `live.js:78` error handling;
`studio.css:235` storage text and `:357` Phase 8 override block. Function/ID names
are the durable references when later implementation changes line numbers.

### Screenshots and measured layout

Fresh evidence, not design mockups:

- [Desktop editor, 1366×768](../../outputs/ux-audit-phase9a-20261103/desktop-editor.png).
- [Mobile recording entry, 390×844](../../outputs/ux-audit-phase9a-20261103/mobile-record.png).
- [Mobile editor](../../outputs/ux-audit-phase9a-20261103/mobile-editor.png).

The [Phase 8 desktop](../../outputs/transcript-phase8-20261103/workspace-desktop.png)
and [active-segment](../../outputs/transcript-phase8-20261103/workspace-active.png)
images provide historical navigation/playback context. The Phase 7 private
microphone screenshot is deliberately excluded from this design handoff.

**V:** On the sampled 1366×768 editor, first editable segment text begins at
document Y≈905 px; title starts at311 px, native audio at493 px, and another
playback toolbar at574 px. Save status starts at1313 px; history at1881 px.
These are CSS-pixel document coordinates for the selected 18.84 s/two-segment
fixture, not timing metrics or general values for all sessions. Automatic scrolling
can change viewport positions; document coordinates show the content stack.

**V:** At390×844, navigation alone is 192 px tall. The compact saved editor's first
text field begins at document Y≈1228 px. Opening new recording while retaining the
old result puts that old editor at ≈2488 px. No horizontal overflow was observed:
document/client width375 px within the390 px viewport. Phase 8's 320 px layout
check is historical evidence, not a new Phase 9A measurement.

## 2. Current UI inventory and assets worth preserving

| Area | Implemented controls/data | Constraints and reuse value |
| --- | --- | --- |
| App shell | Persian `lang`, root RTL, skip link, top brand/navigation, connection pill | Already no permanent visible sidebar; links mostly jump to page anchors, not distinct views |
| File input | PCM WAV picker/drop, byte-limit guidance, source preview, short/long mode, explicit model selector | Preserve validation, selected file on failure and explicit simulation labels; no MP3/M4A support |
| Recording | Device selection, permission states, actual PCM meter, timer, start/stop, review-first audio, optional auto-transcribe, recording download | Preserve teardown, silence/interruption handling and safe review-first default |
| Live | Start/stop, backend execution label, duration/backlog, editable confirmed textarea, separate tentative text, local rescue, text/metrics downloads | Keep partials separate; final IDs and user edits must remain protected; experimental segmentation limits persist |
| Processing | Uploading/queued/running/cancelling/terminal labels, chunk progress, cooperative cancel, explicit retry | Unknown progress must stay indeterminate; terminal metadata can precede worker/slot release |
| Saved workspace | Session title, metadata, retained original audio, native/custom playback, rate/follow, segment search/edit/selection, full-text disclosure | Original times/raw text immutable; timing can be absent/invalid; no word-level editing clock |
| Drafts | 600 ms debounce, explicit save, revision conflicts, per-job rescue, restore, unload guard, per-field native undo | Reuse shared revision and generation checks; no persistent or cross-field undo history |
| History | Existing bounded job list; title/date/model/status/duration, search and sort, retry/delete, storage disclosure | Search is metadata-only; default 100 loaded jobs; no full-history transcript index or trash |
| Export | Current TXT/JSON; saved aligned edited SRT/VTT; separate originals | Preserve save/timing gates, UTF-8, original cue intervals and explicit whole-text limitations |
| Diagnostics | Warnings/raw/segments/chunks/metrics/model settings | Useful on demand; not the primary writing surface |

The code is plain local HTML/CSS/JavaScript with a loopback Python API and bounded
file persistence. There is no frontend framework or database to replace. Current
CSS provides pine actions, warm neutral surfaces, clear focus rings, local font
fallbacks, consistent SVG symbols, logical spacing and reduced-motion support.
Native textareas, audio controls, tabs and disclosures already carry useful
keyboard behavior. These are assets, not reasons to rebuild the application.

## 3. Ranked UX issues

Severity: **P1** obstructs a core task, recovery or accessibility; **P2** causes
avoidable confusion/friction; **P3** is consistency/maintenance work. No new P0
data-loss defect was demonstrated. Phase 7's engine readiness failure remains a
separate release constraint. Severity is design judgment, not a measured frequency.

| ID / rank | Verified observation and evidence | User consequence | Recommended response — R |
| --- | --- | --- | --- |
| U01 / P1 | **V+P:** `render` calls `filter` on every segment input. With search `سلام`, changing the focused field to `درود` hides its own row in the existing fake-DOM harness. E3/E7; no fresh real-browser edit reproduction claimed. | Editing a found phrase can remove the field mid-task. | Keep the actively edited row visible until blur/explicit search change; retain caret and query; test with real DOM, IME composition and keyboard focus. |
| U02 / P1 | **V:** Server boundary errors carry `job_id`, `recoverable`, `recovery`; the live client displays an error code and does not use these fields to offer recovery. E4. | A stopped user cannot readily distinguish saved audio from completed text or find the recovery job. No audio deletion is inferred. | Persistent recovery summary and explicit separate-job retry using existing job identity; download confirmed text; never promise resume-in-place or CPU fallback. |
| U03 / P1 | **V:** Live entry/help has no explicit experimental/continuous-boundary warning; current `info()` exposes availability/backend but not a complete policy/limitations descriptor. E1/E4; H Phase 7. | Users can infer continuous live reliability from CUDA availability. | Readiness and limits before Start; distinguish backend ready, mic permission, capturing, finalizing and durable save. Add a bounded read-only capability descriptor if needed; never hard-code Turbo/GPU success. |
| U04 / P1 | **V:** First editable text is below the sampled desktop's first screen; save feedback is further below the transcript. Navigation alone consumes192 px on mobile. E5/E6/screenshots. | Listening/editing and save confidence compete with duplicated chrome and metadata. | One compact context header and transport; keep draft state near title; move technical details/help on demand; explicit density targets below. |
| U05 / P1 | **V:** `.storage summary` retains `#BED1C4` from the former dark sidebar on the now-white history section. Computed styles confirm it; calculated contrast≈1.60:1. `.storage .muted` is≈1.68:1 on white. E5/E6/E7. | Useful storage/recovery information is faint. This specific pair fails the normal-text target; no whole-app conformance claim. | Use semantic light-surface text tokens; test each component/state, not only the root palette. |
| U06 / P1 | **V:** Draft conflicts preserve typing and report 409, but resolution is a generic message plus a separate confirmed restore action that replaces local text. E2. | Safe storage exists, but comparing current/saved versions is laborious. No silent overwrite was demonstrated. | Conflict panel with copy/download-current, inspect saved version, explicit restore; retain revision checks and avoid automatic merge. |
| U07 / P2 | **V:** New-input action only adds `show-input`; clicking top `متن و صدا` jumps to `#review` and leaves capture visible. Fresh browser confirmed both new input and old result remain visible. No active top-nav `aria-current` was found. E1/E2/E6. | Navigation suggests a mode switch but behaves like page scrolling; old/new audio context is ambiguous. | Explicit capture/workspace view state, current navigation and return action; never clear current edits/source just to change views. |
| U08 / P2 | **V:** History is permanently in the document with its own400 px scroller; transcript has a65 vh scroller. E1/E5. | History is both far away and always occupying the writing page; nested scroll contexts add work. | One on-demand history dialog/sheet, existing list reused; one principal workspace scroll context. |
| U09 / P2 | **V:** Short recording uses `min(30, max_seconds)` while long-mode control/limit is inside collapsed settings. Fresh record-entry state had long mode off/settings closed. E1/E2/E6. | A time limit can be discovered late. Existing limit-stop retains audio and gives feedback. | Show the actual permitted duration and mode beside Start before permission; preserve current limits and review-first behavior. |
| U10 / P2 | **V:** Copy is inside full-text disclosure; edited TXT/JSON/SRT/VTT are similarly weighted buttons, with originals/raw/timing in multiple disclosures. E1/E2. | Common copy costs an extra disclosure step; source/version choice is diffuse. | Copy directly from context toolbar; one export panel, edited/current versus original clearly separated; JSON under advanced. Preserve hidden-editor clipboard fallback. |
| U11 / P2 | **V:** Segment labels/notes10 px, timestamp buttons11 px; long shortcut paragraph repeats above list. No `@font-face` is bundled; CSS names Vazirmatn then system fallbacks. E3/E5/E6. | Dense information is achieved partly by tiny supporting text while whitespace remains large. Installed font identity is not verified. | Increase functional labels, reduce repeated explanations, establish Persian type scale; evaluate a licensed local font separately. |
| U12 / P2 | **V:** App uses both whole-text and segment editing; a normal full-text input invalidates segment edits for subtitle alignment, and rows revert to original segment text/read-only. Warning/reset are present. E2/E3. | Mode consequences are real but easy to discover only after editing. | Clearly named editing modes and a pre-change explanation; preserve current whole-text edit and export options, never distribute it across times. |
| U13 / P2 | **V+P:** `stamp(59.999)` returns `00:60.00`. Human duration/counts use Persian digits while technical time strings use Latin digits, mostly already isolated. E3/E7. | A displayed clock rollover can look invalid; it is not evidence of corrupted stored timing. | Single rounding-before-decomposition formatter; LTR isolated machine timestamps, Persian human labels; test hour/rollover/unknown cases. |
| U14 / P2 | **V:** Status prose mixes formal/informal Persian; unknown messages/codes can surface through fallback strings. `live-engine` infers fallback wording from any ready-event warning, not a typed fallback reason. E2/E4. | Tone and technical wording vary; future non-fallback warnings could be mislabeled. The latter is a code-path risk, not observed wrong-device execution. | Central Persian status/copy map; device/precision from authoritative fields, typed warning categories, technical codes in details. |
| U15 / P2 | **V:** Source-preview and saved-result audio are distinct players, and custom review play does not coordinate the other element. E1/E2/E3. | Both contexts may be visible after opening new input; potential competing playback. Actual simultaneous audible playback was not tested. | Single active playback owner and clear original-versus-pending-source labels; pause other player when context changes. |
| U16 / P3 | **V:** Root radii18/10 px coexist with Phase 8's3/4/6 px and older11/12 px capture/export treatments; dead sidebar/hero rules remain before overrides. E5. | Components lack a deliberate density/shape system; changes depend on cascade order. | Semantic tokens and incremental component consolidation; remove only proven dead styles after visual regression. |

### Accessibility interpretation

For the targeted future AA baseline, normal text needs 4.5:1 contrast and qualifying
large text 3:1; inactive controls have exceptions. The current root muted/white pair
is≈5.01:1 and primary/white≈6.27:1, so the entire palette is not defective.
The storage pair is the verified problem. [W3C contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html).

Use 44×44 CSS px as the **product** target for main touch controls. WCAG2.2 AA's
minimum is 24×24 with defined exceptions/spacing alternatives; 44 px is not being
presented as its universal AA requirement. Existing buttons already have 44 px
minimum height; assess complete hit areas and labels, not checkbox glyphs alone.
[W3C target-size guidance](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).

Future sticky transports/sheets must not hide focused controls. Test focus with
mobile keyboards, zoom and browser chrome; a sticky design is a recommendation,
not evidence of an existing focus-obscuring violation.
[W3C focus guidance](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html).

## 4. Recommended information architecture — R

Two task views share one app shell; utilities open only when requested:

```text
PersianASR
├── متن و صدا — selected saved session / useful no-session state
│   ├── Title + save state + Copy + Export
│   ├── Original-audio transport + segment search
│   └── Editable transcript; optional full-text mode with alignment warning
├── گفتار تازه — capture view, retains the previous workspace in memory
│   ├── بارگذاری فایل
│   ├── ضبط و بازبینی
│   └── زنده · آزمایشی
├── گفتارهای پیشین — on-demand history dialog/sheet
├── تنظیمات — on-demand processing/capture panel
└── اطلاعات این گفتار — metadata, raw output, timing, warnings, recovery/management
```

No dashboard, permanent sidebar, project system, account, cloud sync, new database,
waveform decoration or invented confidence score. Export is a session action, not
a top-level destination. Metrics/diagnostics belong in details, not primary live UI.

Navigation contract:

1. Top navigation shows current task using text plus `aria-current`. Keep the brand
   link, two task entries and history/settings utilities; one clear primary action.
2. Switching views does not stop capture, discard drafts, reset selected source or
   reload a model. An active capture always retains visible Stop/status access.
3. Opening history returns focus to its trigger when closed. Selecting a session
   restores the existing draft/job and closes the panel. Do not replace the store
   or create another history collection. Editing stays completed-job-only.
4. Preserve existing busy/cancelling/worker-release gates. Never make disabled
   controls appear actionable while another job owns the slot.
5. Optional future hash links can encode only view/job ID, never transcript, token
   or audio data. Deep-link parsing must use existing job validation and explicit
   not-found states; no router/framework rewrite is required.
6. Use a small view/panel adapter around current controllers. Keep job state,
   draft state, capture state, playback state and panel state separate: closing a
   panel is not completing a job, and HTTP connection is not model readiness.

## 5. Screen hierarchy and interaction contracts — R

| Surface | Primary hierarchy/action | Essential alternative states and behavior |
| --- | --- | --- |
| No session | Compact purpose heading; new audio or open history | No hero illustration/empty dashboard; one clear next action; disabled live remains explained |
| File capture | WAV source and duration/limits → preview → convert | Invalid/unsupported/oversize, >short limit, digital silence, busy, upload failure; previous source retained; no format support invented |
| Record/review | Device + actual time limit → Record → signal/timer/Stop → listen → Convert | Permission pending/denied, no signal, device loss, encoding failure, limit stop; cancel permission cleanly; automatic conversion stays opt-in |
| Live experimental | Readiness/limit note → Start → confirmed text, separately labeled tentative tail, persistent Stop | Connecting versus permission versus capturing versus finalizing; no signal, backpressure, disconnect, boundary failure; saved input and incomplete transcript distinguished |
| Processing | Selected source/context + truthful status + cooperative Cancel | Unknown load progress stays indeterminate; chunk counts only when provided; terminal state does not imply worker slot already released |
| Saved editing | Title/save state → transport/search → transcript → secondary details | Selected/playing/modified/unsafe rows distinct; loading/unavailable audio; zero/missing/overlapping times; whole-text unaligned mode; save conflict/offline recovery |
| History sheet | Search → sort → rows → open | Empty history, no match, unreadable record warning, failed/interrupted job, storage limit; metadata-only search labeled accurately |
| Export sheet | Version → format → availability reason → Download | Current edited versus original; pending/conflicted save, missing timing, whole-text edits, download error; offer TXT when subtitles unavailable |
| Information/settings | Model, duration/dates, warnings, raw/timing, advanced controls | Technical information stays inspectable; deletion at bottom with session-specific confirmation; no implied trash/undo for permanent delete |

### Workspace and playback

Aim for first editable text by document Y ≤ 320 px at 1366×768, and ≤ 380 px at 390×844
for the same ordinary fixture. These are **new design acceptance targets**, not
achieved measurements. Do not meet them by shrinking text or hiding save errors.

Use one compact title/status row, one coordinated transport and search row. Keep
timeline seeking accessible with native or equivalently tested controls; a native
player plus another full-size player-looking toolbar should not dominate the page.
Start by consolidating surrounding chrome, not reimplementing the audio engine.

Keep session save state visible beside the title while scrolling. Show estimated
segment timing once above the list; repeat notes only for exceptional rows.
Reading width should be about60–78 characters as a starting hypothesis for Persian
usability tests, not a forced narrow card on wide screens. Use the remaining grid
for time gutter/search controls. A content rule, not a box, separates utterances.

Selection is a stable border/label; playback adds a light tint and textual state;
keyboard focus remains a separate visible outline. No word highlighting without
trustworthy alignment. Auto-follow is explicit and never steals the caret, hides
the searched active edit or shifts the page while typing.

### Recording and live

Use named modes so `ضبط و بازبینی` cannot be confused with `زنده · آزمایشی`.
Show the actual configured limit before permission. Use the existing real meter,
not a generated waveform. Stop is a normal capture action, not the same visual
language as permanent deletion. Do not add Pause recording until supported.

Confirmed content: label `تأییدشده · قابل ویرایش`, stable dark text. Tentative tail:
label `موقت · ممکن است تغییر کند`, bounded warm-neutral area and a distinct rule.
Never communicate finality solely through color or fade text below readable contrast.
Late previews may revise only uncommitted content; preserve the existing event
identity rules and manual edits. At completion, link to the persisted session only
after the existing saved job is available; model finals and user edits stay separate.

For boundary failure, proposed copy is `گفتار زنده متوقف شد. صوت دریافت‌شده حفظ شده؛
متن هنوز کامل نیست.` Show a job-linked `پردازش دوبارهٔ صوت ذخیره‌شده` action only
when the existing failed-job retry contract permits it. This creates a separate
job; it is not an automatic retry, seamless resume or change to CPU. Do not offer
failed-job audio download as an already available feature: the current review-audio
route requires completion. Adding a bounded recovery-audio route would be a separate
reviewed API task if later needed.

### Save, conflict and export

Keep editing modes explicit: `ویرایش بخش‌ها` versus `متن یکپارچه`. Before changing
from aligned segment edits, explain that arbitrary whole-text changes cannot be
assigned safe cue timing. Preserve original result and current text; confirmed
reset/restore must name what is being replaced and offer copy/download-current.

Save states: loading, clean, changed locally, saving, saved with actual timestamp,
offline/failed, conflict. Never display `ذخیره شد` based only on browser rescue.
Keep local rescue and unload guards in effect for title and segment changes alike.

Export defaults to current edited TXT as a proposed product choice; retain originals
and JSON under clearly named options. Subtitle actions remain disabled with a
specific adjacent reason, not a tooltip alone. Save-first still applies; export
must not claim to include a newer edit typed during the save. Keep raw intervals,
UTF-8, ordering, positive durations and complete-coverage gates intact.

## 6. Swiss Editorial system proposal — R

Direction: a precise Persian transcription desk. Warm paper, pine ink/actions,
strong alignment, restrained rules and typographic hierarchy. The transcript is
the main content. No gradient hero, analytics tiles, floating ornamental waves,
glass panels or rounded cards around every utterance.

### Tokens and density

| Role | Proposed contract | Existing foundation |
| --- | --- | --- |
| Canvas / paper | `#F6F7F3` / `#FFFFFF` | Retain existing background/surface |
| Text / secondary | `#243B33` / `#53665C`; secondary text on canvas≈5.70:1 | Existing ink retained; root muted may remain where measured to pass |
| Action / active wash | `#256C54` / `#EDF5EF`; action text white≈6.27:1 | Existing pine/soft green |
| Subtle rule / control edge | `#E3E9E1` for decorative divisions; `#78867D` for necessary light-surface control edges, ≈3.81:1 on white | Distinguish decorative line from control identity; validate actual states |
| Warning / danger | Reuse `#805B1D` and `#AA3E46` with text/icon and tested light surfaces | Existing semantic colors; Stop is not permanent-delete styling |
| Shape / depth |2 px editorial markers,4 px controls,8 px overlays; no content-card shadow | Consolidate existing3/4/6/11/12/18 px treatments |
| Spacing |4,8,12,16,24,32 px; compact controls without tiny hit targets | Replace scattered per-component values incrementally |
| Focus | Visible3 px outline with offset; independent of selected/playing states | Preserve existing `:focus-visible`; test overlays/forced colors |
| Motion | Short120–160 ms state transitions; reduced-motion override; no decorative recording animation | Existing reduced-motion rules and real meter |

These are role tokens, not final brand approval or exhaustive color certification.
Use CSS variables for components; retire legacy overrides only after matching
screens/states are checked. Do not add a dark theme in this milestone.

### Persian typography and bidi

- Session title 24/32 px desktop, 22/30 px mobile; page purpose 28/38 when no session.
- Transcript18/34 desktop and 18/32 mobile; interface labels 14/22; secondary
  information 12/20. Avoid 10 px functional labels. These are testable proposals.
- Use current local font stack initially. Assess a properly licensed locally
  bundled Persian font, such as the already named Vazirmatn, as a separate asset
  decision; do not assume the installed font, download it now or use a CDN.
- Root and prose remain RTL; isolate Latin IDs/model names and machine times with
  `bdi`/LTR. Use tabular digits for machine times. Human counts/durations use Persian
  locale; rounding occurs before time decomposition. Preserve ZWNJ and mixed Persian,
  Latin, punctuation, numbers and multiline editing; no text normalization on edit.
- Use logical spacing/borders and intentional control order, not mirrored playback
  semantics by accident. Screen-reader order must follow the task, not CSS placement.
- Use formal, concise Persian consistently: `انتخاب کنید`, `ذخیره نشد`, `در حال تکمیل`.
  Technical codes remain available in details, with an understandable next action.

### Responsive and accessible shell

Desktop≥1200 px: 64 px top shell; compact session context; central flexible editing
grid with time gutter. Optional information panel may use 320 px only when requested
and when sufficient reading width remains. It is never a permanent sidebar.

Tablet768–1199 px: single main workspace; requested panels overlay rather than
crushing the transcript. Mobile<768 px: aim for 56 px shell with compact brand and
labeled/accessible utility actions; session context may use a second compact row.
History/export/settings become one-at-a-time full-width sheets. Do not reproduce
the existing192 px navigation block. At320 px, use an accessible overflow menu for
utilities rather than fitting every text link in multiple rows.

Use native dialog semantics or an equivalently tested implementation: accessible
name, initial focus, Escape closes panel, focus return and modal background isolation.
Non-modal desktop inspectors must not trap focus. Closing a panel never stops an
active recording implicitly. Verify touch targets,200% text/zoom and narrow reflow,
on-screen keyboard/safe-area behavior, focus visibility and forced colors.
Do not intercept text-editing arrows/Home/End or global Space while typing; preserve
native undo/redo. Announce state changes, not every audio clock tick or partial token.

## 7. Component reuse and engineering boundary

| Reuse | Proposed presentation change | Contract/tests to preserve |
| --- | --- | --- |
| `studio.html`, SVG symbols, CSS tokens | Shell/context bar and task hierarchy | RTL, unique IDs/labels, skip link, focus and responsive checks |
| `StudioRecorder`, worklet, callbacks | Compact record/review surface with explicit limits | Device choice, signal meter, permission cancellation, teardown, no auto-submit after interruption |
| `StudioLive` / live UI adapter | Readiness/partial/final/recovery presentation | Sequence/identity, immutable finals, local rescue, backpressure, disconnect and fallback restrictions |
| `StudioWorkspace` / original audio | Coordinated compact transport and time gutter | Seek/rate/highlight, missing times, focus-safe search, raw/time immutability |
| `StudioDrafts` | Context save indicator and conflict panel | Same revision/generation/cache semantics; retain title and segment payloads |
| Existing history/info API | One dialog/sheet with list rows | Same jobs/search scope/storage limits; no duplicate store or silent deletion |
| Existing TXT/JSON and subtitle routes | Export sheet with explicit version | Save-first, server timing validation, failed-download feedback, UTF-8 and correct cue ordering |
| Disclosures/warnings/settings | Requested information panel | Technical evidence retained; no invented confidence, progress, backend or readiness |

Prefer an additive vanilla-JS view/panel controller with clear mount/bind ownership.
Move or restyle existing elements while keeping IDs where practical; if bindings
change, update the corresponding UI tests in the same increment. Do not replace
working controllers with Stitch-generated event logic. No framework, database,
ASR architecture, CUDA library, model or VAD/segmentation tuning is justified by this
audit. A future capability descriptor must expose actual server state without
letting a UI toggle enable global GPU or alter production defaults.

## 8. Screen-by-screen priorities and Codex roadmap — R

Each increment must be independently reviewable and reversible. The order is a
dependency plan, not a time estimate or authorization to implement during Phase 9A.

| Increment | Scope/files likely involved | Exit criteria |
| --- | --- | --- |
| 9B-1 — interaction safeguards | U01/U13; `workspace.js` and workspace tests | Focused edited search result stays visible; caret/IME preserved ; 59.999/3599.999 rollover and unknown time tests pass; no timestamp mutation |
| 9B-2 — recovery and state copy | U02/U03/U06/U09/U14; live UI adapter, draft view, optionally bounded read-only capability metadata | Error fixture links the correct saved job; retry is explicit/separate; all limits/states truthful; current draft survives conflict/offline/save race; no CPU fallback or default change |
| 9B-3 — tokens and shell | U04/U05/U07/U11/U16; CSS/HTML and small view adapter | Two clear task views, compact active navigation, measured contrast, no old-source ambiguity, no permanent sidebar; before/after screenshots and first-editor targets checked |
| 9B-4 — saved workspace | U04/U10/U12/U15; workspace/audio/header composition | One active playback owner; Copy direct with failure fallback; visible save/conflict state; aligned/full-text modes safe; native undo/caret preserved |
| 9B-5 — on-demand utilities | U08/U10; reuse history, details, export APIs | Exactly one history collection; modal focus/return/Escape, empty/error states, original/edited export distinction and disabled reasons work on mobile/desktop |
| 9B-6 — responsive/AT acceptance | All screens and states |1366×768,1440×900,1024×768,768×1024,390×844,320×640; zoom/keyboard/forced-color/IME checks; real screen-reader and long editing-session review documented |

For each increment: retain starting-source hashes of configs/engine files, capture
the relevant old/new fixture, run affected JS/Python tests, and check packaged local
assets when adding modules. At the integrated release candidate, run the entire
ordinary Python/JavaScript suites and appropriate native smoke checks; rerun live
browser/device acceptance if capture adapters or lifecycle wiring changed. Never
substitute a backend replay for a browser-microphone test. Keep Phase 7 reliability
gates separate from workspace acceptance.

Fixtures must include: no session, saved aligned text, missing/zero/overlapping
timing, unaligned whole-text edit, long/repeated Persian mixed-script text, dirty
title, offline/409 conflict, failed job, exhausted storage, permission pending/
denied, silence/device disconnect, live partial/final revision, boundary failure,
queue backpressure, finalizing and delayed worker release. Synthetic states must
be labeled as fixtures, not new real CUDA or microphone evidence.

Release the view changes only when an edited/reopened session and supported
subtitle export preserve original audio/time/result provenance. No new visual
treatment is accepted if it weakens these behaviors. Keep edits in small diffs;
rollback a view increment without reverting the existing dirty checkout.

## 9. Suggested Stitch prompts — not submitted

Use synthetic copy only. Do not upload recordings, private transcripts, local tokens,
logs or personal screenshots to an external design service. These prompts describe
future mockups; generated UI is visual reference, not implementation or acceptance
evidence. Request editable frames, token values and state variants rather than a
new backend/framework.

### Shared foundation prompt

```text
Design PersianASR Studio, a local Persian transcript editing application, in a
Swiss Editorial direction. All prose and editing are Persian RTL. Use warm paper
#F6F7F3, white editing surface, pine #256C54, ink #243B33, strong Persian typography,
structured rules and compact spacing. No permanent sidebar, dashboard tiles,
gradients, glass, hero illustration, decorative waveform, fabricated confidence
or word-level timing. Top task navigation: «متن و صدا» and «گفتار تازه». History,
settings and export appear only on demand. Design desktop 1366×768/1440×900 and
mobile 390×844/320×640. Maintain readable 18px transcript text and accessible controls.
Use synthetic Persian text: «امروز دربارهٔ برنامهٔ کار گفت‌وگو می‌کنیم.»
Label all sample content as design data. Preserve original-versus-edited text,
approximate segment timing, explicit save state and experimental live limitations.
Deliver annotated frames and token/component specifications; do not invent APIs.
```

### A. Saved editing workspace

```text
Apply the shared foundation. Show «گفت‌وگوی نمونه» as the editable session title,
«ذخیره شد · ۱۴:۳۲», Copy and one Export action. One compact audio transport with
speed, follow toggle and segment search. Place the first editable segment within
the top 320px of the desktop document and 380px on mobile; do not shrink typography.
Show four ruled utterances with LTR time gutters. Distinguish selected, playing,
keyboard-focused and unsafe-time rows without color alone. Add separate variants
for missing timing, pending save, offline save,409 conflict and a preserved unaligned
whole-text draft. No word highlights or invented timing. Technical metadata is in
an on-demand information panel. Show a state with the mobile keyboard open.
```

### B. Capture and experimental live

```text
Apply the shared foundation. «گفتار تازه» contains modes «بارگذاری فایل»,
«ضبط و بازبینی», «زنده · آزمایشی». File mode supports PCM WAV only. Recording shows
device, actual configured limit, real-signal meter placeholder, Record/Stop then
review-before-convert; auto-convert unchecked. Live has «تأییدشده · قابل ویرایش»
and a clearly separate «موقت · ممکن است تغییر کند» region, persistent Stop and
truthful finalizing/saving state. Show variants for permission denied, no signal,
model unavailable and boundary failure with saved audio/incomplete transcript plus
explicit separate-job retry. Do not imply continuous gapless reliability or add
Pause recording, automatic fallback or unimplemented audio-download actions.
```

### C. History and export utilities

```text
Apply the shared foundation. History opens as a named dialog on desktop and a
full-width mobile sheet, never a permanent sidebar or duplicate page section.
Use dense rows with title, date, duration, status and model; metadata search and
sort. Show empty/no-match, failed/interrupted and storage-limit variants. Preserve
editing behind the dialog. Export is a separate on-demand sheet: current edited
version versus original model output; TXT primary, valid SRT/WebVTT available,
JSON advanced. Include disabled subtitle timing/whole-text/save-conflict states
with a readable reason and TXT alternative. Annotate focus entry/return, Escape,
keyboard order and 44px main touch targets. Permanent deletion must be explicit.
```

Handoff review: reject attractive frames that omit error/partial/final/conflict
states, hide active Stop, invent word alignment, or require changing engine defaults.
Codex should extract approved layout/tokens/components and adapt the existing
controllers rather than replace them with generated application code.

## 10. Completion and next decision

Phase 9A delivers this specification and local evidence only. Fresh checks were
source inspection, desktop/mobile DOM measurements, screenshots, the two isolated
interaction probes and color calculations. Phase 8's 434 ordinary Python, 86 JS and
two native CUDA/VAD passes are **historical baseline**, not tests rerun for this
documentation-only change. Browser/device permission prompts were not opened.

The proposed next milestone is 9B-1/9B-2: fix focused-search behavior and recovery/
state presentation before changing the broader shell. Then implement the editorial
system in the scoped order above. No frontend redesign, engine/configuration edit,
commit, staging or external Stitch submission is part of this audit.
