from __future__ import annotations

import json
from pathlib import Path

from .cleaning import save_cleaning, normalize_comment, comment_key
from .cli_input import unwrap_cli_input
from .config import load_config
from .content import fetched_at
from .kernel import Kernel, resolve_target
from .works import positive
from .errors import AdapterError
from .receipts import Receipt


async def collect_pages(kernel, identity, parent, limit, budget, raw, progress):
    cursor = 0
    visited = set()
    seen = set()
    unique = []
    progress.update(range_complete=False, source_exhausted=False, next_cursor=0, pages=0, stop_reason="running")
    for page_no in range(budget):
        if str(cursor) in visited:
            raise AdapterError("PAGINATION_STALLED", "评论游标重复，采集未完成")
        visited.add(str(cursor))
        payload = await kernel.page("replies" if parent else "comments", parent or identity, cursor,
                                    count=min(20, limit-len(unique)) if limit else 20, work_id=identity)
        values, more = payload.get("comments"), payload.get("has_more")
        if not isinstance(values, list) or more not in (0,1,True,False):
            raise AdapterError("RESPONSE_INVALID", "评论页缺少合法数据或分页标记")
        for value in values:
            if not isinstance(value, dict):
                raise AdapterError("RESPONSE_INVALID", "评论记录结构无效")
            row = {**value, "aweme_id": identity, "parent_comment_id": parent or "",
                   "fetched_at": fetched_at(), "source": "tiktokdownloader"}
            key = comment_key(normalize_comment(row, len(raw)))
            if key not in seen and limit and len(unique) >= limit:
                continue
            raw.append(row)
            if key not in seen:
                seen.add(key)
                unique.append(row)
        progress.update(pages=page_no+1, fetched=len(unique), next_cursor=payload.get("cursor"))
        if not more:
            progress.update(range_complete=True, source_exhausted=True, stop_reason="source_exhausted")
            return unique
        if limit and len(unique) >= limit:
            progress.update(range_complete=True, source_exhausted=False, stop_reason="count_limit")
            return unique
        next_cursor = payload.get("cursor")
        if not values or next_cursor is None or str(next_cursor) in visited:
            raise AdapterError("PAGINATION_STALLED", "评论尚有下一页但数据或游标停滞")
        cursor = next_cursor
    raise AdapterError("PAGE_BUDGET", "评论达到页数预算，尚未完整")


async def comments(args):
    config = load_config()
    mode = args.get("clean") or config["clean"]
    if mode not in {"useful", "basic", "off"}:
        raise AdapterError("ARGUMENT", "无效的评论清洗模式", 2)
    limit = None if args.get("all") else positive(args.get("limit"), "limit", 100)
    budget = positive(args.get("max-pages"), "max-pages", config["comment_max_pages"])
    reply_limit = positive(args.get("reply-limit"), "reply-limit", 100)
    reply_budget = positive(args.get("reply-max-pages"), "reply-max-pages", 20)
    receipt = Receipt(config, "comments", {"aweme_id": args.get("aweme_id"), "clean": mode,
                                           "limit": limit, "replies": bool(args.get("replies"))})
    raw, primary, replies = [], {}, {}
    try:
        async with Kernel(config) as kernel:
            receipt.value["request_control"] = kernel.request_control
            identity = await resolve_target(args.get("aweme_id"), kernel.client)
            parents = await collect_pages(kernel, identity, None, limit, budget, raw, primary)
            if args.get("replies"):
                for parent in parents:
                    parent_id = parent.get("cid", parent.get("comment_id"))
                    if parent_id and (parent.get("reply_comment_total", parent.get("reply_count", 0)) or 0) > 0:
                        progress = replies.setdefault(str(parent_id), {})
                        await collect_pages(kernel, identity, str(parent_id), reply_limit, reply_budget, raw, progress)
            if raw:
                await kernel.extract(raw, "comment")
        save_cleaning(receipt, raw, config, mode)
        complete = {"range_complete": True, "comments": primary, "replies": replies}
        report = receipt.save(status="completed", completeness=complete)
        return [report] if args.get("with-meta") else report["items"]
    except AdapterError as exc:
        if "artifacts" not in receipt.value:
            try:
                save_cleaning(receipt, raw, config, mode)
            except AdapterError:
                pass
        receipt.save(completeness={"range_complete":False,"comments":primary,"replies":replies,"stop_reason":exc.code})
        raise receipt.fail(exc)


def comments_from_browser(args):
    config = load_config()
    raw = args.get("raw")
    if not isinstance(raw, list):
        raise AdapterError("PROTOCOL", "浏览器评论结果无效")
    receipt = Receipt(config, "comments", {"aweme_id": args.get("aweme_id"), "source": "browser",
                                           "replies": bool(args.get("replies"))})
    if isinstance(args.get("request_control"), dict):
        receipt.value["request_control"] = args["request_control"]
    save_cleaning(receipt, raw, config, args.get("clean") or config["clean"])
    report = receipt.save(status="completed", completeness=args.get("completeness",{}))
    error = args.get("error")
    if error:
        raise receipt.fail(AdapterError(error["code"],error["message"],error.get("exit_code",1)))
    return [report] if args.get("with-meta") else report["items"]


def comments_clean(args):
    config = load_config()
    source = Path(args.get("input", "")).expanduser().resolve()
    try:
        text = source.read_text(encoding="utf-8")
        try:
            raw = json.loads(text)
        except ValueError:
            raw = [json.loads(line) for line in text.splitlines() if line.strip()]
    except (OSError, ValueError) as exc:
        raise AdapterError("ARGUMENT", "原始评论文件不是有效JSON或JSONL", 2) from exc
    raw = unwrap_cli_input(raw)
    if not isinstance(raw, list):
        raise AdapterError("ARGUMENT", "原始评论必须是列表", 2)
    receipt = Receipt(config, "comments-clean", {"source": str(source)})
    try:
        save_cleaning(receipt, raw, config, args.get("clean") or config["clean"])
        return [receipt.save(status="completed", completeness={"range_complete": True})]
    except AdapterError as exc:
        raise receipt.fail(exc)
