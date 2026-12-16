from __future__ import annotations

import asyncio
import json
from pathlib import Path

from .config import load_config, read_object
from .cli_input import unwrap_cli_input
from .content import normalize_detail
from .errors import AdapterError
from .kernel import Kernel, resolve_target
from .media import MediaStore
from .receipts import Receipt
from .works import collect_works, positive, selection


def input_values(args):
    sources = sum(bool(args.get(k)) for k in ("target", "input", "user", "resume"))
    if sources != 1:
        raise AdapterError("ARGUMENT", "需要且只能选择作品、输入清单、指定用户或恢复回执一种来源", 2)
    if args.get("user"):
        return None
    if args.get("resume"):
        previous = read_object(Path(args["resume"]).expanduser())
        if previous.get("operation") != "download":
            raise AdapterError("ARGUMENT", "恢复文件不是有效下载任务回执", 2)
        if isinstance(previous.get("selected_ids"), list):
            return previous["selected_ids"]
        if isinstance(previous.get("selection_receipt"), str) and previous["selection_receipt"]:
            return None
        raise AdapterError("ARGUMENT", "恢复文件缺少下载清单或作品范围回执", 2)
    if args.get("target"):
        return [args["target"]]
    if args["input"] == "-":
        text = args.get("stdin", "")
    else:
        try:
            text = Path(args["input"]).expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            raise AdapterError("ARGUMENT", "无法读取输入作品清单", 2) from exc
    try:
        values = json.loads(text)
    except ValueError:
        values = [line.strip() for line in text.splitlines() if line.strip()]
    values = unwrap_cli_input(values)
    if isinstance(values, dict):
        values = values.get("items", [])
    if not isinstance(values, list) or not values:
        raise AdapterError("ARGUMENT", "作品输入清单不能为空且必须是列表", 2)
    result = []
    for value in values:
        if isinstance(value, dict):
            value = value.get("aweme_id") or value.get("url")
        if not isinstance(value, str) or not value.strip():
            raise AdapterError("ARGUMENT", "清单必须包含作品ID或官方链接", 2)
        result.append(value.strip())
    return result


async def download_work(kernel, store, detail, args):
    identity = detail["aweme_id"]
    whole = detail.get("whole_video_candidates", [])
    if whole:
        try:
            media = await store.fetch(identity, "video", "video", whole)
            return {"aweme_id": identity, "status": "completed", "delivery_mode": "source_video", "files": [media]}
        except AdapterError as exc:
            if not detail.get("images") or exc.code not in {"MEDIA_INVALID", "MEDIA_MISSING"}:
                raise
    if detail.get("images"):
        from .gallery import gallery_download
        return await gallery_download(store, detail, args)
    raise AdapterError("MEDIA_MISSING", "作品没有可直接下载的整篇视频")


async def download(args):
    config = load_config()
    values = input_values(args)
    selector = selection(args, config) if args.get("user") else None
    if not selector and any(args.get(k) not in (None, "", False) for k in ("limit", "range", "ids", "all", "since", "until")):
        raise AdapterError("ARGUMENT", "作品范围参数只适用于 --user", 2)
    checkpoint = None
    user = args.get("user")
    if args.get("resume"):
        previous = read_object(Path(args["resume"]).expanduser())
        inherited = previous.get("request", {}).get("options", {})
        args = inherited | args
        if values is None:
            checkpoint = previous["selection_receipt"]
            pending = read_object(Path(checkpoint).expanduser())
            request = pending.get("request", {})
            if pending.get("operation") != "user-works" or not isinstance(request.get("selection"), dict) or not request.get("user"):
                raise AdapterError("ARGUMENT", "下载回执的作品范围子任务无效", 2)
            selector, user = request["selection"], request["user"]
    directory = args.get("directory") or config["output_dir"]
    receipt = Receipt(config, "download", {"directory": str(Path(directory).expanduser().resolve()),
                                          "options": {k: v for k, v in args.items() if k not in {"stdin", "input", "target", "resume"}}})
    try:
        async with Kernel(config) as kernel:
            if selector:
                identity = await resolve_target(user, kernel.client, user=True)
                selected = Receipt(config, "user-works", {"user": identity, "selection": selector})
                receipt.save(selection_receipt=str(selected.path))
                result = await collect_works(kernel, identity, selector, positive(args.get("max-pages"), "max-pages", config["max_pages"]), selected, checkpoint=checkpoint)
                values = [row["aweme_id"] for row in result["items"]]
            ids = []
            mappings = []
            for value in values:
                identity = await resolve_target(value, kernel.client)
                mappings.append({"input": value, "aweme_id": identity})
                if identity not in ids:
                    ids.append(identity)
            receipt.save(selected_ids=ids, input_mapping=mappings)
            if args.get("preview"):
                plans = []
                for identity in ids:
                    plans.append(await normalize_detail(kernel, await kernel.detail(identity)))
                return [receipt.save(status="preview", items=plans, statistics={"selected": len(ids)})]
            store = MediaStore(kernel, directory)
            items = []
            failure = None
            for index, identity in enumerate(ids):
                receipt.save(status="running", items=items, current_work=identity)
                try:
                    detail = await normalize_detail(kernel, await kernel.detail(identity))
                    try:
                        result = await download_work(kernel, store, detail, args)
                    except AdapterError as exc:
                        if exc.code != "MEDIA_EXPIRED":
                            raise
                        detail = await normalize_detail(kernel, await kernel.detail(identity))
                        result = await download_work(kernel, store, detail, args)
                    result["work"] = detail
                    items.append(result)
                except AdapterError as exc:
                    failure = exc
                    items.append({"aweme_id": identity, "status": "failed", "error": exc.as_dict(), "files": getattr(exc, "files", [])})
                    if exc.exit_code == 77 or exc.code == "RATE_LIMITED":
                        items.extend({"aweme_id": value, "status": "not_started"} for value in ids[index+1:])
                        break
                receipt.save(items=items)
            stats = {"selected": len(ids), "completed": sum(x["status"] == "completed" for x in items),
                     "failed": sum(x["status"] == "failed" for x in items),
                     "not_started": sum(x["status"] == "not_started" for x in items),
                     "reused_files": sum(bool(f.get("reused")) for x in items for f in x.get("files", []))}
            receipt.save(items=items, statistics=stats, completeness={"range_complete": not failure})
            if failure:
                code = failure.exit_code if failure.exit_code == 77 or failure.code == "RATE_LIMITED" else 1
                raise AdapterError("DOWNLOAD_PARTIAL", "下载任务存在未完成项目", code)
            return [receipt.save(status="completed")]
    except AdapterError as exc:
        raise receipt.fail(exc)
    except (asyncio.CancelledError, KeyboardInterrupt):
        receipt.fail(AdapterError("INTERRUPTED", "下载任务已中断", 130))
        raise
