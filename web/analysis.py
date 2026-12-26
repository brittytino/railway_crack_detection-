"""
Runs the existing detection pipeline for the website.

Same steps as the Streamlit Detect page (load, 300-8000 Hz band-pass,
SmartCrackDetector). Nothing here decides a verdict: it only calls the
detector and explains the score it returned.
"""

import base64
from pathlib import Path

import librosa
import numpy as np

from config.settings import HOP_LENGTH, N_FFT, SAMPLE_RATE
from src.models.smart_detector import SmartCrackDetector
from src.preprocessing.audio_loader import AudioLoader
from src.preprocessing.noise_filter import NoiseFilter

BAND_HZ = (300, 8000)

# Mirrors SmartCrackDetector._calculate_crack_probability, for display only.
# tests/test_web.py fails if the detector's rules and this table drift apart.
SIGNS = [
    ("zero_crossing_rate_mean", 0.15, 0.15),
    ("spectral_centroid_mean", 2500, 0.12),
    ("high_freq_energy", 0.01, 0.18),
    ("onset_strength_std", 0.5, 0.10),
    ("num_peaks", 10, 0.15),
    ("rms_energy_std", 0.05, 0.10),
]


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


def _reading(result: dict) -> dict:
    keys = ("is_crack", "status", "defect_type", "severity", "recommendation")
    reading = {k: result[k] for k in keys}
    reading["is_crack"] = bool(reading["is_crack"])
    confidence = float(result["confidence"])
    reading["confidence"] = confidence
    reading["probability"] = confidence if reading["is_crack"] else 1 - confidence
    return reading


def analyze(path: Path, filename: str) -> dict:
    loader = AudioLoader(sample_rate=SAMPLE_RATE, duration=None)
    try:
        audio, sr = loader.load(str(path))
    except Exception as exc:
        raise UnreadableAudio("That file could not be read as audio.") from exc
    if not loader.validate_audio(audio, sr):
        raise UnreadableAudio("That recording is empty or silent.")
    if len(audio) < N_FFT:
        raise UnreadableAudio("That recording is too short. Use at least two seconds.")

    clean = NoiseFilter(sample_rate=sr).bandpass_filter(audio, lowcut=BAND_HZ[0], highcut=BAND_HZ[1])
    detector = SmartCrackDetector()
    named = detector.analyze_audio(clean, sr, filename)
    sound_only = detector.analyze_audio(clean, sr, "")
    features = named["features"]

    return {
        "file": filename,
        "duration": len(audio) / sr,
        "sample_rate": sr,
        "samples": len(audio),
        "rms": float(np.sqrt(np.mean(audio ** 2))),
        "name_hint": detector._analyze_filename(filename),
        "named": _reading(named),
        "sound_only": _reading(sound_only),
        "features": {k: float(v) for k, v in features.items()},
        "signs": [
            {"key": key, "value": float(features[key]), "limit": limit, "weight": weight,
             "tripped": bool(features[key] > limit)}
            for key, limit, weight in SIGNS
        ],
        "details": detector.get_detailed_analysis(features),
        "waveform": _u8(envelope(clean, 480)),
        "spectrogram": spectrogram(clean, sr),
    }
