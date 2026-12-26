"""
Generate a labelled set of simulated recordings for the Training page.

    python generate_sample_data.py

Files go to data/raw/healthy and data/raw/defective. The sounds come from
src/simulation/passby.py, the simulator behind the bundled model.
"""

import logging
from pathlib import Path

import numpy as np
import soundfile as sf

from src.simulation.passby import simulate

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

SAMPLE_RATE = 22050
NUM_HEALTHY = 60
NUM_DEFECTIVE_PER_TYPE = 20


def main():
    """Generate sample dataset"""
    raw = Path(__file__).parent / "data" / "raw"
    jobs = [("healthy", raw / "healthy", "healthy_rail", NUM_HEALTHY)]
    jobs += [(k, raw / "defective", k, NUM_DEFECTIVE_PER_TYPE) for k in ("crack", "corrugation", "weld_failure")]
    seed = 5_000_000
    for kind, folder, prefix, count in jobs:
        folder.mkdir(parents=True, exist_ok=True)
        for i in range(count):
            audio = simulate(kind, np.random.default_rng(seed), duration=5.0, sr=SAMPLE_RATE)
            sf.write(folder / f"{prefix}_{i + 1:03d}.wav", audio, SAMPLE_RATE)
            seed += 1
        logger.info(f"Created {count} {kind} recordings in {folder}")
    logger.info("Open the Training page to train on them.")


if __name__ == "__main__":
    main()
