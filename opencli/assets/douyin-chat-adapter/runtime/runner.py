#!/usr/bin/env python3
"""每次接收一个本地任务，不启动菜单或服务"""
from __future__ import annotations

import contextlib
import json
import signal
import sys

from opencli_douyin.config import configure
from opencli_douyin.errors import AdapterError
from opencli_douyin.runtime import check_runtime, status


def dispatch(operation, args):
    if operation == "status":
        return status()
    if operation == "config":
        return configure(args)
    if operation in {"comments-clean", "comments-browser"}:
        from opencli_douyin.comments import comments_clean, comments_from_browser
        return {"comments-clean": comments_clean, "comments-browser": comments_from_browser}[operation](args)
    if operation == "comments":
        import asyncio
        from opencli_douyin.comments import comments
        return asyncio.run(comments(args))
    if operation == "download":
        import asyncio
        from opencli_douyin.download import download
        return asyncio.run(download(args))
    if operation in {"user-works", "user-videos"}:
        import asyncio
        from opencli_douyin.works import user_works, legacy_user_videos
        return asyncio.run({"user-works": user_works, "user-videos": legacy_user_videos}[operation](args))
    if operation == "auth-save":
        from opencli_douyin.auth import save_auth
        return save_auth(args)
    if operation in {"user-info", "video-detail", "resolve"}:
        import asyncio
        from opencli_douyin.content import user_info, video_detail, resolve
        return asyncio.run({"user-info": user_info, "video-detail": video_detail, "resolve": resolve}[operation](args))
    raise AdapterError("ARGUMENT", "未知的适配器操作", 2)


def stop_task(_signal, _frame):
    raise KeyboardInterrupt


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    signal.signal(signal.SIGTERM, stop_task)
    output = sys.stdout
    code = 0
    try:
        if sys.argv[1:] == ["--check-runtime"]:
            with contextlib.redirect_stdout(sys.stderr):
                result = check_runtime()
            print(json.dumps(result, ensure_ascii=False), file=output)
            return 0 if result["ok"] else 78
        if sys.argv[1:]:
            raise AdapterError("ARGUMENT", "任务参数必须通过标准输入传递", 2)
        try:
            request = json.load(sys.stdin)
        except (ValueError, UnicodeError) as exc:
            raise AdapterError("PROTOCOL", "任务不是有效 JSON", 2) from exc
        if not isinstance(request, dict) or request.get("protocol_version") != 1 or not isinstance(request.get("args", {}), dict):
            raise AdapterError("PROTOCOL", "任务协议版本或参数无效", 2)
        with contextlib.redirect_stdout(sys.stderr):
            rows = dispatch(request.get("operation"), request.get("args", {}))
        if not isinstance(rows, list) or any(not isinstance(x, dict) for x in rows):
            raise AdapterError("PROTOCOL", "内核结果不是行数组")
        result = {"protocol_version": 1, "ok": True, "rows": rows}
    except AdapterError as exc:
        code = exc.exit_code
        result = {"protocol_version": 1, "ok": False, "error": exc.as_dict()}
    except KeyboardInterrupt:
        code = 130
        result = {"protocol_version": 1, "ok": False,
                  "error": {"code": "INTERRUPTED", "message": "任务已中断", "exit_code": code}}
    except Exception as exc:
        code = 1
        result = {"protocol_version": 1, "ok": False,
                  "error": {"code": "INTERNAL", "message": f"内核执行失败（{type(exc).__name__}）", "exit_code": code}}
    print(json.dumps(result, ensure_ascii=False, allow_nan=False), file=output)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
