"""从分离出的人声干轨里挑参考片段（按能量，适合歌声）。

    python scripts/pick_song_ref.py refs/songs/vocals.wav --top 3
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = "E:/vidaos/tools/ffmpeg.exe"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--win", type=float, default=20.0)
    ap.add_argument("--step", type=float, default=2.0)
    ap.add_argument("--outdir", default="refs/song")
    args = ap.parse_args()

    import librosa
    import numpy as np

    y, sr = librosa.load(args.src, sr=22050, mono=True)
    hop = 512
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
    fps = sr / hop
    win = int(args.win * fps)
    step = max(1, int(args.step * fps))
    print(f"时长 {len(y)/sr:.0f}s, 窗口 {args.win:.0f}s", flush=True)

    cands = []
    for i in range(0, len(rms) - win, step):
        seg = rms[i:i + win]
        # 能量高 + 波动小（持续演唱，不是一句话一停）
        score = float(seg.mean()) * (1.0 - min(1.0, float(seg.std()) / (float(seg.mean()) + 1e-9)))
        cands.append((score, i))
    cands.sort(reverse=True)

    picked = []
    for score, i in cands:
        t = i / fps
        if all(abs(t - p[0]) > 25 for p in picked):
            picked.append((t, score))
        if len(picked) >= args.top:
            break

    outdir = ROOT / args.outdir
    outdir.mkdir(parents=True, exist_ok=True)
    print(f"\n{'#':>2} {'起点':>8} {'评分':>8}  文件")
    for k, (t, score) in enumerate(picked, 1):
        dst = outdir / f"song_{k}.wav"
        cmd = [FFMPEG, "-y", "-ss", f"{t:.2f}", "-t", f"{args.win:.2f}", "-i", args.src,
               "-af", "highpass=f=85,afftdn=nf=-25:nt=w,loudnorm=I=-19:TP=-2:LRA=9",
               "-ar", "44100", "-ac", "1", str(dst)]
        subprocess.run(cmd, capture_output=True)
        print(f"{k:>2} {t:7.1f}s {score:8.4f}  {dst.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
