"""Edge-TTS：微软在线神经语音。

零下载、开箱即用，俄语音色自然度很好，而且自带"播报感"，适合游戏解说。
缺点是需要联网；要完全离线就用 silero 引擎。
"""
from __future__ import annotations

import asyncio
import subprocess
import tempfile
from pathlib import Path

# 俄语可用音色
RU_VOICES = {
    "dmitry": "ru-RU-DmitryNeural",     # 男，沉稳
    "svetlana": "ru-RU-SvetlanaNeural", # 女
}


def _norm_voice(v: str) -> str:
    if not v:
        return RU_VOICES["dmitry"]
    if v.lower() in RU_VOICES:
        return RU_VOICES[v.lower()]
    return v  # 直接写全名也认


async def _save(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def synth(text: str, out_wav: str | Path, voice: str = "dmitry",
          sr: int = 24000, rate: str = "+0%", pitch: str = "+0Hz",
          ffmpeg: str = "ffmpeg") -> Path:
    """合成一句到 wav（单声道、指定采样率）。"""
    text = (text or "").strip()
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if not text:
        raise ValueError("空文本")

    with tempfile.TemporaryDirectory(prefix="edge_") as td:
        mp3 = Path(td) / "a.mp3"
        asyncio.run(_save(text, _norm_voice(voice), rate, pitch, mp3))
        if not mp3.exists() or mp3.stat().st_size == 0:
            raise RuntimeError(f"edge-tts 没有返回音频：{text[:40]!r}")
        p = subprocess.run(
            [ffmpeg, "-y", "-i", str(mp3), "-ar", str(sr), "-ac", "1",
             "-c:a", "pcm_s16le", str(out_wav)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if p.returncode != 0:
            raise RuntimeError(f"ffmpeg 转换失败：{p.stderr[-800:]}")
    return out_wav
