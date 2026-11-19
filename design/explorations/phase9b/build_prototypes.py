"""Rebuild only isolated synthetic HTML fixtures and a generated tone track."""
from pathlib import Path
import math
import wave
import struct

ROOT = Path(__file__).resolve().parent
TEXTS = [
    'امروز دربارهٔ نقش صدا در ثبت تجربه‌های روزمره گفت‌وگو می‌کنیم. گاهی یک مکث کوتاه، معنای جمله را روشن‌تر از چند واژه بیان می‌کند.',
    'برای ساختن یک آرشیو مفید، تنها نگه‌داشتن فایل کافی نیست. باید بتوانیم به گفت‌وگو برگردیم، بخش مورد نظر را بشنویم و متن آن را با دقت بازبینی کنیم.',
    'در این نمونه، زمان هر بخش تقریبی است. ویرایش جمله‌ها، زمان صدای اصلی را تغییر نمی‌دهد؛ متن و صدا دو مرجع جداگانه باقی می‌مانند.',
    'خواندن روی صفحه به ریتم نیاز دارد: فاصلهٔ مناسب میان سطرها، نشانه‌گذاری روشن و فضایی که چشم در آن مسیر خود را پیدا کند.',
    'اگر در متن از واژهٔ Studio یا عدد ۱۴۰۵ استفاده کنیم، جهت نوشتن باید همچنان درست بماند. نیم‌فاصله در واژه‌هایی مثل «گفت‌وگو» هم بخشی از متن است.',
    'در پایان، نسخهٔ بازبینی‌شده را دریافت می‌کنیم. این نوشته و تمام زمان‌های همراه آن برای بررسی طراحی ساخته شده‌اند و حاصل تشخیص گفتار نیستند.',
]


def clock(seconds):
    return f'{seconds // 60:02}:{seconds % 60:02}'


def wavebars(count=160):
    return ''.join(f'<i style="--h:{10 + int(abs(math.sin(i * .43) * math.cos(i * .19)) * 46)}px"></i>' for i in range(count))


def transport(seek=True, rate=True, skip=False):
    return '<div class="transport" role="group" aria-label="کنترل پخش صدای آزمایشی">' + (
        '<button class="back" aria-label="پنج ثانیه عقب">−۵</button>' if skip else ''
    ) + '<button class="play primary" aria-label="پخش صدای آزمایشی">▶ پخش</button>' + (
        '<button class="forward" aria-label="پنج ثانیه جلو">+۵</button>' if skip else ''
    ) + ('<input class="seek" type="range" min="0" max="144" step="0.1" value="0" aria-label="موقعیت پخش">' if seek else '') + (
        '<bdi class="clock" dir="ltr"><span class="clock-current">00:00</span> / 02:24</bdi>' if seek else ''
    ) + ('<select class="rate" aria-label="سرعت پخش" dir="ltr"><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="2">2×</option></select>' if rate else '') + '</div>'


SEARCH = '<label class="search"><span class="sr-only">جست‌وجو در متن</span><input type="search" id="search" placeholder="جست‌وجو در متن…" autocomplete="off" aria-describedby="search-feedback"></label><span class="sr-only" id="search-feedback" role="status"></span>'
ACTIONS = '<div class="actions"><button id="copy">کپی متن</button><button class="primary" data-dialog="#export-dialog">دریافت نسخه <span aria-hidden="true">↓</span></button></div>'
TITLE = '<h1><label><span class="sr-only">عنوان گفتار</span><input class="session-title" value="دربارهٔ صدا و حافظه" maxlength="200"></label></h1><p class="save" role="status">نسخهٔ نمایشی · ذخیره‌سازی غیرفعال</p>'
COUNT = '<span class="count" role="status">۶ بخش · زمان تقریبی</span>'
FOOTER = '<footer class="page-footer"><span>زمان‌بندی در سطح بخش است؛ دقت واژه‌ای ندارد.</span><span>میان‌بر پخش در متن: <bdi dir="ltr">Ctrl + Enter</bdi></span></footer>'


def segment(i, variant):
    persian_number = str(i + 1).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))
    label = f'متن بخش {persian_number}'
    editor = f'<div class="editor-wrap"><label class="sr-only" for="edit-{i}">{label}</label><textarea class="editor" id="edit-{i}" dir="rtl" spellcheck="false" rows="2">{TEXTS[i]}</textarea></div>'
    time = f'<button class="select-segment" aria-label="انتخاب بخش {persian_number} و رفتن به {clock(i*24)}" aria-pressed="false"><span>{clock(i*24)} — {clock((i+1)*24)}</span></button>'
    index = f'<span class="index" aria-hidden="true">0{i+1}</span>'
    if variant == 'editorial':
        inner = f'<div class="gutter">{index}{time}</div><div><p class="row-label">{label}</p>{editor}</div>'
    elif variant == 'workstation':
        inner = index + time + editor + f'<div class="cue-meta"><div class="wave" aria-hidden="true">{wavebars(30)}</div><span>۲۴ ثانیه · نمونه</span></div>'
    else:
        inner = f'<div class="segment-top">{index}{time}</div>{editor}<div class="segment-bottom"><span class="row-label">{label}</span><span class="selection-note">متن قابل ویرایش</span></div>'
    return f'<article class="segment" aria-label="بخش {persian_number}">{inner}</article>'


def shell(variant, concept, body):
    return f'''<!doctype html>
<html lang="fa" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#f3f1e9"><meta name="description" content="Isolated PersianASR visual exploration. Synthetic content; no persistence or inference."><title>{concept} — PersianASR Design</title><link rel="icon" href="data:,"><link rel="stylesheet" href="base.css"><link rel="stylesheet" href="{variant}.css"></head>
<body><a class="skip" href="#transcript">رفتن به متن قابل ویرایش</a>
<header class="topnav"><a class="brand" href="index.html" aria-label="بازگشت به سه طرح"><span class="brand-mark" aria-hidden="true">پ</span><span dir="ltr">PersianASR<small dir="rtl">استودیو گفتار فارسی</small></span></a><nav aria-label="ناوبری اصلی"><span class="nav-current" aria-current="page">متن و صدا</span></nav><span class="nav-spacer"></span><span class="concept">{concept.upper()}</span><button class="quiet" data-dialog="#history-dialog">گفتارهای پیشین <span aria-hidden="true">↶</span></button></header>
<div class="demo-banner"><span>نمونهٔ طراحی · متن ساختگی · صدا: بوق آزمایشی</span><a href="index.html">مقایسهٔ سه طرح ↗</a><span class="phase mono">PHASE 9B / 03</span></div>
{body}
<audio id="demo-audio" preload="metadata" src="tone.wav" aria-label="صدای آزمایشی تولیدشده؛ بوق و سکوت، بدون گفتار"></audio>
<dialog id="history-dialog" aria-labelledby="history-title"><div class="dialog-head"><h2 id="history-title">گفتارهای پیشین</h2><button class="close" aria-label="بستن سابقه" autofocus>بستن ×</button></div><p class="meta">فقط نمونهٔ چیدمان؛ به سابقهٔ واقعی متصل نیست.</p><button class="history-row"><strong>دربارهٔ صدا و حافظه</strong><small>همین نمونه · ۶ بخش · ۲ دقیقه و ۲۴ ثانیه</small></button><button class="history-row"><strong>یادداشت‌های یک روز پاییزی</strong><small>محتوای ساختگی · جلسه‌ای بارگیری نمی‌شود</small></button><p class="meta">در محصول: جست‌وجوی عنوان و مدل، بدون جست‌وجوی متن همهٔ گفتارها.</p></dialog>
<dialog id="export-dialog" aria-labelledby="export-title"><div class="dialog-head"><h2 id="export-title">دریافت نسخهٔ نمونه</h2><button class="close" aria-label="بستن دریافت نسخه" autofocus>بستن ×</button></div><p>متن همین صفحه، همراه ویرایش‌های موقت شما. هیچ جلسه‌ای ذخیره نمی‌شود.</p><div class="export-options"><button class="primary" data-download="txt">متن ویرایش‌شده <bdi dir="ltr">TXT ↓</bdi></button><button data-download="json">دادهٔ نمونه و زمان‌های ساختگی <bdi dir="ltr">JSON ↓</bdi></button><button disabled aria-describedby="subtitle-reason">زیرنویس <bdi dir="ltr">SRT / VTT</bdi></button></div><p id="subtitle-reason" class="meta">زیرنویس در این نمونه غیرفعال است؛ صدا گفتار واقعی ندارد و زمان‌ها ساختگی‌اند. در محصول، ذخیره و زمان‌بندی معتبر پیش‌نیاز هستند.</p></dialog>
<dialog id="copy-dialog" aria-labelledby="copy-title"><div class="dialog-head"><h2 id="copy-title">کپی متن نمونه</h2><button class="close" autofocus>بستن ×</button></div><label for="copy-fallback">متن را با میان‌بر کپی مرورگر کپی کنید.</label><textarea class="fallback" id="copy-fallback" readonly dir="rtl"></textarea></dialog>
<div class="toast" role="status" aria-live="polite"></div><script src="prototype.js"></script></body></html>'''


segments = lambda variant: ''.join(segment(i, variant) for i in range(len(TEXTS))) + '<p class="no-results" hidden>بخشی با این عبارت پیدا نشد.</p>'

A = f'''<main class="desk"><section class="desk-heading" aria-label="عنوان و وضعیت"><div><p class="kicker">دفتر گفتار / ۰۱ &nbsp; — &nbsp; بازبینی متن</p>{TITLE}</div><div class="folio"><span class="concept-name" lang="en">The Editorial Desk</span>{ACTIONS}</div></section><div class="desk-tools">{transport()}{SEARCH}</div><section id="transcript" class="manuscript" tabindex="-1" aria-label="متن قابل ویرایش"><div class="manuscript-heading"><h2>متن گفت‌وگو</h2>{COUNT}</div>{segments('editorial')}</section>{FOOTER}</main>'''
B = f'''<main class="workstation"><section class="station-heading" aria-label="عنوان و وضعیت"><div><p class="kicker" dir="ltr">02 / AUDIO WORKSTATION</p>{TITLE}</div>{ACTIONS}</section><section class="audio-console" aria-label="خط زمانی صدای آزمایشی"><div class="console-controls"><div class="big-clock"><span class="clock-current">00:00</span> <span>/ 02:24</span></div>{transport(seek=False, skip=True)}</div><div><div class="ticks"><span>00:00</span><span>00:24</span><span>00:48</span><span>01:12</span><span>01:36</span><span>02:00</span><span>02:24</span></div><div class="timeline"><div class="wave" aria-hidden="true">{wavebars()}</div><span class="playhead" aria-hidden="true"></span><input class="seek" type="range" min="0" max="144" step="0.1" value="0" aria-label="موقعیت روی خط زمانی"></div><p class="timeline-caption">نمای شماتیک · شکل موج واقعی نیست · انتخاب زمان برای شنیدن بوق آزمایشی</p></div></section><div class="cue-heading"><h2>برگهٔ بخش‌ها</h2>{COUNT}{SEARCH}</div><div class="cue-columns" aria-hidden="true"><span>بخش</span><span>بازهٔ صدا</span><span>متن قابل ویرایش</span><span>نمای شماتیک</span></div><section id="transcript" tabindex="-1" aria-label="بخش‌های قابل ویرایش">{segments('workstation')}</section>{FOOTER}</main>'''
C = f'''<main class="hybrid"><section class="spread-heading" aria-label="عنوان و وضعیت"><div><div class="eyebrow"><span class="chapter" aria-hidden="true">03</span><span class="concept-name" lang="en">Hybrid Editorial</span><span class="meta">دفتر بازبینی</span></div>{TITLE}</div>{ACTIONS}</section><div class="spread-toolbar"><h2>متن و صدا، در یک نگاه</h2><div class="left-tools">{COUNT}{SEARCH}</div></div><section id="transcript" class="spread" tabindex="-1" aria-label="گسترهٔ دو ستونی متن">{segments('hybrid')}</section>{FOOTER}<section class="audio-dock" aria-label="پخش صدای همین نمونه"><div class="source-label">صدای همین نمونه <small>بوق آزمایشی · بخش <span class="selected-number">۱</span> از ۶</small></div>{transport(rate=False)}<div class="dock-tools"><button class="back" aria-label="پنج ثانیه عقب">−۵ ثانیه</button><select class="rate" dir="ltr" aria-label="سرعت پخش"><option value="0.75">0.75×</option><option selected value="1">1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option></select></div></section></main>'''

for variant, concept, body in [('editorial', 'A. Editorial Desk', A), ('workstation', 'B. Audio Workstation', B), ('hybrid', 'C. Hybrid Editorial', C)]:
    (ROOT / f'{variant}.html').write_text(shell(variant, concept, body), encoding='utf-8')

# Deliberate quiet tones/silence, never speech. Independent of ASR/model/audio data.
if not (ROOT / 'tone.wav').exists():
    rate = 8000
    with wave.open(str(ROOT / 'tone.wav'), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        for second in range(144):
            samples = []
            for frame in range(rate):
                phase = frame / rate
                envelope = math.sin(math.pi * phase / .12) ** 2 if phase < .12 else 0
                amplitude = int(1800 * envelope * math.sin(2 * math.pi * (330 + (second // 24) * 55) * phase))
                samples.append(struct.pack('<h', amplitude))
            output.writeframes(b''.join(samples))
print('Built A, B, C and synthetic tone.wav in', ROOT)
