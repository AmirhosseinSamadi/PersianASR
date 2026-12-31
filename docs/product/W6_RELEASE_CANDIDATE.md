# W6 · Version 1.0 release candidate review

14 December 2026 · **Hold RC1.** Keep Studio 0.9.0 within the single-user offline Windows pilot. No release, tag, model acquisition, configuration update, schema migration or new extraction permission.

[Acceptance receipt](W6_ACCEPTANCE.json) · [Persian quick start](W6_QUICKSTART.fa.md) · [Windows installation, recovery and license inventory](W6_WINDOWS.md)

## Freeze and release notes

Initial main HEAD 37e356e65f39590549fb28d7b8e41a55ebadb284 had 29 modified tracked paths and 41,421 untracked paths, no staged changes. This checkout cannot be reproduced from HEAD alone. [Baseline](w6/baseline.json) records the NUL-delimited Git porcelain SHA-256, staged index listing digest and 364 selected source, test, script, configuration, lock and acceptance hashes. The local raw listing is .test-temp/w6-initial-status.bin. Keep it private. Git-ignored data and unrelated untracked file contents were not inventoried. [Delta](w6/delta.json) records final hashes for the three product JS files, browser harness and two new verification scripts. Rechecked the selected inputs after the fix. No prior acceptance record changed. Build from an audited allowlist, never ship the working tree.

| Baseline | Preserved constraint |
|---|---|
| P5_PRODUCT_COMPLETION.md and P5_ACCEPTANCE.json | Assisted workflow, immutable selected exports, independent library metadata, 944 Python and 139 JS reference |
| P2_CANVAS_ACCEPTANCE.json | Saffron & Iris, document layout, inspector, classic fallback and retained history |
| P3_SPEAKER_INTELLIGENCE_ACCEPTANCE.json and P3_1_ACCEPTANCE.json | Speaker overlays, synthetic-only quality evidence, sequential CPU/GPU model lifecycle, source timestamps |
| P4_ACCEPTANCE.json | Local meeting isolation and exact authorized quotes. P5 still has incomplete coverage on questions 17, 19 and 47 |
| W1_1_ACCEPTANCE.json and W3_6_ACCEPTANCE.json | Review events and authorship, immutable snapshots, separate reviewed composition, stale versions |
| W3_9_ACCEPTANCE.json | Neither model selected. Qwen3-4B guarded C1 cycle 2 retained, Qwen3.5 remains installed for experiments only |

P5's HTTP 404 came from automatic approval review before a browser process started. W6 successfully launched Chrome. No evidence supports a missing Studio route. Upstream cause beyond that response is unknown.

The alias appeared in the library and on direct reload without changing the source fingerprint. Creating a finding first left the new report without a title even when an alias existed. Canvas now uses the alias on a current untitled draft and suggests it in the existing editable metadata form. Explicit report titles take precedence. Only a user save persists the proposed title. Historical and reviewed reports receive no retrospective title. Existing export semantics remain unchanged. No design reset.

## Acceptance evidence

- [Default regression](w6/python.txt) passed 944 with 11 deselected by pyproject.toml. [Complementary selection](w6/extra.txt) passed seven, skipped the CUDA and real Persian audio tests without approved input and both FFmpeg/ffprobe tests without binaries. The partition accounts for 955 collected Python tests, 951 passed and four skipped. Python suite ran before the final JS-only title correction. [JavaScript](w6/js.txt) passed all 139 after it. No collection drift from P5. Websockets 15.0.1 present. pip check, small-cpu [preflight](w6/preflight.txt) and Ruff on new scripts passed.
- A new small-cpu synthetic browser attempt failed the 2 GiB available RAM gate. Two admission attempts lacked headroom. Once admitted, the sampled system minimum reached 1,985,781,760 bytes and Studio stopped. Peak sampled process working set was 1,048,633,344 bytes. [Native attempt](w6/operator.log) records this failure. The harness waited for a transcript after the server closed. A startup check alone cannot guarantee sustained headroom. No lower reserve, model switch or success credit for that attempt. Investigate memory and commit headroom under controlled idle conditions before repeating.
- [Browser receipt](w6/reopen/browser-run.json) covers the separate replay of retained P5 synthetic native output. Set W6_CANVAS=1 and W6_OPERATOR_STORE to the original isolated P5 operator test root with its sentinel and matching job, use the installed PERSIANASR_SPEAKER_BUNDLE and run node scripts/accept_p2_canvas.cjs after scripts/w6_print.py. It verifies the garden WAV against the authored fixture, copies only six source/job files into a fresh store and leaves original reports alone. The fixture is local and excluded from distribution. Use a newly prepared equivalent synthetic store if that private test root expires. The initial click missed attachment. The harness now centers the control and checks the evidence row before submitting. Final run verified alias, playback, evidence, human correction, coverage, finalization, reviewed composition, export, library search, historical read-only selection, restart, exact Markdown recovery and classic fallback. No fresh ASR, diarization or LLM result is claimed from replay.
- Inspected [1366](w6/reopen/document-1366x768.png), [1440](w6/reopen/alias-library-1440x900.png), [1920](w6/reopen/document-1920x1080.png) and [390](w6/reopen/document-390x844.png) captures. The Persian title fits the tested screens. Compact cover on the laptop, desktop inspector and collapsed mobile inspector retain the existing hierarchy. Mobile is emulation. [Reopened alias](w6/reopen/alias-reopened-1440x900.png) and [restored report](w6/reopen/recovered-report-1440x900.png) cover different points in the workflow.
- scripts/w6_print.py validated frozen P5 hashes, RTL Word markup, Tahoma, PAGE, report 3, composition 2, text 1, owner, deadline, condition and references. Inspected both pages of [evidence PDF](p5-product/evidence.pdf), [Word rendering](p5-product/word-render.pdf) and the two single-page registers. [36-row layout fixture](w6/pagination.docx) used the existing renderers directly, with no factual regeneration. Inspected every page in [Chromium](w6/reopen/pagination.pdf) and [Word](w6/word-pages.pdf). Repeated headings, consecutive rows 1–36, end marker and footers held across four versus three pages. Pagination depends on fonts, paper, margins, scale and browser support for page counters. CDP used the print HTML with local fonts. Native print-dialog choices, pathological single rows taller than a page and natural long reports remain unqualified. The separate W6 [reviewed report](w6/reopen/reviewed-report.fa.md) is report 5, text 0, composition 2.

## Explicit AI draft proposal · approval required

The ordinary path allows human entry and review. studio_meeting_service.py checks both generation policy and provider configuration. studio_analysis_worker.py has an internal native entry and a separate simulated replay entry. Its history check rejects reviewed legacy/current reports and existing Report11. These protections remain in force. P4 contextual selection grants no extraction permission.

1. After separate policy and semantic approval only, expose «درخواست پیش‌نویس آزمایشی» for a current, fully aligned authorized source with no prior canonical or legacy report. A disabled server policy denies direct requests too. Never trigger on import, opening a meeting, retry or startup.
2. Confirm one local attempt with an explanation of possible omissions, model mistakes, resource cost and required review. Bind a unique attempt to job, transcript, draft revision, fingerprint, report head and pinned provider. Refuse stale, historical, dirty or concurrent work. Never accept caller-supplied providers or filesystem paths.
3. Reuse ControlledAnalysisWorker and the frozen guarded pipeline only after validating their adapter and review projection. Hold the exclusive resource lease, unload ASR first, block competing inference, keep GPU and RAM limits, timeouts, cancellation and owned-process cleanup. No fallback to unguarded prose.
4. Require authorized exact region IDs and quotes for claims and qualifiers, keep conditions, ambiguity, conflicts, unknown owners and deadlines. Drop unsupported claims. Preserve machine origin, model/configuration fingerprint and human replacement links. Never upgrade older unknown provenance. Recheck all bindings before atomic append. On cancellation, drift or invalid results leave prior records untouched.
5. Present «پیشنهاد هوش مصنوعی · بازبینی نشده» separately. Require a disposition for every suggestion, source coverage and explicit report review followed by independent composition review. Rejected findings cannot enter approved projections. Existing reports use the current manual version flow. Regeneration over Report11 would need a further reviewed design. Never unlock reviewed overwrite.
6. Before activation require negative endpoint, stale-write, competing job, rejection, evidence, cancellation, crash/restart and historical export tests, independent semantic evaluation and written approval. No activation implemented in W6.

## Real-world plan and blockers

[W4/W5 intake](W4_W5_AUDIO_MANIFEST.json) contains zero eligible recordings. No new authorization or independent reviewer was supplied. Keep [review forms](W4_W5_PERSIAN_REVIEW_PACKET.fa.md) blank until admission. No natural speech was processed. Before any run record consent scope, retention, pseudonymous case ID, hash, duration, channels, speakers, noise and overlap. Freeze independent Persian references and scoring before inspecting output.

| Priority | Blocker | Exit evidence |
|---|---|---|
| P0 | Current speaker CPU pilot cap of 120 s in studio_speakers.py | Separate bounded long-audio design, resource and accuracy qualification before changing the cap. Never concatenate unverified per-window labels |
| P0 | Native memory stop | Repeat cold and warm runs with sampled RAM, commit and GPU, reliable admission, cancellation and recovery. No guard breach |
| P0 | No consented recordings or independent reviewers | Authorized 5–10, then 15–30, then 30–60 minute multi-speaker sessions, then longer only within separately supported limits. Gate each stage on review and resource results |
| P0 | Semantic reliability and activation | Independent review of report usefulness, missed commitments, owner, deadline and conditional false positives. Keep autonomous claims and activation blocked |
| P0 | Distribution and second computer | Signed allowlist, complete wheelhouse, third-party clearance, clean offline installation and documented restore/uninstall on different Windows hardware |
| P1 | Physical microphone, optional codecs, print and archive scale | Real device and supported format matrix, approved FFmpeg provenance if needed, long report pagination, large-store search and restart timings |

At each stage use the same authorized audio and keep human-reference transcript and native ASR arms separate. Record raw and normalized WER/CER, name/date errors, DER with explicit collar and overlap inclusion, speaker count, unknown/ambiguous attribution rate and mapped timed-region accuracy. Score actual automatic output separately from reviewed output with precision, recall, rejection, abstentions, unsupported decisions, missing actions and wrong qualifiers. Mark disabled arms unrun. Record assistant answer coverage, exact and relevant citations, abstention and isolation, independent usefulness ratings with reasons, correction counts and active review minutes per audio minute. Measure stage latency, real-time factor, peak working set and GPU, minimum available RAM, commit headroom, seek error at transitions and end, restart and export equivalence. Stop on unauthorized evidence, revision loss or resource breach. No metrics from a blocked stage may be imputed from synthetic material.

## Verdicts

| Dimension | Disposition |
|---|---|
| Engineering stability | Regression pass, native resource qualification on hold |
| Product usability | Pass for controlled retained-source workflow |
| Packaging | Reproducible private wheel, distribution on hold |
| Semantic qualification | Blocked for general use |
| Real-world audio qualification | Blocked, no eligible session |
| Release readiness | Hold 1.0 RC1 |
