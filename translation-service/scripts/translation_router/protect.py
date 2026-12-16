from __future__ import annotations

import re

from .glossary import protect_terms


CODE_BLOCK_RE = re.compile(r"```[\s\S]*?```")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
URL_RE = re.compile(r"https?://[^\s)]+")


def _replace_matches(text: str, regex: re.Pattern[str], prefix: str, mapping: dict[str, str]) -> str:
    counter = len(mapping) + 1

    def repl(match: re.Match[str]) -> str:
        nonlocal counter
        placeholder = f"[[TR{counter:04d}]]"
        mapping[placeholder] = match.group(0)
        counter += 1
        return placeholder

    return regex.sub(repl, text)


def protect_text(text: str) -> tuple[str, dict[str, str]]:
    mapping: dict[str, str] = {}
    protected = text
    protected = _replace_matches(protected, CODE_BLOCK_RE, "CODE", mapping)
    protected = _replace_matches(protected, INLINE_CODE_RE, "INLINE", mapping)
    protected = _replace_matches(protected, URL_RE, "URL", mapping)
    protected, term_mapping = protect_terms(protected)
    mapping.update(term_mapping)
    return protected, mapping


def restore_text(text: str, mapping: dict[str, str]) -> str:
    restored = text
    for placeholder, original in sorted(mapping.items(), key=lambda item: len(item[0]), reverse=True):
        restored = restored.replace(placeholder, original)
    return restored
