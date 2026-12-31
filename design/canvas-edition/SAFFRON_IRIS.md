# زعفران و زنبق | بازبینی هویت بصری Canvas Edition

**نسخهٔ تعاملی برای تأیید بصری مالک محصول آماده است.** فایل را در Chrome باز کنید. «ظاهر سند» پنج بوم، سه رنگ ابزار و کنترل‌های خواندن را در اختیار می‌گذارد. برای مشاهدهٔ سه جلد یا انتخاب تصویر از دستگاه، «تغییر تصویر…» را بزنید. [اجرای نسخهٔ جدید](index.html) · [اجرای نسخهٔ پیشین](fallback/botanical/index.html) · [مقایسهٔ مستقیم دو نسخه](screenshots/saffron-iris/before-after.png)

## ارزیابی بصری

در مقایسهٔ دو تصویر هم‌اندازه، عنوان جلسه، اولین سطر خلاصه، کادر نقل‌قول و پهنای پنل در همان جای آشنا دیده می‌شوند. تفاوت اصلی در حاشیهٔ کاغذ و جلد است. رد قلم زعفرانی دور سند امتداد دارد و چاپ درشت گل زعفران به جلد شخصیت می‌دهد. برای اینکه بافت طلایی هنگام خواندن با سطرهای متن رقابت نکند، پس از دیدن اولین رندر، شدت آن را در حاشیه کمتر کردیم. رنگ زنبقی در پیوند شاهد، انتخاب فعال و تمرکز صفحه‌کلید دیده می‌شود. رنگ ابزار، نام و رنگ گوینده و وضعیت بازبینی از هم مستقل‌اند. وضعیت‌های تأیید، انتظار و رد، هم برچسب فارسی دارند و هم نشانهٔ مجزا.

پیشنهاد بصری برای شروع، «رؤیای زعفران» با جلد استاندارد است. «مهتاب» برای بازخوانی طولانی حاشیه‌ای آرام‌تر دارد. در «شبانه» جلد زرد روشن‌ترین بخش صفحه است. انتخاب «آبراه» یا پنهان‌کردن جلد، تمرکز بیشتری به متن می‌دهد. در لپ‌تاپ ۱۳۶۶ × ۷۶۸، جلد فشرده ۹۲ پیکسل است و اولین تصمیم از پیکسل ۷۳۴ آغاز می‌شود. [جلدهای قابل انتخاب](screenshots/saffron-iris/cover-collection-1440x900.png) · [توکن‌های طراحی](tokens.css) · [آثار و شرح تولید](assets/SAFFRON_IRIS_ART.md)

| بوم | اثر در اندازهٔ واقعی مرورگر |
|---|---|
| رؤیای زعفران | [گواش زعفرانی و صورتی](screenshots/saffron-iris/canvas-saffron-dream-1440x900.png) |
| باغ زنبق | [چاپ گلبرگ روی کاغذ یاسی](screenshots/saffron-iris/canvas-iris-garden-1440x900.png) |
| سوربه | [کلاژ مرجانی و تمشکی](screenshots/saffron-iris/canvas-sorbet-1440x900.png) |
| مهتاب | [آبرنگ آبی و یاسی](screenshots/saffron-iris/canvas-moonlight-1440x900.png) |
| شبانه | [مدارهای طلایی روی زمینهٔ نیلی با سند تیره](screenshots/saffron-iris/canvas-nocturne-1440x900.png) |

## پذیرش عملکردی و کنتراست

آزمون مرورگر در هر چهار اندازه موفق بود. گردش از یافته به شاهد و رونوشت، پخش همگام، بازگشت به موقعیت قبلی، جست‌وجو، فیلتر گوینده، اصلاح در متن، بازبینی، تاریخچه و دریافت Markdown بررسی شد. تغییر بوم، حالت روشن یا تیره و رنگ ابزار را مستقل نگه داشت. انتخاب‌ها پس از بارگذاری مجدد بازیابی شدند. در آزمون موبایل ۲۲ کنترل رونوشت دست‌کم ۴۴ × ۴۴ پیکسل CSS بودند. ارزیابی موبایل با شبیه‌سازی لمس در Chrome دسکتاپ انجام شد. گویندگان و گزیده‌های صوتی جلسهٔ فنی همچنان نمایشی‌اند. [اندازه‌گیری چیدمان](qa/saffron-layout-results.json) · [آزمون گردش کار](qa/saffron-polish.txt) · [بازبینی و خروجی](qa/saffron-regression.txt)

کنتراست از رنگ‌های محاسبه‌شدهٔ Chromium و روشنایی نسبی sRGB سنجیده شد. ۴۲۰ مقایسه در شش ترکیبِ سه رنگ ابزار و دو حالت روشن و تیره انجام شد. نمونه‌ها متن اصلی و فرعی، نوشته و نشان وضعیت، گوینده، رنگ تمرکز، مرز کنترل، نوار پیمایش و سطح انتخاب را پوشش دادند. هر مقایسه با نسبت گردنشده سنجیده شد. دامنهٔ این نتیجه رنگ و کنتراست است. [داده‌های کامل و آستانهٔ هر نمونه](qa/saffron-contrast.json) · [معیار متن WCAG](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) · [معیار کنترل WCAG](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)

| سنجش | روشن | تیره |
|---|---:|---:|
| متن اصلی روی کاغذ | 15.41:1 | 13.21:1 |
| متن فرعی روی کاغذ | 6.70:1 | 7.73:1 |
| زنبقی پیش‌فرض روی کاغذ | 7.15:1 | 7.80:1 |
| کمترین نسبت متن سنجیده‌شده | 5.04:1 | 4.94:1 |
| کمترین نسبت نشانهٔ کنترلی سنجیده‌شده | 3.08:1 | 3.10:1 |

## تصاویر گردش کار

| نما | لپ‌تاپ | دسکتاپ | دسکتاپ عریض | موبایل |
|---|---|---|---|---|
| سند پیش‌فرض | [1366 × 768](screenshots/saffron-iris/01-document-1366x768.png) | [1440 × 900](screenshots/saffron-iris/01-document-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/01-document-1920x1080.png) | [390 × 844](screenshots/saffron-iris/01-document-390x844.png) |
| جلد فشرده | [1366 × 768](screenshots/saffron-iris/02-compact-1366x768.png) | [1440 × 900](screenshots/saffron-iris/02-compact-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/02-compact-1920x1080.png) | [390 × 844](screenshots/saffron-iris/02-compact-390x844.png) |
| جلد تمام‌نما | [1366 × 768](screenshots/saffron-iris/03-immersive-saffron-1366x768.png) | [1440 × 900](screenshots/saffron-iris/03-immersive-saffron-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/03-immersive-saffron-1920x1080.png) | [390 × 844](screenshots/saffron-iris/03-immersive-saffron-390x844.png) |
| حالت تیره | [1366 × 768](screenshots/saffron-iris/04-dark-1366x768.png) | [1440 × 900](screenshots/saffron-iris/04-dark-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/04-dark-1920x1080.png) | [390 × 844](screenshots/saffron-iris/04-dark-390x844.png) |
| فهرست سند | [1366 × 768](screenshots/saffron-iris/05-outline-1366x768.png) | [1440 × 900](screenshots/saffron-iris/05-outline-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/05-outline-1920x1080.png) | [390 × 844](screenshots/saffron-iris/05-outline-390x844.png) |
| شواهد تصمیم | [1366 × 768](screenshots/saffron-iris/06-evidence-1366x768.png) | [1440 × 900](screenshots/saffron-iris/06-evidence-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/06-evidence-1920x1080.png) | [390 × 844](screenshots/saffron-iris/06-evidence-390x844.png) |
| اصلاح اقدام در متن | [1366 × 768](screenshots/saffron-iris/07-inline-review-1366x768.png) | [1440 × 900](screenshots/saffron-iris/07-inline-review-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/07-inline-review-1920x1080.png) | [390 × 844](screenshots/saffron-iris/07-inline-review-390x844.png) |
| جلسهٔ فنی طولانی | [1366 × 768](screenshots/saffron-iris/08-long-meeting-1366x768.png) | [1440 × 900](screenshots/saffron-iris/08-long-meeting-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/08-long-meeting-1920x1080.png) | [390 × 844](screenshots/saffron-iris/08-long-meeting-390x844.png) |
| رونوشت گسترده | [1366 × 768](screenshots/saffron-iris/09-transcript-1366x768.png) | [1440 × 900](screenshots/saffron-iris/09-transcript-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/09-transcript-1920x1080.png) | [390 × 844](screenshots/saffron-iris/09-transcript-390x844.png) |
| شنیدن گزیده | [1366 × 768](screenshots/saffron-iris/10-listening-1366x768.png) | [1440 × 900](screenshots/saffron-iris/10-listening-1440x900.png) | [1920 × 1080](screenshots/saffron-iris/10-listening-1920x1080.png) | [390 × 844](screenshots/saffron-iris/10-listening-390x844.png) |

## بازیابی و محدوده

نسخهٔ Botanical با فایل‌های اجرایی و دارایی‌های خودش در پوشهٔ جداگانه حفظ شد. مقایسهٔ هش هنگام کپی و اجرای آن در مرورگر انجام شد. نسخهٔ جدید تنظیمات خواندن و تصویر شخصی قبلی را به ارث می‌برد و برای تنظیمات ظاهری جدید کلید مجزایی دارد. در انتقال از بوم‌های قبلی، «رؤیای زعفران» انتخاب می‌شود. تغییرها در نمونهٔ طراحی باقی مانده‌اند. ادغام با Studio اصلی به تأیید بصری مالک محصول وابسته است. [ورودی نسخهٔ بازیابی](fallback/botanical/index.html) · [نتیجهٔ آزمون هویت و بازیابی](qa/saffron-identity.txt)

