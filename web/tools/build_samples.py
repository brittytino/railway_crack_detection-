"""
Writes the simulated recordings used by the website. Run from the project root:

    python -m web.tools.build_samples

passby_a to passby_d are scenes the model never trained on, one per class, chosen
as clear examples: the first seed it gets right with a margin. How often it is
right overall is in the model report. The fault board uses louder faults.
"""

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from src.simulation.passby import CLASSES, Conditions, simulate
from src.detection.detector import NAMES
from web.analysis import analyze, envelope

ROOT = Path(__file__).resolve().parents[2]
CLEAR = Conditions(speed=(14, 24), fault_db=(13, 16), noise_db=(-38, -30), mic_db=2, confuser=0)


def main():
    samples, board = ROOT / "assets" / "samples", ROOT / "web" / "static" / "audio"
    samples.mkdir(exist_ok=True)
    board.mkdir(exist_ok=True)
    for i, (letter, kind) in enumerate(zip("abcd", CLASSES)):
        for seed in range(4_000_000 + i, 4_000_400, 4):
            audio = simulate(kind, np.random.default_rng(seed))
            sf.write(samples / f"passby_{letter}.ogg", audio, 22050)
            result = analyze(samples / f"passby_{letter}.ogg", "")
            right = result["defect_type"] == (None if kind == "healthy" else NAMES[kind])
            if right and result["verdict"] != "unsure" and abs(result["defect_score"] - 0.5) > 0.2:
                break
    peaks = {}
    for i, kind in enumerate(CLASSES):
        audio = simulate(kind, np.random.default_rng(4_100_000 + i), duration=4, conditions=CLEAR)
        audio = audio / np.abs(audio).max() * 0.8
        sf.write(board / f"{kind}.ogg", audio, 22050)
        peaks[kind] = envelope(audio, 110).astype(float).round(3).tolist()
    (ROOT / "web" / "static" / "data" / "faults.json").write_text(json.dumps(peaks, separators=(",", ":")))


if __name__ == "__main__":
    main()
