"""
Builds the bundled model from simulated recordings. A few minutes on 4 cores.

    python -m src.detection.train_default
"""

import argparse
import time
from functools import partial
from pathlib import Path

import joblib
import numpy as np

from src.detection.detector import DEFAULT_MODEL
from src.detection.training import _predict, evaluate, extract_all, train
from src.simulation.passby import CLASSES, HARSH, TYPICAL, simulate

# Half healthy, half split between the faults. Seeds never overlap between sets.
MIX = ("healthy", "crack", "healthy", "corrugation", "healthy", "weld_failure")


def recording(kind, seed, conditions):
    rng = np.random.default_rng(seed)
    return simulate(kind, rng, duration=rng.uniform(3, 8), conditions=conditions)


def scenes(count, first_seed, conditions):
    labels = [MIX[i % len(MIX)] for i in range(count)]
    return [partial(recording, k, first_seed + i, conditions) for i, k in enumerate(labels)], labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recordings", type=int, default=3600)
    parser.add_argument("--cache", help="file that keeps the measured features between runs")
    args = parser.parse_args()
    started = time.time()
    fit, fit_y = scenes(args.recordings, 1_000_000, TYPICAL)
    test, test_y = scenes(900, 2_000_000, TYPICAL)
    harsh, harsh_y = scenes(900, 3_000_000, HARSH)
    if args.cache and Path(args.cache).exists():
        fit, test, harsh = joblib.load(args.cache)
    else:
        fit, test, harsh = extract_all(fit), extract_all(test), extract_all(harsh)
        if args.cache:
            joblib.dump((fit, test, harsh), args.cache)
    print(f"Features ready after {time.time() - started:.0f} s", flush=True)
    bundle = train(fit, fit_y, test, test_y, "ensemble", "simulated recordings",
                   progress=lambda step, share: print(f"  {share:4.0%} {step}", flush=True))
    y = np.array([bundle["classes"].index(k) for k in harsh_y])
    bundle["report"]["harsh"] = evaluate(_predict(bundle["model"], harsh), y, bundle["threshold"], bundle["classes"])
    assert set(bundle["classes"]) == set(CLASSES)
    DEFAULT_MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, DEFAULT_MODEL, compress=("xz", 3))
    for name in ("test", "harsh"):
        r = bundle["report"][name]
        print(name, {k: v for k, v in r.items() if k != "roc"})
    print("threshold", bundle["threshold"], "familiar limit", bundle["familiar_limit"])
    print(f"Saved {DEFAULT_MODEL} ({DEFAULT_MODEL.stat().st_size / 1e6:.1f} MB) in {time.time() - started:.0f} s")


if __name__ == "__main__":
    main()
