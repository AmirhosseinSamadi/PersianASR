# Canvas Edition · visual review

[Supplied reference next to final browser render](screenshots/reference-comparison.png) · [Final master at 1440 × 900](screenshots/01-workspace-1440x900.png)

## Reading the reference

The supplied image shows a compact desktop window containing a warm toolbar, an illustrated canvas, an inset document cover and a narrow inspector. Approximately 21% of the inner window width belongs to the inspector. The document occupies about 80% of the remaining canvas. The controls visually recede behind the page. These are estimates from the supplied image, whose raster also includes an outer presentation margin.

Canvas Edition retains that hierarchy. At 1440 px, its 286 px inspector uses about 20% of the window, and its 875 px document uses about 76% of the remaining canvas. The toolbar is 52 px high. The main cover is deliberately panoramic, so the first Persian summary and one source quotation remain visible at laptop height. PersianASR’s own identity comes from the garden print, the paper-textured backgrounds, Persian type, ink-green controls and source interactions. The comparison preserves both pictures at native resolution. Their window dimensions differ.

## Three refinements after the first working render

| Pass | Observation at actual browser size | Change and resulting view |
|---|---|---|
| 1 · Page proportions | The first 820 px sheet left wide gutters, and the document heading and cover had different right margins. The title competed with the artwork. [Initial capture](qa/pass1-1440.png) | Widened the sheet to 875 px at 1440, aligned the cover and text, reduced the main desktop heading from 34 to 31 px, and added small overlapping initials to the participant entry point. The canvas now fits the viewport independently of the long document. [Re-render](qa/pass2-1440.png) |
| 2 · Inspector rhythm | The five equally sized miniatures made the second row look unfinished. Their art occupied too little space to distinguish the themes. | Set two larger previews above three smaller ones. Each shows canvas, inset cover, sheet and lines of type. An outlined edge and a check identify the selection, including in dark appearance. [Re-render](qa/pass3-1440.png) |
| 3 · Color and reading hierarchy | Full-size review of the cooler presets revealed a tonal-mapping error that posterized the background. The quotation fill also carried too much visual weight. | Rebuilt all four alternate palettes with continuous tone interpolation, softened the quotation tint and rule, raised its speaker label to 13 px, and emphasized the tree-preservation condition in the summary. Tightened inspector spacing on short desktop screens. [Final master](screenshots/01-workspace-1440x900.png) · [Botanical](screenshots/02-botanical.png) · [Midnight](screenshots/06-dark.png) |

## Responsive and interaction judgments

At **1366 × 768** the page shows the cover, metadata, summary and quotation. The inspector scrolls independently for the last options. At **1440 × 900** its five theme choices and reading controls fit together. At **1920 × 1080** the page is capped at 970 px to preserve readable line lengths. That choice leaves noticeably more painted canvas at the sides.

At **390 × 844**, the page opens with the inspector closed. The image becomes shorter, metadata wraps and the document remains horizontally contained. The inspector opens as a single temporary sheet. On desktop, inline correction keeps the evidence visible alongside the field being edited. On mobile, the editor repeats the source quotation immediately above Save.

## Remaining weaknesses

- The cover establishes the meeting’s subject quickly, but occupies a substantial portion of the first laptop viewport. The cover switch gives frequent reviewers a denser starting point.
- The evidence panel is well suited to the two brief excerpts in this meeting. Longer exchanges and overlapping speakers would require more scrolling, particularly on mobile.
- The local narration is brief and approximate. It demonstrates time binding and playback, while natural Persian speech quality remains unassessed.
- The inspector’s tighter metadata is legible in the captured renders. Screen-reader use, extended reading comfort, real multi-hour transcripts and user preference still need independent testing.

The browser checks establish that the controls work. The supplied images and the runnable screen are the material for the owner’s visual decision.

