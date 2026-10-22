"""Generate an original one-second tone fixture, with no recorded speech or personal data."""

import math
import struct
import wave
from pathlib import Path


def main() -> None:
    path = Path(__file__).resolve().parents[1] / "examples" / "sample.wav"
    path.parent.mkdir(exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setparams((1, 2, 16000, 16000, "NONE", "not compressed"))
        handle.writeframes(
            b"".join(
                struct.pack("<h", int(2000 * math.sin(2 * math.pi * 440 * i / 16000)))
                for i in range(16000)
            )
        )
    print(f"Generated synthetic tone (NOT Persian speech): {path}")


if __name__ == "__main__":
    main()
