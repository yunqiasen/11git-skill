from __future__ import annotations

import re

# 超过此长度才分段。deeplx / googletrans 对单次请求长度敏感，
# 过长会截断或触发限流；3000 字符是经验安全值
DEFAULT_MAX_LENGTH = 3000

_SENTENCE_SPLIT_RE = re.compile(r"([.!?。！？]\s+)")


def split_into_segments(content: str, max_length: int = DEFAULT_MAX_LENGTH) -> list[str]:
    """按段落切分长文本，单段超长再按句子切，每段不超过 max_length

    保持段落边界（空行）不被破坏，翻译后用同样的 \n\n 拼回，
    避免整段直发通道时的截断和结构错乱
    """
    paragraphs = content.split("\n\n")
    segments: list[str] = []
    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        para_len = len(para)

        # 单段就超长：先冲掉累积段，再按句子切
        if para_len > max_length:
            if current:
                segments.append("\n\n".join(current))
                current = []
                current_len = 0
            segments.extend(_split_long_paragraph(para, max_length))
            continue

        if current_len + para_len > max_length and current:
            segments.append("\n\n".join(current))
            current = [para]
            current_len = para_len
        else:
            current.append(para)
            current_len += para_len + 2  # +2 补 \n\n

    if current:
        segments.append("\n\n".join(current))
    return segments


def _split_long_paragraph(para: str, max_length: int) -> list[str]:
    parts = _SENTENCE_SPLIT_RE.split(para)
    # split 后偶数项是句子主体，奇数项是分隔标点+空白，成对拼回
    sentences: list[str] = []
    for i in range(0, len(parts), 2):
        sentence = parts[i]
        if i + 1 < len(parts):
            sentence += parts[i + 1]
        if sentence:
            sentences.append(sentence)

    segments: list[str] = []
    buffer: list[str] = []
    buffer_len = 0
    for sentence in sentences:
        if buffer_len + len(sentence) > max_length and buffer:
            segments.append("".join(buffer))
            buffer = [sentence]
            buffer_len = len(sentence)
        else:
            buffer.append(sentence)
            buffer_len += len(sentence)
    if buffer:
        segments.append("".join(buffer))
    return segments
