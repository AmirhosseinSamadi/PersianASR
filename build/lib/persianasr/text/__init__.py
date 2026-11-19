"""Conservative orthographic policies; raw text must never pass through these implicitly."""

import re
import unicodedata
from typing import Literal

from persianasr.schemas import Contract


class NormalizationPolicy(Contract):
    unicode_form: Literal["NFC", "NFKC"] = "NFC"
    digits: Literal["preserve", "persian", "latin"] = "preserve"
    zwnj: Literal["preserve", "space", "remove"] = "preserve"
    punctuation_spacing: bool = True
    strip_punctuation: bool = False


DISPLAY = NormalizationPolicy()
# Keep ZWNJ/digits/punctuation unless the experiment explicitly changes this policy.
EVALUATION = NormalizationPolicy(punctuation_spacing=False)


def normalize(text: str, policy: NormalizationPolicy = DISPLAY) -> str:
    value = unicodedata.normalize(policy.unicode_form, text).translate(str.maketrans("يك", "یک"))
    if policy.digits == "persian":
        value = value.translate(str.maketrans("0123456789٠١٢٣٤٥٦٧٨٩", "۰۱۲۳۴۵۶۷۸۹۰۱۲۳۴۵۶۷۸۹"))
    elif policy.digits == "latin":
        value = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    if policy.zwnj != "preserve":
        value = value.replace("\u200c", " " if policy.zwnj == "space" else "")
    if policy.strip_punctuation:
        value = "".join(" " if unicodedata.category(c).startswith("P") else c for c in value)
    if policy.punctuation_spacing:
        # Only Persian marks: avoid altering decimal points, URLs, or technical notation.
        value = re.sub(r"\s+([،؛؟])", r"\1", value)
        value = re.sub(r"([،؛؟])(?=[^\s،؛؟])", r"\1 ", value)
    return " ".join(value.split())
