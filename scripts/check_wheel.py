"""Check that the wheel ships Studio and independent model reference data."""

import json
import sys
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as wheel:
    for name in (
        "studio.html",
        "studio.css",
        "studio.js",
        "workspace.js",
        "recorder.js",
        "capture-worklet.js",
        "drafts.js",
        "live.js",
        "live-worklet.js",
        "live-ui.js",
    ):
        assert wheel.read("persianasr/" + name), name
    reference = json.loads(wheel.read("persianasr/backends/whisper-trusted-assets.json"))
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
