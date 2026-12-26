"""
Trains and honestly evaluates the rail-condition model.

Windows from one recording never straddle the train/test split, the decision
threshold is chosen without looking at the test recordings, and identical audio
filed under two labels is refused.
"""

import hashlib
import logging
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import joblib
import librosa
import numpy as np
from sklearn.decomposition import PCA
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from src.detection.features import SIGN_KEYS, SR, split_windows, window_features
from src.models.ensemble import EnsembleClassifier
from src.preprocessing.noise_filter import NoiseFilter

logger = logging.getLogger(__name__)

EXTENSIONS = {".wav", ".mp3", ".flac", ".ogg"}
MIN_PER_CLASS = 10
FORMAT = 1

MODELS = {
    "random_forest": {"type": "random_forest", "params": {"n_estimators": 150, "max_depth": 14, "min_samples_leaf": 3, "class_weight": "balanced"}},
    "xgboost": {"type": "xgboost", "params": {"n_estimators": 250, "learning_rate": 0.08, "max_depth": 5}},
    "svm": {"type": "svm", "params": {"kernel": "rbf", "C": 3.0, "class_weight": "balanced"}},
}


class DatasetError(ValueError):
    """The recordings cannot support an honest training run."""


# --- data -------------------------------------------------------------------

def load_folders(healthy_dir, defective_dir) -> Dict:
    """
    Reads labelled recordings. The folder gives the label. Inside the defective
    folder, a sub-folder or file prefix (crack, corrugation, weld) gives the type;
    if any recording has no type, all of them are treated simply as "defect".
    """
    items = []
    for folder, healthy in ((healthy_dir, True), (defective_dir, False)):
        root = Path(folder)
        if not root.is_dir():
            raise DatasetError(f"Folder not found: {folder}")
        for path in sorted(p for p in root.rglob("*") if p.suffix.lower() in EXTENSIONS):
            where = str(path.relative_to(root)).lower()
            kind = "healthy" if healthy else next(
                (label for word, label in (("crack", "crack"), ("corrugation", "corrugation"), ("weld", "weld_failure"))
                 if word in where), "defect")
            items.append((path, kind))
    if any(kind == "defect" for _, kind in items):
        items = [(p, k if k == "healthy" else "defect") for p, k in items]

    audio, labels, seen, unreadable, repeats = [], [], {}, [], 0
    for path, kind in items:
        try:
            y, _ = librosa.load(str(path), sr=SR, mono=True)
        except Exception:
            unreadable.append(path.name)
            continue
        if len(y) < SR or not np.any(y):
            unreadable.append(path.name)
            continue
        digest = hashlib.sha1(y.tobytes()).hexdigest()
        if digest in seen:
            other, other_kind = seen[digest]
            if other_kind != kind:
                raise DatasetError(f"{path.name} and {other.name} are the same recording but are labelled "
                                   f"“{kind}” and “{other_kind}”. Fix the labels first.")
            repeats += 1
            continue
        seen[digest] = (path, kind)
        audio.append(y)
        labels.append(kind)
    counts = {k: labels.count(k) for k in dict.fromkeys(["healthy", *labels])}
    short = [f"{k} ({v})" for k, v in counts.items() if v < MIN_PER_CLASS]
    if short or len(counts) < 2:
        raise DatasetError(f"At least {MIN_PER_CLASS} different recordings are needed for healthy rail and for each "
                           f"defect type. Too few: {', '.join(short) or 'defective recordings (0)'}.")
    return {"audio": audio, "labels": labels, "unreadable": unreadable, "repeats": repeats}


def vary(audio: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """A changed copy of a training recording: other level, tone and background."""
    spec = np.fft.rfft(np.roll(audio, rng.integers(len(audio))))
    curve = np.interp(np.linspace(0, 1, len(spec)), np.linspace(0, 1, 8) ** 2, rng.uniform(-5, 5, 8))
    out = np.fft.irfft(spec * 10 ** (curve / 20), len(audio))
    noise = rng.standard_normal(len(audio)) * out.std() * 10 ** (rng.uniform(-35, -15) / 20)
    return out + noise


def recording_features(audio: np.ndarray, sr: int = SR) -> List[dict]:
    """Features for each window of a raw recording."""
    clean = NoiseFilter(sr).bandpass_filter(audio, lowcut=300, highcut=8000)
    return [window_features(w, sr) for w in split_windows(clean, sr)[0]]


def extract_all(recordings: Sequence, jobs: int = -1) -> List[np.ndarray]:
    """recordings: arrays, or zero-argument callables that return one."""
    def one(r):
        rows = recording_features(r() if callable(r) else r)
        return np.array([list(f.values()) for f in rows], dtype=np.float32)
    return joblib.Parallel(n_jobs=jobs)(joblib.delayed(one)(r) for r in recordings)


def feature_names() -> List[str]:
    rng = np.random.default_rng(0)
    return list(window_features(rng.standard_normal(int(3 * SR))))


# --- model -------------------------------------------------------------------

def pool(window_probs: np.ndarray) -> np.ndarray:
    """Recording-level probabilities: the average over its windows."""
    return window_probs.mean(axis=0)


def _fit(kind, X: List[np.ndarray], y: np.ndarray) -> EnsembleClassifier:
    names = list(MODELS) if kind == "ensemble" else [kind]
    model = EnsembleClassifier([MODELS[n] for n in names])
    model.train(np.concatenate(X), np.repeat(y, [len(x) for x in X]))
    return model


def _predict(model, X: List[np.ndarray]) -> np.ndarray:
    flat = model.predict_proba(np.concatenate(X))
    return np.array([pool(p) for p in np.split(flat, np.cumsum([len(x) for x in X])[:-1])])


def wilson(hits: int, total: int) -> List[float]:
    """95% interval for a proportion."""
    if not total:
        return [0.0, 1.0]
    z, p = 1.96, hits / total
    mid, half = p + z * z / (2 * total), z * np.sqrt(p * (1 - p) / total + z * z / (4 * total ** 2))
    return [float(max(0, (mid - half) / (1 + z * z / total))), float(min(1, (mid + half) / (1 + z * z / total)))]


def evaluate(probs: np.ndarray, y: np.ndarray, threshold: float, classes: List[str]) -> dict:
    """Recording-level results. Class 0 is healthy."""
    score, truth = 1 - probs[:, 0], y > 0
    flagged = score >= threshold
    predicted = np.where(flagged, probs[:, 1:].argmax(axis=1) + 1, 0)
    fpr, tpr, _ = roc_curve(truth, score)
    keep = np.unique(np.linspace(0, len(fpr) - 1, 100).astype(int))
    caught, alarms = int((flagged & truth).sum()), int((flagged & ~truth).sum())
    correct = int((flagged == truth).sum())
    return {
        "recordings": int(len(y)), "healthy": int((~truth).sum()), "defective": int(truth.sum()),
        "accuracy": correct / len(y), "accuracy_range": wilson(correct, len(y)),
        "caught": caught / truth.sum(), "caught_range": wilson(caught, int(truth.sum())),
        "false_alarms": alarms / (~truth).sum(), "false_alarms_range": wilson(alarms, int((~truth).sum())),
        "precision": caught / max(caught + alarms, 1),
        "roc_auc": float(roc_auc_score(truth, score)),
        "roc": [fpr[keep].round(4).tolist(), tpr[keep].round(4).tolist()],
        "confusion": confusion_matrix(y, predicted, labels=range(len(classes))).tolist(),
        "caught_by_type": {c: float(flagged[y == i].mean()) for i, c in enumerate(classes) if i and (y == i).any()},
    }


def train(train_X, train_labels, test_X, test_labels, model: str = "ensemble", source: str = "",
          extra_X: Optional[List[np.ndarray]] = None, extra_groups: Optional[Sequence[int]] = None,
          progress: Callable[[str, float], None] = lambda *_: None) -> dict:
    """
    Fits a model bundle. X are lists with one (windows x features) array per
    recording. extra_X are varied copies; extra_groups gives the index of the
    training recording each came from, so copies stay in their original's fold.
    """
    classes = ["healthy", *sorted({*train_labels, *test_labels} - {"healthy"})]
    y = np.array([classes.index(k) for k in train_labels])
    y_test = np.array([classes.index(k) for k in test_labels])
    extra_X, groups = list(extra_X or []), np.array(extra_groups if extra_groups is not None else [], dtype=int)

    # Threshold from out-of-fold predictions on the training recordings only.
    oof = np.zeros((len(y), len(classes)))
    folds = StratifiedKFold(4, shuffle=True, random_state=0)
    for i, (a, b) in enumerate(folds.split(y, y)):
        progress("Cross-checking", 0.1 + 0.15 * i)
        keep = np.isin(groups, a)
        X_fold = [train_X[j] for j in a] + [x for x, k in zip(extra_X, keep) if k]
        oof[b] = _predict(_fit(model, X_fold, np.concatenate([y[a], y[groups[keep]]])), [train_X[j] for j in b])
    fpr, tpr, cuts = roc_curve(y > 0, 1 - oof[:, 0])
    threshold = float(np.clip(cuts[np.argmax(tpr - fpr)], 0.05, 0.95))

    progress("Fitting the final model", 0.75)
    final = _fit(model, list(train_X) + extra_X, np.concatenate([y, y[groups]]))

    # How far a recording is from anything heard in training.
    flat = np.concatenate(train_X)
    space = Familiar(flat)
    # Judged on recordings that are not among the remembered ones.
    distance = np.array([space.distance(x) for x in test_X])

    progress("Testing on held-out recordings", 0.92)
    names = feature_names()
    healthy = np.concatenate([x for x, k in zip(train_X, y) if k == 0])
    ranges = {k: [float(v) for v in np.percentile(healthy[:, names.index(k)], [5, 95])] for k in SIGN_KEYS}
    importance = np.mean([m.get_feature_importance() for m in final.models if m.model_type != "svm"] or
                         [np.zeros(len(names))], axis=0)
    order = np.argsort(importance)[::-1][:12]
    bundle = {
        "format": FORMAT, "model": final, "classes": classes, "features": names, "threshold": threshold,
        "space": space, "familiar_limit": float(np.percentile(distance, 99) * 1.05), "healthy_ranges": ranges,
        "report": {
            "source": source, "model": model, "trained": date.today().isoformat(),
            "training_recordings": len(y), "features": len(names),
            "test": evaluate(_predict(final, test_X), y_test, threshold, classes), "classes": classes,
            "importance": [[names[i], float(importance[i])] for i in order if importance[i] > 0],
        },
    }
    progress("Done", 1.0)
    return bundle


class Familiar:
    """Remembers a sample of training windows and measures how far new ones are."""

    def __init__(self, X: np.ndarray, keep: int = 4000, neighbours: int = 5):
        self.scale = StandardScaler().fit(X)
        X = self.scale.transform(X)
        self.pca = PCA(min(40, len(X) - 1), random_state=0).fit(X)
        if len(X) > keep:
            X = X[np.random.default_rng(0).choice(len(X), keep, replace=False)]
        self.nearest = NearestNeighbors(n_neighbors=min(neighbours, len(X))).fit(self.pca.transform(X).astype(np.float32))

    def distance(self, X: np.ndarray) -> float:
        """Median over the windows of one recording."""
        X = self.scale.transform(X)
        Z = self.pca.transform(X)
        near = self.nearest.kneighbors(Z.astype(np.float32))[0].mean(axis=1)
        missed = np.linalg.norm(X - self.pca.inverse_transform(Z), axis=1)  # what the components cannot express
        return float(np.median(np.hypot(near, missed)))


def train_from_folders(healthy_dir, defective_dir, model="ensemble", test_split=0.2, copies=2,
                       progress: Callable[[str, float], None] = lambda *_: None) -> dict:
    """The Training page: load, split by recording, fit, test."""
    progress("Reading recordings", 0.01)
    data = load_folders(healthy_dir, defective_dir)
    labels = data["labels"]
    if min(labels.count(k) for k in set(labels)) * test_split < 2:
        raise DatasetError("The test split leaves fewer than two test recordings for a class. Add recordings or raise the split.")
    idx = np.arange(len(labels))
    a, b = train_test_split(idx, test_size=test_split, random_state=42, stratify=labels)
    progress("Measuring recordings", 0.04)
    X = extract_all(data["audio"])
    rng = np.random.default_rng(42)
    groups = [g for g in range(len(a)) for _ in range(copies)]
    varied = [vary(data["audio"][a[g]], rng) for g in groups]
    bundle = train([X[i] for i in a], [labels[i] for i in a], [X[i] for i in b], [labels[i] for i in b], model,
                   f"your recordings in {healthy_dir} and {defective_dir}",
                   extract_all(varied) if varied else None, groups, progress)
    bundle["report"].update(unreadable=data["unreadable"], repeats=data["repeats"])
    return bundle
