"""RVC 参数网格：找正确的 f0 方法和移调量。

    E:\\vidaos\\envs\\rvc\\Scripts\\python.exe scripts\\rvc_sweep.py --src work/rvc_probe.wav
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
MODEL = "E:/vidaos/.models/tsoi_rvc/victorcoy.pth"
INDEX = "E:/vidaos/.models/tsoi_rvc/added_IVF1015_Flat_nprobe_1_victorcoy_v2.index"


def f0_stats(path: str | Path) -> float:
    import librosa
    y, sr = librosa.load(str(path), sr=16000)
    f0 = librosa.yin(y, fmin=60, fmax=450, sr=sr, frame_length=1024, hop_length=256)
    v = f0[(f0 > 60) & (f0 < 450)]
    return float(np.median(v)) if len(v) else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="work/rvc_probe.wav")
    ap.add_argument("--device", default="cuda:0")
    args = ap.parse_args()

    import torch
    _orig = torch.load

    def _load(*a, **k):
        k.setdefault("weights_only", False)
        return _orig(*a, **k)

    torch.load = _load

    from rvc_python.infer import RVCInference

    outdir = PROJECT / "out" / "rvc_sweep"
    outdir.mkdir(parents=True, exist_ok=True)
    src = str((PROJECT / args.src).resolve())
    print(f"src={src}  srcF0={f0_stats(src):.1f}Hz", flush=True)

    rvc = RVCInference(device=args.device)
    rvc.load_model(MODEL, version="v2", index_path=INDEX)
    print(f"tgt_sr={rvc.vc.tgt_sr}", flush=True)

    combos = [
        ("rmvpe", 0, 0.75),
        ("rmvpe", -12, 0.75),
        ("rmvpe", -24, 0.75),
        ("harvest", 0, 0.75),
        ("harvest", -12, 0.75),
        ("rmvpe", -5, 0.5),
    ]
    for method, key, irate in combos:
        rvc.set_params(f0method=method, f0up_key=key, index_rate=irate,
                       protect=0.33, filter_radius=3, rms_mix_rate=1, resample_sr=0)
        dst = outdir / f"{method}_k{key}_i{irate}.wav"
        try:
            rvc.infer_file(src, str(dst))
            print(f"  {method:8s} key={key:4d} irate={irate:<4} -> F0={f0_stats(dst):6.1f}Hz  {dst.name}",
                  flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  {method} key={key} FAILED: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
