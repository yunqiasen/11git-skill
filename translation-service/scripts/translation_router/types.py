from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TranslateOutcome:
    success: bool
    channel: str
    translated_text: str = ""
    error: str | None = None
    latency_sec: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class RoutePlan:
    input_type: str
    primary_channel: str
    fallback_channel: str | None
    preserve_markdown: bool = False
    preserve_yaml: bool = False
