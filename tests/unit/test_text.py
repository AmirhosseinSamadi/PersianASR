import pytest

from persianasr.text import EVALUATION, NormalizationPolicy, normalize


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("عربي كيان", "عربی کیان"),
        ("  سلام\n  دنیا\t", "سلام دنیا"),
        ("می\u200cروم", "می\u200cروم"),
        ("سلام ،دنیا؟خوب", "سلام، دنیا؟ خوب"),
        ("123.45 C++ https://example.com", "123.45 C++ https://example.com"),
        ("", ""),
    ],
)
def test_display(source, expected):
    assert normalize(source) == expected


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("preserve", "۱۲٣4"),
        ("persian", "۱۲۳۴"),
        ("latin", "1234"),
    ],
)
def test_digits(mode, expected):
    assert normalize("۱۲٣4", NormalizationPolicy(digits=mode)) == expected


def test_evaluation_explicit():
    assert normalize("سلام،دنیا", EVALUATION) == "سلام،دنیا"
    assert (
        normalize("می\u200cروم!", NormalizationPolicy(zwnj="space", strip_punctuation=True))
        == "می روم"
    )


def test_normalization_idempotent():
    text = "  كي ۱۲ می\u200cرود ،بله؟ "
    assert normalize(normalize(text)) == normalize(text)
