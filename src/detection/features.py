"""
Turns recordings into the numbers the model learns from.

Built on the project's MFCC and spectral extractors, plus measures of impacts,
rhythm and tones. Level is normalised first, so loudness alone cannot decide.
"""

from typing import List, Tuple

import librosa
import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt
from scipy.stats import kurtosis

from config.settings import HOP_LENGTH, N_FFT, N_MFCC
from src.feature_extraction.mfcc_extractor import MFCCExtractor
from src.feature_extraction.spectral_features import SpectralFeatureExtractor

WINDOW = 3.0   # seconds the model hears at a time
STEP = 1.5
SR = 22050

# Shown to people as the "six signs". Also inputs to the model.
SIGN_KEYS = ("zero_crossing_rate_mean", "spectral_centroid_mean", "high_freq_energy",
             "onset_strength_std", "num_peaks", "rms_energy_std")

BANDS = ((300, 800), (800, 2000), (2000, 4000), (4000, 7800))


# Steady noise scores about 1.0 (at most 1.3 in 200 trials). Simulated passing trains
# scored 2.5 or more in 800 trials.
PASSBY_LIMIT = 1.8


def fluctuation(clean: np.ndarray, sr: int = SR) -> float:
    """How much the sound swells and knocks, relative to steady noise."""
    hop, span = 256, 8
    power = np.abs(librosa.stft(clean, n_fft=1024, hop_length=hop)) ** 2
    freqs = np.arange(513) * sr / 1024
    scores = []
    for lo, hi in BANDS:
        level = uniform_filter1d(power[(freqs >= lo) & (freqs < hi)].sum(axis=0), span)
        scores.append(level.std() / (level.mean() + 1e-20) * np.sqrt((hi - lo) * span * hop / sr))
    return float(max(scores))


def split_windows(audio: np.ndarray, sr: int = SR) -> Tuple[np.ndarray, List[float]]:
    """Overlapping 3 s windows; a short recording is repeated to fill one."""
    size, step = int(WINDOW * sr), int(STEP * sr)
    if len(audio) < size:
        return np.tile(audio, int(np.ceil(size / len(audio))))[None, :size], [0.0]
    starts = list(range(0, len(audio) - size + 1, step))
    if len(audio) - size - starts[-1] > step // 2:
        starts.append(len(audio) - size)
    return np.stack([audio[s:s + size] for s in starts]), [s / sr for s in starts]


def signs(audio: np.ndarray, sr: int = SR) -> dict:
    """The plain-language measurements, taken on level-normalised audio."""
    audio = audio / (np.sqrt(np.mean(audio ** 2)) + 1e-9) * 0.1
    rms = librosa.feature.rms(y=audio)[0]
    centroid = librosa.feature.spectral_centroid(y=audio, sr=sr)[0]
    zcr = librosa.feature.zero_crossing_rate(audio)[0]
    stft = np.abs(librosa.stft(audio))
    onset = librosa.onset.onset_strength(y=audio, sr=sr)
    peaks = librosa.util.peak_pick(onset, pre_max=3, post_max=3, pre_avg=3, post_avg=5, delta=0.5, wait=10)
    return {
        "zero_crossing_rate_mean": float(zcr.mean()), "zero_crossing_rate_std": float(zcr.std()),
        "spectral_centroid_mean": float(centroid.mean()), "spectral_centroid_std": float(centroid.std()),
        "spectral_rolloff_mean": float(librosa.feature.spectral_rolloff(y=audio, sr=sr).mean()),
        "spectral_bandwidth_mean": float(librosa.feature.spectral_bandwidth(y=audio, sr=sr).mean()),
        "rms_energy_mean": float(rms.mean()), "rms_energy_std": float(rms.std()),
        "high_freq_energy": float(stft[int(stft.shape[0] * 0.6):].mean()),
        "onset_strength_std": float(onset.std()),
        "num_peaks": float(len(peaks) / (len(audio) / sr)),   # per second
    }


def _impact_and_tone(audio: np.ndarray, sr: int) -> dict:
    out = {}
    hop = 128
    for lo, hi in BANDS:
        x = sosfiltfilt(butter(4, (lo, hi), btype="band", fs=sr, output="sos"), audio)
        frames = x[:len(x) // hop * hop].reshape(-1, hop)
        env = np.sqrt((frames ** 2).mean(axis=1)) + 1e-9
        slow = np.convolve(env, np.ones(35) / 35, mode="same")
        crest = env / slow
        name = f"{lo}hz"
        out[f"impact_kurtosis_{name}"] = float(np.log1p(max(kurtosis(x), 0)))
        out[f"impact_crest_{name}"] = float(np.percentile(crest, 99.5))
        out[f"impact_crest90_{name}"] = float(np.percentile(crest, 90))
        out[f"impact_rate_{name}"] = float((crest > 2).mean())
        c = crest - crest.mean()
        ac = np.correlate(c, c, "full")[len(c) - 1:]
        ac = ac / (ac[0] + 1e-9)
        lag = lambda s: int(s * sr / hop)  # noqa: E731
        out[f"rhythm_{name}"] = float(ac[lag(0.04):lag(0.4)].max())
        # How long impacts ring: average shape just after the strongest ones
        top = np.argsort(crest[4:-12])[-8:] + 4
        after = np.mean([env[i:i + 10] / env[i] for i in top], axis=0)
        out[f"ring_{name}"] = float(after[1:].mean())
    spec = librosa.amplitude_to_db(np.abs(librosa.stft(audio, n_fft=4096, hop_length=1024)) + 1e-6)
    band = slice(int(280 * 4096 / sr), int(7800 * 4096 / sr))
    mean = spec[band].mean(axis=1)
    smooth = np.convolve(np.pad(mean, 20, mode="edge"), np.ones(41) / 41, mode="valid")
    ridge = mean - smooth
    k = int(ridge.argmax())
    freqs = np.arange(4096 // 2 + 1)[band] * sr / 4096
    per_frame = spec[band] - smooth[:, None]
    for name, lo, hi in (("low", 280, 2500), ("high", 2500, 7800)):
        sel = (freqs >= lo) & (freqs < hi)
        out[f"tone_{name}"] = float(ridge[sel].max())
        out[f"tone_spread_{name}"] = float(np.std(per_frame[sel].max(axis=0)))
    out["tone_hz"] = float(np.log2(freqs[k]))
    second = np.interp(freqs[k] * 2, freqs, ridge) if freqs[k] * 2 < 7800 else 0.0
    out["tone_harmonic"] = float(second)
    return out


def window_features(audio: np.ndarray, sr: int = SR) -> dict:
    audio = np.asarray(audio, dtype=np.float64)
    audio = audio / (np.sqrt(np.mean(audio ** 2)) + 1e-9) * 0.1
    out = signs(audio, sr)
    out.pop("rms_energy_mean")
    mfcc = MFCCExtractor(sr, N_MFCC, N_FFT, HOP_LENGTH).extract(audio)
    for i in range(1, N_MFCC):          # coefficient 0 is just loudness
        out[f"mfcc_{i}_mean"] = float(mfcc[i].mean())
        out[f"mfcc_{i}_std"] = float(mfcc[i].std())
    spectral = SpectralFeatureExtractor(sr, N_FFT, HOP_LENGTH)
    for name, value in zip(spectral.get_feature_names(), spectral.extract_summary_stats(audio)):
        if name.startswith(("spectral_contrast", "spectral_flux")):
            out[name] = float(value)
    out.update(_impact_and_tone(audio, sr))
    return out
