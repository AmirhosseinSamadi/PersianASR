"""Run native Sherpa preflight with local synthetic voices and bounded resources."""

import array
import hashlib
import json
import subprocess
import sys
import tarfile
import threading
import time
import wave

from p3_acquire_speaker import ROOT, SCOPE, STORE, verify

from persianasr.meeting_resources import MIN_AVAILABLE_RAM, ResourceSampler, available_ram
from persianasr.studio_windows_job import contain_studio_children

EVIDENCE = ROOT / "docs/product/p3-speakers"
RATE = 16000


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def prepare():
    for item in json.loads(SCOPE.read_text(encoding="utf-8"))["artifacts"]:
        verify(STORE / item["name"], item)
    archive = STORE / "sherpa-onnx-pyannote-segmentation-3-0.tar.bz2"
    with tarfile.open(archive, "r:bz2") as stream:
        for source, target, limits in (
            ("model.onnx", "segmentation-fp32.onnx", 20 * 1024**2),
            ("LICENSE", "SEGMENTATION-LICENSE.txt", 64 * 1024),
        ):
            member = stream.getmember("sherpa-onnx-pyannote-segmentation-3-0/" + source)
            if not member.isfile() or not 0 < member.size <= limits:
                raise ValueError("Unexpected archive member")
            with stream.extractfile(member) as item:
                (STORE / target).write_bytes(item.read())
    with (STORE / "segmentation-fp32.onnx").open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fixture():
    signals = []
    for voice in ["DAVID", "ZIRA"]:
        with wave.open(str(STORE / "speech-fixture" / (voice + ".wav")), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2):
                raise ValueError("Fixture voices must be 16 kHz mono PCM")
            signals.append(array.array("h", wav.readframes(wav.getnframes())))
    clock = RATE // 2
    reference = []
    intervals = []
    for ix, speaker in enumerate([0, 1, 0, 1]):
        samples = signals[speaker]
        intervals.append((clock, samples))
        reference.append(
            {"speaker": speaker, "start": clock / RATE, "end": (clock + len(samples)) / RATE}
        )
        clock += len(samples) + (RATE // 2 if ix != 2 else -RATE)
    mix = array.array("h", [0]) * clock
    for offset, samples in intervals:
        for index, value in enumerate(samples, offset):
            mix[index] += value // 2
    audio = STORE / "controlled-two-voices.wav"
    with wave.open(str(audio), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(mix.tobytes())
    save(
        EVIDENCE / "synthetic-reference.json",
        {
            "provenance": (
                "Local Windows SAPI David and Zira voices. Clip bounds include internal silences. "
                "No manual speech annotations."
            ),
            "scoring": "preflight smoke only; clip placement cannot establish DER",
            "audio_sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
            "duration_seconds": len(mix) / RATE,
            "placements": reference,
        },
    )
    browser = STORE / "controlled-two-voices-short.wav"
    short = array.array("h", [0]) * (18 * RATE)
    for offset, speaker, duration in [
        (RATE // 2, 0, 7 * RATE),
        (7 * RATE, 1, 7 * RATE),
        (14 * RATE, 0, 3 * RATE),
    ]:
        for index, value in enumerate(signals[speaker][:duration], offset):
            short[index] += value // 2
    with wave.open(str(browser), "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        wav.writeframes(short.tobytes())
    return audio


def invoke(audio, clusters, *, cancel=False):
    if (available_ram() or 0) < MIN_AVAILABLE_RAM:
        raise RuntimeError("Minimum available RAM gate")
    flag = STORE / f"cancel-{clusters}.flag"
    flag.unlink(missing_ok=True)
    logs = []
    args = [
        sys._base_executable,
        "-B",
        "-I",
        "-S",
        str(ROOT / "src/persianasr/speaker_native.py"),
        str(STORE),
        str(audio),
        str(clusters),
        str(flag),
        "startup-test",
    ]
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        watcher = ResourceSampler(child.pid)

        def capture():
            for line in child.stdout:
                logs.append(line.rstrip())
                if cancel and '"phase": "processing"' in line:
                    flag.touch()

        reader = threading.Thread(target=capture)
        reader.start()
        deadline = time.monotonic() + 120
        reason = None
        while child.poll() is None:
            if watcher.ram_pressure or (available_ram() or 0) < MIN_AVAILABLE_RAM:
                reason = "RAM minimum breached"
            elif time.monotonic() >= deadline:
                reason = "Preflight timeout"
            if reason:
                child.kill()
                break
            time.sleep(0.1)
        code = child.wait(timeout=10)
        reader.join(timeout=5)
        stderr = child.stderr.read()
        measurements = watcher.close()
    flag.unlink(missing_ok=True)
    values = [json.loads(line) for line in logs if line.startswith("{")]
    end = values[-1] if values else {}
    expected = "cancelled" if cancel else "complete"
    turns = end.get("turns", [])
    bounded = bool(turns) and all(
        0 <= r["start"] < r["end"] <= end["source_frames"] / RATE + 1 / RATE for r in turns
    )
    passed = (
        code == 0
        and not reason
        and end.get("phase") == expected
        and not end.get("network_attempts")
        and (cancel or bounded)
        and (measurements["minimum_system_available_bytes"] or 0) >= MIN_AVAILABLE_RAM
        and (measurements["peak_ram_bytes"] or 0) >= 64 * 1024**2
        and measurements["peak_gpu_mib"] is not None
        and measurements["peak_gpu_mib"] <= 3584
    )
    return {
        "speaker_count_request": clusters,
        "passed": passed,
        "expected": expected,
        "exit_code": code,
        "child_exited": child.poll() is not None,
        "stop_reason": reason,
        "events": values,
        "worker_stdout": logs,
        "worker_stderr": stderr,
        "resources": measurements,
        "unique_tracks": len({r["speaker"] for r in turns}),
    }


def main():
    contain_studio_children()
    results = {"device": "cpu", "environment": "isolated verified wheels; network-restricted shell"}
    try:
        results["fp32_graph_sha256"] = prepare()
        audio = fixture()
        results["runs"] = []
        for count, cancel in ((-1, False), (2, False), (2, True)):
            run = invoke(audio, count, cancel=cancel)
            results["runs"].append(run)
            if not run["passed"]:
                break
        results["passed"] = len(results["runs"]) == 3 and all(
            run["passed"] for run in results["runs"]
        )
    except Exception as error:
        results.update(passed=False, error=f"{type(error).__name__}: {error}")
    save(EVIDENCE / "native-preflight.json", results)
    print(json.dumps(results, ensure_ascii=False))
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
