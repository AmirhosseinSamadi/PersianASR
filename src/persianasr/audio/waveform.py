"""Optional NumPy/SciPy conversion, preserving source metadata in DecodedAudio."""

from math import gcd

from persianasr.audio import DecodedAudio


def to_mono_float32(audio: DecodedAudio, target_rate: int = 16000):
    import numpy as np

    if target_rate <= 0:
        raise ValueError("Target rate must be positive")
    width = audio.metadata.sample_width_bytes
    if width == 1:
        samples = (np.frombuffer(audio.pcm, dtype=np.uint8).astype(np.float32) - 128) / 128
    elif width == 3:
        octets = np.frombuffer(audio.pcm, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        integers = octets[:, 0] | (octets[:, 1] << 8) | (octets[:, 2] << 16)
        integers = (integers ^ 0x800000) - 0x800000
        samples = integers.astype(np.float32) / 8388608
    else:
        samples = np.frombuffer(audio.pcm, dtype=f"<i{width}").astype(np.float32)
        samples /= float(1 << (width * 8 - 1))
    if audio.metadata.channels > 1:
        samples = samples.reshape(-1, audio.metadata.channels).mean(axis=1, dtype=np.float32)
    source_rate = audio.metadata.sample_rate
    if source_rate != target_rate:
        from scipy.signal import resample_poly

        divisor = gcd(source_rate, target_rate)
        samples = resample_poly(samples, target_rate // divisor, source_rate // divisor)
    return np.ascontiguousarray(samples, dtype=np.float32)
