from __future__ import annotations

import os
from pathlib import Path


class ConfigError(RuntimeError):
    pass


def skill_root() -> Path:
    return Path(__file__).resolve().parents[2]


def get_deeplx_url() -> str:
    direct = os.environ.get("DEEPLX_URL", "").strip()
    if direct:
        return direct

    api_key = os.environ.get("DEEPLX_API_KEY", "").strip()
    if not api_key:
        raise ConfigError("Missing DEEPLX_URL or DEEPLX_API_KEY")

    api_base = os.environ.get("DEEPLX_API_BASE", "https://api.deeplx.org").rstrip("/")
    return f"{api_base}/{api_key}/translate"


def get_siliconflow_api_key() -> str:
    api_key = os.environ.get("SILICONFLOW_API_KEY", "").strip()
    if not api_key:
        raise ConfigError("Missing SILICONFLOW_API_KEY")
    return api_key


def get_siliconflow_api_base() -> str:
    return os.environ.get("SILICONFLOW_API_BASE", "https://api.siliconflow.cn/v1").rstrip("/")


def get_siliconflow_model() -> str:
    return os.environ.get("SILICONFLOW_MODEL", "tencent/Hunyuan-MT-7B").strip()


def get_googletrans_delay() -> float:
    raw = os.environ.get("GOOGLETRANS_DELAY", "1.5").strip()
    try:
        return float(raw)
    except ValueError as exc:
        raise ConfigError(f"Invalid GOOGLETRANS_DELAY: {raw}") from exc


def get_glossary_path() -> Path:
    raw = os.environ.get("TRANSLATION_GLOSSARY", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return skill_root() / "assets" / "glossary.yaml"
