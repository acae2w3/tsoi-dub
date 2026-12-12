"""ffmpeg 封装：拼接、变速、响度、重采样。"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

FFMPEG = os.environ.get("TSOI_FFMPEG", "ffmpeg")


def set_ffmpeg(path: str) -> None:
    global FFMPEG
    FFMPEG = path


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({p.returncode}):\n{' '.join(cmd)}\n{p.stderr[-2000:]}")
    return p.stderr


def probe_duration(path: str | Path) -> float:
    p = subprocess.run([FFMPEG, "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", p.stderr)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def silence(duration: float, sr: int, out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-f", "lavfi", "-i",
          f"anullsrc=r={sr}:cl=mono", "-t", f"{duration:.3f}",
          "-c:a", "pcm_s16le", str(out)])
    return out


def write_wav(samples, sr: int, out: str | Path) -> Path:
    """samples: 一维 float32 numpy 数组，范围 [-1,1]。"""
    import numpy as np
    import wave

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(np.asarray(samples, dtype="float32"), -1.0, 1.0)
    pcm = (arr * 32767.0).astype("<i2")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return out


def concat(parts: list[tuple[str | Path, float]], sr: int, out: str | Path) -> Path:
    """把 (wav路径, 之后停顿秒数) 依次拼接。"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="tsoidub_"))
    entries: list[Path] = []
    sil_cache: dict[float, Path] = {}

    for i, (path, pause) in enumerate(parts):
        entries.append(Path(path))
        if pause and pause > 0.01:
            key = round(pause, 3)
            if key not in sil_cache:
                sil_cache[key] = silence(key, sr, tmpdir / f"sil_{key}.wav")
            entries.append(sil_cache[key])

    listfile = tmpdir / "list.txt"
    with open(listfile, "w", encoding="utf-8") as f:
        for e in entries:
            f.write("file '" + str(e).replace("\\", "/").replace("'", "'\\''") + "'\n")

    _run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
          "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out)])
    return out


def atempo(path: str | Path, speed: float, out: str | Path) -> Path:
    """改变语速但保持音高（0.5~2.0）；超出范围自动串联。"""
    if abs(speed - 1.0) < 1e-3:
        return Path(path)
    chain = []
    remaining = speed
    while remaining > 2.0:
        chain.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5:
        chain.append("atempo=0.5")
        remaining /= 0.5
    chain.append(f"atempo={remaining:.4f}")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-i", str(path), "-af", ",".join(chain),
          "-c:a", "pcm_s16le", str(out)])
    return out


def loudnorm(path: str | Path, out: str | Path, lufs: float = -16.0,
             tp: float = -1.5, sr: int = 44100, channels: int = 1) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-i", str(path),
          "-af", f"loudnorm=I={lufs}:TP={tp}:LRA=11",
          "-ar", str(sr), "-ac", str(channels), "-c:a", "pcm_s16le", str(out)])
    return out


def to_mono_sr(path: str | Path, sr: int, out: str | Path) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-i", str(path), "-ac", "1", "-ar", str(sr),
          "-c:a", "pcm_s16le", str(out)])
    return out


def trim_edges(path: str | Path, out: str | Path, threshold_db: float = -45.0) -> Path:
    """去掉首尾静音。"""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    _run([FFMPEG, "-y", "-i", str(path),
          "-af", f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:"
                 f"start_silence=0.05,areverse,"
                 f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:"
                 f"start_silence=0.05,areverse",
          "-c:a", "pcm_s16le", str(out)])
    return out
