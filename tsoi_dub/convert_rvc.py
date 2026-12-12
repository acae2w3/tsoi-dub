"""RVC 换声（调用独立的 rvc 环境）。

为什么用子进程：RVC 依赖 fairseq + numpy 1.23，和 Seed-VC 的依赖互相打架，
所以放在独立的 venv（envs/rvc）里，通过子进程调用，两边互不污染。
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def convert(src: str | Path, dst: str | Path, python_exe: str, model: str,
            index: str = "", f0_method: str = "rmvpe", index_rate: float = 0.75,
            protect: float = 0.33, pitch: int = 0, half: bool = False) -> Path:
    src = Path(src).resolve()
    dst = Path(dst).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    script = ROOT / "scripts" / "rvc_convert.py"
    if not script.exists():
        raise FileNotFoundError(f"缺少 {script}")
    if not Path(python_exe).exists():
        raise FileNotFoundError(
            f"找不到 rvc 环境的 python：{python_exe}\n"
            "RVC 需要一个独立环境（见 README 的「RVC 环境」一节）")

    cmd = [
        python_exe, str(script),
        "--src", str(src), "--dst", str(dst),
        "--model", str(model),
        "--f0", f0_method,
        "--index-rate", str(index_rate),
        "--protect", str(protect),
        "--pitch", str(pitch),
        "--half", "1" if half else "0",
    ]
    if index:
        cmd += ["--index", str(index)]

    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0 or not dst.exists() or dst.stat().st_size == 0:
        tail = (p.stdout or "")[-1500:] + (p.stderr or "")[-1500:]
        raise RuntimeError(f"RVC 转换失败：\n{tail}")
    return dst
