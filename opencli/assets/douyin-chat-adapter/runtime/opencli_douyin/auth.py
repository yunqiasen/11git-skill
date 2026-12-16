from __future__ import annotations

import time
from pathlib import Path
import re

from .config import atomic_json, load_config
from .errors import AdapterError


def save_auth(args):
    items = args.get("cookies")
    if not isinstance(items, list):
        raise AdapterError("ARGUMENT", "认证同步需要当前抖音会话返回的 Cookie", 2)
    selected = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        domain = str(item.get("domain", "")).lstrip(".").lower()
        if domain != "douyin.com" and not domain.endswith(".douyin.com"):
            continue
        expiry = item.get("expirationDate", item.get("expires", -1))
        if isinstance(expiry, (int, float)) and expiry > 0 and expiry < time.time():
            continue
        name, value = item.get("name"), item.get("value")
        if not isinstance(name, str) or not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name):
            continue
        if not isinstance(value, str) or re.search(r"[\x00-\x20;\x7f]", value):
            continue
        selected[name] = value
    if not selected:
        raise AdapterError("AUTH_REQUIRED", "当前浏览器没有可同步的抖音 Cookie", 77)
    profile = args.get("profile") or ""
    if not isinstance(profile, str) or len(profile) > 200:
        raise AdapterError("ARGUMENT", "浏览器 profile 标识无效", 2)
    target = Path(load_config()["credentials_file"]).expanduser().resolve()
    atomic_json(target, {"cookie": "; ".join(f"{name}={value}" for name, value in sorted(selected.items())),
                         "updated_at": time.time(), "source": "browser", "browser_profile": profile}, private=True)
    return [{"protocol_version": 1, "authentication": "configured_not_verified",
             "cookie_count": len(selected), "credentials_file": str(target)}]
