# PersianASR Studio design system

The Persian RTL shell has three destinations: the meeting library, audio input and the open meeting. Within a meeting, transcript/audio and report are separate views of the same record. A source citation returns focus to the corresponding transcript field. The header retains a keyboard skip link.

| Component | Presentation and behavior |
|---|---|
| Page and panels | Neutral background `#f3f6f4`, white reading surfaces, `#cddbd8` outlines and 12–16 px corners. The desktop workspace caps its width. Library columns collapse according to available content width. |
| Type | Locally available Vazirmatn, Segoe UI, Tahoma, Arial, then sans-serif. No network font request. Primary text `#192f33`, secondary text `#50656a`; automatic direction for user titles and separate LTR spans for time and technical values. |
| Library | A compact dark-teal heading groups the saved count and upload action. Search and sort directly precede the meeting buttons. Each button has a title, transcription state, audio length when known and one last-change timestamp. Date and duration use Persian locale. |
| Navigation and input | Native buttons, named labels, visible keyboard focus and an active step exposed to assistive technology. The upload choice includes a format limit, preview, duration, and explicit submit. Hidden media pauses when leaving its view. |
| Status | Mint highlights the selected meeting. Processing, failure and interruption are named in text. A failed refresh preserves the visible list with recovery instructions. Initial loading and a genuinely empty library display different messages. |
| Report | Origin, current edit/review state and resource warnings precede the summary. Technical validation details expand on demand. Topics, decisions, actions, evidence, and the editing form use labeled disclosures. A saved edit and an explicit human review are distinct actions. |
| Narrow layouts | Below 760 px, status and branding share a row, navigation moves below and the filters stack. Cards wrap long names and keep a large click target. The header can wrap the upload action at narrower widths. |

Implemented in `src/persianasr/studio.html`, `studio.css`, `studio.js`, and the existing report renderer `meeting.js`. The [visual QA record](FINAL_VISUAL_QA.md) identifies the browser checks and their limits.
