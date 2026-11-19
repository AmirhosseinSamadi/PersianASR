# PersianASR Studio — Phase 9B-3 design review

**Date:** 2026-11-04, Asia/Tehran. **Status:** visual exploration complete; awaiting design selection. No production redesign implemented.

**Recommendation: C — Hybrid Editorial.** Its ruled, two-column transcript spread
and pine audio dock give text and listening equal importance. The manuscript has
enough presence to feel like a professional Persian writing surface, while playback
remains accessible during scrolling. It is visibly different from the existing
single stack of session metadata, audio, toolbars and transcript panels.

This recommendation is a design judgment informed by browser review. It is not
user-research evidence, production acceptance, or approval to integrate the design.

## Open and compare

Start with [the local launcher](index.html), or the
[running loopback preview](http://127.0.0.1:8913/index.html) while the preview server
is active. [README.md](README.md) contains the restart command and fixture contract.
All three pages also open directly from disk, with browser-dependent clipboard behavior.

| Direction | HTML preview | Independent layout stylesheet | Desktop 1366×768 | Desktop 1440×900 | Mobile 390×844 |
| --- | --- | --- | --- | --- | --- |
| A — Editorial Desk | [editorial.html](editorial.html) | [editorial.css](editorial.css) | [Screenshot](screenshots/a-editorial-1366x768.jpg) | [Screenshot](screenshots/a-editorial-1440x900.jpg) | [Screenshot](screenshots/a-editorial-390x844.jpg) |
| B — Audio Workstation | [workstation.html](workstation.html) | [workstation.css](workstation.css) | [Screenshot](screenshots/b-workstation-1366x768.jpg) | [Screenshot](screenshots/b-workstation-1440x900.jpg) | [Screenshot](screenshots/b-workstation-390x844.jpg) |
| C — Hybrid Editorial | [hybrid.html](hybrid.html) | [hybrid.css](hybrid.css) | [Screenshot](screenshots/c-hybrid-1366x768.jpg) | [Screenshot](screenshots/c-hybrid-1440x900.jpg) | [Screenshot](screenshots/c-hybrid-390x844.jpg) |

### A — manuscript and marginal time gutter

![Editorial Desk, desktop](screenshots/a-editorial-1366x768.jpg)

### B — audio console and cue sheet

![Audio Workstation, desktop](screenshots/b-workstation-1366x768.jpg)

### C — editorial spread and audio dock

![Hybrid Editorial, desktop](screenshots/c-hybrid-1366x768.jpg)

| A — mobile | B — mobile | C — mobile |
| --- | --- | --- |
| ![Editorial Desk mobile](screenshots/a-editorial-390x844.jpg) | ![Audio Workstation mobile](screenshots/b-workstation-390x844.jpg) | ![Hybrid Editorial mobile](screenshots/c-hybrid-390x844.jpg) |

## Product understanding and boundaries

Read the [Phase 9A audit](../../../docs/design/PHASE9_PRODUCT_UX_AUDIT.md),
[interaction/recovery handoff](../../../docs/design/PHASE9B_INTERACTION_RECOVERY.md),
and the current `studio.html`, `studio.css` and `workspace.js`. Inspected the previous
desktop and mobile editor screenshots under `outputs/ux-audit-phase9a-20261103/`.
The audit's measured first editor position, approximately 905px on desktop,
motivated a compact title/save/action header and removal of duplicate audio chrome.
That number is historical audit evidence; production was not remeasured here.

The core journey is input or record → local processing → listen and navigate →
edit timestamped segments → copy/export → reopen from history. This exploration
concentrates on the saved editing workspace and the two requested utility surfaces.
Capture, processing, errors and recovery are integration constraints, rather than
new working screens in this playground.

Contracts to retain in a later approved integration:

- Plain local HTML/CSS/JS; existing Python API, storage and processing defaults.
- Native editable controls, Persian RTL, ZWNJ, mixed-script text and per-field undo.
- Original audio, original text and model intervals remain immutable. Timing is
  approximate at segment level; invalid/absent/overlapping times cannot imply alignment.
- Preserve focused search results, composition handling, caret and same-job updates.
- Preserve title and segment revision checks, explicit save states, local rescue,
  conflict inspection and explicit confirmed replacement. A browser-only rescue
  never earns a server-saved indicator.
- Keep aligned and whole-text editing distinct. Subtitle export requires valid
  coverage, alignment and a saved revision; original and edited exports remain separate.
- History uses the existing bounded jobs list and metadata search. No duplicate
  session store or full-history transcript index is proposed.
- Capture/Live navigation must retain Stop, pending source and edits. Live stays
  experimental, with the existing continuous-speech warning and recovery path.
  No seamless resume, automatic retry or automatic CPU fallback is implied.

All prototype text, titles, history entries and intervals are synthetic. The only
audio is a locally generated 144-second beep/silence track. B's waveform is labeled
schematic and does not represent that track or real speech. There are no production
imports, API calls, microphone access, inference calls or persistence. Initial save
state explicitly says saving is disabled; edits say they disappear on close.

## Structural differences and tradeoffs

| | A — Editorial Desk | B — Audio Workstation | C — Hybrid Editorial |
| --- | --- | --- | --- |
| Spatial model | Centered 880px manuscript; one continuous reading column; numbered time gutter | Full-width audio console above a cue sheet with number/time/text lanes | Row-major RTL spread, two transcript columns; full-width bottom audio dock |
| Primary task | Read and polish prose | Locate, listen and correct cues | Alternate between writing and listening |
| Reading rhythm | Most comfortable for long paragraphs; 20px text with 42px leading | Broad text lane and 18px text favor scanning; long line lengths on large displays | 19–20px text in moderate-width columns; several cues visible together |
| Audio access | Compact transport above the manuscript; scroll away during long reading | Largest time overview and explicit ±5 controls; top console scrolls away | Play/seek always available in dock; source and selected segment remain named |
| Navigation cost | Time gutter close to each paragraph | Best overview for repeated cue-to-time jumps | Nearby segment timestamps plus persistent transport; no global timeline |
| Principal weakness | Audio controls require returning to the top on long sessions | Audio chrome delays first text on phones; a real waveform would require new work | Pairwise rows can leave white space beside a much longer cue; reading crosses columns |
| Mobile treatment | Single-column manuscript; time strip above each paragraph | Compact console, reduced timeline ticks and stacked cue rows | One column; dock stays available; desktop rate/back controls removed at phone width |
| Implementation effort | Lowest: one document and gutter | Highest: honest waveform generation/loading and long-audio performance need design/engineering | Moderate: CSS grid, shared playback owner, safe dock/viewport handling |

These are different compositions, not color variants. A constrains the reading
measure and treats time as marginalia. B uses the whole width as a time-based cue
instrument. C changes the document into a spread and relocates audio ownership to
a persistent footer. None has a permanent sidebar, dashboard cards, gradients or
decorative imagery.

## Evaluation across the eight requested criteria

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Visual composition | Strong asymmetrical title/folio and calm paper column | Purposeful console/table composition; utilitarian rather than literary | Strongest overall identity: running folio, ruled spread and contrasting dock |
| Transcript readability | Best sustained reading measure | Best dense scanning; widest lines are less comfortable for prose | Balanced readable measure; long unequal cues remain a layout tradeoff |
| Audio workflow | Adequate for occasional reference listening | Strongest cue/time overview; schematic waveform is only an affordance study | Strongest continuous access while editing; controls remain in the first viewport |
| Information hierarchy | Title → text; tools deliberately quiet | Audio → cue → text, reinforced by aligned time lanes | Title → spread → persistent transport; selection shown by rule, timestamp state and label |
| Persian RTL | Root/prose RTL; isolated LTR time gutter | RTL cue order with intentionally LTR audio time axis and transport | RTL row-major DOM order: 1 right, 2 left, then 3 right; phone order remains 1–6 |
| Responsiveness | Good reflow; compact transport wraps at 320px | Reflows to stacked cues; fixed a hidden-controls/min-content waveform defect | Two columns above 1000px, one below; simplified phone dock and page-end clearance |
| Accessibility | Native textareas, labels, skip link, focus and announced search results | Same foundation; timeline receives visible enclosing focus ring and keyboard seek | Same foundation; fixed dock increases keyboard/zoom verification needs |
| Feasibility | Direct reuse of existing segment/draft controllers | Existing transport can be reused; waveform is a separate feature dependency | Existing controllers with new grid/dock presentation and on-demand native dialogs |

### Measured density and reflow

Coordinates are CSS-pixel document positions of the first editable textarea's top,
with an unmodified synthetic fixture. They are not viewport scroll positions or
the exact glyph baseline. See [browser-metrics.json](browser-metrics.json).

| Viewport | A first editor | B first editor | C first editor |
| --- | --- | --- | --- |
| 1366×768 | 294.9px | 309.2px | 309.8px |
| 1440×900 | 322.9px | 309.2px | 327.8px |
| 390×844 | 401.3px | 449.6px | 366.8px |

All three satisfy the approximately 320px desktop target at 1366×768. At 1440px,
A and C add modest manuscript spacing. C brings editable text into view earliest
on phones. A and especially B have a measurable mobile chrome cost; this is a
tradeoff, not a claim that they meet the audit's optional 380px phone aspiration.

No horizontal document overflow appeared in the nine requested views. Additional
768px and 320px inspections found no off-screen buttons/inputs/selects; transcript
widths and column counts are recorded in [responsive-checks.json](responsive-checks.json).
The B waveform initially forced an oversized grid track and hid controls on phones;
explicit zero minimum widths and a constrained timeline fixed it. Tablet cue lanes
and C's one-column breakpoint were adjusted after review.

## Shared visual system and reusable components

The existing pine, ink, semantic warning/error colors and focus treatment are
valuable. This playground gives them a warmer paper context and more disciplined
rules, while avoiding the current mixed legacy radii and duplicate metadata blocks.

| Token | Value / treatment | Role |
| --- | --- | --- |
| `--canvas` | `#F3F1E9` | Warm neutral application ground |
| `--paper` | `#FDFCF7` | Transcript and overlay surface |
| `--ink` | `#243B33` | Main text, major rules, C audio dock |
| `--muted` | `#59665D` | Supporting text on light surfaces |
| `--pine` / `--hover` | `#256C54` / `#19563F` | Primary action and selected time |
| `--wash` | `#E7EEE5` | Selected cue and audio-console field |
| `--rule` / `--edge` | `#D3D6CB` / `#78867D` | Decorative divisions / necessary control boundaries |
| Warning / error | `#805B1D` / `#AA3E46` | Existing semantic colors; dirty edit state uses warning |
| Type | Tahoma, Segoe UI, Arial, sans-serif | Local Persian-capable stack; no font installation/CDN |
| Transcript | 18–20px; approximately 35–42px line height | Comfortable Persian reading without tiny functional text |
| Titles | 22px B; 30px A/C desktop; 23–25px phones | B deliberately prioritizes its audio console |
| Supporting / interface type | Mostly 12px / 14px | Small fixture disclaimers are 10–11px |
| Spacing / rules | Mostly 4/8/12/16/24/32px; 1px divisions, 3px major rule | Precise editorial grid; direction-specific gutters |
| Shape / focus | 2–3px controls; 6px dialogs; 3px outline | Restrained corners and clear keyboard focus |

Palette calculations are in [artifact-verification.json](artifact-verification.json).
Normal ink, secondary text, pine-button text and warning text meet the targeted
4.5:1 contrast in the measured pairs. Required control edges meet 3:1 on the canvas.
Decorative rules and schematic waveforms are not treated as text/control boundaries.
This is a targeted calculation, not a whole-page accessibility conformance claim.

Components worth carrying forward after approval:

1. Compact top shell, inline title/save state and direct copy/export actions.
2. Native textarea segment, isolated machine timestamp, selected/playing/focused states.
3. Search with normalization for matching only, announced count and focused-row protection.
4. One audio owner with play/pause, native range seek, clock and rate control.
5. Native history/export dialogs: named, modal, initial focus, Escape and focus return.
6. Export version/reason language, manual clipboard fallback and adjacent disabled explanation.

The prototype JavaScript demonstrates these affordances with in-memory fixtures.
It must not replace `StudioWorkspace`, `StudioDrafts` or existing orchestration.
An approved implementation should adapt their established state/revision contracts.

## Browser validation and limits

Used the available in-app browser with explicit viewport overrides and JPEG
screenshots. The CSS viewports are exactly the requested sizes, as recorded in the
metrics. The browser capture exports a uniformly reduced raster: 1351×759 for
1366×768, 1425×891 for 1440×900, and 375×811 for 390×844. Filenames describe the
tested CSS viewport; images have not been resized or padded to imply otherwise.
Visually inspected all nine requested compositions, then mobile history and export
overlays. Capture framing, viewport metrics and HTML links/labels are verified by
[verify_artifacts.py](verify_artifacts.py).

| Check | Evidence and result |
| --- | --- |
| Edit/search/selection, all three | [prototype-checks.json](prototype-checks.json): query finds one cue; nonmatching edited cue stays focused/visible; explicit nonmatch yields empty state; second timestamp seeks to 24s; ArrowDown selects the next cue |
| Audio, all three | Actual local tone media reports 144s; play/pause, 1.5× rate, playing cue and native keyboard seek were checked. This proves media state, not speech synchronization or an auditory usability study |
| History dialog, all three | Modal state and initial close-button focus checked; Escape closes and returns focus to history trigger. History rows do not load sessions |
| Clipboard/TXT, all three | [transfer-checks.json](transfer-checks.json): copied synthetic text read back; downloaded UTF-8 TXT read back and matched; subtitle control disabled |
| Persian undo/redo and JSON, C/shared control | [native-edit-json-checks.json](native-edit-json-checks.json): typed Persian suffix, Ctrl+Z removed the last inserted character, redo restored it. Browser automation grouped undo per character. Export JSON retained the edit, fixture marker, six cues and original synthetic intervals |
| Mobile overlays and dock, C | [mobile-dialog-checks.json](mobile-dialog-checks.json): both dialogs fit; last editor focused fully above dock in the tested viewport. [History screenshot](screenshots/c-history-390x844.jpg), [export screenshot](screenshots/c-export-390x844.jpg) |
| Labels and console | All inputs/textareas/selects have accessible labels; no warning/error console messages observed during the main prototype checks |
| Boundary verification | 220 pre-existing source/config/test/docs/root files snapshotted; all remain byte-identical. No production files changed |

Main phone buttons, time selectors and ranges have at least 44px-high targets.
Times are LTR; human counts and segment labels are Persian. Native editable fields
preserve literal text, including ZWNJ and Latin `Studio`; matching normalization
does not rewrite the transcript. Reduced-motion and forced-color rules are present.

Remaining acceptance work belongs to the approved integration phase: physical
phone/on-screen keyboard and safe-area testing, 200% zoom/text scaling, real
screen-reader review, physical Persian IME composition, very long/unequal cues,
long-session fatigue and complete error/offline/conflict/unaligned states. CSS
and native dialog semantics alone do not prove those cases. The clipboard fallback
exists but its failure branch was not forced in this run. No production regression,
GPU, ASR or Live acceptance result is claimed or required by this isolated phase.

## Design decision

Select **C — Hybrid Editorial** for the next design approval discussion. Its
distinctive composition comes from the spread and the audio dock, not added
decoration. It also has the best phone entry position of these explorations and
avoids making a new waveform pipeline a prerequisite for a useful editor.

Retain the C composition as shown. Before integration, validate long unequal cues
and whether row-major two-column reading is comfortable for sustained proofreading.
Use the existing one-column response below 1000px. Confirm dock behavior with a
real mobile keyboard and large text, then bind the existing save/recovery state
machine and export/history contracts. These are future approval conditions, not
authorization to implement them now.

**Stop point:** three browser-previewable prototypes, nine requested screenshots,
two utility-state screenshots, comparative evidence and one recommendation are
delivered. The production UI and all existing uncommitted work are preserved.
