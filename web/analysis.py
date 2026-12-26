"""
Prepares detector results for the website. The verdict comes from
src.detection.detector; this module only shapes it for the browser.
"""

import base64
from pathlib import Path

import librosa
import numpy as np

from config.settings import HOP_LENGTH, N_FFT, SAMPLE_RATE
from src.detection.detector import RailDetector, load_model
from src.preprocessing.audio_loader import AudioLoader


class UnreadableAudio(ValueError):
    """The upload could not be decoded or holds no usable sound."""


def _u8(values: np.ndarray) -> str:
    return base64.b64encode(np.clip(values * 255, 0, 255).astype(np.uint8).tobytes()).decode()


def envelope(audio: np.ndarray, columns: int) -> np.ndarray:
    """Peak level per column, scaled so the loudest column is 1."""
    peaks = np.array([np.abs(c).max() if len(c) else 0.0 for c in np.array_split(audio, columns)])
    return peaks / (peaks.max() or 1.0)


def spectrogram(audio: np.ndarray, sr: int, columns: int = 240, bands: int = 72) -> dict:
    mel = librosa.feature.melspectrogram(y=audio, sr=sr, n_mels=bands, n_fft=N_FFT, hop_length=HOP_LENGTH)
    db = (librosa.power_to_db(mel, ref=np.max) + 80) / 80
    idx = np.linspace(0, db.shape[1] - 1, min(columns, db.shape[1])).astype(int)
    picked = db[:, idx]
    return {"rows": bands, "columns": picked.shape[1], "data": _u8(picked)}


def model_summary() -> dict:
    """What the active model learned from and how it did on held-out recordings."""
    report = load_model()["report"]
    keys = ("recordings", "caught", "caught_range", "false_alarms", "false_alarms_range", "caught_by_type")
    return {
        "source": report["source"], "trained": report["trained"],
        "training_recordings": report["training_recordings"], "features": report["features"],
        "test": {k: report["test"][k] for k in keys},
        "harsh": {k: report["harsh"][k] for k in keys} if "harsh" in report else None,
    }


def analyze(path: Path, filename: str) -> dict:
    loader = AudioLoader(sample_rate=SAMPLE_RATE, duration=None)
    try:
        audio, sr = loader.load(str(path))
    except Exception as exc:
        raise UnreadableAudio("That file could not be read as audio.") from exc
    if not loader.validate_audio(audio, sr):
        raise UnreadableAudio("That recording is empty or silent.")
    if len(audio) < sr:
        raise UnreadableAudio("That recording is too short. Use at least three seconds.")

    result = RailDetector().analyze(audio, sr)
    clean = result.pop("filtered")
    return {
        **result,
        "file": filename,  # shown back to the visitor; the detector never sees it
        "duration": len(audio) / sr,
        "sample_rate": sr,
        "samples": len(audio),
        "trained_on": model_summary()["source"],
        "waveform": _u8(envelope(clean, 480)),
        "spectrogram": spectrogram(clean, sr),
    }
