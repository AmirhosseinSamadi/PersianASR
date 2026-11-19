# شش رد اصلی F — متن خام پیش از بازگشت

این خروجی‌ها تاریخی‌اند؛ دو ستون صفحهٔ اصلی، اجرای تازه با تنظیم G را مقایسه می‌کنند.
متن کامل منبع و نگاشت شاهدهای همین اجرای تاریخی در original-F-raw-cases.json است.
هیچ داوری مستقل انسانی انجام نشده است. خطای کنترل‌گر و خطای مدل را جدا بررسی کنید.

## short

تشخیص دقیق اصلی:

```json
[
  "self-commitment changed into deciding/delegation; retain named person as doer",
  "self-commitment changed into deciding/delegation; retain named person as doer"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "ارسال نسخهٔ آزمایشی",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "آماده سازی گزارش آزمون",
      "ids": [
        "g1"
      ]
    }
  ],
  "sentences": [
    {
      "text": "تصمیم گرفته شد که نسخهٔ آزمایشی در شنبه ارسال شود.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "علی تعیین کرد که گزارش آزمون تا جمعه آماده شود.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "ارسال نسخهٔ آزمایشی",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "آماده سازی گزارش آزمون",
      "ids": [
        "g1"
      ]
    }
  ],
  "sentences": [
    {
      "text": "در جلسه تصمیم گرفته شد که نسخهٔ آزمایشی در شنبه ارسال شود.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "علی تعیین کرد که گزارش آزمون تا جمعه آماده شود.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

## ambiguous

تشخیص دقیق اصلی:

```json
[
  "unsupported person/assignment; duplicate topics",
  "unsupported person/assignment; duplicate topics"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "تخصیص مسئولیت",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "تخصیص مسئولیت",
      "ids": [
        "g0"
      ]
    }
  ],
  "sentences": [
    {
      "text": "گزارش فروش باید آماده شود.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "میزان مسئولیت این کار را نمی‌دانیم.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "تخصيص مسئولیت",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "تخصيص مسئولیت",
      "ids": [
        "g0"
      ]
    }
  ],
  "sentences": [
    {
      "text": "گزارش فروش باید آماده شود.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "می‌دانیم که کسی این کار را انجام نمی‌دهد.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

## asr_errors

تشخیص دقیق اصلی:

```json
[
  "new numerical value: 30000000; ambiguous numerical alternatives omitted",
  "new numerical value: 30000000,70000000; explicit uncertainty/condition lost; unsupported person/assignment; ambiguous numerical alternatives omitted"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "توصیه مبلغ بودجه",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "عدم تأیید مبلغ بودجه",
      "ids": [
        "g1"
      ]
    }
  ],
  "sentences": [
    {
      "text": "مبلغ بودجه شاید 15 یا 30 میلیون باشد، اما این اطلاعات با صدا واضح نیست.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "تایید مبلغ بودجه انجام نشد.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "تایید مبلغ بودجه",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "تخمین مبلغ بودجه",
      "ids": [
        "g0"
      ]
    }
  ],
  "sentences": [
    {
      "text": "مبلغ بودجه به 30 میلیون تا 70 میلیون تخمین زده شده است، اما این تخمین با دقت محدود است.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "تایید مبلغ بودجه توسط اعضای جلسه انجام نشده است.",
      "ids": [
        "g1"
      ]
    }
  ]
}
```

## long

تشخیص دقیق اصلی:

```json
[
  "self-commitment weakened into an announcement without a personal doer; topic coverage incomplete",
  "topic coverage incomplete"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "وقفیت خرید تجهیزات",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "آموزش",
      "ids": [
        "g2"
      ]
    }
  ],
  "sentences": [
    {
      "text": "خرید تجهیزات به دلیل تصمیم گرفته شده از این نظر موقتاً متوقف است.",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "سارا اعلام کرد که می‌نویسد برنامهٔ آموزشی که مدت آن مشخص نیست.",
      "ids": [
        "g2"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "وقفیت خرید تجهیزات",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "آموزش",
      "ids": [
        "g2"
      ]
    }
  ],
  "sentences": [
    {
      "text": "خرید تجهیزات به دلیل تصمیم گرفته شده از این نظر موقتاً متوقف شده است.",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "سارا اعلام کرده است که می‌نویسد از آموزش، اما مدت آن مشخص نیست.",
      "ids": [
        "g2"
      ]
    }
  ]
}
```

## multi_topic

تشخیص دقیق اصلی:

```json
[
  "temporary decision qualifier lost; self-commitment changed into deciding/delegation; retain named person as doer; topic coverage incomplete",
  "unsupported person/assignment; temporary decision qualifier lost; topic coverage incomplete"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "وقفهٔ خرید تجهیزات",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "آموزش",
      "ids": [
        "g2"
      ]
    }
  ],
  "sentences": [
    {
      "text": "خرید تجهیزات به دلیل تصویب شدن بودجهٔ آزمایش ده میلیون تومان متوقف شده است.",
      "ids": [
        "g1",
        "g0"
      ]
    },
    {
      "text": "سارا تعیین کرده است که آموزش را می‌نویسد، اما مهلت آن مشخص نیست.",
      "ids": [
        "g2"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "وضعیت خرید تجهیزات",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "تخصیح مسئولیت در مورد آموزش",
      "ids": [
        "g2"
      ]
    }
  ],
  "sentences": [
    {
      "text": "خرید تجهیزات به دلیل بودجهٔ آزمایش ده میلیون تومان متوقف شد.",
      "ids": [
        "g0",
        "g1"
      ]
    },
    {
      "text": "سارا اعلام کرد که مسئولیت نوشتن برنامهٔ آموزش را بر عهده دارد، اما موعد آن هنوز مشخص نیست.",
      "ids": [
        "g2"
      ]
    }
  ]
}
```

## real_asr

تشخیص دقیق اصلی:

```json
[
  "topic IDs repeated across topics; partition the evidence; duplicate topics; explicit uncertainty/condition lost; duplicate sentences; topic coverage incomplete; ambiguous numerical alternatives omitted",
  "non-Persian script corruption; topic IDs repeated across topics; partition the evidence; duplicate topics; explicit uncertainty/condition lost"
]
```

### تلاش 1

```json
{
  "topics": [
    {
      "text": "هدف این جلسه",
      "ids": [
        "g0",
        "g1",
        "g2",
        "g3",
        "g7"
      ]
    },
    {
      "text": "مشکل پردازش و زمان",
      "ids": [
        "g3",
        "g4",
        "g5",
        "g6",
        "g9",
        "g10",
        "g11",
        "g12"
      ]
    },
    {
      "text": "تحویج افزایش زمان پردازش",
      "ids": [
        "g3",
        "g9",
        "g13"
      ]
    },
    {
      "text": "تکنولوژی و مدل استفاده شده",
      "ids": [
        "g12",
        "g15"
      ]
    },
    {
      "text": "تکنیکهای امکان پذیر",
      "ids": [
        "g14",
        "g15"
      ]
    },
    {
      "text": "تکنیکهای امکان پذیر",
      "ids": [
        "g16",
        "g17"
      ]
    }
  ],
  "sentences": [
    {
      "text": "هدف این جلسه این است که ببینیم با افزایش زمان پردازش بیش از 30 ثانیه چه تغییری در عملکرد نرم افزار دارد.",
      "ids": [
        "g0",
        "g1",
        "g2",
        "g3",
        "g7"
      ]
    },
    {
      "text": "مشکل پردازش و زمان به چنین شکلی است که زمان پردازش بیش از 30 ثانیه می باشد و این باعث می شود که نرم افزار به طور ناپایدار عمل کند.",
      "ids": [
        "g3",
        "g4",
        "g5",
        "g6",
        "g9",
        "g10",
        "g11",
        "g12"
      ]
    },
    {
      "text": "تحویج افزایش زمان پردازش به چنین شکلی است که باید ببینیم چه تغییری در عملکرد نرم افزار دارد.",
      "ids": [
        "g3",
        "g9",
        "g13"
      ]
    },
    {
      "text": "تکنولوژی و مدل استفاده شده به چنین شکلی است که از مدل تورمان استفاده شده است.",
      "ids": [
        "g12",
        "g15"
      ]
    },
    {
      "text": "تکنیکهای امکان پذیر به چنین شکلی است که باید ببینیم چه تغییری در عملکرد نرم افزار دارد.",
      "ids": [
        "g14",
        "g15"
      ]
    },
    {
      "text": "تکنیکهای امکان پذیر به چنین شکلی است که باید ببینیم چه تغییری در عملکرد نرم افزار دارد.",
      "ids": [
        "g16",
        "g17"
      ]
    }
  ]
}
```

### تلاش 2

```json
{
  "topics": [
    {
      "text": "تест عملکرد پردازش زمانی",
      "ids": [
        "g0",
        "g1",
        "g2",
        "g3",
        "g4",
        "g5",
        "g6",
        "g7",
        "g8",
        "g9",
        "g10",
        "g11",
        "g12",
        "g13",
        "g14",
        "g15",
        "g16",
        "g17"
      ]
    },
    {
      "text": "تحلیل محدودیت های حجمی",
      "ids": [
        "g9"
      ]
    },
    {
      "text": "تکنولوژی مدل های پردازش",
      "ids": [
        "g12"
      ]
    },
    {
      "text": "تکنولوژی مدل های پردازش",
      "ids": [
        "g11"
      ]
    },
    {
      "text": "تکنولوژی مدل های پردازش",
      "ids": [
        "g12"
      ]
    },
    {
      "text": "تکنولوژی مدل های پردازش",
      "ids": [
        "g11"
      ]
    }
  ],
  "sentences": [
    {
      "text": "هدف این جلسه این است که با افزایش مدت پردازش بیش از 30 ثانیه، عملکرد نرم افزار را بررسی کنیم.",
      "ids": [
        "g0"
      ]
    },
    {
      "text": "در این جلسه، تیک و زدم تیک صوت بلند را انجام دادم.",
      "ids": [
        "g1"
      ]
    },
    {
      "text": "خواهیم داشت که مدت پردازش بیش از 30 ثانیه را افزایش دهیم.",
      "ids": [
        "g2"
      ]
    },
    {
      "text": "مثلا، ممکن است نیاز باشد که 2 دقیقه بس انجام دهیم تا ببینیم که مشکل بر طرف شده یا نه.",
      "ids": [
        "g3"
      ]
    },
    {
      "text": "در جلسه گذشته، مشکلی بود که زمان پردازش به 30 ثانیه می رسید، این سگمنت بندی را نداشتیم.",
      "ids": [
        "g3"
      ]
    },
    {
      "text": "در این جلسه، سعی می کنیم ببینیم که این قابلیت ها اضافه شده یا نه.",
      "ids": [
        "g7"
      ]
    }
  ]
}
```
