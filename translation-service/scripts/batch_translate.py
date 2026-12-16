#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from translation_router.batch import batch_translate_directory  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Batch translate files with routing")
    parser.add_argument("--input-dir", required=True, help="Input directory")
    parser.add_argument("--output-dir", required=True, help="Output directory")
    parser.add_argument("--pattern", default="*", help="Glob pattern, default *")
    parser.add_argument("--dispatch-mode", choices=["primary_then_fallback", "split_channels"], default="primary_then_fallback")
    parser.add_argument("--target", default="zh-cn", help="Target language: zh-cn or en, default zh-cn")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    result = batch_translate_directory(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.output_dir),
        pattern=args.pattern,
        dispatch_mode=args.dispatch_mode,
        target_lang=args.target,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(main())
