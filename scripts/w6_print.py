"""Exercise the existing print and Word renderers without touching a meeting."""

import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from persianasr.studio_documents import number, print_html, word

root = Path("docs/product")
out = root / "w6"
p5 = root / "p5-product"
proof = json.loads((root / "P5_ACCEPTANCE.json").read_bytes())
for name, expected in proof["sha256"].items():
    assert hashlib.sha256((p5 / name).read_bytes()).hexdigest() == expected
for name in ("evidence", "actions"):
    with ZipFile(p5 / (name + ".docx")) as archive:
        xml = archive.read("word/document.xml").decode()
        assert "w:bidi" in xml and "Tahoma" in xml
        assert "PAGE" in archive.read("word/footer1.xml").decode()
        for text in ("نسخهٔ گزارش ۳", "ترکیب ۲", "نسخهٔ متن ۱", "رعنا", "چهارشنبه"):
            assert text in xml
        if name == "evidence":
            assert "تأیید کتبی واحد امنیت" in xml and "شواهد و ارجاع" in xml
        else:
            assert "<w:tblHeader" in xml
rows = [
    ("title", "آزمون صفحه‌بندی سند فارسی"),
    ("meta", "نمونهٔ ساختگی برای بررسی چاپ و جدول چندصفحه‌ای"),
    ("heading", "مرور اقدام‌ها"),
]
for i in range(1, 37):
    rows.append(
        (
            "action",
            "در صورت تأیید کتبی، نتیجهٔ بررسی پروندهٔ "
            + number(i)
            + " به گروه عملیات ارسال شود. | مسئول: رعنا | موعد: چهارشنبه · ثبت انسانی",
        )
    )
rows.extend([("heading", "پایان بررسی"), ("body", "پایان نمونهٔ آزمایشی سی‌وشش ردیفی")])
(out / "pagination.docx").write_bytes(word(rows))
(out / "pagination.html").write_bytes(print_html(rows))
print(
    "Verified P5 hashes, revisions, metadata, conditional evidence and table. "
    "W6 layout fixture ready."
)
