"""把参考音整体移调（保持时长），用来把参考音"拉到"目标音高。

Seed-VC 会把参考音的基频水平带到输出上，所以想让输出落在 ~115Hz 的男声区，
就先把参考音降到那个音高。

    python scripts/pitch_ref.py refs/songlow/auto_1.wav -3.5 refs/songlow/auto_1_pitched.wav
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    src, semi, dst = sys.argv[1], float(sys.argv[2]), sys.argv[3]

    import librosa
    import soundfile as sf

    y, sr = librosa.load(src, sr=None, mono=True)
    y2 = librosa.effects.pitch_shift(y, sr=sr, n_steps=semi)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    sf.write(dst, np.clip(y2, -1, 1), sr)

    f0 = librosa.yin(y2, fmin=60, fmax=400, sr=16000) if sr != 16000 else librosa.yin(y2, fmin=60, fmax=400, sr=sr)
    v = f0[(f0 > 60) & (f0 < 400)]
    print(f"{src} -> {dst}  移调 {semi:+.1f} 半音，新中位 F0 ≈ {np.median(v):.1f}Hz (yin)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
