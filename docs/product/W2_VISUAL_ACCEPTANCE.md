# PersianASR W2.4 Visual Acceptance

The captures show the actual local Studio in Chrome 158 on Windows. The viewport sizes were set in Chrome, with device emulation at 390 and 320 pixels. The server used an isolated synthetic Persian session and an actual WAV file. The browser asserted that the page had no horizontal overflow at capture time. The reference uses a different synthetic meeting. Compare layout, hierarchy and behavior across the same viewport rather than individual lines of text. [Reference review](../../design/w2-reference/review.html) · [Production integration](W2_PRODUCTION_INTEGRATION.md)

## Matched viewport comparisons

| Viewport | Actual Studio | W2.0.2 reference | Observed |
|---|---|---|---|
| 1920 × 1080 | [Production](w2-screenshots/studio-1920x1080.png) | [Reference](../../design/w2-reference/screenshots/studio-1920x1080.png) | The decision ledger and inline evidence share a centered, wider 1680 px content area. The contextual heading includes the first recap line and the toolbar has a dedicated recap entry. Source roles and revision metadata replace sample speaker details. |
| 1440 × 900 | [Production](w2-screenshots/studio-1440x900.png) | [Reference](../../design/w2-reference/screenshots/studio-1440x900.png) | Split workspace and selected ledger row remain visible. Larger controls and the third view fit alongside history, edit and review. |
| 1366 × 768 | [Production](w2-screenshots/studio-1366x768.png) | [Reference](../../design/w2-reference/screenshots/studio-1366x768.png) | The two columns remain intact. The inline inspector stays available during report scrolling, and evidence actions can wrap. |
| 1024 × 768 | [Production](w2-screenshots/studio-1024x768.png) | [Reference](../../design/w2-reference/screenshots/studio-1024x768.png) | The ledger fills one column and evidence opens in a modal drawer when selected. Real anchors remain visible in the collapsed timeline. |
| 390 × 844 | [Production](w2-screenshots/studio-390x844.png) | [Reference](../../design/w2-reference/screenshots/studio-390x844.png) | Wrapped actions retain touch targets and the ledger remains primary. The production session switch and global navigation use more height. |
| 320 × 720 | [Production](w2-screenshots/studio-320x720.png) | [Reference](../../design/w2-reference/screenshots/studio-320x720.png) | Controls wrap and no horizontal overflow was observed. The first ledger row starts lower than in the reference and requires scrolling for the full row. |

## States and interaction evidence

| State | Actual Studio capture | Observation |
|---|---|---|
| Multiple references on mobile | [390 × 844](w2-screenshots/drawer-390x844.png) · [Approved drawer](../../design/w2-reference/screenshots/drawer-390x844.png) | Darkened backdrop, bottom drawer, exact quote, reference switching and focus returned to the originating citation on Escape. |
| Executive recap | [1920 × 1080](w2-screenshots/recap-1920x1080.png) | Four persisted recap lines with numbered and timed sources where qualified. |
| Detailed report | [1920 × 1080](w2-screenshots/report-1920x1080.png) · [320 × 720](w2-screenshots/report-320x720.png) · [Long report scrolled](w2-screenshots/report-long-scroll-320x720.png) | Persian and mixed script render within the viewport. The long practice document includes 18 additional grounded notes with text-only evidence. |
| Collapsible timeline | [1920 × 1080](w2-screenshots/timeline-1920x1080.png) | Live media position and evidence marks use the qualified WAV. The expanded timeline includes untimed evidence as text. |
| Historical report | [1920 × 1080](w2-screenshots/history-1920x1080.png) | Read-only revision shows its own evidence and the matching source-version label. |
| Save conflict | [1920 × 1080](w2-screenshots/conflict-1920x1080.png) | Explicit conflict feedback and the still-present local structured form. |
| Changed source | [1920 × 1080](w2-screenshots/stale-1920x1080.png) | Stale report is read-only. The inspector shows the older snapshot and withholds the jump into the current transcript. |
| Missing audio | [1920 × 1080](w2-screenshots/missing-audio-stale-1920x1080.png) | The exact passage stays available and seeking is disabled. |
| Missing report | [1920 × 1080](w2-screenshots/empty-1920x1080.png) | A new simulated ASR job displays the empty-report view. |

The implementation retains Cobalt Precision's navy shell, soft blue selection, bordered ledger, evidence panel and modal drawer. The application header uses real library and session actions. Review is a report-level action. The metadata and timeline omit prototype speaker rosters, per-claim review totals and scripted chapters. These differences follow the W1 API surface. Locally served Vazirmatn and its SIL OFL ship in the wheel. Real hardware and additional browsers remain outside this verification. [Font license](../../src/persianasr/assets/Vazirmatn-OFL.txt)
