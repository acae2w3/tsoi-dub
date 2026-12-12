"""参数扫描：同一段干声，试不同的参考音 / cfg 强度，输出到 out/sweep/。

用法：
    python scripts/sweep.py --dry work/demo_full/dry.wav
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tsoi_dub import convert  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", default="work/demo_full/dry.wav")
    ap.add_argument("--refs", default="refs/ref_A.wav,refs/ref_C.wav,refs/ref_D.wav")
    ap.add_argument("--cfgs", default="0.7,0.85,0.95")
    ap.add_argument("--steps", type=int, default=30)
    args = ap.parse_args()

    dry = ROOT / args.dry
    outdir = ROOT / "out" / "sweep"
    outdir.mkdir(parents=True, exist_ok=True)

    for ref_s in args.refs.split(","):
        ref = (ROOT / ref_s.strip()).resolve()
        if not ref.exists():
            print(f"skip missing {ref}")
            continue
        for cfg_s in args.cfgs.split(","):
            cfg = float(cfg_s)
            tag = f"{ref.stem}_cfg{cfg:g}"
            dst = outdir / f"{tag}.wav"
            print(f"\n>>> {tag}", flush=True)
            try:
                convert.convert(dry, ref, dst, steps=args.steps, cfg_rate=cfg)
                print(f"    ok -> {dst.name}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"    FAILED: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
