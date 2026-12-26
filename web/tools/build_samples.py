"""
Writes the simulated recordings used by the website. Run from the project root:

    python -m web.tools.build_samples

passby_a to passby_d are ordinary scenes from seeds the model never trained on,
one per class and not picked for their result. The fault board uses clearer scenes.
"""

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from src.simulation.passby import CLASSES, Conditions, simulate
from web.analysis import envelope

ROOT = Path(__file__).resolve().parents[2]
CLEAR = Conditions(speed=(14, 24), fault_db=(13, 16), noise_db=(-38, -30), mic_db=2, confuser=0)


def main():
    samples, board = ROOT / "assets" / "samples", ROOT / "web" / "static" / "audio"
    samples.mkdir(exist_ok=True)
    board.mkdir(exist_ok=True)
    for i, (letter, kind) in enumerate(zip("abcd", CLASSES)):
        sf.write(samples / f"passby_{letter}.ogg", simulate(kind, np.random.default_rng(4_000_000 + i)), 22050)
    peaks = {}
    for i, kind in enumerate(CLASSES):
        audio = simulate(kind, np.random.default_rng(4_100_000 + i), duration=4, conditions=CLEAR)
        audio = audio / np.abs(audio).max() * 0.8
        sf.write(board / f"{kind}.ogg", audio, 22050)
        peaks[kind] = envelope(audio, 110).astype(float).round(3).tolist()
    (ROOT / "web" / "static" / "data" / "faults.json").write_text(json.dumps(peaks, separators=(",", ":")))


if __name__ == "__main__":
    main()
