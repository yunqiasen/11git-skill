#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from translation_router.router import route_translate  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Route text or files through translation channels")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--text", help="Text to translate")
    group.add_argument("--file", help="Path to file to translate")
    parser.add_argument("--output", help="Output path for file translation")
    parser.add_argument("--output-format", choices=["json", "text"], default="json")
    parser.add_argument("--dispatch-mode", choices=["primary_then_fallback", "split_channels"], default="primary_then_fallback")
    parser.add_argument("--target", default="zh-cn", help="Target language: zh-cn or en (default zh-cn)")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    result = route_translate(
        text=args.text,
        file_path=args.file,
        output_path=args.output,
        dispatch_mode=args.dispatch_mode,
        target_lang=args.target,
    )

    if args.output_format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        translated = result.get("translated_text", "")
        print(translated)
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
