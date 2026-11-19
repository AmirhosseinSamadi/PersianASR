"""Build only D. Read the same synthetic transcript as A; never rebuild A/B/C."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Transcript(HTMLParser):
    def __init__(self):
        super().__init__()
        self.texts = []
        self.collecting = False

    def handle_starttag(self, tag, attrs):
        if tag == 'textarea' and 'editor' in dict(attrs).get('class', '').split():
            self.collecting = True
            self.texts.append('')

    def handle_data(self, data):
        if self.collecting:
            self.texts[-1] += data

    def handle_endtag(self, tag):
        if tag == 'textarea':
            self.collecting = False


parser = Transcript()
parser.feed((ROOT / 'editorial.html').read_text(encoding='utf-8'))
assert len(parser.texts) == 6
rows = []
digits = str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')
for i, text in enumerate(parser.texts):
    num = str(i + 1).translate(digits)
    start = f'{i*24//60:02}:{i*24%60:02}'
    end = f'{(i+1)*24//60:02}:{(i+1)*24%60:02}'
    rows.append(f'''<article class="d-segment" data-start="{i*24}" data-end="{(i+1)*24}" aria-label="بخش {num}">
      <div class="d-gutter"><span class="d-number" aria-hidden="true">{num}</span><button class="d-time" aria-pressed="false" aria-label="انتخاب بخش {num}، رفتن به {start}"><span>{start}</span><span class="d-end">{end}</span></button><span class="d-cue-state" aria-hidden="true"></span></div>
      <div class="d-text"><label class="sr-only" for="d-edit-{i}">متن بخش {num}</label><textarea class="d-editor" id="d-edit-{i}" dir="rtl" spellcheck="false" rows="2">{escape(text)}</textarea><p class="d-time-note" hidden>زمان این بخش نامعتبر است؛ متن برای ویرایش حفظ شده است.</p></div>
    </article>''')

page = '''<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover,interactive-widget=resizes-content"><meta name="theme-color" content="#243b33"><title>D — Editorial Audio Workspace | PersianASR</title><link rel="icon" href="data:,"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="editorial-audio.css"></head>
<body class="concept-d"><a class="skip" href="#d-reader">رفتن به متن قابل ویرایش</a><div class="d-app">
<header class="d-masthead"><div class="d-header-inner"><a class="brand" href="index.html" aria-label="مقایسهٔ چهار طرح"><span class="brand-mark" aria-hidden="true">پ</span><span dir="ltr">PersianASR<small dir="rtl">استودیو گفتار فارسی</small></span></a><span class="d-current" aria-current="page">متن و صدا</span><span class="d-concept" lang="en" dir="ltr">D / Editorial Audio Workspace</span><button class="quiet d-state-trigger" data-dialog="d-states">حالت‌ها<span class="sr-only">ی نمایشی طراحی</span></button><button class="quiet" data-dialog="d-history" aria-label="گفتارهای پیشین">سابقه ↶</button></div></header>
<section class="d-chrome" aria-label="جلسه و ابزارهای متن"><div class="d-session"><div class="d-heading"><div class="d-folio" aria-hidden="true">04</div><div class="d-title-block"><h1><label><span class="sr-only">عنوان گفتار</span><input id="d-title" value="دربارهٔ صدا و حافظه" maxlength="200"></label></h1><p class="d-meta">نمونهٔ طراحی · متن ساختگی · <bdi dir="ltr">02:24</bdi> صدای بوق</p></div></div><p id="d-save" role="status" data-state="clean">ذخیره‌سازی غیرفعال · نمونهٔ طراحی</p></div>
<div class="d-tools"><label class="d-search-label"><span class="sr-only">جست‌وجو در متن</span><input id="d-search" type="search" placeholder="جست‌وجو در متن…" autocomplete="off" aria-describedby="d-search-count"></label><span id="d-search-count" role="status">۶ بخش</span><span class="d-tools-space"></span><button id="d-copy" aria-label="کپی متن">کپی <span class="d-desktop">متن</span></button><button class="primary" data-dialog="d-export" aria-label="دریافت نسخه">دریافت <span aria-hidden="true">↓</span></button></div></section>
<main id="d-reader" class="d-reader" tabindex="-1" aria-label="متن گفتار، به ترتیب زمان"><div class="d-manuscript">
<section id="d-notice" class="d-notice" hidden aria-labelledby="d-notice-title"><div><strong id="d-notice-title"></strong><p id="d-notice-text"></p></div><div class="d-notice-actions"><button id="d-rescue">دریافت متن فعلی</button><button id="d-inspect" data-dialog="d-inspection" hidden>بررسی نسخهٔ نمونه</button></div></section>
<div class="d-running-head"><h2>متن گفت‌وگو</h2><span>ترتیب زمانی · ویرایش بخش‌ها</span></div>
<div id="d-segments">__ROWS__</div><p id="d-empty" hidden>بخشی با این عبارت پیدا نشد.</p>
<section id="d-whole" hidden><label for="d-whole-text">ویرایش یکپارچهٔ نمونه · اتصال به زمان‌ها نامشخص است</label><textarea id="d-whole-text" class="d-editor" dir="rtl" rows="8"></textarea></section>
<footer class="d-endnote"><span>پایان متن نمونه</span><span>زمان‌های بخش‌ها تقریبی‌اند و با ویرایش تغییر نمی‌کنند.</span></footer></div></main>
<footer class="d-player" aria-label="پخش صدای همین نمونه"><div class="d-player-inner"><div class="d-player-context"><strong>صدای همین گفتار <span>· بوق آزمایشی</span></strong><span id="d-selected">بخش ۱ از ۶</span></div><div class="d-position"><label class="sr-only" for="d-seek">موقعیت پخش</label><input id="d-seek" type="range" dir="ltr" min="0" max="144" step="0.1" value="0" aria-valuetext="00:00 از 02:24"><bdi class="d-clock" dir="ltr"><span id="d-clock">00:00</span><span class="d-duration"> / 02:24</span></bdi></div>
<div class="d-controls" role="group" aria-label="کنترل پخش"><button id="d-back" aria-label="پنج ثانیه عقب" title="پنج ثانیه عقب">−۵<span class="d-desktop"> ثانیه</span></button><button id="d-play" aria-label="پخش صدای آزمایشی"><span aria-hidden="true">▶</span> پخش</button><button id="d-forward" aria-label="پنج ثانیه جلو" title="پنج ثانیه جلو">+۵<span class="d-desktop"> ثانیه</span></button><label class="sr-only" for="d-rate">سرعت پخش</label><select id="d-rate" dir="ltr"><option value="0.75">0.75×</option><option selected value="1">1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select><button data-dialog="d-time-dialog" aria-label="رفتن به زمان دقیق">زمان<span class="d-desktop"> دقیق</span></button></div></div></footer></div>
<audio id="d-audio" src="tone.wav" preload="metadata" aria-label="صدای ساختگی بوق، بدون گفتار"></audio>
<dialog id="d-time-dialog" aria-labelledby="d-jump-heading"><div class="dialog-head"><h2 id="d-jump-heading">رفتن به زمان دقیق</h2><button class="close" autofocus aria-label="بستن زمان دقیق">بستن ×</button></div><form id="d-jump-form"><label for="d-jump">زمان از ابتدای صدا</label><p id="d-jump-help" class="meta">دقیقه:ثانیه، با اعشار اختیاری؛ از 00:00 تا 02:24. ارقام فارسی هم پذیرفته می‌شوند.</p><div class="d-jump-row"><input id="d-jump" type="text" inputmode="text" dir="ltr" placeholder="01:12.5" autocomplete="off" aria-describedby="d-jump-help d-jump-error"><button class="primary" type="submit">رفتن به زمان</button></div><p id="d-jump-error" role="status"></p></form><p class="meta">در متن: <bdi dir="ltr">Ctrl+Enter</bdi> برای پخش/مکث. روی دکمهٔ زمان: ↑ و ↓ برای انتخاب بخش. کلید فاصله در متن برای تایپ باقی می‌ماند.</p></dialog>
<dialog id="d-history" aria-labelledby="d-history-title"><div class="dialog-head"><h2 id="d-history-title">گفتارهای پیشین</h2><button class="close" autofocus aria-label="بستن سابقه">بستن ×</button></div><p class="meta">نمایش ساختگی؛ به سابقهٔ واقعی متصل نیست.</p><button class="history-row"><strong>دربارهٔ صدا و حافظه</strong><small>همین نمونه · ۶ بخش · ۲ دقیقه و ۲۴ ثانیه</small></button><button class="history-row"><strong>یادداشت‌های یک روز پاییزی</strong><small>نمونهٔ چیدمان؛ جلسه‌ای بارگیری نمی‌شود</small></button></dialog>
<dialog id="d-export" aria-labelledby="d-export-title"><div class="dialog-head"><h2 id="d-export-title">دریافت نسخهٔ نمونه</h2><button class="close" autofocus aria-label="بستن دریافت نسخه">بستن ×</button></div><p>متن فعلی با ویرایش‌های موقت؛ هیچ جلسه‌ای ذخیره نمی‌شود.</p><div class="export-options"><button class="primary" data-download="txt">متن فعلی <bdi dir="ltr">TXT ↓</bdi></button><button data-download="json">نسخهٔ بازیابی نمونه <bdi dir="ltr">JSON ↓</bdi></button><button disabled aria-describedby="d-subtitle-reason">زیرنویس <bdi dir="ltr">SRT / VTT</bdi></button></div><p class="meta" id="d-subtitle-reason">صدا گفتار ندارد و زمان‌ها ساختگی‌اند؛ زیرنویس غیرفعال است. در محصول، ذخیره و هم‌ترازی معتبر پیش‌نیاز است.</p></dialog>
<dialog id="d-copy-dialog" aria-labelledby="d-copy-title"><div class="dialog-head"><h2 id="d-copy-title">کپی متن فعلی</h2><button class="close" autofocus>بستن ×</button></div><label for="d-copy-text">متن انتخاب‌شده را با میان‌بر مرورگر کپی کنید.</label><textarea class="fallback" id="d-copy-text" readonly dir="rtl"></textarea></dialog>
<dialog id="d-states" aria-labelledby="d-states-title"><div class="dialog-head"><h2 id="d-states-title">حالت‌های نمایشی طراحی</h2><button class="close" autofocus aria-label="بستن حالت‌ها">بستن ×</button></div><p class="meta">فقط برای بررسی طراحی. انتخاب حالت، متن و عنوان فعلی را جایگزین نمی‌کند و درخواست واقعی نمی‌فرستد.</p><label for="d-state">وضعیت نمونه</label><select id="d-state"><option value="clean">ویرایش بخش‌ها · حالت عادی</option><option value="offline">قطع ارتباط و ذخیره نشدن</option><option value="conflict">تعارض نسخه‌ها</option><option value="unaligned">ویرایش یکپارچهٔ بدون هم‌ترازی</option><option value="timing">زمان‌بندی نامعتبر یک بخش</option><option value="audio">خطای پخش صدا</option><option value="recovery">صوت حفظ‌شده و متن ناقص</option></select><button id="d-apply-state" class="primary">نمایش این حالت</button></dialog>
<dialog id="d-inspection" aria-labelledby="d-inspection-title"><div class="dialog-head"><h2 id="d-inspection-title">بررسی نسخهٔ نمونه</h2><button class="close" autofocus>بستن ×</button></div><p>نمونهٔ فقط‌خواندنی؛ متن محلی شما دست‌نخورده است. این نسخه از سرور بارگیری نشده است.</p><label for="d-saved-text">نمونهٔ متن اولیه</label><textarea class="fallback" id="d-saved-text" readonly dir="rtl"></textarea><button disabled>جایگزینی به سرور متصل نیست</button><p class="meta">در محصول، دریافت نسخه و تأیید جداگانه با کنترل revision/generation لازم است.</p></dialog>
<div class="d-toast" role="status" aria-live="polite"></div><script src="editorial-audio.js"></script></body></html>'''
(ROOT / 'editorial-audio.html').write_text(page.replace('__ROWS__', ''.join(rows)), encoding='utf-8')
print('Built only editorial-audio.html from six synthetic paragraphs.')
