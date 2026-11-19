# C1.2C baseline failure matrix

Agent analysis; independent human verification pending.

| Case | Missing decisions | Missing actions | Cause |
| --- | --- | --- | --- |
| short | r1 | none found | Model omission/mismatched evidence; schema permits independent free text. |
| multi_topic | r2 | r3 | Raw model omits findings; summary does not restore them. |
| no_decisions | none found | none found | No structured false decision; free-form prose is not semantically verified. |
| ambiguous | none found | r1 | Raw model drops task; empty actions vacuously pass null-owner checks. |
| revised | none found | none found | Both findings survive; pipeline lacks explicit supersession. |
| asr_errors | none found | none found | Model elaborates uncertain ASR; quote checks do not verify paraphrases. |
| unaligned | r1 | none found | Explicit decision only in prose; null timing does not justify omission. |
| long | r241 | r242: intended training task | All inputs batched; terminal extraction fails before reduce, not truncation. Repeated prose and 31 reloads dominate latency. |
