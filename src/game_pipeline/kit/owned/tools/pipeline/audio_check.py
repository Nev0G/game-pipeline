#!/usr/bin/env python3
"""Mesure une musique en boucle : niveau, saturation, spectre, largeur, couture.

    uv run --no-project --with numpy --with scipy --with soundfile python tools/pipeline/audio_check.py a.ogg [b.ogg...]

Plusieurs fichiers = les pistes d'un même morceau : elles doivent avoir la même longueur.
Ces mesures trouvent les défauts techniques ; seul l'utilisateur dit si le morceau est bon, en l'écoutant.
"""
from __future__ import annotations

import sys

import numpy as np
import soundfile as sf
from scipy import signal

BANDS = ((0, 40), (40, 150), (150, 600), (600, 2500), (2500, 20000))


def db(value: float) -> float:
    return 20 * np.log10(max(float(value), 1e-9))


def main(paths: list[str]) -> int:
    if not paths:
        print(__doc__)
        return 2
    sizes, problems = set(), []
    for path in paths:
        x, rate = sf.read(path, always_2d=True)
        sizes.add(len(x))
        mono = x.mean(1)
        freqs, power = signal.welch(mono, rate, nperseg=min(8192, len(mono)))
        total = power.sum() or 1.0
        share = [100 * power[(freqs >= a) & (freqs < b)].sum() / total for a, b in BANDS]
        levels = [db(np.sqrt((x[i:i + rate * 2] ** 2).mean())) for i in range(0, max(1, len(x) - rate * 2), rate * 2)]
        peak = float(np.abs(x).max())
        # Saut entre la dernière et la première valeur, face aux plus grands pas du morceau : 1 ou moins ne s'entend pas.
        seam = abs(mono[0] - mono[-1]) / (np.percentile(np.abs(np.diff(mono)), 99.9) + 1e-9)
        width = ((x[:, 0] - x[:, -1]) / 2).std() / (mono.std() + 1e-9)
        print(f"{path}\n  {len(x) / rate:.2f} s, {rate} Hz, {x.shape[1]} canal(aux), moyenne {db(np.sqrt((x ** 2).mean())):.1f} dB, pic {peak:.2f}, largeur {width:.2f}")
        print("  spectre % <40 | 40-150 | 150-600 | 600-2500 | >2500 : " + " | ".join(f"{s:.1f}" for s in share))
        print(f"  niveau par 2 s : {min(levels):.1f} à {max(levels):.1f} dB ; couture : {seam:.2f} (1 au plus)")
        if peak > 0.95:
            problems.append(f"{path} : pic à {peak:.2f} (0.95 au plus)")
        if seam > 1:
            problems.append(f"{path} : la boucle claque (couture {seam:.2f})")
    if len(sizes) > 1:
        problems.append(f"pistes de longueurs différentes : {sorted(sizes)}")
    for problem in problems:
        print(f"  PROBLÈME : {problem}")
    print(f"[ÉCHEC] {len(problems)} problème(s)" if problems else "[OK] Rien à signaler, reste à l'écouter.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding=None if sys.stdout.isatty() else "utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
