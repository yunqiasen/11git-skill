from __future__ import annotations

import re
from pathlib import Path

import yaml

from .config import get_glossary_path


def load_glossary() -> list[str]:
    path = get_glossary_path()
    if not path.exists():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    terms = data.get("terms", [])
    return [term for term in terms if isinstance(term, str) and term.strip()]


def protect_terms(text: str) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    protected = text

    patterns = []
    for term in load_glossary():
        patterns.append(re.escape(term))

    if not patterns:
        return protected, mapping

    for index, pattern in enumerate(sorted(patterns, key=len, reverse=True), start=1):
        placeholder = f"[[TRM{index:04d}]]"

        def repl(match: re.Match[str]) -> str:
            mapping.setdefault(placeholder, match.group(0))
            return placeholder

        replaced = re.sub(pattern, repl, protected, flags=re.IGNORECASE)
        if replaced != protected:
            protected = replaced
    return protected, mapping
