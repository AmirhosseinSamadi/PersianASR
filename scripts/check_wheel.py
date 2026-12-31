"""Check that the wheel ships Studio and independent model reference data."""

import json
import sys
from pathlib import Path
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as wheel:
    expected = (Path(__file__).parent / "windows_kit/package-files.txt").read_text().splitlines()
    metadata = [
        "persianasr-0.9.0.dist-info/" + name
        for name in ("METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD")
    ]
    if sorted(wheel.namelist()) != sorted(expected + metadata):
        raise ValueError("Package content differs from the reviewed list")
    for name in (
        "studio.html",
        "studio.css",
        "studio.js",
        "workspace.js",
        "meeting.js",
        "intelligence.js",
        "intelligence.css",
        "assets/Vazirmatn-Regular.woff2",
        "assets/Vazirmatn-Bold.woff2",
        "assets/Vazirmatn-OFL.txt",
        "recorder.js",
        "capture-worklet.js",
        "drafts.js",
        "live.js",
        "live-worklet.js",
        "live-ui.js",
    ):
        assert wheel.read("persianasr/" + name), name
    reference = json.loads(wheel.read("persianasr/backends/whisper-trusted-assets.json"))
    for asset in (
        "index.html",
        "app.js",
        "controls.js",
        "report.js",
        "appearance.js",
        "speakers.js",
        "assistant.js",
        "documents.js",
        "assistant.css",
        "app.css",
        "workspace.css",
        "tokens.css",
        *(
            f"assets/{art}.jpg"
            for art in (
                "saffron-dream",
                "iris-garden",
                "sorbet",
                "moonlight",
                "nocturne",
                "cover-crocus",
                "cover-geometry",
                "cover-water",
            )
        ),
    ):
        assert wheel.read("persianasr/canvas/" + asset), asset
    assert reference["model_id"] == "openai/whisper-large-v3"
    assert reference["publisher_signature_verified"] is False
    assert len(reference["files"]) == 10
    for module in ("benchmark", "experiment", "streaming"):
        assert wheel.read("persianasr/evaluation/" + module + ".py"), module
    assert wheel.read("persianasr/studio_storage.py")
    assert wheel.read("persianasr/studio_launcher.py")
    assert wheel.read("persianasr/streaming.py")
    assert wheel.read("persianasr/studio_stream.py")
    assert wheel.read("persianasr/backends/accelerated.py")
    assert all(not n.endswith((".wav", ".safetensors", ".bin", ".onnx")) for n in wheel.namelist())
print("Wheel Studio, benchmark modules and pinned reference present; no audio or model weights")
