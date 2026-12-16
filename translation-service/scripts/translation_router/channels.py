from __future__ import annotations

import time

import requests

from .config import (
    ConfigError,
    get_deeplx_url,
    get_googletrans_delay,
    get_siliconflow_api_base,
    get_siliconflow_api_key,
    get_siliconflow_model,
)
from .types import TranslateOutcome


# 目标语言映射：统一入口用 zh-cn / en，各通道有各自的代码习惯
def _deeplx_lang(target_lang: str) -> str:
    # DeepLX 用大写 ISO 代码，中文用 ZH
    key = target_lang.lower()
    if key in {"zh", "zh-cn", "zh-hans", "chinese"}:
        return "ZH"
    if key in {"en", "en-us", "english"}:
        return "EN"
    return target_lang.upper()


def _google_lang(target_lang: str) -> str:
    # googletrans 用小写，中文用 zh-cn
    key = target_lang.lower()
    if key in {"zh", "zh-cn", "zh-hans", "chinese"}:
        return "zh-cn"
    if key in {"en", "en-us", "english"}:
        return "en"
    return key


def _siliconflow_lang_name(target_lang: str) -> str:
    # siliconflow 是 LLM，用自然语言指定目标语言
    key = target_lang.lower()
    if key in {"zh", "zh-cn", "zh-hans", "chinese"}:
        return "Simplified Chinese"
    if key in {"en", "en-us", "english"}:
        return "English"
    return target_lang


def translate_with_deeplx(text: str, target_lang: str = "zh-cn") -> TranslateOutcome:
    started = time.perf_counter()
    try:
        response = requests.post(
            get_deeplx_url(),
            json={"text": text, "target_lang": _deeplx_lang(target_lang)},
            timeout=90,
        )
        response.raise_for_status()
        data = response.json()
        return TranslateOutcome(
            success=True,
            channel="deeplx",
            translated_text=data.get("data", ""),
            latency_sec=time.perf_counter() - started,
            raw=data,
        )
    except Exception as exc:
        return TranslateOutcome(
            success=False,
            channel="deeplx",
            error=str(exc),
            latency_sec=time.perf_counter() - started,
        )


def translate_with_googletrans(text: str, target_lang: str = "zh-cn") -> TranslateOutcome:
    started = time.perf_counter()
    dest = _google_lang(target_lang)
    try:
        from googletrans import Translator
        import time as _time

        delay = get_googletrans_delay()
        try:
            translator = Translator(service_urls=["translate.googleapis.com"], http2=False)
        except Exception:
            translator = Translator()

        if delay > 0:
            _time.sleep(delay)
        result = translator.translate(text, dest=dest, src="auto")
        return TranslateOutcome(
            success=True,
            channel="googletrans",
            translated_text=result.text,
            latency_sec=time.perf_counter() - started,
            raw={"source_lang": result.src, "target_lang": result.dest},
        )
    except Exception as exc:
        fallback = _translate_with_google_legacy(text, dest)
        if fallback.success:
            fallback.latency_sec = time.perf_counter() - started
            return fallback
        return TranslateOutcome(
            success=False,
            channel="googletrans",
            error=fallback.error or str(exc),
            latency_sec=time.perf_counter() - started,
        )


def _translate_with_google_legacy(text: str, dest: str = "zh-cn") -> TranslateOutcome:
    try:
        response = requests.get(
            "https://translate.googleapis.com/translate_a/single",
            params={
                "client": "gtx",
                "sl": "auto",
                "tl": dest,
                "dt": "t",
                "q": text,
            },
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        translated = "".join(part[0] for part in data[0] if part and part[0])
        return TranslateOutcome(
            success=True,
            channel="googletrans",
            translated_text=translated,
            raw={"source_lang": data[2] if len(data) > 2 else "auto"},
        )
    except Exception as exc:
        return TranslateOutcome(success=False, channel="googletrans", error=str(exc))


def translate_with_siliconflow(text: str, preserve_markdown: bool = False, target_lang: str = "zh-cn") -> TranslateOutcome:
    started = time.perf_counter()
    try:
        lang_name = _siliconflow_lang_name(target_lang)
        user_prompt = (
            f"Translate the following content into {lang_name}. "
            "Return only the translation. Preserve product names, numbers, dates, and line breaks when possible.\n\n"
        )
        if preserve_markdown:
            user_prompt = (
                f"Translate the following content into {lang_name}. "
                "Return only the translation. Preserve Markdown structure, code fences, inline code, URLs, and YAML frontmatter placeholders.\n\n"
            )
        payload = {
            "model": get_siliconflow_model(),
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": "You are a professional translator."},
                {"role": "user", "content": user_prompt + text},
            ],
        }
        response = requests.post(
            f"{get_siliconflow_api_base()}/chat/completions",
            headers={
                "Authorization": f"Bearer {get_siliconflow_api_key()}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=180,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return TranslateOutcome(
            success=True,
            channel="siliconflow",
            translated_text=content,
            latency_sec=time.perf_counter() - started,
            raw=data,
        )
    except Exception as exc:
        return TranslateOutcome(
            success=False,
            channel="siliconflow",
            error=str(exc),
            latency_sec=time.perf_counter() - started,
        )


def check_deeplx() -> dict:
    try:
        outcome = translate_with_deeplx("Health check")
        return {"ok": outcome.success, "error": outcome.error, "latency_sec": round(outcome.latency_sec, 3)}
    except ConfigError as exc:
        return {"ok": False, "error": str(exc), "latency_sec": 0.0}


def check_googletrans() -> dict:
    outcome = translate_with_googletrans("Health check")
    return {"ok": outcome.success, "error": outcome.error, "latency_sec": round(outcome.latency_sec, 3)}


def check_siliconflow() -> dict:
    try:
        outcome = translate_with_siliconflow("Health check")
        return {"ok": outcome.success, "error": outcome.error, "latency_sec": round(outcome.latency_sec, 3)}
    except ConfigError as exc:
        return {"ok": False, "error": str(exc), "latency_sec": 0.0}
