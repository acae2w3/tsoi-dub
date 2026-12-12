"""俄语解说稿 -> 带停顿的语音片段序列。

支持写法：
  普通句子。下一句！
  空行 = 段落停顿（更长）
  [pause:1.5] = 手动插入 1.5 秒停顿
  [slow] ... [/slow] = 这一段放慢（暂时不支持，仅占位）
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Segment:
    text: str
    pause_after: float
    kind: str = "sentence"          # sentence | paragraph | marker


# 俄语里这些缩写/单字母 + 句点不是句末
_ABBREV = {
    "т.д", "т.п", "т.е", "др", "г", "гг", "в", "вв", "ст", "стр",
    "им", "проф", "акад", "рис", "см", "напр", "тыс", "млн", "млрд",
}


def _split_sentences(text: str) -> list[str]:
    """按 . ! ? … 切句，避开缩写和单个字母。"""
    text = text.strip()
    if not text:
        return []
    parts: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        buf.append(ch)
        if ch in ".!?…":
            # 吃掉连续标点（?!  ... 之类）
            j = i + 1
            while j < n and text[j] in ".!?…":
                buf.append(text[j])
                j += 1
            rest = text[j:]
            at_boundary = rest[:1].isspace() or rest == ""
            if not at_boundary:
                i = j
                continue
            token = "".join(buf).strip()
            # 缩写 / 首字母 / 数字小数点保护
            last_word = re.split(r"[\s(«\"—-]", token)[-1].rstrip(".…!?").lower()
            prev_char = token[-2] if len(token) >= 2 else ""
            is_abbrev = last_word in _ABBREV or (len(last_word) == 1 and last_word.isalpha())
            is_decimal = token[-1] == "." and prev_char.isdigit()
            if not is_abbrev and not is_decimal:
                parts.append(token)
                buf = []
            i = j
            continue
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return [p for p in parts if re.search(r"\w", p)]


def parse_script(raw: str, pause_sentence: float = 0.35,
                 pause_paragraph: float = 0.85, pause_clause: float = 0.18) -> list[Segment]:
    """把整篇文稿解析成 (句子, 其后停顿) 序列。"""
    segments: list[Segment] = []
    lines = raw.replace("\r\n", "\n").split("\n")

    paragraph_buf: list[str] = []

    def flush_paragraph(is_last: bool = False) -> None:
        if not paragraph_buf:
            return
        blob = " ".join(paragraph_buf).strip()
        paragraph_buf.clear()
        if not blob:
            return
        sents = _split_sentences(blob)
        for k, s in enumerate(sents):
            last_in_para = k == len(sents) - 1
            pause = pause_paragraph if last_in_para else pause_sentence
            # 逗号/分号处如果句子很长，拆开并给短停顿
            if len(s) > 140:
                for chunk in re.split(r"(?<=[,;:])\s+", s):
                    chunk = chunk.strip()
                    if not chunk:
                        continue
                    p = pause_clause if chunk is not chunk.rstrip(",;:") else pause
                    segments.append(Segment(chunk, p))
            else:
                segments.append(Segment(s, pause))

    pause_re = re.compile(r"\[pause:\s*([\d.]+)\s*\]", re.IGNORECASE)

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            continue

        # 处理行内的 [pause:x]
        pieces = pause_re.split(stripped)
        # split 结果：[文本, "1.5", 文本, ...]
        idx = 0
        while idx < len(pieces):
            piece = pieces[idx]
            if piece.strip():
                paragraph_buf.append(piece.strip())
            # 紧跟其后的数字即停顿
            if idx + 1 < len(pieces):
                flush_paragraph()
                try:
                    val = float(pieces[idx + 1])
                except ValueError:
                    val = pause_sentence
                if segments:
                    segments[-1].pause_after = val
                else:
                    segments.append(Segment("", val, kind="marker"))
                idx += 2
                continue
            idx += 1

    flush_paragraph(is_last=True)

    # 清理：合并空文本
    out = [s for s in segments if s.text or s.pause_after > 0]
    if out and not out[-1].text:
        out.pop()
    return out


def estimate_seconds(segments: list[Segment], chars_per_second: float = 14.0) -> float:
    """粗略估计成片时长（俄语约每秒 13~15 字符）。"""
    speech = sum(len(s.text) for s in segments) / max(chars_per_second, 1e-6)
    silence = sum(s.pause_after for s in segments)
    return speech + silence
