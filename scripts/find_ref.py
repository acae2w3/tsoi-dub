"""在长访谈音频里自动寻找"最像崔"的参考片段。

思路：崔是偏低沉的男声（说话基频约 100~130 Hz），访谈里另一个人（采访者）音调更高。
所以按窗口扫描，挑 **基频落在 95~145 Hz 且说话密集** 的片段。

用法：
    python scripts/find_ref.py "E:/vidaos/refs/tv1988_hp.wav" --top 3
输出：refs/auto/auto_1.wav ...
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = str(Path("E:/vidaos/tools/ffmpeg.exe"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--win", type=float, default=22.0)
    ap.add_argument("--step", type=float, default=3.0)
    ap.add_argument("--fmin", type=float, default=95.0)
    ap.add_argument("--fmax", type=float, default=145.0)
    ap.add_argument("--outdir", default="refs/auto")
    args = ap.parse_args()

    import librosa
    import numpy as np

    sr = 16000
    y, _ = librosa.load(args.src, sr=sr, mono=True)
    hop = 256
    frame = 1024
    print(f"分析 {len(y)/sr:.0f}s 音频 ...", flush=True)
    f0 = librosa.yin(y, fmin=70, fmax=400, sr=sr, frame_length=frame, hop_length=hop)
    rms = librosa.feature.rms(y=y, frame_length=frame, hop_length=hop)[0]
    n = min(len(f0), len(rms))
    f0, rms = f0[:n], rms[:n]

    thr = float(np.percentile(rms, 45))
    voiced = (f0 > 70) & (f0 < 400) & (rms > thr)

    win = int(args.win * sr / hop)
    step = max(1, int(args.step * sr / hop))
    cand = []
    for i in range(0, n - win, step):
        v = voiced[i:i + win]
        ratio = v.sum() / win
        if ratio < 0.35:
            continue
        seg = f0[i:i + win][v]
        if len(seg) < 10:
            continue
        med = float(np.median(seg))
        if not (args.fmin <= med <= args.fmax):
            continue
        score = ratio * (1.0 - abs(med - 118.0) / 45.0)
        cand.append((score, i, med, ratio))

    cand.sort(reverse=True)
    # 去重：同一位置附近只留一个
    picked = []
    for c in cand:
        t = c[1] * hop / sr
        if all(abs(t - p[1]) > 15 for p in picked):
            picked.append((c[0], t, c[2], c[3]))
        if len(picked) >= args.top:
            break

    outdir = ROOT / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"\n{'#':>2} {'时间':>8} {'中位F0':>7} {'说话占比':>8}  文件")
    for k, (score, t, med, ratio) in enumerate(picked, 1):
        dst = outdir / f"auto_{k}.wav"
        cmd = [FFMPEG, "-y", "-ss", f"{t:.2f}", "-t", f"{args.win:.2f}", "-i", args.src,
               "-af", "highpass=f=90,afftdn=nf=-25:nt=w,loudnorm=I=-19:TP=-2:LRA=9",
               "-ar", "44100", "-ac", "1", str(dst)]
        subprocess.run(cmd, capture_output=True)
        print(f"{k:>2} {t:7.1f}s {med:7.1f}Hz {ratio:7.0%}  {dst.name}")
    if not picked:
        print("没找到符合条件的片段，放宽 --fmin/--fmax 再试")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
