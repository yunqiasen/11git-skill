from __future__ import annotations

from datetime import datetime, timezone

from .kernel import Kernel, resolve_target


async def resolve(args):
    async with Kernel() as kernel:
        return [{"id": await resolve_target(args.get("value"), kernel.client, user=bool(args.get("user")))}]


def fetched_at():
    return datetime.now(timezone.utc).isoformat()


def urls(value):
    if isinstance(value, list):
        items = [entry.get("src") for entry in value if isinstance(entry, dict)]
    elif isinstance(value, dict):
        items = value.get("url_list", value.get("urlList", []))
    else:
        return []
    return list(dict.fromkeys(x for x in items if isinstance(x, str) and x.startswith(("http://", "https://")))) if isinstance(items, list) else []


def video_candidates(video):
    if not isinstance(video, dict):
        return []
    ranked = []
    for bitrate in video.get("bit_rate", []) or []:
        if not isinstance(bitrate, dict):
            continue
        address = bitrate.get("play_addr", {})
        score = (max(address.get("width", 0) or 0, address.get("height", 0) or 0), bitrate.get("FPS", 0) or 0, bitrate.get("bit_rate", 0) or 0)
        ranked.append((score, {"urls": urls(address), "width": address.get("width"), "height": address.get("height"),
                               "quality": str(bitrate.get("gear_name") or bitrate.get("bit_rate") or "available"),
                               "source_id": address.get("uri")}))
    ranked.sort(key=lambda row: row[0], reverse=True)
    result = [row[1] for row in ranked if row[1]["urls"]]
    address = video.get("play_addr", video.get("playAddr", {}))
    fallback = urls(address)
    if fallback:
        result.append({"urls": fallback, "width": video.get("width"), "height": video.get("height"),
                       "quality": "available", "source_id": address.get("uri") if isinstance(address, dict) else None})
    return result


async def normalize_detail(kernel, raw):
    await kernel.extract([raw])
    identity = str(raw["aweme_id"])
    author = raw.get("author") or {}
    stats = raw.get("statistics") or {}
    images = []
    media = []
    for index, image in enumerate(raw.get("images") or [], 1):
        candidates = video_candidates(image.get("video"))
        image_urls = image.get("download_url_list") or image.get("url_list") or []
        dynamic_urls = list(dict.fromkeys(url for candidate in candidates for url in candidate["urls"]))
        images.append({"width": image.get("width", 0), "height": image.get("height", 0),
                       "urls": image_urls, "video_urls": dynamic_urls})
        media.append({"index": index, "kind": "dynamic" if candidates else "image",
                      "urls": dynamic_urls or image_urls, "candidates": candidates,
                      "width": image.get("width"), "height": image.get("height"),
                      "source_id": image.get("uri")})
    video = raw.get("video") or {}
    candidates = video_candidates(video)
    whole = candidates if not images else []
    # 图集的顶层 play_addr 常是配乐，只有明确的图集成片字段才作为整篇候选
    rendered = raw.get("image_post_info", {}).get("video") or raw.get("image_video")
    if images and isinstance(rendered, dict):
        whole = video_candidates(rendered)
    if not images:
        media = [{"index": 1, "kind": "video", "urls": [u for c in candidates for u in c["urls"]],
                  "candidates": candidates, "width": video.get("width"), "height": video.get("height")}]
    music = raw.get("music") or {}
    music_urls = urls(music.get("play_url"))
    duration = raw.get("duration", video.get("duration", 0))
    return {"aweme_id": identity, "aweme_type": raw.get("aweme_type", 0), "desc": raw.get("desc", ""),
            "author": author.get("nickname", ""), "author_id": str(author.get("uid", "")),
            "sec_uid": author.get("sec_uid"), "create_time": raw.get("create_time", ""),
            "duration": duration, "duration_ms": duration if isinstance(duration, (float, int)) else None,
            **{key: stats.get(key, 0) for key in ("play_count", "digg_count", "comment_count", "share_count", "collect_count")},
            "images": images, "media": media, "whole_video_candidates": whole,
            "music_url": music_urls[0] if music_urls else "", "music_duration": music.get("duration", 0),
            "url": f"https://www.douyin.com/{'note' if images else 'video'}/{identity}",
            "source": "browser_transport" if kernel.used_browser else "tiktokdownloader", "fetched_at": fetched_at()}


async def video_detail(args):
    async with Kernel() as kernel:
        raw = await kernel.detail(args.get("aweme_id"))
        return [await normalize_detail(kernel, raw)]


async def user_info(args):
    async with Kernel() as kernel:
        raw = await kernel.user(args.get("user"))
        extracted = (await kernel.extract([raw], "user"))[0]
    result = {key: raw.get(key) for key in (
        "sec_uid", "uid", "unique_id", "nickname", "signature", "follower_count",
        "following_count", "aweme_count", "total_favorited")}
    result.update(avatar=extracted.get("avatar") or None,
                  url=f"https://www.douyin.com/user/{raw['sec_uid']}",
                  source="tiktokdownloader", fetched_at=fetched_at())
    return [result]
