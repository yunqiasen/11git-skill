#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from translation_router.channels import (  # noqa: E402
    check_deeplx,
    check_googletrans,
    check_siliconflow,
)


def main() -> int:
    report = {
        "success": True,
        "channels": {
            "deeplx": check_deeplx(),
            "googletrans": check_googletrans(),
            "siliconflow": check_siliconflow(),
        },
    }
    report["success"] = any(item.get("ok") for item in report["channels"].values())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
