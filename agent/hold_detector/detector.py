import numpy as np

SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2


class HoldMusicDetector:
    """
    Detects hold music by looking for sustained tonal audio with
    low spectral entropy (hold music is periodic; speech is not).
    """

    def __init__(self, silence_threshold: float = 0.01, entropy_threshold: float = 5.0):
        self.silence_threshold = silence_threshold
        self.entropy_threshold = entropy_threshold

    def is_hold_music(self, pcm_bytes: bytes) -> bool:
        if len(pcm_bytes) < BYTES_PER_SAMPLE:
            return False

        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0

        rms = float(np.sqrt(np.mean(samples ** 2)))
        if rms < self.silence_threshold:
            return False

        fft = np.abs(np.fft.rfft(samples))
        fft_norm = fft / (fft.sum() + 1e-10)
        entropy = float(-np.sum(fft_norm * np.log2(fft_norm + 1e-10)))

        return entropy < self.entropy_threshold
