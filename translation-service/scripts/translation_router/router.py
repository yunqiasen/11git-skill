from __future__ import annotations

import json
import time
from pathlib import Path

from .channels import (
    translate_with_deeplx,
    translate_with_googletrans,
    translate_with_siliconflow,
)
from .extract import detect_input_type, extract_file_text
from .protect import protect_text, restore_text
from .segment import split_into_segments
from .structured import translate_markdown_document, translate_yaml_document
from .types import RoutePlan, TranslateOutcome


def build_route_plan(input_type: str) -> RoutePlan:
    if input_type == "plain_text":
        return RoutePlan(input_type=input_type, primary_channel="deeplx", fallback_channel="siliconflow")
    if input_type == "markdown":
        return RoutePlan(input_type=input_type, primary_channel="googletrans", fallback_channel="siliconflow", preserve_markdown=True, preserve_yaml=True)
    if input_type == "yaml":
        return RoutePlan(input_type=input_type, primary_channel="googletrans", fallback_channel="siliconflow", preserve_yaml=True)
    if input_type in {"html", "text_file", "document"}:
        return RoutePlan(input_type=input_type, primary_channel="siliconflow", fallback_channel="googletrans")
    return RoutePlan(input_type=input_type, primary_channel="deeplx", fallback_channel="siliconflow")


def route_translate(
    text: str | None = None,
    file_path: str | None = None,
    output_path: str | None = None,
    dispatch_mode: str = "primary_then_fallback",
    force_primary_channel: str | None = None,
    force_fallback_channel: str | None = None,
    target_lang: str = "zh-cn",
) -> dict:
    started = time.perf_counter()
    path = Path(file_path).expanduser().resolve() if file_path else None
    input_type = detect_input_type(path, text)
    plan = build_route_plan(input_type)
    if force_primary_channel is not None:
        plan.primary_channel = force_primary_channel
    if force_fallback_channel is not None:
        plan.fallback_channel = force_fallback_channel

    if text is None:
        assert path is not None
        source_text = extract_file_text(path, input_type)
    else:
        source_text = text

    outcome = _translate_with_plan(source_text, plan, target_lang)
    used_fallback = False
    if not outcome.success and plan.fallback_channel:
        fallback_plan = RoutePlan(
            input_type=plan.input_type,
            primary_channel=plan.fallback_channel,
            fallback_channel=None,
            preserve_markdown=plan.preserve_markdown,
            preserve_yaml=plan.preserve_yaml,
        )
        outcome = _translate_with_plan(source_text, fallback_plan, target_lang)
        used_fallback = outcome.success

    result = {
        "success": outcome.success,
        "input_type": input_type,
        "target_lang": target_lang,
        "primary_channel": plan.primary_channel,
        "fallback_channel": plan.fallback_channel,
        "channel_used": outcome.channel if outcome.success else None,
        "fallback_used": used_fallback,
        "latency_sec": round(time.perf_counter() - started, 3),
        "error": outcome.error,
        "output_path": None,
        "translated_text": outcome.translated_text if outcome.success else "",
    }

    if outcome.success and path:
        out_path = Path(output_path).expanduser().resolve() if output_path else _default_output_path(path, target_lang)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(outcome.translated_text, encoding="utf-8")
        result["output_path"] = str(out_path)
    return result


def _translate_with_plan(source_text: str, plan: RoutePlan, target_lang: str = "zh-cn") -> TranslateOutcome:
    translate_func = _channel_func(plan.primary_channel, preserve_markdown=plan.preserve_markdown, target_lang=target_lang)

    if plan.input_type == "yaml":
        outcome = translate_yaml_document(source_text, translate_func)
        if outcome.success:
            outcome.channel = plan.primary_channel
        return outcome

    if plan.input_type == "markdown":
        outcome = translate_markdown_document(source_text, translate_func, translate_yaml_values=plan.preserve_yaml)
        if outcome.success:
            outcome.channel = plan.primary_channel
        return outcome

    protected, mapping = protect_text(source_text)
    outcome = translate_func(protected)
    if not outcome.success:
        return outcome
    outcome.translated_text = restore_text(outcome.translated_text, mapping)
    return outcome


def _channel_func(channel: str, preserve_markdown: bool = False, target_lang: str = "zh-cn"):
    """返回带自动分段的翻译函数

    分段在调用点已完成占位符保护之后执行（plain 路径先 protect，markdown 路径在
    structured.py 内 protect body），代码块/URL 已被替换为不含 \\n\\n 的短记号，
    分段不会切断被保护内容。短文本 split 后只有一段，等同直发
    """
    if channel == "deeplx":
        base = lambda text: translate_with_deeplx(text, target_lang=target_lang)
    elif channel == "googletrans":
        base = lambda text: translate_with_googletrans(text, target_lang=target_lang)
    elif channel == "siliconflow":
        base = lambda text: translate_with_siliconflow(text, preserve_markdown=preserve_markdown, target_lang=target_lang)
    else:
        raise ValueError(f"Unknown channel: {channel}")

    def segmented(text: str) -> TranslateOutcome:
        segments = split_into_segments(text)
        if len(segments) <= 1:
            return base(text)
        parts: list[str] = []
        for segment in segments:
            outcome = base(segment)
            if not outcome.success:
                return outcome
            parts.append(outcome.translated_text)
        return TranslateOutcome(success=True, channel=channel, translated_text="\n\n".join(parts))

    return segmented


def _default_output_path(path: Path, target_lang: str = "zh-cn") -> Path:
    suffix = path.suffix or ".txt"
    lang_tag = _lang_tag(target_lang)
    return path.with_name(f"{path.stem}.{lang_tag}{suffix}")


def _lang_tag(target_lang: str) -> str:
    key = target_lang.lower()
    if key in {"zh", "zh-cn", "zh-hans", "chinese"}:
        return "zh"
    if key in {"en", "en-us", "english"}:
        return "en"
    return key
