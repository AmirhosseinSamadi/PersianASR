"""Memory accounting checks; empty phases are unknown, not fabricated zero peaks."""

from scripts.diagnose_meeting_memory import interval


def test_unsampled_phase_is_unknown():
    result = interval([], 0, 1)
    assert result["samples"] == 0
    assert result["available_min"] is None and result["working_set_peak"] is None


def test_phase_bounds_and_nonadditive_memory_fields():
    samples = [
        {
            "time": n,
            "system": {"available": 100 - n, "physical_load_percent": n},
            "parent": {"working_set": 10},
            "child": {"working_set": n * 10, "private": n * 20} if n else None,
        }
        for n in range(4)
    ]
    result = interval(samples, 1, 2)
    assert result["samples"] == 2
    assert result["available_min"] == 98
    assert result["working_set_peak"] == 20
    assert result["private_peak"] == 40
    assert "total_ram" not in result  # These overlap; summing them would double-count.
