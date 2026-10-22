from collections import Counter
from itertools import product

import pytest

from persianasr.evaluation import edit_counts
from persianasr.evaluation.alignment import align_errors


def test_known_alignment():
    errors = align_errors("سلام دوست عزیز".split(), "سلام همکار عزیز امروز".split())
    assert [edit.operation for edit in errors] == ["substitution", "insertion"]
    assert errors[0].reference == "دوست"
    assert errors[0].prediction == "همکار"
    assert (errors[0].reference_index, errors[0].prediction_index) == (1, 1)
    assert errors[1].reference is None
    assert errors[1].reference_index == 3


def test_alignment_counts_match_metric_for_all_short_pairs():
    sequences = [tokens for length in range(4) for tokens in product(("الف", "ب"), repeat=length)]
    for reference, prediction in product(sequences, repeat=2):
        counts = edit_counts(reference, prediction)
        errors = Counter(edit.operation for edit in align_errors(reference, prediction))
        assert errors["substitution"] == counts.substitutions
        assert errors["deletion"] == counts.deletions
        assert errors["insertion"] == counts.insertions


def test_empty_sides():
    assert align_errors([], []) == ()
    assert align_errors(["کلمه"], [])[0].prediction is None
    assert align_errors([], ["کلمه"])[0].reference is None


def test_traceback_budget():
    with pytest.raises(ValueError, match="budget"):
        align_errors(["a"] * 10, ["b"] * 10, max_cells=100)
