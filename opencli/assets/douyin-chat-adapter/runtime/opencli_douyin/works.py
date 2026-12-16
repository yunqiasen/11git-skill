from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from .config import load_config, read_object
from .content import normalize_detail
from .errors import AdapterError
from .kernel import Kernel, resolve_target
from .receipts import Receipt

SELECTORS = ("limit", "range", "ids", "all")


def positive(value, name, default):
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
        if isinstance(value, bool) or str(parsed) != str(value) or parsed < 1:
            raise ValueError()
    except (ValueError, TypeError) as exc:
        raise AdapterError("ARGUMENT", f"{name} 必须是正整数", 2) from exc
    return parsed


def date_boundary(value, timezone, *, end=False):
    if not value:
        return None
    try:
        text = str(value).replace("/", "-")
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=ZoneInfo(timezone))
        if re.fullmatch(r"(?:\d{4}-\d{2}-\d{2}|\d{8})", text) and end:
            parsed += timedelta(days=1)
        return parsed.timestamp()
    except (ValueError, TypeError) as exc:
        raise AdapterError("ARGUMENT", "日期范围格式无效", 2) from exc


def selection(args, config):
    provided = [key for key in SELECTORS if args.get(key) not in (None, "", False)]
    dates = bool(args.get("since") or args.get("until"))
    if len(provided) + dates > 1:
        raise AdapterError("ARGUMENT", "最近数量、日期、序号、ID清单与全部模式不能混用", 2)
    mode = "dates" if dates else (provided[0] if provided else "limit")
    result = {"mode": mode}
    if mode == "limit":
        result["limit"] = positive(args.get("limit"), "limit", 20)
    elif mode == "range":
        match = re.fullmatch(r"([1-9]\d*):([1-9]\d*)", str(args["range"]))
        if not match or int(match[1]) > int(match[2]):
            raise AdapterError("ARGUMENT", "序号范围必须是起始:结束，序号从1开始", 2)
        result.update(start=int(match[1]), end=int(match[2]))
    elif mode == "ids":
        values = args["ids"] if isinstance(args["ids"], list) else re.split(r"[,\s]+", args["ids"].strip())
        if not values or any(not re.fullmatch(r"\d{5,24}", str(value)) for value in values):
            raise AdapterError("ARGUMENT", "ID清单包含无效作品ID", 2)
        result["ids"] = list(dict.fromkeys(str(value) for value in values))
    elif mode == "dates":
        start = date_boundary(args.get("since"), config["timezone"])
        end = date_boundary(args.get("until"), config["timezone"], end=True)
        if start is not None and end is not None and start >= end:
            raise AdapterError("ARGUMENT", "开始日期必须早于结束边界", 2)
        result.update(since=start, until=end, timezone=config["timezone"])
    return result


def select_rows(rows, selector):
    for row in rows:
        if not isinstance(row.get("create_time"), (int, float)):
            raise AdapterError("RESPONSE_INVALID", "作品缺少有效发布时间，不能声称稳定范围排序")
    ordered = sorted(rows, key=lambda row: (-row["create_time"], str(row["aweme_id"])))
    mode = selector["mode"]
    if mode == "limit":
        return ordered[:selector["limit"]]
    if mode == "range":
        return ordered[selector["start"] - 1:selector["end"]]
    if mode == "ids":
        wanted = set(selector["ids"])
        return [row for row in ordered if str(row["aweme_id"]) in wanted]
    if mode == "dates":
        start, end = selector["since"], selector["until"]
        return [row for row in ordered if (start is None or row["create_time"] >= start) and (end is None or row["create_time"] < end)]
    return ordered


async def collect_works(kernel, user, selector, max_pages, receipt, *, checkpoint=None):
    binding = hashlib.sha256(json.dumps({"user": user, "selector": selector,
                                        "auth": hashlib.sha256(kernel.cookie.encode()).hexdigest(),
                                        "api": "ttd-5.8-post-v1"}, sort_keys=True).encode()).hexdigest()
    stored = read_object(Path(checkpoint)) if checkpoint else {}
    if stored and stored.get("binding") != binding:
        stored = {}
        receipt.value["warnings"].append("恢复上下文不一致，重新枚举作品")
    rows = {str(row["aweme_id"]): row for row in stored.get("raw_works", [])}
    cursor = stored.get("next_cursor", 0)
    seen_cursors = set(str(x) for x in stored.get("seen_cursors", []))
    received = stored.get("received", len(rows))
    count = stored.get("pages", 0)
    exhausted = bool(stored.get("source_exhausted"))

    def snapshot(*, retry_cursor=False):
        seen = seen_cursors - {str(cursor)} if retry_cursor else seen_cursors
        return {"binding": binding, "raw_works": list(rows.values()), "next_cursor": cursor,
                "seen_cursors": sorted(seen), "received": received, "pages": count,
                "source_exhausted": exhausted}

    try:
        if not exhausted:
            for _ in range(max_pages):
                if str(cursor) in seen_cursors:
                    raise AdapterError("PAGINATION_STALLED", "作品分页游标重复，范围未完成")
                seen_cursors.add(str(cursor))
                payload = await kernel.page("works", user, cursor)
                page = payload.get("aweme_list")
                more = payload.get("has_more")
                if not isinstance(page, list) or more not in (0, 1, False, True):
                    raise AdapterError("RESPONSE_INVALID", "作品分页缺少数据列表或完成标记")
                count += 1
                received += len(page)
                for row in page:
                    if not isinstance(row, dict) or not row.get("aweme_id"):
                        raise AdapterError("RESPONSE_INVALID", "作品分页包含无效作品")
                    author = (row.get("author") or {}).get("sec_uid")
                    if author != user:
                        raise AdapterError("AUTHOR_MISMATCH", "作品作者无法核对或不属于指定用户")
                    rows[str(row["aweme_id"])] = row
                exhausted = not bool(more)
                next_cursor = payload.get("max_cursor")
                if not exhausted and (not page or next_cursor is None or str(next_cursor) in seen_cursors):
                    raise AdapterError("PAGINATION_STALLED", "作品分页未到末页但无新数据或游标")
                cursor = next_cursor if next_cursor is not None else cursor
                receipt.save(**snapshot(),
                             completeness={"source_exhausted": exhausted, "range_complete": False},
                             statistics={"received": received, "unique": len(rows), "pages": count})
                if exhausted:
                    break
            if not exhausted:
                raise AdapterError("PAGE_BUDGET", "已达到作品页数预算，目标范围尚未完整")
        selected = select_rows(list(rows.values()), selector)
        if selector["mode"] == "ids":
            missing = set(selector["ids"]) - set(rows)
            if missing:
                receipt.value["unavailable_ids"] = sorted(missing)
                raise AdapterError("UNAVAILABLE_WORKS", "指定ID中存在不可访问、已删除或不属于该用户的作品")
        items = [await normalize_detail(kernel, row) for row in selected]
        receipt.save(status="completed", items=items, **snapshot(),
                     completeness={"source_exhausted": exhausted, "range_complete": True, "stop_reason": "source_exhausted"},
                     statistics={"received": received, "unique": len(rows), "selected": len(items), "pages": count})
        return receipt.value
    except AdapterError as exc:
        receipt.save(**snapshot(retry_cursor=True),
                     completeness={"source_exhausted": exhausted, "range_complete": False, "stop_reason": exc.code},
                     statistics={"received": received, "unique": len(rows), "selected": 0, "pages": count})
        raise receipt.fail(exc)


async def legacy_user_videos(args):
    limit = min(20, positive(args.get("limit"), "limit", 20))
    comment_limit = min(10, positive(args.get("comment_limit"), "comment_limit", 10))
    async with Kernel() as kernel:
        user = await resolve_target(args.get("sec_uid"), kernel.client, user=True)
        payload = await kernel.page("works", user, count=limit)
        raw = payload.get("aweme_list")
        if not isinstance(raw, list):
            raise AdapterError("RESPONSE_INVALID", "用户作品响应结构无效")
        if not raw:
            raise AdapterError("EMPTY_RESULT", "指定用户没有返回作品", 66)
        result = []
        for index, item in enumerate(raw[:limit], 1):
            detail = await normalize_detail(kernel, item)
            comments = []
            if args.get("with_comments") is not False:
                payload = await kernel.page("comments", detail["aweme_id"], count=comment_limit)
                values = payload.get("comments")
                if not isinstance(values, list):
                    raise AdapterError("RESPONSE_INVALID", "热门评论响应结构无效")
                comments = [{"text": row.get("text", ""), "digg_count": row.get("digg_count", 0),
                             "nickname": (row.get("user") or {}).get("nickname", "")} for row in values[:comment_limit]]
            urls = detail["media"][0]["urls"] if detail["media"] and not detail["images"] else []
            result.append({"index": index, "aweme_id": detail["aweme_id"], "title": detail["desc"],
                           "duration": round((detail["duration_ms"] or 0) / 1000), "digg_count": detail["digg_count"],
                           "play_url": urls[0] if urls else "", "top_comments": comments})
        return result


async def user_works(args):
    config = load_config()
    selector = selection(args, config)
    limit = positive(args.get("max-pages"), "max-pages", config["max_pages"])
    receipt = Receipt(config, "user-works", {"user": args.get("user"), "selection": selector})
    try:
        async with Kernel(config) as kernel:
            user = await resolve_target(args.get("user"), kernel.client, user=True)
            return [await collect_works(kernel, user, selector, limit, receipt, checkpoint=args.get("resume"))]
    except AdapterError as exc:
        if not exc.receipt:
            raise receipt.fail(exc)
        raise
