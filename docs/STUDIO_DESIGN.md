# Studio visual refresh — 2026-10-24

**Current update, 2026-11-03:** Phase8 replaces the permanent sidebar with top navigation and integrates the existing history, audio player and native editors into the editorial transcript workspace. Local palette/icon/type foundations remain. See the [Phase8 report and browser evidence](V0.9.0_TRANSCRIPT_WORKSPACE_PHASE8.md); the dated refresh below is historical.

The Studio uses a Persian-first writing-workspace design: a deep pine sidebar,
warm light canvas, white input/review panels, emerald actions and restrained lime accents.
All assets remain local; no font service, image service or new frontend dependency is required.

## Design and interaction

- A custom waveform mark, consistent SVG icons and a decorative voice-to-document illustration
  establish the visual identity. Decorative waves do not represent captured audio or live inference.
- Input and review have distinct headings, icons and controls. Technical settings and original
  model outputs remain in disclosures. Real microphone metering remains separate from decoration.
- The three-step indicator reflects input, preparation/processing and completed review, with
  `aria-current="step"` on the active step.
- The editor adds a copy action. It copies the current edited text, retains the simulated-output
  disclaimer when relevant, and selects the editor with guidance if clipboard access fails.
- Native audio playback, review-first recording, WAV validation, cancellation, history, drafts
  and export semantics are preserved.
- Small screens stack the work panels and put history below the workspace, with a history link
  in the header. Short desktop layouts use a compact introduction and upload panel.
- Focus outlines, keyboard-operable tabs, skip navigation, live status messages, reduced-motion
  preferences and forced-color active-state borders are supported.

## Validation

- JavaScript syntax check passed.
- Recorder, draft and interface suites: **56 passed**. New coverage checks edited-text copy,
  simulated-output labeling, unavailable/rejected clipboard fallback and workflow-step transitions.
- Studio HTTP integration and launcher suites: **62 passed**. Local socket tests required
  execution outside the restricted process environment, with temporary files inside the workspace.
- Browser checks used the real local Studio server with existing model configuration. A generated
  one-second tone was submitted to the explicitly simulated backend; no model inference was needed.
  File selection, input preview, result/audio review, editing, copy and draft saving were verified.
- Confirmed copied text retained its simulation disclaimer and that reopening the history restored
  the saved edit. Record-tab controls and settings navigation were checked without requesting
  microphone permission.
- Result/editor layouts checked at 1440×900, 1280×720, 1024×768, 768×1024, 390×844 and 320×640.
  Document width equaled available width at each size, with no horizontal overflow. Desktop
  and mobile screens were visually inspected.

Physical microphone capture and fresh Whisper accuracy/inference acceptance were not repeated
for this visual refresh. Existing independent-device acceptance requirements still apply.

Changed product files: `src/persianasr/studio.html`, `studio.css` and `studio.js`.
Targeted regression coverage is in `tests/studio_recorder.test.cjs`.
