from __future__ import annotations

import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .config import load_config

ENGINE_ROOT = Path(__file__).resolve().parents[1]


def check_runtime(config=None):
    config = config or load_config(check_timezone=False)
    missing = []
    if sys.version_info < (3, 12):
        missing.append("Python>=3.12")
    lock = ENGINE_ROOT / "requirements.lock"
    if not lock.is_file():
        missing.append("requirements.lock")
    else:
        for line in lock.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            pin, separator, marker = line.partition(";")
            if separator:
                if marker.strip() != 'sys_platform == "win32"':
                    missing.append("requirements.lock platform condition")
                    continue
                if sys.platform != "win32":
                    continue
            name, expected = pin.strip().split("==", 1)
            try:
                actual = importlib.metadata.version(name)
                if actual != expected:
                    missing.append(f"{name}=={expected} (installed {actual})")
            except importlib.metadata.PackageNotFoundError:
                missing.append(f"{name}=={expected}")
    for module in ("curl_cffi", "aiofiles", "aiosqlite", "rich", "emoji", "pydantic"):
        try:
            importlib.import_module(module)
        except (ImportError, OSError):
            if not any(x.startswith(module) for x in missing):
                missing.append(module)
    try:
        ZoneInfo(config["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        missing.append("IANA timezone data (tzdata)")
    tools = {}
    for name in ("ffmpeg", "ffprobe"):
        executable = shutil.which(os.environ.get(f"OPENCLI_DOUYIN_{name.upper()}", config[name]))
        if executable:
            try:
                result = subprocess.run([executable, "-version"], capture_output=True, timeout=5)
                if result.returncode:
                    executable = None
            except (OSError, subprocess.TimeoutExpired):
                executable = None
        tools[name] = executable
        if not executable:
            missing.append(name)
    return {"ok": not missing, "python_version": sys.version.split()[0], "missing": missing, "tools": tools}


def status():
    config = load_config()
    origin_file = ENGINE_ROOT / "vendor" / "origin.json"
    origin = json.loads(origin_file.read_text(encoding="utf-8")) if origin_file.exists() else {}
    credential = Path(config["credentials_file"]).expanduser()
    return [{"protocol_version": 1, "runtime": check_runtime(config),
             "core": {k: origin.get(k) for k in ("project", "version", "commit", "license")},
             "authentication": "configured_not_verified" if credential.is_file() else "not_configured",
             "chat": "not_checked"}]
