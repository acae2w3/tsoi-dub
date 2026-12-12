"""用 RVC 换声（崔的 victorcoy 模型）。

必须用 rvc 环境运行：
    E:\\vidaos\\envs\\rvc\\Scripts\\python.exe scripts\\rvc_convert.py \
        --src work/demo_full/dry.wav --dst out/rvc_test.wav

常用参数：
    --pitch 0        音高（半音）。源和崔音域接近时保持 0
    --index-rate .75 越接近训练音色；太高会丢咬字
    --protect .33    保护清辅音，防"嘶"声变味；说话建议 0.33~0.5
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]

MODEL = Path("E:/vidaos/.models/tsoi_rvc/victorcoy.pth")
INDEX = Path("E:/vidaos/.models/tsoi_rvc/added_IVF1015_Flat_nprobe_1_victorcoy_v2.index")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--model", default=str(MODEL))
    ap.add_argument("--index", default=str(INDEX))
    ap.add_argument("--device", default="cuda:0")
    ap.add_argument("--pitch", type=int, default=0)
    ap.add_argument("--index-rate", type=float, default=0.75)
    ap.add_argument("--protect", type=float, default=0.33)
    ap.add_argument("--f0", default="rmvpe")
    ap.add_argument("--filter-radius", type=int, default=3)
    ap.add_argument("--rms-mix", type=float, default=1.0)
    ap.add_argument("--half", type=int, default=0,
                    help="1=半精度（快，偶发噪声）；0=全精度（推荐，音高更稳）")
    args = ap.parse_args()

    # torch 2.6 起 torch.load 默认 weights_only=True，fairseq 的 checkpoint 会被拒，
    # 这里在导入 rvc_python 之前把默认值改回 False。
    import torch
    _orig_load = torch.load

    def _load(*a, **k):
        k.setdefault("weights_only", False)
        return _orig_load(*a, **k)

    torch.load = _load

    from rvc_python.infer import RVCInference

    print(f"[rvc] device={args.device} model={Path(args.model).name}", flush=True)
    rvc = RVCInference(device=args.device)
    rvc.config.is_half = bool(args.half)
    rvc.vc.config.is_half = bool(args.half)
    rvc.load_model(args.model, version="v2",
                   index_path=args.index if Path(args.index).exists() else "")
    print("[rvc] model loaded", flush=True)

    params = dict(
        f0method=args.f0,
        f0up_key=args.pitch,
        index_rate=args.index_rate,
        protect=args.protect,
        filter_radius=args.filter_radius,
        rms_mix_rate=args.rms_mix,
        resample_sr=0,
    )
    try:
        rvc.set_params(**params)
    except Exception as e:  # noqa: BLE001
        print(f"[rvc] set_params 部分失败（继续）：{e}", flush=True)

    dst = Path(args.dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"[rvc] converting {args.src} -> {dst}", flush=True)
    rvc.infer_file(str(PROJECT / args.src) if not Path(args.src).is_absolute() else args.src,
                   str(dst if dst.is_absolute() else PROJECT / dst))
    print(f"[rvc] done, size={dst.stat().st_size/1024:.0f}KB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
