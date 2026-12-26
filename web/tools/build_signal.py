"""
Regenerates web/static/data/signal.json, the real measurements behind the
"From sound to score" section. Run from the project root:

    python -m web.tools.build_signal
"""

import json
from pathlib import Path

import librosa
import numpy as np

from config.settings import N_FFT, SAMPLE_RATE
from src.preprocessing.audio_loader import AudioLoader
from web.analysis import analyze, envelope

ROOT = Path(__file__).resolve().parents[2]
COLUMNS = 162  # divisible by the six signs


def main():
    path = ROOT / "assets" / "train_sound.mp3"
    audio, sr = AudioLoader(SAMPLE_RATE, None).load(str(path))
    level = np.abs(librosa.stft(audio, n_fft=N_FFT)).mean(axis=1)
    db = librosa.amplitude_to_db(level, ref=np.max)
    spectrum = np.array([c.max() for c in np.array_split((db + 60) / 60, COLUMNS)]).clip(0.02, 1)
    result = analyze(path, path.name)
    out = {
        "file": path.name,
        "duration": round(result["duration"], 2),
        "raw": envelope(audio, COLUMNS).astype(float).round(3).tolist(),
        "spectrum": spectrum.astype(float).round(3).tolist(),
        "nyquist": sr / 2,
        "signs": result["signs"],
        "probability": result["sound_only"]["probability"],
    }
    target = ROOT / "web" / "static" / "data" / "signal.json"
    target.write_text(json.dumps(out, separators=(",", ":")))
    print(f"Wrote {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
