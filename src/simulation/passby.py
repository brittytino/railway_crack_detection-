"""
Simulated microphone recordings of a train passing one spot on the track.

There is no public, labelled set of rail-crack recordings, so the bundled model
learns from these. Every recording is its own scene: train speed, axle layout,
rolling noise, microphone colour, background and fault strength are all drawn at
random. Healthy scenes include things that sound suspicious (rail joints, wheel
flats, brake squeal, horns, ballast hits), so the model cannot pass by calling every knock or
tone a defect.

This is a model of the physics, not a recording of it. Results on simulated
audio say nothing certain about real track.
"""

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

CLASSES = ("healthy", "crack", "corrugation", "weld_failure")


@dataclass(frozen=True)
class Conditions:
    """Ranges a scene is drawn from."""
    speed: tuple = (10.0, 40.0)        # m/s
    fault_db: tuple = (-8.0, 14.0)     # fault level relative to rolling noise
    noise_db: tuple = (-38.0, -14.0)   # background relative to the train
    tilt: tuple = (-6.0, -2.0)         # dB per octave of rolling noise
    mic_db: float = 5.0                # size of microphone colouration
    confuser: float = 0.45             # chance of each harmless look-alike


TYPICAL = Conditions()
# Faster and slower trains, weaker faults, louder background, odder microphones.
HARSH = Conditions(speed=(7.0, 50.0), fault_db=(-12.0, 8.0), noise_db=(-22.0, -6.0),
                   tilt=(-8.0, -1.0), mic_db=9.0, confuser=0.65)


def _db(x):
    return 10 ** (x / 20)


def _shaped_noise(rng, n, sr, gain_db):
    """Gaussian noise with a spectrum given by gain_db(frequencies)."""
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / sr)
    f[0] = f[1]
    out = np.fft.irfft(spec * _db(gain_db(f)), n)
    return out / (np.std(out) + 1e-12)


def _ring(rng, sr, modes, decay, length=0.12):
    """Impulse response of struck steel: a few decaying modes."""
    t = np.arange(int(length * sr)) / sr
    h = np.zeros_like(t)
    for f in modes:
        h += rng.uniform(0.4, 1) * np.exp(-t / (decay * rng.uniform(0.7, 1.4))) * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.28))
    return h / (np.sqrt(np.sum(h ** 2)) + 1e-12)


def _impacts(n, sr, times, gains, h):
    train = np.zeros(n)
    idx = (np.asarray(times) * sr).astype(int)
    ok = (idx >= 0) & (idx < n)
    np.add.at(train, idx[ok], np.asarray(gains)[ok])
    return fftconvolve(train, h)[:n]


def _to_level(x, reference_rms, level_db):
    """Scale the loudest 50 ms-ish part of x against the rolling noise."""
    power = np.convolve(x ** 2, np.ones(1024) / 1024, mode="same")
    peak = np.sqrt(np.percentile(power[power > 0], 98)) if np.any(power > 0) else 0
    return x * (reference_rms * _db(level_db) / peak) if peak > 0 else x


def simulate(kind: str, rng: np.random.Generator, duration: float = 6.0, sr: int = 22050,
             conditions: Conditions = TYPICAL) -> np.ndarray:
    """One mono recording of the given class, peak-normalised at a random level."""
    if kind not in CLASSES:
        raise ValueError(f"Unknown rail condition: {kind}")
    c = conditions
    n = int(duration * sr)
    t = np.arange(n) / sr
    speed = rng.uniform(*c.speed)

    # When each axle passes the microphone.
    coach, bogie, wheelbase = rng.uniform(17, 26), rng.uniform(11, 18), rng.uniform(1.8, 3.0)
    first = rng.uniform(-3, 0.12) * duration if rng.random() < 0.6 else rng.uniform(0, 0.15) * duration
    offsets = np.array([0, wheelbase, bogie, bogie + wheelbase])
    coaches = int(np.ceil((duration - first) * speed / coach)) + 1
    axles = first + (np.arange(coaches)[:, None] * coach + offsets).ravel() / speed
    axles = axles + rng.normal(0, 0.002, len(axles))
    axles = axles[(axles > -0.3) & (axles < duration + 0.3)]
    if len(axles) < 4:
        axles = np.linspace(0.1, duration - 0.1, 8)

    # Rolling noise, louder as each axle goes by.
    tilt, centre = rng.uniform(*c.tilt), rng.uniform(400, 1800)
    bumps = [(rng.uniform(300, 5000), rng.uniform(0.15, 0.5), rng.uniform(-6, 9)) for _ in range(4)]

    def rolling_spectrum(f):
        octave = np.log2(f / centre)
        g = np.where(octave > 0, tilt * octave, 1.5 * octave)
        for f0, width, gain in bumps:
            g = g + gain * np.exp(-((np.log2(f / f0) / width) ** 2))
        return g

    width = rng.uniform(1.2, 5.0) / speed
    swell = np.zeros(n)
    for a in axles:
        swell += 1 / (1 + ((t - a) / width) ** 2)
    swell = rng.uniform(0.25, 0.8) + swell / (swell.max() + 1e-9)
    rolling = _shaped_noise(rng, n, sr, rolling_spectrum) * swell
    level = np.sqrt(np.mean(rolling ** 2))
    audio = rolling.copy()

    wheel_gain = rng.uniform(0.6, 1.3, len(axles))
    fault_db = rng.uniform(*c.fault_db)

    # --- faults ---------------------------------------------------------
    if kind == "crack":
        # A narrow gap: each wheel gives a short, bright, irregular click, often doubled.
        h = _ring(rng, sr, rng.uniform(2200, 7500, rng.integers(3, 6)), rng.uniform(0.0008, 0.004), 0.04)
        gains = wheel_gain * rng.lognormal(0, 0.55, len(axles))
        gains[rng.random(len(axles)) < 0.15] *= 0.1
        times, extra = axles, rng.random(len(axles)) < 0.6
        times = np.concatenate([times, axles[extra] + rng.uniform(0.002, 0.012, extra.sum())])
        gains = np.concatenate([gains, gains[extra] * rng.uniform(0.3, 0.8, extra.sum())])
        audio += _to_level(_impacts(n, sr, times, gains, h), level, fault_db)
    elif kind == "corrugation":
        # Ripples of 25-80 mm: a tone at speed / wavelength that breathes with the axles.
        f0 = np.clip(speed / rng.uniform(0.025, 0.08), 320, 2400)
        drift = np.cumsum(rng.standard_normal(n)) / np.sqrt(n) * rng.uniform(0.002, 0.012)
        phase = 2 * np.pi * np.cumsum(f0 * (1 + drift)) / sr
        jitter = np.cumsum(rng.standard_normal(n)) * rng.uniform(0.005, 0.03)
        tone = sum(a * np.sin(k * phase + jitter * k) for k, a in ((1, 1), (2, rng.uniform(0.1, 0.6)), (3, rng.uniform(0, 0.35))))
        audio += _to_level(tone * swell, level, fault_db - 4)
    elif kind == "weld_failure":
        # A dip in the running surface: a heavy, lower thump under every wheel.
        h = _ring(rng, sr, rng.uniform(320, 1100, rng.integers(2, 5)), rng.uniform(0.008, 0.03), 0.18)
        audio += _to_level(_impacts(n, sr, axles, wheel_gain * rng.lognormal(0, 0.2, len(axles)), h), level, fault_db)

    # --- harmless look-alikes, in every class ------------------------------
    if rng.random() < c.confuser:   # ordinary rail joint: softer and broader than a bad weld
        h = _ring(rng, sr, rng.uniform(500, 3200, 5), rng.uniform(0.003, 0.009), 0.08)
        audio += _to_level(_impacts(n, sr, axles + rng.uniform(-0.2, 0.2), wheel_gain, h), level, rng.uniform(-14, 1))
    if rng.random() < c.confuser * 0.5:   # one flat wheel: evenly repeating knock
        turn = np.pi * rng.uniform(0.76, 1.0) / speed
        beats = np.arange(rng.uniform(0, turn), duration, turn)
        near = np.exp(-((beats - rng.uniform(0, duration)) / rng.uniform(0.5, 2)) ** 2)
        h = _ring(rng, sr, rng.uniform(400, 2600, 4), rng.uniform(0.004, 0.015), 0.1)
        audio += _to_level(_impacts(n, sr, beats, near, h), level, rng.uniform(-10, 4))
    if rng.random() < c.confuser * 0.5:   # brake or curve squeal
        f = rng.uniform(1800, 6500)
        on = np.clip(1 - np.abs(t - rng.uniform(0, duration)) / rng.uniform(0.3, 2.0), 0, 1)
        wobble = 2 * np.pi * np.cumsum(f * (1 + 0.004 * np.sin(2 * np.pi * rng.uniform(2, 7) * t))) / sr
        audio += _to_level(np.sin(wobble) * on, level, rng.uniform(-14, 4))
    if rng.random() < c.confuser * 0.25:  # horn
        on = ((t > rng.uniform(0, duration * 0.7)) & (t < rng.uniform(duration * 0.3, duration))).astype(float)
        if on.any():
            horn = sum(np.sin(2 * np.pi * f * k * t) / k for f in rng.uniform(300, 480, 2) for k in (1, 2, 3, 4))
            audio += _to_level(horn * on, level, rng.uniform(-12, 4))
    if rng.random() < c.confuser * 0.6:   # stones and rattles at random moments
        k = rng.integers(2, 12)
        h = _ring(rng, sr, rng.uniform(900, 6000, 4), rng.uniform(0.001, 0.006), 0.05)
        audio += _to_level(_impacts(n, sr, rng.uniform(0, duration, k), rng.lognormal(0, 0.6, k), h), level, rng.uniform(-14, 2))

    # --- surroundings and microphone --------------------------------------
    slope = rng.uniform(-6, 0)
    background = _shaped_noise(rng, n, sr, lambda f: slope * np.log2(f / 500))
    audio += background * level * _db(rng.uniform(*c.noise_db))
    delay = rng.uniform(0.0008, 0.006)      # reflection from the ground
    d = int(delay * sr)
    audio[d:] += rng.uniform(0.1, 0.6) * audio[:-d]
    f = np.fft.rfftfreq(n, 1 / sr)
    f[0] = f[1]
    knots = np.log2([60, 300, 800, 2000, 5000, 11025])
    colour = np.interp(np.log2(f), knots, rng.uniform(-c.mic_db, c.mic_db, len(knots)))
    audio = np.fft.irfft(np.fft.rfft(audio) * _db(colour), n)
    if rng.random() < 0.25:                 # lossy codec or cheap microphone
        audio = sosfilt(butter(6, rng.uniform(6000, 10000), fs=sr, output="sos"), audio)
    peak = rng.uniform(0.15, 1.15)          # some recordings clip
    return np.clip(audio / np.abs(audio).max() * peak, -1, 1).astype(np.float32)
