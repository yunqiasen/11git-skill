from __future__ import annotations

import json
import math
import os
from pathlib import Path
import tempfile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import AdapterError

PATH_KEYS = {"output_dir", "state_dir", "credentials_file", "python", "ffmpeg", "ffprobe"}
STRING_KEYS = PATH_KEYS | {"browser_profile", "proxy", "timezone", "clean"}
INTEGER_KEYS = {"max_pages", "comment_max_pages", "concurrency", "retry", "flood_count"}
NUMBER_KEYS = {"image_seconds", "request_interval", "timeout", "flood_seconds"}
DEFAULT_SHORT_PHRASES = ["来了", "路过", "打卡", "沙发", "前排", "好看"]


def config_root() -> Path:
    return Path(os.environ.get("OPENCLI_CONFIG_DIR", Path.home() / ".opencli")).expanduser().resolve()


def config_file() -> Path:
    return Path(os.environ.get("OPENCLI_DOUYIN_CONFIG", config_root() / "douyin.json")).expanduser().resolve()


def defaults() -> dict:
    state = config_root() / "data" / "douyin"
    return {"state_dir": str(state), "output_dir": str(state / "downloads"),
            "credentials_file": str(config_root() / "credentials" / "douyin.json"),
            "ffmpeg": os.environ.get("OPENCLI_DOUYIN_FFMPEG", "ffmpeg"),
            "ffprobe": os.environ.get("OPENCLI_DOUYIN_FFPROBE", "ffprobe"),
            "python": "", "browser_profile": "", "proxy": "", "timezone": "Asia/Shanghai",
            "max_pages": 200, "comment_max_pages": 20, "concurrency": 3,
            "retry": 2, "image_seconds": 3.0, "request_interval": 1.0,
            "timeout": 30.0, "clean": "useful", "flood_seconds": 600.0,
            "flood_count": 3, "short_phrases": list(DEFAULT_SHORT_PHRASES)}


def read_object(path: Path, *, optional=False) -> dict:
    if optional and not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AdapterError("CONFIG", f"无法读取有效 JSON 配置：{path}", 78) from exc
    if not isinstance(data, dict):
        raise AdapterError("CONFIG", "配置必须是 JSON 对象", 78)
    return data


def validate(values: dict, *, check_timezone=True) -> dict:
    result = dict(values)
    known = set(defaults())
    for key, value in values.items():
        if key not in known:
            raise AdapterError("ARGUMENT", f"不支持的配置项：{key}", 2)
        if key in STRING_KEYS and not isinstance(value, str):
            raise AdapterError("ARGUMENT", f"{key} 必须是字符串", 2)
        if key in INTEGER_KEYS and (type(value) is not int or value < (0 if key == "retry" else 1)):
            raise AdapterError("ARGUMENT", f"{key} 必须是有效整数", 2)
        if key in NUMBER_KEYS and (type(value) not in (int, float) or not math.isfinite(value) or value <= 0):
            raise AdapterError("ARGUMENT", f"{key} 必须是有限正数", 2)
        if key == "retry" and value > 2:
            raise AdapterError("ARGUMENT", "retry 最大为 2", 2)
        if key == "request_interval" and value < 1:
            raise AdapterError("ARGUMENT", "请求间隔不能小于 1 秒", 2)
        if key == "clean" and value not in {"useful", "basic", "off"}:
            raise AdapterError("ARGUMENT", "clean 必须是 useful、basic 或 off", 2)
        if key == "proxy" and value:
            from urllib.parse import urlsplit
            try:
                proxy = urlsplit(value)
                if proxy.scheme not in {"http", "https", "socks5", "socks5h"} or not proxy.hostname or proxy.query or proxy.fragment or proxy.path not in {"", "/"}:
                    raise ValueError()
                proxy.port
            except ValueError as exc:
                raise AdapterError("ARGUMENT", "代理必须是带受支持协议及有效主机的地址", 2) from exc
        if key == "short_phrases" and (not isinstance(value, list) or any(not isinstance(x, str) for x in value)):
            raise AdapterError("ARGUMENT", "short_phrases 必须是字符串数组", 2)
        if key == "timezone" and check_timezone:
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError) as exc:
                raise AdapterError("ARGUMENT", "无法识别指定时区", 2) from exc
        if key in {"output_dir", "state_dir", "credentials_file"} and not value:
            raise AdapterError("ARGUMENT", f"{key} 不能为空", 2)
    return result


def load_config(*, check_timezone=True) -> dict:
    try:
        return defaults() | validate(read_object(config_file(), optional=True), check_timezone=check_timezone)
    except AdapterError as exc:
        raise AdapterError("CONFIG", str(exc), 78) from exc


def restrict_private_file(path: Path, descriptor: int):
    if os.name != "nt":
        os.fchmod(descriptor, 0o600)
        return
    import ctypes
    from ctypes import wintypes
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    convert = security.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)]
    convert.restype = wintypes.BOOL
    apply = security.SetFileSecurityW
    apply.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
    apply.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    acl = ctypes.c_void_p()
    # Windows chmod 不能限制读取；禁止继承，仅允许新文件所有者和 SYSTEM。
    if not convert("D:P(A;;FA;;;OW)(A;;FA;;;SY)", 1, ctypes.byref(acl), None):
        raise OSError(ctypes.get_last_error(), "无法创建 Windows 私有文件权限")
    try:
        if not apply(str(path), 0x80000004, acl):
            raise OSError(ctypes.get_last_error(), "无法设置 Windows 私有文件权限")
    finally:
        kernel.LocalFree(acl)


def atomic_json(path: Path, value, *, private=False):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, name = tempfile.mkstemp(prefix=".douyin-", suffix=".tmp", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            if private:
                restrict_private_file(temp, stream.fileno())
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def public_config(value: dict) -> dict:
    result = dict(value)
    if result.get("proxy"):
        from urllib.parse import urlsplit, urlunsplit
        parsed = urlsplit(result["proxy"])
        host = parsed.hostname or ""
        if parsed.port:
            host += f":{parsed.port}"
        result["proxy"] = urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    return result


def configure(args: dict):
    if args.get("set"):
        try:
            incoming = json.loads(args["set"])
        except (ValueError, TypeError) as exc:
            raise AdapterError("ARGUMENT", "--set 需要 JSON 对象", 2) from exc
        if not isinstance(incoming, dict):
            raise AdapterError("ARGUMENT", "--set 需要 JSON 对象", 2)
        saved = read_object(config_file(), optional=True) | validate(incoming)
        atomic_json(config_file(), saved, private=True)
    return [{"protocol_version": 1, "config_file": str(config_file()), "config": public_config(load_config())}]
