"""命令行入口。

    python -m tsoi_dub.cli check
    python -m tsoi_dub.cli tts   script.txt -o out/dry.wav
    python -m tsoi_dub.cli vc    out/dry.wav -r refs/ref_A.wav -o out/vc.wav
    python -m tsoi_dub.cli dub   script.txt -r refs/ref_A.wav -o out/ep01.wav
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


# ---------------- 配置 ----------------
DEFAULTS = {
    "paths": {"ffmpeg": "ffmpeg", "silero_model": "models/silero/v4_ru.pt",
              "out_dir": "out", "work_dir": "work"},
    "tts": {"speaker": "aidar", "sample_rate": 48000, "put_accent": True, "put_yo": True,
            "pause_sentence": 0.35, "pause_paragraph": 0.85, "pause_clause": 0.18,
            "speed": 1.0, "trim_silence": True},
    "vc": {"engine": "rvc",
           # --- RVC ---
           "rvc_python": "E:/vidaos/envs/rvc/Scripts/python.exe",
           "rvc_model": "E:/vidaos/.models/tsoi_rvc/victorcoy.pth",
           "rvc_index": "E:/vidaos/.models/tsoi_rvc/added_IVF1015_Flat_nprobe_1_victorcoy_v2.index",
           "rvc_f0_method": "rmvpe",
           "rvc_index_rate": 0.75,
           "rvc_protect": 0.33,
           "rvc_f0_up_key": 0,
           "rvc_half": False,
           # --- Seed-VC ---
           "reference": "refs/fans/fans_2.wav", "diffusion_steps": 30,
           "inference_cfg_rate": 0.7, "length_adjust": 1.0, "f0_condition": False,
           "fp16": True, "semi_tone_shift": 0},
    "mix": {"target_lufs": -16, "true_peak": -1.5, "output_sample_rate": 44100, "channels": 1},
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path: str | Path | None = None) -> dict:
    cfg = DEFAULTS
    p = Path(path) if path else ROOT / "config.yaml"
    if p.exists():
        import yaml
        with open(p, encoding="utf-8") as f:
            cfg = _deep_merge(DEFAULTS, yaml.safe_load(f) or {})
    return cfg


def _p(cfg: dict, key: str) -> Path:
    """把配置里的相对路径解析成绝对路径。"""
    raw = cfg["paths"][key]
    p = Path(raw)
    return p if p.is_absolute() else (ROOT / p)


# ---------------- 子命令 ----------------
def _apply_overrides(cfg: dict, args) -> dict:
    """把命令行/GUI 传入的临时参数覆盖到配置上。"""
    v = cfg["vc"]
    t = cfg["tts"]
    if getattr(args, "engine", None):
        v["engine"] = args.engine
    if getattr(args, "index_rate", None) is not None:
        v["rvc_index_rate"] = args.index_rate
    if getattr(args, "protect", None) is not None:
        v["rvc_protect"] = args.protect
    if getattr(args, "pitch", None) is not None:
        v["rvc_f0_up_key"] = args.pitch
    if getattr(args, "voice", None):
        t["voice"] = args.voice
    if getattr(args, "speed", None) is not None:
        t["speed"] = args.speed
    return cfg


def cmd_check(args) -> int:
    ok = True
    print("=== 环境检查 ===")
    try:
        import torch
        print(f"torch      : {torch.__version__}")
        cuda = torch.cuda.is_available()
        print(f"cuda       : {cuda}" + (f"  ({torch.cuda.get_device_name(0)})" if cuda else ""))
        if not cuda:
            print("  ! 没有 CUDA，换声会非常慢")
            ok = False
    except Exception as e:  # noqa: BLE001
        print(f"torch      : 导入失败 {e}")
        ok = False

    cfg = load_config(args.config)
    sil = _p(cfg, "silero_model")
    engine = (cfg["tts"].get("engine") or "edge").lower()
    if sil.exists():
        print(f"silero模型 : {sil}  OK")
    elif engine == "silero":
        print(f"silero模型 : {sil}  缺失（当前引擎是 silero，会失败）")
        ok = False
    else:
        print(f"silero模型 : 缺失（当前引擎是 edge，不影响）")

    ref = Path(args.ref) if args.ref else (ROOT / cfg["vc"]["reference"])
    print(f"参考音     : {ref}  {'OK' if ref.exists() else '缺失'}")
    ok = ok and ref.exists()

    cache = ROOT / "checkpoints" / "hf_cache"
    n = len(list(cache.rglob("*.pth"))) + len(list(cache.rglob("*.bin"))) + len(list(cache.rglob("*.safetensors")))
    print(f"seed-vc权重: {cache}  找到 {n} 个权重文件")
    if n == 0:
        print("  ! 还没预热，先运行 python scripts/warmup.py")
        ok = False

    ff = cfg["paths"]["ffmpeg"]
    print(f"ffmpeg     : {ff}  {'OK' if Path(ff).exists() or shutil.which(ff) else '找不到'}")
    return 0 if ok else 1


def cmd_tts(args) -> int:
    from . import audio, text_utils, tts_silero

    cfg = load_config(args.config)
    audio.set_ffmpeg(cfg["paths"]["ffmpeg"])
    t = cfg["tts"]

    raw = Path(args.text).read_text(encoding="utf-8")
    segs = text_utils.parse_script(raw, t["pause_sentence"], t["pause_paragraph"], t["pause_clause"])
    if not segs:
        print("文稿是空的")
        return 1
    est = text_utils.estimate_seconds(segs)
    print(f"共 {len(segs)} 句，预计 {est/60:.1f} 分钟")

    sr = int(t["sample_rate"])
    engine = (t.get("engine") or "silero").lower()

    work = _p(cfg, "work_dir") / "_tts"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    if engine == "edge":
        from . import tts_edge
        print(f"TTS 引擎: Edge-TTS ({t.get('voice', 'dmitry')})")

        def speak(text: str, out_path: Path) -> None:
            tts_edge.synth(text, out_path, voice=t.get("voice", "dmitry"), sr=sr,
                           rate=t.get("rate", "+0%"), pitch=t.get("pitch", "+0Hz"),
                           ffmpeg=cfg["paths"]["ffmpeg"])
    else:
        model = tts_silero.load(_p(cfg, "silero_model"))
        if t.get("speaker") not in tts_silero.speakers(model):
            avail = ", ".join(tts_silero.speakers(model))
            print(f"! speaker '{t.get('speaker')}' 不在模型里，可用: {avail}")
        print(f"TTS 引擎: Silero ({t.get('speaker', 'aidar')})")

        def speak(text: str, out_path: Path) -> None:
            wav = tts_silero.synth(model, text, speaker=t["speaker"], sample_rate=sr,
                                   put_accent=t["put_accent"], put_yo=t["put_yo"])
            audio.write_wav(wav, sr, out_path)

    parts: list[tuple[Path, float]] = []
    for i, seg in enumerate(segs, 1):
        if not seg.text:
            continue
        out = work / f"{i:04d}.wav"
        try:
            speak(seg.text, out)
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"第 {i} 句合成失败（{seg.text[:50]!r}）：{e}") from e
        parts.append((out, seg.pause_after))
        print(f"\r  TTS {i}/{len(segs)}", end="", flush=True)
    print()

    dry = Path(args.out)
    dry.parent.mkdir(parents=True, exist_ok=True)
    audio.concat(parts, sr, dry)

    if t.get("speed", 1.0) != 1.0:
        audio.atempo(dry, t["speed"], dry.with_name(dry.stem + "_speed" + dry.suffix))
        dry = dry.with_name(dry.stem + "_speed" + dry.suffix)

    print(f"干声: {dry}  ({audio.probe_duration(dry):.1f}s)")
    return 0


def _convert(cfg: dict, src, out, ref=None) -> Path:
    """按 config 里的 vc.engine 选择换声引擎。"""
    from . import audio, convert

    v = cfg["vc"]
    engine = (v.get("engine") or "seedvc").lower()

    if engine == "rvc":
        from . import convert_rvc
        model = Path(v["rvc_model"])
        if not model.exists():
            raise FileNotFoundError(f"找不到 RVC 模型：{model}")
        print(f"  引擎: RVC   模型={model.name}  index_rate={v['rvc_index_rate']}  "
              f"protect={v['rvc_protect']}  f0={v['rvc_f0_method']}")
        return convert_rvc.convert(src, out, v["rvc_python"], model,
                                   index=v.get("rvc_index", ""),
                                   f0_method=v["rvc_f0_method"],
                                   index_rate=float(v["rvc_index_rate"]),
                                   protect=float(v["rvc_protect"]),
                                   pitch=int(v["rvc_f0_up_key"]),
                                   half=bool(v["rvc_half"]))

    ref = Path(ref) if ref else (ROOT / v["reference"])
    print(f"  引擎: Seed-VC 参考={Path(ref).name}  cfg={v['inference_cfg_rate']}")
    return convert.convert(src, ref, out,
                           steps=v["diffusion_steps"], cfg_rate=v["inference_cfg_rate"],
                           length_adjust=v["length_adjust"], f0_condition=v["f0_condition"],
                           fp16=v["fp16"], semi_tone_shift=v["semi_tone_shift"])


def cmd_vc(args) -> int:
    cfg = load_config(args.config)
    cfg = _apply_overrides(cfg, args)
    audio.set_ffmpeg(cfg["paths"]["ffmpeg"])
    out = Path(args.out)

    print(f"换声: {args.audio}  ->  {out.name}")
    _convert(cfg, args.audio, out, args.ref)
    print(f"输出: {out}  ({audio.probe_duration(out):.1f}s)")
    return 0


def cmd_dub(args) -> int:
    from . import audio, convert

    cfg = load_config(args.config)
    cfg = _apply_overrides(cfg, args)
    audio.set_ffmpeg(cfg["paths"]["ffmpeg"])
    v, m = cfg["vc"], cfg["mix"]
    ref = Path(args.ref) if args.ref else (ROOT / v["reference"])
    out = Path(args.out)

    work = _p(cfg, "work_dir") / (out.stem or "ep")
    work.mkdir(parents=True, exist_ok=True)
    dry = work / "dry.wav"

    print("--- 1/3 俄语 TTS ---")
    ns = argparse.Namespace(text=args.text, out=str(dry), config=args.config, ref=args.ref)
    if cmd_tts(ns) != 0:
        return 1

    print("--- 2/3 换成崔的音色 ---")
    converted = work / "converted.wav"
    _convert(cfg, dry, converted, ref)

    print("--- 3/3 响度标准化 ---")
    out.parent.mkdir(parents=True, exist_ok=True)
    audio.loudnorm(converted, out, lufs=m["target_lufs"], tp=m["true_peak"],
                   sr=m["output_sample_rate"], channels=m["channels"])
    dur = audio.probe_duration(out)
    print(f"\n完成: {out}  ({dur/60:.2f} 分钟)")
    return 0


def _add_vc_args(p) -> None:
    """vc / dub 共用的换声参数（GUI 也是通过它们传参）。"""
    p.add_argument("--engine", choices=["rvc", "seedvc"], default=None, help="换声引擎")
    p.add_argument("--index-rate", type=float, default=None, help="RVC 音色强度 0~1")
    p.add_argument("--protect", type=float, default=None, help="RVC 清辅音保护 0~0.5")
    p.add_argument("--pitch", type=int, default=None, help="RVC 移调（半音）")


def cmd_gui(args) -> int:
    from . import gui
    return gui.main()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="tsoi-dub", description="用维克多·崔的声音做俄语解说")
    ap.add_argument("--config", default=None, help="配置文件，默认 ./config.yaml")
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="检查环境")
    c.add_argument("-r", "--ref", default=None)
    c.set_defaults(func=cmd_check)

    t = sub.add_parser("tts", help="只要俄语干声")
    t.add_argument("text")
    t.add_argument("-o", "--out", required=True)
    t.add_argument("--config", default=None)
    t.set_defaults(func=cmd_tts)

    vc = sub.add_parser("vc", help="只做换声")
    vc.add_argument("audio")
    vc.add_argument("-r", "--ref", default=None)
    vc.add_argument("-o", "--out", required=True)
    _add_vc_args(vc)
    vc.set_defaults(func=cmd_vc)

    d = sub.add_parser("dub", help="整条流水线：文稿 -> 成品音轨")
    d.add_argument("text")
    d.add_argument("-r", "--ref", default=None)
    d.add_argument("-o", "--out", required=True)
    _add_vc_args(d)
    d.add_argument("--voice", default=None, help="TTS 音色，如 dmitry / svetlana")
    d.add_argument("--speed", type=float, default=None, help="语速，1.0 为原速")
    d.set_defaults(func=cmd_dub)

    g = sub.add_parser("gui", help="打开图形界面")
    g.set_defaults(func=cmd_gui)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
