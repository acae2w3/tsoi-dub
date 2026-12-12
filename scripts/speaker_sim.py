"""说话人相似度检测：客观衡量"像不像崔"。

用 Seed-VC 自带的 CAMPPlus 说话人嵌入模型（CAM++），算余弦相似度：
    output-vs-reference  越高越像目标音色
    output-vs-source     越低越好（说明音色被换掉了）

用法：
    python scripts/speaker_sim.py out/demo_full.wav --ref refs/ref_A.wav --src work/demo_full/dry.wav
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_CACHE"] = str(ROOT / "checkpoints" / "hf_cache")


def embed(model, path: str | Path):
    import torch
    import torchaudio

    wav, sr = torchaudio.load(str(path))
    if wav.size(0) > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != 16000:
        wav = torchaudio.functional.resample(wav, sr, 16000)
    feat = torchaudio.compliance.kaldi.fbank(
        wav, num_mel_bins=80, dither=0, sample_frequency=16000)
    feat = feat - feat.mean(dim=0, keepdim=True)
    with torch.no_grad():
        return model(feat.unsqueeze(0))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("output")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--src", default=None)
    args = ap.parse_args()

    import torch
    from huggingface_hub import hf_hub_download
    from seed_vc.modules.campplus.DTDNN import CAMPPlus

    ckpt = hf_hub_download(repo_id="funasr/campplus", filename="campplus_cn_common.bin")
    model = CAMPPlus(feat_dim=80, embedding_size=192)
    model.load_state_dict(torch.load(ckpt, map_location="cpu"))
    model.eval()

    def cos(a, b):
        return torch.nn.functional.cosine_similarity(a, b, dim=-1).item()

    e_out = embed(model, args.output)
    e_ref = embed(model, args.ref)
    print(f"output vs reference : {cos(e_out, e_ref):.4f}")
    if args.src:
        e_src = embed(model, args.src)
        print(f"output vs source    : {cos(e_out, e_src):.4f}")
        print(f"reference vs source : {cos(e_ref, e_src):.4f}")
        print("\n判读：output-vs-reference 明显高于 output-vs-source，说明音色确实被换成了参考音。")
        print("      一般认为 >0.6 已能听出同一人；<0.4 则不像。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
