import pytest

from persianasr.evaluation import aggregate, cer, rtf, wer


def test_known_edits():
    counts = wer("one two three", "one four three five")
    assert (counts.substitutions, counts.deletions, counts.insertions) == (1, 0, 1)
    assert counts.reference_units == 3
    assert counts.rate == pytest.approx(2 / 3)
    assert cer("کتاب", "کباب").rate == 0.25


@pytest.mark.parametrize(
    ("reference", "prediction", "rate", "errors"),
    [
        ("", "", 0.0, 0),
        ("", "a b", None, 2),
        ("a b", "", 1.0, 2),
        ("a", "a", 0.0, 0),
        ("a", "b c d", 3.0, 3),
    ],
)
def test_empty_and_extreme(reference, prediction, rate, errors):
    counts = wer(reference, prediction)
    assert counts.rate == rate
    assert counts.errors == errors


def test_character_policy():
    assert cer("a b", "ab").deletions == 1
    assert cer("می\u200cروم", "میروم").deletions == 1


def test_corpus_aggregation_is_not_mean_rate():
    counts = aggregate([wer("a", "b"), wer("b " * 9, "b " * 9)])
    assert counts.reference_units == 10
    assert counts.rate == 0.1
    assert aggregate([wer("", "insert"), wer("word", "word")]).rate == 1.0


@pytest.mark.parametrize(
    ("processing", "audio"), [(-1, 1), (1, 0), (float("nan"), 1), (1, float("inf"))]
)
def test_invalid_rtf(processing, audio):
    with pytest.raises(ValueError):
        rtf(processing, audio)


def test_rtf():
    assert rtf(2, 4) == 0.5
