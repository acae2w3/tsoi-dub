"""预下载 Seed-VC 需要的全部模型权重（走 hf-mirror）。

用法：
    python scripts/warmup.py
模型会落在 checkpoints/hf_cache/，与 seed-vc 运行时读取的位置一致，
所以跑过一次之后，正式合成就不再联网。
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_CACHE"] = str(ROOT / "checkpoints" / "hf_cache")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

from huggingface_hub import hf_hub_download, snapshot_download  # noqa: E402

SINGLE_FILES = [
    ("Plachta/Seed-VC", "DiT_seed_v2_uvit_whisper_small_wavenet_bigvgan_pruned.pth"),
    ("Plachta/Seed-VC", "config_dit_mel_seed_uvit_whisper_small_wavenet.yml"),
    ("funasr/campplus", "campplus_cn_common.bin"),
]

SNAPSHOTS = [
    "openai/whisper-small",
    "nvidia/bigvgan_v2_22khz_80band_256x",
]


def main() -> int:
    print(f"cache dir: {os.environ['HF_HUB_CACHE']}")
    print(f"endpoint : {os.environ['HF_ENDPOINT']}")
    failed = []

    for repo, fn in SINGLE_FILES:
        t0 = time.time()
        try:
            p = hf_hub_download(repo_id=repo, filename=fn)
            size = Path(p).stat().st_size / 1e6
            print(f"[ok] {repo}/{fn}  {size:.1f} MB  {time.time()-t0:.1f}s")
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {repo}/{fn}: {e}")
            failed.append(f"{repo}/{fn}")

    for repo in SNAPSHOTS:
        t0 = time.time()
        try:
            p = snapshot_download(repo_id=repo, ignore_patterns=["*.msgpack", "*.h5", "*.ot", "*.flax"])
            total = sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file()) / 1e6
            print(f"[ok] {repo}  {total:.1f} MB  {time.time()-t0:.1f}s")
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {repo}: {e}")
            failed.append(repo)

    if failed:
        print("\nFAILED: " + ", ".join(failed))
        return 1
    print("\nALL WEIGHTS READY")
    return 0


if __name__ == "__main__":
    sys.exit(main())
