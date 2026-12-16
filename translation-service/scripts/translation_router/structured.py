from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

from .protect import protect_text, restore_text
from .types import TranslateOutcome


@dataclass
class StructuredResult:
    translated_text: str
    mapping_count: int


def translate_yaml_document(content: str, translate_func) -> TranslateOutcome:
    started = None
    try:
        data = yaml.safe_load(content)
        translated = _translate_yaml_values(data, translate_func)
        dumped = yaml.safe_dump(translated, allow_unicode=True, sort_keys=False)
        return TranslateOutcome(success=True, channel="structured", translated_text=dumped)
    except Exception as exc:
        return TranslateOutcome(success=False, channel="structured", error=str(exc))


def _translate_yaml_values(node, translate_func):
    if isinstance(node, dict):
        return {key: _translate_yaml_values(value, translate_func) for key, value in node.items()}
    if isinstance(node, list):
        return [_translate_yaml_values(item, translate_func) for item in node]
    if isinstance(node, str) and node.strip():
        protected, mapping = protect_text(node)
        translated = translate_func(protected)
        if not translated.success:
            raise RuntimeError(translated.error or "yaml translation failed")
        return restore_text(translated.translated_text, mapping)
    return node


def split_markdown_frontmatter(content: str) -> tuple[str, str]:
    if content.startswith("---\n"):
        match = re.match(r"^---\n(.*?)\n---\n?", content, re.DOTALL)
        if match:
            frontmatter = match.group(1)
            body = content[match.end():]
            return frontmatter, body
    return "", content


def translate_markdown_document(content: str, translate_func, translate_yaml_values: bool = True) -> TranslateOutcome:
    try:
        frontmatter, body = split_markdown_frontmatter(content)
        restored_frontmatter = ""
        if frontmatter:
            restored_frontmatter = frontmatter
            if translate_yaml_values:
                yaml_outcome = translate_yaml_document(frontmatter, translate_func)
                if yaml_outcome.success:
                    restored_frontmatter = yaml_outcome.translated_text.strip()
        protected_body, mapping = protect_text(body)
        body_outcome = translate_func(protected_body)
        if not body_outcome.success:
            return body_outcome
        restored_body = restore_text(body_outcome.translated_text, mapping)
        if restored_frontmatter:
            final_text = f"---\n{restored_frontmatter}\n---\n\n{restored_body.lstrip()}"
        else:
            final_text = restored_body
        return TranslateOutcome(success=True, channel=body_outcome.channel, translated_text=final_text, raw=body_outcome.raw)
    except Exception as exc:
        return TranslateOutcome(success=False, channel="structured", error=str(exc))
