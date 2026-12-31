"""Isolated Windows CPU child for the approved Sherpa assets."""

import array
import json
import socket
import sys
import time
import wave
from pathlib import Path


def main():
    root = Path(sys.argv[1])
    sys.path.insert(0, str(root / "runtime"))
    network_calls = []

    def deny_network(event, _):
        if event.startswith("socket."):
            network_calls.append(event)
            raise PermissionError("Network disabled for speaker inference")

    sys.addaudithook(deny_network)
    if "startup-test" in sys.argv:
        try:
            socket.socket()
        except PermissionError:
            network_calls.clear()
        else:
            raise RuntimeError("Python network gate failed")

    import sherpa_onnx as sherpa

    start = time.perf_counter()
    config = sherpa.OfflineSpeakerDiarizationConfig(
        segmentation=sherpa.OfflineSpeakerSegmentationModelConfig(
            pyannote=sherpa.OfflineSpeakerSegmentationPyannoteModelConfig(
                model=str(root / "segmentation-fp32.onnx"), window_shift_ratio=0.1
            ),
            provider="cpu",
            num_threads=2,
        ),
        embedding=sherpa.SpeakerEmbeddingExtractorConfig(
            model=str(root / "wespeaker_en_voxceleb_resnet34_LM.onnx"),
            provider="cpu",
            num_threads=2,
        ),
        clustering=sherpa.FastClusteringConfig(num_clusters=int(sys.argv[3]), threshold=0.5),
        min_duration_on=0.3,
        min_duration_off=0.5,
    )
    if not config.validate():
        raise ValueError("Invalid native configuration")
    engine = sherpa.OfflineSpeakerDiarization(config)
    print(json.dumps({"phase": "loaded", "load_seconds": time.perf_counter() - start}), flush=True)
    with wave.open(sys.argv[2], "rb") as wav:
        frames = wav.getnframes()
        if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (
            engine.sample_rate,
            1,
            2,
        ):
            raise ValueError("Expected 16 kHz mono PCM16")
        if engine.sample_rate != 16000 or not 1 <= frames <= 16000 * 3600:
            raise ValueError("Audio outside preflight limits")
        cancel_file = Path(sys.argv[4])
        samples = array.array("f")
        while len(samples) < frames:
            if cancel_file.exists():
                return
            pcm = array.array("h", wav.readframes(min(frames - len(samples), 65536)))
            if not pcm:
                raise ValueError("Truncated normalized audio")
            samples.extend(sample / 32768 for sample in pcm)

    def progress(done, total):
        if done == 1:
            print(json.dumps({"phase": "processing", "chunks": total}), flush=True)
        return int(cancel_file.exists())

    started = time.perf_counter()
    turns = engine.process(samples, callback=progress).sort_by_start_time()
    if cancel_file.exists():
        print(json.dumps({"phase": "cancelled", "network_attempts": network_calls}), flush=True)
        return
    print(
        json.dumps(
            {
                "phase": "complete",
                "seconds": time.perf_counter() - started,
                "source_frames": frames,
                "sample_rate": engine.sample_rate,
                "network_attempts": network_calls,
                "turns": [
                    {"speaker": row.speaker, "start": row.start, "end": row.end} for row in turns
                ],
            },
            allow_nan=False,
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
