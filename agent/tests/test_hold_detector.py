import pytest
import numpy as np
from agent.hold_detector.detector import HoldMusicDetector


def make_audio(freq_hz: float, duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    t = np.linspace(0, duration_s, int(sample_rate * duration_s))
    wave = (np.sin(2 * np.pi * freq_hz * t) * 32767).astype(np.int16)
    return wave.tobytes()


def make_silence(duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    return bytes(int(sample_rate * duration_s) * 2)


def make_speech_like(duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    rng = np.random.default_rng(42)  # fixed seed for determinism
    t = np.linspace(0, duration_s, int(sample_rate * duration_s))
    wave = np.zeros_like(t)
    for freq in [200, 400, 800, 1600, 3200]:
        wave += np.sin(2 * np.pi * freq * t + rng.random())
    wave = (wave / wave.max() * 16000).astype(np.int16)
    return wave.tobytes()


def test_pure_tone_is_hold_music():
    detector = HoldMusicDetector()
    audio = make_audio(440)
    assert detector.is_hold_music(audio) is True


def test_silence_is_not_hold_music():
    detector = HoldMusicDetector()
    audio = make_silence()
    assert detector.is_hold_music(audio) is False


def test_speech_like_audio_is_not_hold_music():
    detector = HoldMusicDetector()
    audio = make_speech_like()
    assert detector.is_hold_music(audio) is False
