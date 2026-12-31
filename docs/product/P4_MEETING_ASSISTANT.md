# P4 · Evidence-grounded offline meeting assistant

## Scope and operation

From the repository root, run `.\start-studio.cmd --profile small-cpu` and open [local Studio](http://127.0.0.1:8765/). Open a completed, versioned meeting in Canvas. Choose **پرسش از جلسه** in the inspector or under **کارهای گزارش**. Use the suggested questions or type a Persian question. A finding response shows the accepted text, condition, status and recorded qualifiers. A transcript response shows verbatim excerpts and their attribution when available. Choose the document icon to open the excerpt in the expanded reader, or the play icon to hear the verified retained audio. The return action restores the prior document position and the open conversation. The copy control includes the exact quotes, canonical region identifiers, source times when available and the source fingerprint. Use **پاک کردن گفت‌وگو** to delete only the conversation.

The released scope of this milestone is a closed-form assistant for one meeting. Its Persian sentences come from reviewed facts, the original transcript and fixed explanatory text. For contextual questions, local inference selects excerpts. A question about a reason can receive several relevant texts, with an explicit caveat when the causal relationship is unconfirmed. Free-form model prose, a finding inferred from a missing review, and cross-meeting retrieval are outside this scope.

[Integrated experience](../../src/persianasr/canvas/assistant.js) · [Acceptance record](P4_ACCEPTANCE.json)

## Relation to the accepted baseline

Canvas uses the P2 document and contextual inspector layout. P3 supplies source-bound speaker labels, manual attribution and unknown/ambiguous states. P3.1 supplies the stable native multi-chunk CPU path used in the browser fixture. W1.1 and P1 supply the finding ledger and immutable report snapshots. P4 reads that ledger and keeps history independent of the W3.6 composition. Neither a whole-report W1.0 approval nor W3.6 presentation grants finding-level authority. W3.9 remains a failed autonomous extraction qualification. Its existing Qwen3-4B model is reused only for an explicitly requested, bounded QA operation. The installed Qwen3.5-4B artifact stays unused in this milestone.

[P2 Canvas](P2_CANVAS_INTEGRATION.md) · [P3 speaker intelligence](P3_SPEAKER_INTELLIGENCE_IMPLEMENTATION.md) · [P3.1 stabilization](P3_1_AUDIO_PIPELINE_STABILIZATION.md) · [W1.1](W1_1_CANONICAL_CONTRACT.md) · [P1](P1_HUMAN_ASSISTED_MVP.md) · [W3.6](W3_6_MEETING_SUMMARIZATION.md) · [W3.9](W3_9_ACCEPTANCE.json)

## Retrieval and answer construction

| Layer | Implementation |
|---|---|
| Search representation | NFKC, Arabic/Persian character folding, diacritic removal, half-space and whitespace folding, Persian and Arabic-Indic digit normalization, Latin case folding and a small explicit technical-language alias table. Original strings and exact evidence remain separate. |
| Ranking | Inverted postings and BM25 with stable tie behavior, a limited character-trigram fallback, and a top-eight lexical cutoff. A separate lexical view searches the text and authorized support of eligible reviewed findings. This is lexical retrieval with a small alias table. |
| Filtering and context | Explicit time or time range, recorded speaker name or ordinal, and single-speaker attribution. Ambiguous names ask for clarification. Ambiguous or overlapping speaker rows can appear in topic search but do not qualify as single-speaker results. Neighbor context is bounded and stays inside the same filters. |
| Authority | Individually accepted current W1.1 findings supply decisions, commitments, owners and deadlines. Conditions and semantic state stay attached. Historical, rejected and pending rows are separate explicit paths. A question with no qualifying finding can return source excerpts under a transcript label. A speaker label supplies no responsibility inference. |
| Model boundary | The pinned Qwen3-4B profile only receives the question and at most eight clipped candidate excerpts, using the existing non-thinking template and JSON-constrained responses. The server verifies each returned candidate ID and uses exact source text. Personalized recommendations are absent. A lexical anchor remains at the front of a selected excerpt set. |
| Exactness | Each citation is authorized against the captured canonical snapshot. Finding qualifiers use the original references and exact quotes from W1.1. Playing audio independently verifies the retained WAV against its intake digest. Exact quotes demonstrate literal provenance. Relevance and entailment are separate checks. |

Speaker aliases are shown as recorded. An unknown owner or deadline stays **ثبت نشده**. The first release handles determinate follow-ups referring to one previous finding. An ambiguous reference prompts clarification. Selection errors, unavailable pinned assets or policy failures yield safe extractive output when a valid snapshot is available. Client-visible results indicate an actual native failure. The selections never mutate source content.

[Retrieval and answer compiler](../../src/persianasr/meeting_assistant.py) · [Pinned local runtime and conversation service](../../src/persianasr/studio_assistant.py) · [Resource ownership](../../src/persianasr/studio_meeting_service.py)

## Conversation lifecycle and security

The authenticated loopback routes are scoped under `/api/jobs/{job}`. GET and POST `/meeting-assistant` read history and send a bounded question. POST `/meeting-assistant-cancel` cancels only the admitted attempt. GET `/meeting-assistant-citation` binds a turn, group and citation to the exact meeting. DELETE `/meeting-assistant` removes only its separate sidecar.

`meeting-assistant.v1.json` holds up to 60 turns per meeting with independent format version and checksum. Each turn stores the question, answer and actual transcript ID, draft revision, source fingerprint, report ID/revision, and speaker revision/digest. Store bounds and the existing atomic writer govern appends. A failed write leaves earlier turns readable. Report, speaker and transcript writes use their original contracts. When any source binding changes, the history is marked historical, the saved quotes remain readable, and current navigation/playback from those answers is blocked. Regeneration makes a separate turn. The worker rechecks the full binding under the Studio lock before publishing a native result. Another job's follow-up identifier is rejected. No migration of existing canonical records is needed.

Transcript text enters the model as untrusted JSON data. Literal chat delimiters are made inert in the model input. The output grammar and typed allow-list restrict results to authorized indices. A deceptive source passage can still be displayed as a verbatim excerpt when relevant. It cannot issue an action, become a reviewed decision, or set a field in a canonical record. The assistant has no tool calls or write capabilities outside its own history.

The single Studio inference worker controls ASR, Sherpa diarization and the owned llama.cpp child. The assistant waits for exclusive admission, unloads ASR on its owner thread, uses the pinned model and dependencies, checks GPU placement and enforces the existing RAM floor and sampled GPU policy. Shutdown and user cancellation stop the owned child. If process exit cannot be confirmed, the slot remains unavailable. The absence of P4 conversation state from a newly opened meeting is verified separately from account or multi-user access, which the pilot does not provide.

## Frozen Persian evaluation

The 48 authored questions and reference IDs were frozen before any scored native completion. The lexical run used 985 synthetic timed regions, including 960 intervening rows and references near the end. The playback/browser fixture and fault-injection development data are separate. No human reviewer independent of the implementation scored these answers. Resource sampling used a 200 ms target interval. RTF for actual meetings and ASR/speaker quality were outside this evaluation.

| Metric | Frozen result |
|---|---:|
| Reference retrieval recall at 8, micro | 45/49 (91.8%) |
| Cases with all references retrieved | 34/37 |
| Answer correctness against class, required findings and reference reach | 44/48 (91.7%) |
| Complete answers against all reference IDs | 42/48 (87.5%) |
| Contextual/reference topical support under the frozen rule | 34/37 |
| Exact quotations | 56/56 |
| Correct abstention or clarification | 10/11 |
| Observed critical unsupported decisions, owners or deadlines | 0 |
| Native contextual completions | 8/8, all with confirmed 37/37 CUDA layers |
| Native latency, median and nearest-rank P95 | 6.758 s and 11.532 s, including cold load and cleanup |
| Native input and generated selection tokens | 4,740 and 83 |
| Sampled native GPU, working set and available system RAM | 3,063 MiB peak GPU, 722 MiB peak child working set, 3.52 GiB minimum available RAM |

**Every correctness or completeness failure.**

| Case | Observed result |
|---|---|
| 15 | The conversational plural request for all open questions abstained despite two supported findings. |
| 17 | The contextual answer included the privacy rationale but omitted the reviewed storage excerpt. It also exposed two irrelevant excerpts that were explicitly labeled as transcript text. |
| 31 | The assistant retrieved unrelated transcript text for an unanswerable card-number question. Its qualification note prevented a factual answer, but it should have abstained. |
| 33 | The timestamped point request with a generic wrapper abstained despite an in-range region. |
| 34 | The timestamped range request with a generic wrapper abstained despite an in-range region. |
| 47 | The privacy-related excerpt was shown, but the second reference requested by the frozen completeness rule was absent. |

[Frozen questions and scoring rules](p4-assistant/qualification.fa.json) · [Pre-inference hashes](p4-assistant/freeze.json) · [All answers, retrieval provenance and native outputs](p4-assistant/qualification-results.json) · [Readable Persian answer samples](p4-assistant/sample-answers.fa.md) · [Scoring runner](../../scripts/p4_evaluate.py)

## Browser and regression evidence

The actual browser fixture uses the authorized 38.52-second P3 synthetic English SAPI WAV. Whisper generated the timed regions and Sherpa ONNX produced the speaker tracks. The acceptance harness authored an explicit Persian region overlay and used real W1.1 review writes to create the approved meeting. The Persian excerpts are controlled fixture text. The audio checks verify playback and provenance.

The browser copied a reviewed answer with its region ID, opened and played its cited source at the recorded 5.5-second offset, exercised speaker and follow-up questions, displayed the condition and preserved a rejected suggestion as rejected. It cancelled an owned llama.cpp child during load, confirmed exit and kept the conversation unchanged. A speaker edit made earlier answers historical. A restart recovered those turns and the identical approved W1.1 report. Regeneration returned a current turn, a second meeting refused a foreign follow-up, and clearing the first conversation preserved its report. The native browser answer used the installed Qwen3-4B model with 491 input tokens, 7 output tokens, and 37/37 CUDA layers. The browser requests stayed on loopback. Across both browser phases the observed minimum available system RAM was 3.24 GiB and sampled peak GPU use was 3,063 MiB.

[Browser execution receipt](p4-assistant/browser-acceptance.json) · [Assistant opening state](p4-assistant/assistant-ready-1440x900.png) · [Reviewed answer](p4-assistant/assistant-reviewed-answer-1440x900.png) · [Native contextual answer](p4-assistant/assistant-contextual-answer-1440x900.png) · [Historical answer state](p4-assistant/assistant-historical-1440x900.png) · [Mobile conversation](p4-assistant/assistant-mobile-390x844.png)

The regression inventory uses the same default markers and installed `websockets==15.0.1` environment as P3.1. **937 Python tests passed**, seven more than the P3.1 baseline of 930, and the same 11 opt-in tests were deselected. The two streaming modules still contain 25 collected cases within that selection. The new cases cover normalization, canonical findings, exact audio bytes, same-meeting continuation, deletion, restart, stale citations, cancellation, and cleanup quarantine. An existing offline evaluation test emitted one unclosed-file `ResourceWarning`. **All 139 JavaScript tests passed.**

[Python results](p4-assistant/python-regression.txt) · [JavaScript results](p4-assistant/javascript-regression.txt) · [Assistant regression tests](../../tests/integration/test_studio_assistant.py)

## Remaining release blockers

Independent Persian review on natural, authorized meetings is still required. The synthetic long transcript qualifies bounded retrieval, while sustained real-audio ingestion, playback, resource behavior and offline second-machine use remain open. The frozen misses limit confidence for general Persian phrasing, automatic abstention, and reason and timestamp questions. The native contextual feature remains excerpt selection with visibly qualified answers. Broad semantic reliability, autonomous extraction and unrestricted prose generation require separate qualification.
