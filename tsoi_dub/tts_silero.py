"""Silero 俄语 TTS：本地 .pt 直接加载，不联网。

Silero 的俄语模型是公认最自然的一档，且自带重音标注（put_accent），
这对俄语解说至关重要——重音读错整句就"外国人味"。
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

_model_cache: dict[tuple[str, str], object] = {}


def load(model_path: str | Path, device: str | None = None):
    """加载本地 Silero .pt（torch.package 格式）。"""
    import torch

    model_path = str(model_path)
    if not Path(model_path).exists():
        raise FileNotFoundError(
            f"找不到 Silero 模型：{model_path}\n"
            "请运行：python scripts/get_silero.py"
        )
    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"
    key = (model_path, device)
    if key in _model_cache:
        return _model_cache[key]

    importer = torch.package.PackageImporter(model_path)
    model = importer.load_pickle("tts_models", "model")
    model.to(device)
    _model_cache[key] = model
    return model


def speakers(model) -> list[str]:
    sp = getattr(model, "speakers", None)
    return list(sp) if sp else []


def synth(model, text: str, speaker: str = "aidar", sample_rate: int = 48000,
          put_accent: bool = True, put_yo: bool = True) -> np.ndarray:
    """合成一句，返回一维 float32。"""
    text = (text or "").strip()
    if not text:
        return np.zeros(0, dtype="float32")

    kwargs = dict(text=text, speaker=speaker, sample_rate=sample_rate,
                  put_accent=put_accent, put_yo=put_yo)
    try:
        audio = model.apply_tts(**kwargs)
    except TypeError:
        # 老版本签名没有 put_yo
        kwargs.pop("put_yo", None)
        audio = model.apply_tts(**kwargs)

    if hasattr(audio, "cpu"):
        audio = audio.cpu().numpy()
    return np.asarray(audio, dtype="float32").reshape(-1)
