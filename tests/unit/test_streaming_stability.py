"""Characterize observed instability and preserve immutable output safeguards."""

import pytest

from persianasr.streaming import Agreement, HypothesisWord, StreamError, token_key


def words(texts):
    return [HypothesisWord(text, i * 0.2, (i + 1) * 0.2) for i, text in enumerate(texts)]


@pytest.mark.parametrize(
    "before,after",
    [
        (["با", "ایک", "واکسن", "بعد"], ["با", "یک", "واکسن", "بعد"]),
        (["کم", "تر", "باشد", "بعد"], ["کمتر", "باشد", "بعد"]),
        (["بازی", "بعد"], ["یعنی", "بعد"]),
        (["ایمان", "بعد"], ["این", "منطقه", "بعد"]),
    ],
)
def test_observed_prefix_revisions_never_silently_rewrite_committed_words(before, after):
    agreement = Agreement()
    agreement.update(words(before))
    accepted, _ = agreement.update(words(before))
    snapshot = tuple(agreement.committed)
    assert accepted and snapshot
    assert agreement.update(words(after))[0] == []
    with pytest.raises(StreamError, match="unstable_committed_prefix"):
        agreement.update(words(after), final=True)
    assert tuple(agreement.committed) == snapshot


@pytest.mark.parametrize(
    "before,after",
    [
        ("مي‌روم،", "می‌روم"),
        ("كتاب", "کتاب"),
        ("ا\u0653ب", "آب"),
    ],
)
def test_unicode_equivalents_match_without_rewriting_already_committed_raw_text(before, after):
    agreement = Agreement()
    agreement.update(words([before, "بعد"]))
    agreement.update(words([before, "بعد"]))
    snapshot = tuple(agreement.committed)
    agreement.update(words([after, "پایان"]), final=True)
    assert agreement.committed[0] == snapshot[0]
    assert agreement.committed[0].text == before
    assert token_key(before) == token_key(after)


def test_normalization_preserves_meaningful_persian_boundaries_and_repetitions():
    assert token_key("ایک") != token_key("یک")
    assert token_key("کم تر") != token_key("کمتر")
    assert token_key("می‌روم") != token_key("میروم")
    agreement = Agreement()
    repeated = words(["سلام", "سلام", "بعد"])
    agreement.update(repeated)
    accepted, _ = agreement.update(repeated)
    assert [w.text for w in accepted] == ["سلام", "سلام"]
