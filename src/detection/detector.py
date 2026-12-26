"""
The rail-condition detector used by the website and the workspace.

It hears the audio and nothing else: file names never reach it. When a
recording is unlike everything the model was trained on, it says so and gives
no verdict.
"""

import logging
from functools import lru_cache
from pathlib import Path
from typing import Dict, Optional

import joblib
import numpy as np

from config.settings import BASE_DIR
from src.detection.features import PASSBY_LIMIT, SIGN_KEYS, SR, WINDOW, fluctuation, signs, split_windows, window_features
from src.detection.training import FORMAT, pool
from src.preprocessing.noise_filter import NoiseFilter

logger = logging.getLogger(__name__)

DEFAULT_MODEL = BASE_DIR / "models" / "default" / "rail_model.joblib"
CUSTOM_MODEL = BASE_DIR / "models" / "trained" / "rail_model.joblib"

SIMULATED = "simulated recordings"
NAMES = {"healthy": "Healthy rail", "crack": "Surface crack", "corrugation": "Rail corrugation",
         "weld_failure": "Weld failure", "defect": "Defect"}


@lru_cache(maxsize=2)
def _load(path: str, modified: float) -> dict:
    bundle = joblib.load(path)
    if bundle.get("format") != FORMAT:
        raise RuntimeError(f"{path} was saved by another version. Train the model again.")
    return bundle


def active_model() -> Path:
    """Your own trained model if there is one, otherwise the bundled one."""
    return CUSTOM_MODEL if CUSTOM_MODEL.exists() else DEFAULT_MODEL


def load_model(path: Optional[Path] = None) -> dict:
    path = path or active_model()
    if not path.exists():
        raise FileNotFoundError("No model found. Run: python -m src.detection.train_default")
    return _load(str(path), path.stat().st_mtime)


class RailDetector:
    def __init__(self, bundle: Optional[dict] = None):
        self.bundle = bundle or load_model()

    @property
    def report(self) -> dict:
        return self.bundle["report"]

    def analyze(self, audio: np.ndarray, sr: int = SR) -> Dict:
        """Analyses a raw mono recording at 22,050 Hz."""
        if sr != SR:
            raise ValueError(f"Expected audio at {SR} Hz, got {sr}")
        b = self.bundle
        clean = NoiseFilter(sr).bandpass_filter(audio, lowcut=300, highcut=8000)
        windows, starts = split_windows(clean, sr)
        X = np.array([list(window_features(w, sr).values()) for w in windows], dtype=np.float32)
        per_window = b["model"].predict_proba(X)
        probs = pool(per_window)
        score, limit = 1 - probs[0], b["threshold"]
        distance = b["space"].distance(X)

        flagged = bool(score >= limit)
        kind = b["classes"][1 + int(probs[1:].argmax())]
        reason = None
        if fluctuation(clean, sr) < PASSBY_LIMIT:
            verdict, reason = "unsure", "no_train"
        elif distance > b["familiar_limit"]:
            verdict, reason = "unsure", "unfamiliar"
        else:
            verdict = "defect" if flagged else "healthy"
        measured = signs(clean, sr)
        # Rescaled so the decision threshold sits at 50%.
        centred = 0.5 * score / limit if score < limit else 0.5 + 0.5 * (score - limit) / (1 - limit)
        confidence = float(centred if flagged else 1 - centred)
        return {
            "verdict": verdict,
            "reason": reason,
            "simulated_model": self.report["source"] == SIMULATED,
            "status": {"unsure": "NO VERDICT", "defect": "DEFECT DETECTED", "healthy": "HEALTHY"}[verdict],
            "is_crack": verdict == "defect",
            "defect_type": NAMES[kind] if verdict == "defect" else None,
            "defect_score": float(centred),
            "confidence": confidence if verdict != "unsure" else None,
            "class_scores": {NAMES[c]: float(p) for c, p in zip(b["classes"], probs)},
            "timeline": [{"start": s, "end": min(s + WINDOW, len(audio) / sr),
                          "score": float(0.5 * v / limit if v < limit else 0.5 + 0.5 * (v - limit) / (1 - limit))}
                         for s, v in zip(starts, 1 - per_window[:, 0])],
            "unfamiliarity": distance / b["familiar_limit"],
            "features": measured,
            "signs": [{"key": k, "value": measured[k], "low": b["healthy_ranges"][k][0], "high": b["healthy_ranges"][k][1],
                       "outside": bool(measured[k] > b["healthy_ranges"][k][1])} for k in SIGN_KEYS],
            "recommendation": self._recommend(verdict, confidence, reason),
            "filtered": clean,
        }

    @staticmethod
    def _recommend(verdict: str, confidence: float, reason: Optional[str]) -> str:
        if reason == "no_train":
            return "This sounds like steady noise, with no train passing. Record while a train goes by."
        if verdict == "unsure":
            return ("This recording is unlike anything the model was trained on, so any verdict would be a guess. "
                    "Train the model on labelled recordings from your own microphone and track.")
        if verdict == "healthy":
            return "No sign of a defect in this recording. Keep to the normal inspection schedule."
        if confidence >= 0.85:
            return "Strong match. Have this section inspected first."
        if confidence >= 0.65:
            return "Likely match. Record it again, and inspect if the result repeats."
        return "Borderline. Record it again before acting on it."
