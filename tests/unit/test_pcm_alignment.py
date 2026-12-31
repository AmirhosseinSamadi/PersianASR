import io
import wave
from types import SimpleNamespace
from uuid import uuid4

import pytest

from persianasr import meeting_resources
from persianasr.speaker_attribution import attribute
from persianasr.studio_speakers import PCM_SETTINGS, projection


def wav_bytes(samples, width=2, channels=1):
    stream = io.BytesIO()
    with wave.open(stream, "wb") as w:
        w.setparams((channels, width, 1000, 0, "NONE", ""))
        w.writeframes(samples)
    return stream.getvalue()


def turn(actor, a, b):
    return SimpleNamespace(speaker_id=actor, start_frame=a, end_frame=b, origin="model")


region = SimpleNamespace(start=0, end=1, id="r")


@pytest.mark.parametrize("width,channels", [(1, 1), (2, 1), (3, 2), (4, 1)])
def test_padding_and_legacy_digest(width, channels):
    zero = (b"\x80" if width == 1 else b"\x00") * width * channels
    signal = zero[:-1] + b"\x02"
    data = wav_bytes(zero * 200 + signal * 700 + zero * 100, width, channels)
    run = SimpleNamespace(
        settings_digest=PCM_SETTINGS,
        audio=SimpleNamespace(
            sample_rate=1000, frame_count=1000, channels=channels, sample_width_bytes=width
        ),
    )
    source = SimpleNamespace(regions=[region])
    turns = [turn("A", 200, 820)]
    result = projection(run, turns, source, {}, data)["r"]
    assert result["state"] == "single" and result["coverage"] == 0.62
    run.settings_digest = "historic"
    assert projection(run, turns, source, {}, data)["r"]["state"] == "unknown"


@pytest.mark.parametrize(
    "turns,expected",
    [
        ([turn("A", 0, 940), turn("B", 940, 1000)], "ambiguous"),
        ([turn("A", 0, 660), turn("B", 500, 1000)], "overlap"),
        ([turn("A", 0, 990), turn(None, 990, 1000)], "unknown"),
        ([turn("A", 0, 340), turn("A", 650, 1000)], "unknown"),
        ([turn("A", 0, 749)], "unknown"),
        ([turn("A", 0, 750)], "single"),
        ([], "unknown"),
    ],
)
def test_evidence_thresholds(turns, expected):
    with wave.open(io.BytesIO(wav_bytes(b"\x01\x00" * 1000))) as f:
        assert attribute(turns, region, 1000, 1000, {}, pcm=f)["state"] == expected


def test_silence_cannot_supply_support():
    with wave.open(io.BytesIO(wav_bytes(bytes(12000)))) as f:
        r = SimpleNamespace(start=0, end=6, id="r")
        assert attribute([turn("A", 0, 6000)], r, 1000, 6000, {}, pcm=f)["state"] == "unknown"
    with wave.open(io.BytesIO(wav_bytes(bytes(800) + b"\x01\x00" * 600))) as f:
        assert attribute([turn("A", 0, 780)], region, 1000, 1000, {}, pcm=f)["state"] == "unknown"


def test_explicit_correction_precedes_projection():
    event = uuid4()
    r = attribute([], region, 1000, 1000, {"r": ("B", event)}, pcm=object())
    assert r["origin"] == "human" and r["speakers"] == ["B"] and r["event_id"] == str(event)


def test_commit_pressure_stops_before_load(monkeypatch):
    monkeypatch.setattr(meeting_resources, "available_ram", lambda: 5 * 1024**3)
    monkeypatch.setattr(meeting_resources, "system_commit", lambda: (5000, 100))
    with pytest.raises(ValueError, match="Insufficient commit"):
        meeting_resources.require_small_cpu_memory(1000)


@pytest.mark.parametrize("failure", [False, True])
def test_cpu_studio_probes_cuda_without_skipping_checks(monkeypatch, failure):
    import json
    import subprocess
    import sys

    from persianasr import profiles
    from persianasr.config import AppConfig

    config = profiles.profile_config(AppConfig(), "small-cpu")
    checked = []

    def probe(command, **kwargs):
        assert command[-1] == "persianasr.profile_probe"
        if failure:
            raise OSError("child unavailable")
        return SimpleNamespace(
            stdout=json.dumps(
                {
                    key: {"id": key, "available": False}
                    for key, row in profiles.PROFILES.items()
                    if row.device == "cuda"
                }
            )
        )

    def readiness(config, key):
        checked.append(key)
        return {"id": key, "available": True}

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(subprocess, "run", probe)
    monkeypatch.setattr(profiles, "readiness", readiness)
    result = profiles.studio_readiness(config, isolate_cuda=True)
    assert [r["id"] for r in result] == list(profiles.PROFILES)
    assert checked == (list(profiles.PROFILES) if failure else ["legacy-large-cpu", "small-cpu"])
    assert result[1]["available"] is failure
