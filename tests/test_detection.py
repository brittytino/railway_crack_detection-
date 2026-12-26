"""Tests for the trained detector. Run with: python -m pytest tests/test_detection.py"""

import shutil
import sys
from pathlib import Path

import librosa
import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.detection.detector import DEFAULT_MODEL, RailDetector, load_model  # noqa: E402
from src.detection.features import SR, split_windows  # noqa: E402
from src.detection.training import DatasetError, feature_names, load_folders, train_from_folders  # noqa: E402
from src.simulation.passby import CLASSES, simulate  # noqa: E402


@pytest.fixture(scope="module")
def detector():
    return RailDetector(load_model(DEFAULT_MODEL))


def test_model_matches_the_feature_code(detector):
    assert detector.bundle["features"] == feature_names()


def test_separates_unheard_trains(detector):
    """Fresh seeds, far from chance in both directions."""
    healthy = [detector.analyze(simulate("healthy", np.random.default_rng(7_000_000 + i))) for i in range(40)]
    damaged = [detector.analyze(simulate(CLASSES[1 + i % 3], np.random.default_rng(7_100_000 + i))) for i in range(45)]
    assert np.mean([r["is_crack"] for r in healthy]) < 0.3
    assert np.mean([r["is_crack"] for r in damaged]) > 0.75


def test_same_audio_same_answer(detector):
    results = [detector.analyze(librosa.load(ROOT / "assets" / f, sr=SR)[0])
               for f in ("train_crack_audio.mp3", "train_normal_audio.mp3")]
    assert results[0]["verdict"] == results[1]["verdict"]
    assert results[0]["defect_score"] == results[1]["defect_score"]


def test_loudness_does_not_matter(detector):
    audio = simulate("crack", np.random.default_rng(1)) * 0.5
    a, b = detector.analyze(audio), detector.analyze(audio * 0.1)
    assert abs(a["defect_score"] - b["defect_score"]) < 0.05


@pytest.mark.parametrize("name", ["noise", "tone", "chords"])
def test_no_verdict_on_things_that_are_not_trains(detector, name):
    t = np.arange(SR * 5) / SR
    noise = np.random.default_rng(3).standard_normal(len(t))
    audio = {"noise": noise, "tone": np.sin(2 * np.pi * 440 * t) + noise * 1e-3,
             "chords": sum(np.sin(2 * np.pi * f * t) for f in (262, 330, 392)) * (np.sin(12 * t) > 0) + noise * 0.01}[name]
    assert detector.analyze(audio)["verdict"] == "unsure"


def test_windows_cover_the_recording():
    for seconds in (1, 3, 4, 7.4, 10):
        windows, starts = split_windows(np.ones(int(seconds * SR)))
        assert len(windows) == len(starts)
        assert windows.shape[1] == 3 * SR
        assert starts[-1] + 3 >= seconds - 0.76


def _folders(tmp_path, count):
    for i in range(count):
        for label, folder in (("healthy", "good"), ("crack", "bad")):
            (tmp_path / folder).mkdir(exist_ok=True)
            name = "crack" if label == "crack" else "ok"
            sf.write(tmp_path / folder / f"{name}_{i}.wav", simulate(label, np.random.default_rng(100 + i), 3.0), SR)
    return tmp_path / "good", tmp_path / "bad"


def test_training_on_your_own_folders(tmp_path):
    good, bad = _folders(tmp_path, 12)
    bundle = train_from_folders(good, bad, "random_forest", test_split=0.25, copies=1)
    assert bundle["classes"] == ["healthy", "crack"]
    assert bundle["report"]["test"]["recordings"] == 6
    assert RailDetector(bundle).analyze(simulate("crack", np.random.default_rng(5)))["verdict"] in ("defect", "healthy", "unsure")


def test_refuses_contradictory_or_scarce_recordings(tmp_path):
    good, bad = _folders(tmp_path, 10)
    assert len(load_folders(good, bad)["audio"]) == 20
    shutil.copy(good / "ok_0.wav", bad / "crack_copy.wav")
    with pytest.raises(DatasetError, match="same recording"):
        load_folders(good, bad)
    (bad / "crack_copy.wav").unlink()
    (bad / "crack_1.wav").unlink()
    with pytest.raises(DatasetError, match="At least 10"):
        load_folders(good, bad)
