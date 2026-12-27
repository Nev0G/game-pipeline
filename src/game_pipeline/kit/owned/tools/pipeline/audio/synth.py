"""Petite boîte à outils de synthèse : tout est en 44,1 kHz, tableaux stéréo (n, 2)."""
import numpy as np
from scipy import signal

SR = 44100
rng = np.random.default_rng(21)


def hz(midi):
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


def t(seconds):
    return np.arange(int(seconds * SR)) / SR


def stereo(x, pan=0.0):
    """pan : -1 gauche, +1 droite, puissance constante."""
    if x.ndim == 2:
        return x
    a = (pan + 1.0) * np.pi / 4.0
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * np.sqrt(2) * 0.8


def adsr(n, attack=0.005, decay=0.1, sustain=0.6, release=0.1, hold=None):
    """Enveloppe ; `hold` = durée totale avant le relâchement (secondes)."""
    a, d, r = (min(n, max(1, int(v * SR))) for v in (attack, decay, release))
    off = n - r if hold is None else min(n, int(hold * SR))
    env = np.full(n, float(sustain))
    env[:min(a, n)] = np.linspace(0, 1, a)[:n]
    if a < n:
        k = min(d, n - a)
        env[a:a + k] = np.linspace(1, sustain, d)[:k]
    if off < n:
        level = env[off - 1] if off > 0 else 0.0
        k = min(r, n - off)
        env[off:off + k] = level * np.linspace(1, 0, r)[:k]
        env[off + k:] = 0
    return env


def decay(n, tau, attack=0.002):
    x = np.exp(-np.arange(n) / SR / tau)
    a = max(1, int(attack * SR))
    x[:min(a, n)] *= np.linspace(0, 1, a)[:n]
    return x


def filt(x, kind, freq, order=2):
    return signal.sosfilt(signal.butter(order, freq, kind, fs=SR, output="sos"), x, axis=0)


def low(x, f, order=2):
    return filt(x, "lowpass", f, order)


def high(x, f, order=2):
    return filt(x, "highpass", f, order)


def band(x, lo, hi, order=2):
    return filt(x, "bandpass", [lo, hi], order)


def sweep_low(x, freqs, res=0.9):
    """Passe-bas résonant dont la fréquence suit `freqs` (par blocs de 64 échantillons)."""
    out = np.empty_like(x)
    zi = np.zeros(2)
    for i in range(0, len(x), 64):
        w = 2 * np.pi * min(freqs[i], SR * 0.45) / SR
        alpha = np.sin(w) / (2 * res)
        c = np.cos(w)
        b = np.array([(1 - c) / 2, 1 - c, (1 - c) / 2])
        a = np.array([1 + alpha, -2 * c, 1 - alpha])
        out[i:i + 64], zi = signal.lfilter(b / a[0], a / a[0], x[i:i + 64], zi=zi)
    return out


def noise(seconds):
    return rng.standard_normal(int(seconds * SR)) * 0.3


def sine(freq, seconds, phase=0.0):
    n = int(seconds * SR)
    f = np.broadcast_to(freq, n)
    return np.sin(2 * np.pi * np.cumsum(f) / SR + phase)


def saw(freq, seconds, detune=(0.0,)):
    """Dent de scie à bande limitée (PolyBLEP), voix désaccordées en centièmes."""
    n = int(seconds * SR)
    out = np.zeros(n)
    for cents in detune:
        f = np.broadcast_to(freq, n) * 2 ** (cents / 1200)
        dt = f / SR
        ph = (np.cumsum(dt) + rng.random()) % 1.0
        y = 2 * ph - 1
        k = ph < dt
        u = ph[k] / dt[k]
        y[k] -= u + u - u * u - 1
        k = ph > 1 - dt
        u = (ph[k] - 1) / dt[k]
        y[k] -= u * u + u + u + 1
        out += y
    return out / len(detune)


def square(freq, seconds, width=0.5):
    a = saw(freq, seconds)
    shift = int(SR / np.mean(freq) * width)
    return (a - np.roll(a, shift)) * 0.5


def fm(freq, seconds, ratio=1.0, index=2.0, index_tau=0.3):
    n = int(seconds * SR)
    mod = np.sin(2 * np.pi * freq * ratio * np.arange(n) / SR) * index * np.exp(-np.arange(n) / SR / index_tau)
    return np.sin(2 * np.pi * freq * np.arange(n) / SR + mod)


def bell(freq, seconds, tau=0.6, partials=((1, 1), (2.76, 0.5), (5.4, 0.25), (8.93, 0.12))):
    n = int(seconds * SR)
    x = np.zeros(n)
    for ratio, gain in partials:
        if freq * ratio < SR * 0.45:
            x += gain * np.sin(2 * np.pi * freq * ratio * np.arange(n) / SR) * np.exp(-np.arange(n) / SR / (tau / ratio ** 0.7))
    x[:44] *= np.linspace(0, 1, 44)
    return x


def drive(x, amount):
    return np.tanh(x * amount) / np.tanh(amount)


def impulse(seconds=1.8, tau=0.45, lo=250, hi=5200):
    n = int(seconds * SR)
    x = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR / tau)[:, None]
    x = low(high(x, lo), hi)
    x[:int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))[:, None]
    return x / np.sqrt((x ** 2).sum(0))


def reverb(x, amount=0.2, seconds=1.4, tau=0.35, lo=250, hi=5200):
    """Réverbération ajoutée au son sec ; la queue allonge le tableau."""
    x = stereo(x)
    ir = impulse(seconds, tau, lo, hi)
    dry = np.concatenate([x, np.zeros((len(ir) - 1, 2))])
    wet = np.stack([signal.fftconvolve(x[:, c], ir[:, c]) for c in range(2)], 1)
    return dry + wet * amount


def reverb_loop(x, amount=0.2, seconds=2.2, tau=0.55, lo=250, hi=5200):
    """Même effet, mais la queue rejoint le début : la boucle reste sans couture."""
    ir = np.zeros_like(x)
    tail = impulse(seconds, tau, lo, hi)
    ir[:len(tail)] = tail
    wet = np.fft.irfft(np.fft.rfft(x, axis=0) * np.fft.rfft(ir, axis=0), n=len(x), axis=0)
    return x + wet * amount


def mix(*parts):
    """parts : (son, début en secondes, gain[, panoramique])."""
    laid = []
    for part in parts:
        x, at, gain = part[:3]
        x = stereo(x, part[3] if len(part) > 3 else 0.0) * gain
        laid.append((x, int(at * SR)))
    out = np.zeros((max(len(x) + at for x, at in laid), 2))
    for x, at in laid:
        out[at:at + len(x)] += x
    return out
