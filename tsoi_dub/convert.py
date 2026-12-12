"""Seed-VC 换音色封装。

关键点：
- 只加载一次模型（seed-vc 的 main() 每次都会重新 load_models，很慢，这里打补丁缓存）
- 整段音频一次性转换，让它内部的 30 秒窗口 + 交叉淡化保证音色全程一致
"""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 已打补丁的模块
_svc = None


def _load_module():
    global _svc
    if _svc is not None:
        return _svc

    os.chdir(ROOT)                       # seed-vc 把 HF_HUB_CACHE 设成相对路径
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    (ROOT / "checkpoints" / "hf_cache").mkdir(parents=True, exist_ok=True)

    from seed_vc import inference as svc  # noqa: PLC0415

    # 缓存 load_models：同一进程内只加载一次
    if not getattr(svc, "_tsoi_patched", False):
        original = svc.load_models
        cache: dict[int, object] = {}

        def cached_load_models(a):
            key = 1 if not a.f0_condition else 2
            if key not in cache:
                print(f"[seed-vc] loading models (f0_condition={a.f0_condition}) ...", flush=True)
                cache[key] = original(a)
            else:
                print("[seed-vc] reusing loaded models", flush=True)
            return cache[key]

        svc.load_models = cached_load_models
        svc._tsoi_patched = True

    _svc = svc
    return svc


def convert(source: str | Path, reference: str | Path, out_wav: str | Path,
            steps: int = 30, cfg_rate: float = 0.7, length_adjust: float = 1.0,
            f0_condition: bool = False, fp16: bool = True,
            semi_tone_shift: int = 0) -> Path:
    """把 source（内容）换成 reference（音色）的声音。"""
    svc = _load_module()

    source = Path(source).resolve()
    reference = Path(reference).resolve()
    out_wav = Path(out_wav).resolve()
    if not source.exists():
        raise FileNotFoundError(f"source 不存在: {source}")
    if not reference.exists():
        raise FileNotFoundError(f"reference 不存在: {reference}")

    raw_dir = out_wav.parent / "_vc_raw"
    if raw_dir.exists():
        shutil.rmtree(raw_dir, ignore_errors=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    args = argparse.Namespace(
        source=str(source),
        target=str(reference),
        output=str(raw_dir),
        diffusion_steps=int(steps),
        length_adjust=float(length_adjust),
        inference_cfg_rate=float(cfg_rate),
        f0_condition=bool(f0_condition),
        auto_f0_adjust=False,
        semi_tone_shift=int(semi_tone_shift),
        checkpoint=None,
        config=None,
        fp16=bool(fp16),
    )

    svc.main(args)

    produced = sorted(raw_dir.glob("*.wav"), key=lambda p: p.stat().st_mtime)
    if not produced:
        raise RuntimeError("seed-vc 没有产出文件，检查上面的报错")
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(produced[-1]), str(out_wav))
    shutil.rmtree(raw_dir, ignore_errors=True)
    return out_wav
