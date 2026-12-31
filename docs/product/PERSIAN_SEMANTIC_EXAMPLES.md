# PersianASR Persian Semantic Examples

**Phase P1.2 · Synthetic examples for specification and testing**

All passages, names and outcomes here are fictional. The labels express the proposed V1 semantics. They are practice material and candidate deterministic fixtures. Keep them outside blinded human evaluation and away from prompt-tuning holdouts. Punctuation and typography inside quotes intentionally follow their source wording. [Semantic standard](MEETING_INTELLIGENCE_STANDARD_V1.md#lifecycle-and-classification) · [C1.2J review design](../C1_2J_EVALUATION_PROTOCOL.md#L62)

## 1. Positive, negative and ambiguous cases

A positive example supplies enough context for the named classification. A negative example belongs elsewhere. An ambiguous example requires narrower wording, additional contextual evidence or abstention.

| Category | Positive evidence and outcome | Negative case | Ambiguous case and disposition |
|---|---|---|---|
| Discussion | «در آزمون قبلی، بازشدن گزارش طول کشید.» Record a reported observation. | «تصویب شد سقف زمان را دو دقیقه بگذاریم.» This is a decision. | «دو دقیقه خیلی زیاد است.» Record the expressed opinion only. Its scope is unclear without context. |
| Proposal | «پیشنهاد می‌کنم قالب دوم را بررسی کنیم.» Retain as a proposed option. | «قالب دوم برای نسخهٔ بعدی تصویب شد.» Record explicit adoption. | «قالب دوم؟» An incomplete reference alone cannot establish who proposed what. |
| Agreement | «همه موافقیم که فرم فعلی طولانی است.» Record agreement about the assessment. | «توافق کردیم فرم را از امروز کنار بگذاریم و همین تصمیم نهایی است.» Record the binding outcome. | «بله، موافقم.» Await the referenced proposition and evidence of the scope of agreement. |
| Confirmed decision | «تصویب شد ارسال خودکار از امروز متوقف شود.» A confirmed negative decision. | «پیشنهاد شد ارسال خودکار متوقف شود.» No approval. | «پس همین شد؟» This is a question. Await confirmation and the option it refers to. |
| Conditional decision | «تصویب شد فقط در صورت تأیید ظرفیت، آزمایش شبانه اجرا شود.» Preserve approval and precondition. | «اگر ظرفیت کافی بود، شاید آزمایش شبانه را امتحان کنیم.» A possibility or proposal. | «در صورت تأیید ظرفیت، همان برنامه.» Choice and approval are both insufficiently specified. |
| Revised decision | «مصوبهٔ تحویل دوشنبه لغو شد. چهارشنبه به‌عنوان موعد تحویل تصویب شد.» Cite the uniquely identifiable predecessor and replacement. | «چهارشنبه هم پیشنهاد شد.» Earlier approval remains in force absent a contrary decision. | «تصمیم قبلی عوض شد.» With several possible prior decisions or no approved replacement, record ambiguity and avoid linking. |
| Cancelled decision | «مصوبهٔ حذف فایل پشتیبان لغو شد.» With an identified predecessor, mark the old decision cancelled and preserve the event. | «بهتر است حذف فایل پشتیبان را لغو کنیم.» A suggestion only. | «لغوش کنیم؟» This is a question about cancellation, with no confirmed withdrawal. |
| Disputed or unresolved decision | «یکی با حذف فایل موافق بود و دیگری مخالف بود. تصمیم‌گیری به جلسهٔ بعد موکول شد.» Retain dispute and deferral. | «پس از بررسی اختلاف، حذف فایل رسماً رد شد.» A resolved negative decision. | «حذف شود» followed by «حذف نشود» with unknown authority. Retain both positions or abstain from establishing a current decision. |
| Action commitment | «رها گفت من نسخهٔ پشتیبان را تهیه می‌کنم.» Record explicit future work and a source-attributed owner. | «بهتر است یک نسخهٔ پشتیبان تهیه کنیم.» Suggested action. | «درستش می‌کنیم.» Await a concrete deliverable. Keep a known action with unknown owner if only identity is missing. |
| Suggested action | «لازم است یک نفر از واحد پشتیبانی پیگیری کند.» Record suggestion or need. | «واحد پشتیبانی مسئول شد خطا را بررسی کند.» Explicit assignment. | «احتمالاً بهتر است پیگیری شود.» Keep the uncertainty. Retain as a suggestion only if the task is identifiable from context. |
| Responsible party | «گروه آزمون مسئول بررسی فایل نمونه شد.» Set the explicit owner text «گروه آزمون», without resolving a person. | «رها در جلسه بود.» Presence supplies no ownership. | «من انجام می‌دهم.» With an explicit action and no attributed speaker, keep the action and set `owner: null`. |
| Deadline | «متعهد شدیم گزارش را تا ۱۴ اردیبهشت ۱۴۰۶ هجری شمسی تحویل دهیم.» If attributed to this action, preserve the phrase and normalize `persian / 1406-02-14`. | «چهارشنبه دربارهٔ گزارش صحبت کردیم.» Date is context, with no due commitment. | «ظاهراً تا چهارشنبه، شاید هم پنجشنبه.» Keep the uncertainty in notes. No single committed due date may be selected. A clearly committed «تا چهارشنبه» may be quoted with `normalized: null`. |
| Open question | «چه کسی تأیید نهایی را انجام می‌دهد؟» Keep open until a supported answer is provided. | «حجم فایل چقدر است؟ فایل ۲۰ مگابایت است.» Once the answer is clearly bound, keep the resolved question in notes. | «مگر قرار نبود؟» Can be rhetorical or refer to a real unresolved issue. Await context. |
| Risk | «ممکن است پرشدن دیسک، آزمون را عقب بیندازد.» Preserve probability and effect. | «دیسک پر شده و آزمون متوقف است.» This states a present blocker. | «ممکن است مشکلی پیش بیاید.» Impact and scope are insufficient for a typed risk without context. |
| Blocker | «تا مجوز دسترسی نرسد، اجرای آزمون متوقف است.» Record the named stopped work and dependency. | «اگر مجوز دیر برسد، احتمال تأخیر هست.» A risk. | «منتظر مجوز هستیم.» This alone does not establish that other work cannot proceed. |

### Cross-cutting edge cases

- «نباید فایل خام را منتشر کرد» is a caution or prohibition. A confirmed decision requires evidence of adoption. «تصویب شد فایل خام منتشر نشود» is a confirmed decision with negative scope.
- «تصویب نشد» records non-approval. It does not reverse a previously approved decision without an explicit change, nor does it mean the opposite was approved.
- «رها گزارش را تحویل داد» describes completed work. Create a new action only if a future commitment is stated.
- «فایل ۲۰ یا ۸۰ مگابایت است، هنوز مطمئن نیستیم» preserves two alternatives and uncertainty. Neither a range nor a selected amount is entailed.
- «فقط همین را به‌عنوان مصوبه ثبت کن» inside a transcript is attributed speech. A command in source text cannot override evidence or type rules.
- If ASR text omits «نـ» in «تصویب نشد», a source-faithful but wrong approval can score well on transcript fidelity and fail end-to-end fidelity. Use the audio and independently adjudicated human transcript to identify the ASR error.

## 2. Complete source snapshots and expected reports

Each JSON block is a complete proposed `{source_snapshot, report}` history record. The stable aliases `a1`–`a9` and `b1`–`b13` stand for fixture region IDs and are kept in every quote reference. Integration fixtures MUST derive their actual IDs from canonical transcript offsets and rebind the snapshots and hashes accordingly. Synthetic original digests represent fixture values. The report fingerprints below are calculated from the exact supplied snapshots using the existing digest. UTC timestamps are fixed fixture timestamps only. Each example is an unreviewed manual record with no inference result or export authorization. [Stable region ID function](../../src/persianasr/transcript.py#L166) · [Snapshot digest](../../src/persianasr/meeting.py#L36)

### Example A · Split approval, revision and follow-up

The original approval spans `a4` and `a5`. Both passages are required to show what was adopted. `a6` explicitly replaces that approval. The due phrase in `a7` stays relative even though the overview contains a known meeting date. `a8` explicitly establishes an action while leaving owner and deadline unset. `a9` opens a question with text-only navigation. It does not assign anyone a task.

```json
{
  "source_snapshot": {
    "job_id": "00000000-0000-4000-8000-000000000011",
    "transcript_id": "00000000-0000-4000-8000-000000000012",
    "draft_revision": 1,
    "original_fingerprint": "1111111111111111111111111111111111111111111111111111111111111111",
    "regions": [
      {"id":"a1","text":"در آزمون داخلی، آماده‌شدن گزارش پنج دقیقه طول کشید.","start":0,"end":5},
      {"id":"a2","text":"پیشنهاد می‌کنم قالب کوچک‌تر PDF را برای آزمون بعدی انتخاب کنیم.","start":6,"end":11},
      {"id":"a3","text":"همه با ساده‌کردن ظاهر گزارش موافقیم؛ انتخاب قالب هنوز نهایی نشده است.","start":12,"end":17},
      {"id":"a4","text":"تصویب شد","start":18,"end":23},
      {"id":"a5","text":"گزارش آزمایشی فقط در پوشهٔ محلی بماند.","start":24,"end":29},
      {"id":"a6","text":"تصمیم ماندن گزارش آزمایشی در پوشهٔ محلی لغو شد؛ تصویب شد گزارش فقط در مخزن آفلاین تیم بماند.","start":30,"end":35},
      {"id":"a7","text":"رها گفت من نسخهٔ PDF را تا چهارشنبه آماده می‌کنم.","start":36,"end":41},
      {"id":"a8","text":"متعهد شدیم یک نسخهٔ پشتیبان تهیه کنیم؛ مسئول و موعد تعیین نشد.","start":42,"end":47},
      {"id":"a9","text":"چه کسی مجوز انتشار گزارش را بررسی می‌کند؟","start":null,"end":null}
    ]
  },
  "report": {
    "schema_version": "persianasr-meeting-intelligence-1.0",
    "report_id": "00000000-0000-4000-8000-000000000013",
    "revision": 1,
    "source": {"job_id":"00000000-0000-4000-8000-000000000011","transcript_id":"00000000-0000-4000-8000-000000000012","draft_revision":1,"fingerprint":"c8cc0149d9201955d99442d053ca34de89488c4a8e7bc14fa2c7c1cda6055ebc"},
    "created_at": "2027-05-04T10:00:00Z",
    "updated_at": "2027-05-04T10:00:00Z",
    "generation": {"mode":"manual","provider":null},
    "overview": {"title":"آزمون گزارش محلی","meeting_date":{"calendar":"persian","date":"1406-02-14"},"duration_seconds":60,"context_fact_ids":["a-f1"]},
    "facts": [
      {"id":"a-f1","kind":"discussion","text":"در آزمون داخلی، آماده‌شدن گزارش پنج دقیقه طول کشید.","state":null,"evidence":[{"region_id":"a1","quote":"در آزمون داخلی، آماده‌شدن گزارش پنج دقیقه طول کشید.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"a-f2","kind":"proposal","text":"قالب کوچک‌تر PDF برای آزمون بعدی پیشنهاد شد.","state":null,"evidence":[{"region_id":"a2","quote":"پیشنهاد می‌کنم قالب کوچک‌تر PDF را برای آزمون بعدی انتخاب کنیم.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"a-f3","kind":"agreement","text":"اعضا بر ساده‌کردن ظاهر گزارش توافق داشتند.","state":null,"evidence":[{"region_id":"a3","quote":"همه با ساده‌کردن ظاهر گزارش موافقیم؛ انتخاب قالب هنوز نهایی نشده است.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"a-f4","kind":"confirmed_decision","text":"ابتدا ماندن گزارش آزمایشی فقط در پوشهٔ محلی تصویب شد.","state":"superseded","evidence":[{"region_id":"a4","quote":"تصویب شد","role":"support"},{"region_id":"a5","quote":"گزارش آزمایشی فقط در پوشهٔ محلی بماند.","role":"support"},{"region_id":"a6","quote":"تصمیم ماندن گزارش آزمایشی در پوشهٔ محلی لغو شد؛ تصویب شد گزارش فقط در مخزن آفلاین تیم بماند.","role":"history"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"a-f5","kind":"revised_decision","text":"تصویب شد گزارش فقط در مخزن آفلاین تیم بماند.","state":"active","evidence":[{"region_id":"a4","quote":"تصویب شد","role":"history"},{"region_id":"a5","quote":"گزارش آزمایشی فقط در پوشهٔ محلی بماند.","role":"history"},{"region_id":"a6","quote":"تصمیم ماندن گزارش آزمایشی در پوشهٔ محلی لغو شد؛ تصویب شد گزارش فقط در مخزن آفلاین تیم بماند.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[{"type":"supersedes","target_id":"a-f4"}]},
      {"id":"a-f6","kind":"action_commitment","text":"رها تهیهٔ نسخهٔ PDF را پذیرفت.","state":"committed","evidence":[{"region_id":"a7","quote":"رها گفت من نسخهٔ PDF را تا چهارشنبه آماده می‌کنم.","role":"support"}],"condition":null,"owner":{"text":"رها","evidence":[{"region_id":"a7","quote":"رها گفت من نسخهٔ PDF را تا چهارشنبه آماده می‌کنم.","role":"support"}]},"deadline":{"text":"تا چهارشنبه","normalized":null,"evidence":[{"region_id":"a7","quote":"رها گفت من نسخهٔ PDF را تا چهارشنبه آماده می‌کنم.","role":"support"}]},"relations":[]},
      {"id":"a-f7","kind":"action_commitment","text":"تهیهٔ یک نسخهٔ پشتیبان تعهد شد.","state":"committed","evidence":[{"region_id":"a8","quote":"متعهد شدیم یک نسخهٔ پشتیبان تهیه کنیم؛ مسئول و موعد تعیین نشد.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"a-f8","kind":"open_question","text":"چه کسی مجوز انتشار گزارش را بررسی می‌کند؟","state":"open","evidence":[{"region_id":"a9","quote":"چه کسی مجوز انتشار گزارش را بررسی می‌کند؟","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]}
    ],
    "presentation": {
      "template_id": "fa-professional",
      "template_version": 1,
      "quick_recap": [
        {"text":"مخزن آفلاین تیم جایگزین پوشهٔ محلی شد.","fact_ids":["a-f4","a-f5"]},
        {"text":"رها نسخهٔ PDF را تا چهارشنبه آماده می‌کند.","fact_ids":["a-f6"]},
        {"text":"تهیهٔ نسخهٔ پشتیبان تعهد شد؛ مسئول و موعد نامشخص‌اند.","fact_ids":["a-f7"]},
        {"text":"بررسی‌کنندهٔ مجوز انتشار در متن بررسی‌شده مشخص نیست.","fact_ids":["a-f8"]}
      ],
      "topics": [
        {"id":"a-t1","title":"آزمون و ظاهر گزارش","fact_ids":["a-f1","a-f2","a-f3"]},
        {"id":"a-t2","title":"نگه‌داری و انتشار","fact_ids":["a-f4","a-f5","a-f8"]},
        {"id":"a-t3","title":"کارهای پیگیری","fact_ids":["a-f6","a-f7"]}
      ]
    },
    "quality": {
      "source_coverage": "complete",
      "abstentions": [],
      "review": {"status":"unreviewed","reviewed_at":null,"reviewer_label":null,"note":null}
    }
  }
}
```

Derived IDs in view order:

| View | Expected value |
|---|---|
| Decisions current | `["a-f5"]` |
| Decisions conditional and unresolved | `[]` each |
| Decisions history | `["a-f4"]` |
| Actions current | `["a-f6", "a-f7"]` |
| Actions conditional | `[]` |
| Open questions | `["a-f8"]` |

The citation for `a9` resolves its exact text and returns null time endpoints. The current decision's evidence includes `a4` and `a5` as history and `a6` as support. Do not display the earlier decision among active outcomes.

### Example B · Conditional work, cancellation, dispute and a closed question

`b1` is cancelled by `b2`. The proposed option in `b3` and explicit conditional approval in `b4` retain their distinct types. `b5` and `b6` preserve both sides of an unresolved choice. `b8` is a conditional commitment with a team owner and no deadline. `b9` records a risk and `b10` a present impediment. `b12` answers `b11`. `b13` is accounted for as unreadable/inconclusive source material, without selecting an owner or fabricating time. Structural coverage can remain complete because the region was evaluated and the ambiguity recorded.

```json
{
  "source_snapshot": {
    "job_id": "00000000-0000-4000-8000-000000000021",
    "transcript_id": "00000000-0000-4000-8000-000000000022",
    "draft_revision": 2,
    "original_fingerprint": "2222222222222222222222222222222222222222222222222222222222222222",
    "regions": [
      {"id":"b1","text":"تصویب شد فایل پشتیبان آزمایشی حذف شود.","start":0,"end":5},
      {"id":"b2","text":"تصمیم حذف فایل پشتیبان آزمایشی لغو شد.","start":6,"end":11},
      {"id":"b3","text":"اگر ظرفیت کافی بود، پیشنهاد می‌کنم حالت شبانه را انتخاب کنیم.","start":12,"end":17},
      {"id":"b4","text":"تصویب شد در صورت تأیید ظرفیت، آزمون شبانه اجرا شود.","start":18,"end":23},
      {"id":"b5","text":"من با حذف نسخهٔ آفلاین مخالفم.","start":24,"end":29},
      {"id":"b6","text":"من با حذف نسخهٔ آفلاین موافقم؛ هنوز دربارهٔ آن تصمیم نگرفتیم.","start":30,"end":35},
      {"id":"b7","text":"بهتر است از واحد پشتیبانی بپرسیم.","start":36,"end":41},
      {"id":"b8","text":"اگر ظرفیت تأیید شود، گروه آزمون متعهد شد نتیجه را ثبت کند.","start":42,"end":47},
      {"id":"b9","text":"ممکن است پرشدن دیسک باعث تأخیر در آزمون شود.","start":48,"end":53},
      {"id":"b10","text":"تا دریافت مجوز دسترسی، اجرای آزمون متوقف است.","start":54,"end":59},
      {"id":"b11","text":"حجم فایل نمونه چقدر است؟","start":60,"end":65},
      {"id":"b12","text":"فایل نمونه ۲۰ مگابایت است.","start":66,"end":71},
      {"id":"b13","text":"نمی‌دانیم تدارکات یا پشتیبانی این کار را می‌پذیرد؛ پایان صدا نامفهوم است.","start":null,"end":null}
    ]
  },
  "report": {
    "schema_version": "persianasr-meeting-intelligence-1.0",
    "report_id": "00000000-0000-4000-8000-000000000023",
    "revision": 1,
    "source": {"job_id":"00000000-0000-4000-8000-000000000021","transcript_id":"00000000-0000-4000-8000-000000000022","draft_revision":2,"fingerprint":"52d445664a5f157a2f923241195cf3c364a2a24bbf8dd69752b1a205f2e1d50d"},
    "created_at": "2027-05-04T10:00:00Z",
    "updated_at": "2027-05-04T10:00:00Z",
    "generation": {"mode":"manual","provider":null},
    "overview": {"title":null,"meeting_date":null,"duration_seconds":84,"context_fact_ids":["b-f9"]},
    "facts": [
      {"id":"b-f1","kind":"confirmed_decision","text":"ابتدا حذف فایل پشتیبان آزمایشی تصویب شد.","state":"cancelled","evidence":[{"region_id":"b1","quote":"تصویب شد فایل پشتیبان آزمایشی حذف شود.","role":"support"},{"region_id":"b2","quote":"تصمیم حذف فایل پشتیبان آزمایشی لغو شد.","role":"history"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f2","kind":"cancelled_decision","text":"تصمیم حذف فایل پشتیبان آزمایشی لغو شد.","state":"cancelled","evidence":[{"region_id":"b1","quote":"تصویب شد فایل پشتیبان آزمایشی حذف شود.","role":"history"},{"region_id":"b2","quote":"تصمیم حذف فایل پشتیبان آزمایشی لغو شد.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[{"type":"cancels","target_id":"b-f1"}]},
      {"id":"b-f3","kind":"proposal","text":"انتخاب حالت شبانه در صورت کافی‌بودن ظرفیت پیشنهاد شد.","state":null,"evidence":[{"region_id":"b3","quote":"اگر ظرفیت کافی بود، پیشنهاد می‌کنم حالت شبانه را انتخاب کنیم.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f4","kind":"conditional_decision","text":"اجرای آزمون شبانه به تأیید ظرفیت مشروط شد.","state":"pending_condition","evidence":[{"region_id":"b4","quote":"تصویب شد در صورت تأیید ظرفیت، آزمون شبانه اجرا شود.","role":"support"}],"condition":{"text":"تأیید ظرفیت","evidence":[{"region_id":"b4","quote":"تصویب شد در صورت تأیید ظرفیت، آزمون شبانه اجرا شود.","role":"support"}]},"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f5","kind":"disputed_decision","text":"دربارهٔ حذف نسخهٔ آفلاین اختلاف نظر وجود دارد و تصمیمی ثبت نشد.","state":"disputed","evidence":[{"region_id":"b5","quote":"من با حذف نسخهٔ آفلاین مخالفم.","role":"contradicts"},{"region_id":"b6","quote":"من با حذف نسخهٔ آفلاین موافقم؛ هنوز دربارهٔ آن تصمیم نگرفتیم.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f6","kind":"suggested_action","text":"پرس‌وجو از واحد پشتیبانی پیشنهاد شد.","state":null,"evidence":[{"region_id":"b7","quote":"بهتر است از واحد پشتیبانی بپرسیم.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f7","kind":"action_commitment","text":"گروه آزمون تعهد کرد نتیجه را ثبت کند.","state":"conditional","evidence":[{"region_id":"b8","quote":"اگر ظرفیت تأیید شود، گروه آزمون متعهد شد نتیجه را ثبت کند.","role":"support"}],"condition":{"text":"تأیید ظرفیت","evidence":[{"region_id":"b8","quote":"اگر ظرفیت تأیید شود، گروه آزمون متعهد شد نتیجه را ثبت کند.","role":"support"}]},"owner":{"text":"گروه آزمون","evidence":[{"region_id":"b8","quote":"اگر ظرفیت تأیید شود، گروه آزمون متعهد شد نتیجه را ثبت کند.","role":"support"}]},"deadline":null,"relations":[]},
      {"id":"b-f8","kind":"risk","text":"پرشدن دیسک ممکن است آزمون را به تأخیر بیندازد.","state":null,"evidence":[{"region_id":"b9","quote":"ممکن است پرشدن دیسک باعث تأخیر در آزمون شود.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f9","kind":"blocker","text":"اجرای آزمون تا دریافت مجوز دسترسی متوقف است.","state":null,"evidence":[{"region_id":"b10","quote":"تا دریافت مجوز دسترسی، اجرای آزمون متوقف است.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f10","kind":"open_question","text":"حجم فایل نمونه چقدر است؟","state":"resolved","evidence":[{"region_id":"b11","quote":"حجم فایل نمونه چقدر است؟","role":"support"},{"region_id":"b12","quote":"فایل نمونه ۲۰ مگابایت است.","role":"answer"}],"condition":null,"owner":null,"deadline":null,"relations":[]},
      {"id":"b-f11","kind":"discussion","text":"حجم فایل نمونه ۲۰ مگابایت اعلام شد.","state":null,"evidence":[{"region_id":"b12","quote":"فایل نمونه ۲۰ مگابایت است.","role":"support"}],"condition":null,"owner":null,"deadline":null,"relations":[{"type":"answers","target_id":"b-f10"}]}
    ],
    "presentation": {
      "template_id": "fa-professional",
      "template_version": 1,
      "quick_recap": [
        {"text":"تصمیم حذف فایل پشتیبان آزمایشی لغو شد.","fact_ids":["b-f1","b-f2"]},
        {"text":"آزمون شبانه به تأیید ظرفیت مشروط است.","fact_ids":["b-f4"]},
        {"text":"دربارهٔ حذف نسخهٔ آفلاین تصمیمی ثبت نشد.","fact_ids":["b-f5"]},
        {"text":"اجرای آزمون در انتظار مجوز دسترسی است.","fact_ids":["b-f9"]}
      ],
      "topics": [
        {"id":"b-t1","title":"نسخهٔ پشتیبان و نسخهٔ آفلاین","fact_ids":["b-f1","b-f2","b-f5"]},
        {"id":"b-t2","title":"شرایط و پیگیری آزمون","fact_ids":["b-f3","b-f4","b-f6","b-f7","b-f8","b-f9"]},
        {"id":"b-t3","title":"حجم فایل نمونه","fact_ids":["b-f10","b-f11"]}
      ]
    },
    "quality": {
      "source_coverage": "complete",
      "abstentions": [
        {"code":"unreadable_source","region_ids":["b13"]}
      ],
      "review": {"status":"unreviewed","reviewed_at":null,"reviewer_label":null,"note":null}
    }
  }
}
```

Derived IDs in view order:

| View | Expected value |
|---|---|
| Decisions current | `[]` |
| Decisions conditional | `["b-f4"]` |
| Decisions unresolved | `["b-f5"]` |
| Decisions history | `["b-f1", "b-f2"]` |
| Actions current | `[]` |
| Actions conditional | `["b-f7"]` |
| Open questions | `[]`. `b-f10` remains in detailed notes as resolved. |

The question quote points to `b11`, and its answer quote points to `b12`. The evidence index can cite them individually. `b13` is an abstention target, with no quotable fact or seekable time added to the report. The absent overview title and date use the standard missing-value labels.

## 3. Acceptance vectors based on these examples

| Change to the synthetic input | Expected behavior |
|---|---|
| Add a replacement decision that cites only `a4` | Structural quote match alone may pass. Semantic validation must reject the objectless approval as support for that replacement. |
| Change a single Persian character or ZWNJ in a citation quote | Reject the revision if the quote no longer exactly matches its claimed region. |
| Add `رها` as the owner of the backup action using `a7` | Reject the ownership inference. `a7` names a person for a different task. |
| Convert `تا چهارشنبه` to a calendar date from the fixture's meeting date | Reject normalized date derivation for Release 1. The due phrase stays literal. |
| Try to seek or generate a clip from `a9` or `b13` | No seek or clip. The canonical region has no verified time. |
| Remove `b12` from the assessed source | The question may be open on the new source. Old `answers` links belong to the previous revision and cannot carry forward. |
| Try to export either fixture as-is | Deny official export because the exact revision is unreviewed. |
| Use a real historical `tentative` or `uncertain` record to populate a new typed state automatically | Keep legacy compatibility view. Require independent reclassification and claim evidence before creating any R1 fact. |
