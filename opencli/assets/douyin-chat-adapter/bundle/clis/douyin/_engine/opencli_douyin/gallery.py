from __future__ import annotations

import asyncio
import math
from pathlib import Path
import tempfile

from .config import atomic_json, read_object
from .errors import AdapterError
from .media import fingerprint, inspect_media, media_lock, process

FRAME_RATE = 30


def image_seconds(args, config):
    value = args.get("image-seconds", config["image_seconds"])
    try:
        seconds = float(value)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError()
    except (ValueError, TypeError) as exc:
        raise AdapterError("ARGUMENT", "图片停留时长必须是有限正数", 2) from exc
    return seconds


def canvas(first):
    width, height = first.get("width"), first.get("height")
    if not width or not height or width < 1 or height < 1:
        raise AdapterError("MEDIA_INVALID", "首个媒体缺少有效尺寸")
    width *= first.get("sample_aspect_ratio", 1.0)
    factor = min(1, 1920/max(width, height))
    return max(2, int(width*factor)//2*2), max(2, int(height*factor)//2*2)


async def compose(store, work_id, pages, music, seconds):
    width, height = canvas(pages[0])
    durations = [seconds if page["kind"] == "image" else page["duration"] for page in pages]
    if any(duration <= 0 for duration in durations):
        raise AdapterError("MEDIA_INVALID", "动态页没有有效时长")
    durations = [round(value*FRAME_RATE)/FRAME_RATE for value in durations]
    if any(duration <= 0 for duration in durations):
        raise AdapterError("ARGUMENT", "图片或片段时长不能小于一帧", 2)
    total = sum(durations)
    params = {"pages": [{"sha256": p["sha256"], "kind": p["kind"], "duration": duration} for p, duration in zip(pages, durations)],
              "music": music["sha256"] if music else None, "canvas": [width, height], "fps": FRAME_RATE, "version": 2}
    identity = {"platform": "douyin", "work": work_id, "role": "composition", "parameters": fingerprint(params)}
    key, state_path, lock_path = store.paths(identity)
    async with media_lock(lock_path):
        record = read_object(state_path, optional=True)
        existing = store.valid_record(record)
        if existing:
            return existing
        with tempfile.TemporaryDirectory(prefix="compose-", dir=store.cache) as temp:
            staging = Path(temp)
            normalized = []
            for index, (page, duration) in enumerate(zip(pages, durations)):
                segment = staging/f"segment-{index}.mkv"
                command = [store.config["ffmpeg"], "-v", "error", "-nostdin", "-y"]
                if page["kind"] == "image":
                    command += ["-loop", "1", "-framerate", str(FRAME_RATE)]
                command += ["-i", page["path"]]
                keep_audio = not music and page.get("has_audio") and page["kind"] != "image"
                if not keep_audio:
                    command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
                command += ["-map", "0:v:0", "-map", "0:a:0" if keep_audio else "1:a:0",
                            "-vf", f"scale='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)':ih,setsar=1,scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FRAME_RATE},setpts=PTS-STARTPTS",
                            "-af", "aresample=48000,aformat=channel_layouts=stereo,apad,asetpts=PTS-STARTPTS",
                            "-t", str(duration), "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                            "-c:a", "pcm_s16le", str(segment)]
                code, _, _ = await process(command, timeout=1800)
                if code:
                    raise AdapterError("COMPOSE_FAILED", f"第{index+1}页媒体规范化失败")
                normalized.append(segment)
            listing = staging/"segments.txt"
            listing.write_text("".join(f"file '{segment.name}'\n" for segment in normalized), encoding="utf-8")
            final = staging/"video.mp4"
            command = [store.config["ffmpeg"], "-v", "error", "-nostdin", "-y", "-f", "concat", "-safe", "1", "-i", str(listing)]
            if music:
                command += ["-stream_loop", "-1", "-i", music["path"], "-map", "0:v:0", "-map", "1:a:0"]
            else:
                command += ["-map", "0:v:0", "-map", "0:a:0"]
            command += ["-t", str(total), "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(final)]
            code, _, _ = await process(command, timeout=1800)
            if code:
                raise AdapterError("COMPOSE_FAILED", "图集视频拼接失败")
            info = await inspect_media(final, "video", store.config)
            if abs(info["duration"]-total) > max(0.1, len(pages)/FRAME_RATE):
                raise AdapterError("COMPOSE_DURATION", "成片时长与页面计划不一致")
            destination = store.destination(work_id, f"composition-{key[:12]}", "mp4")
            final.replace(destination)
            info.update(path=str(destination), role="composition", quality="composed", reused=False,
                        planned_duration=total, page_durations=durations,
                        music_policy="loop" if music and music["duration"] < total else "trim" if music and music["duration"] > total else "original" if music else "original_or_silence",
                        parameters=params)
            atomic_json(state_path, {"identity": identity, "status": "completed", "file": info}, private=True)
            return info


async def gallery_download(store, detail, args):
    seconds = image_seconds(args, store.config)
    identity = detail["aweme_id"]
    operations = []
    for page in detail["media"]:
        candidates = page.get("candidates") or [{"urls": page["urls"], "quality": "image"}]
        operations.append(store.fetch(identity, f"page-{page['index']:03d}", page["kind"], candidates))
    music_requested = args.get("music") is not False and bool(detail.get("music_url"))
    if music_requested:
        operations.append(store.fetch(identity, "music", "audio", [{"urls": [detail["music_url"]], "quality": "source"}]))
    results = await asyncio.gather(*operations, return_exceptions=True)
    successful = [item for item in results if isinstance(item, dict)]
    errors = [item for item in results if isinstance(item, BaseException)]
    if errors:
        error = next((item for item in errors if isinstance(item, AdapterError)), AdapterError("MEDIA_FAILED", "部分图集素材下载失败"))
        error.files = successful
        raise error
    pages = results[:len(detail["media"])]
    music = results[-1] if music_requested else None
    try:
        video = await compose(store, identity, pages, music, seconds)
    except AdapterError as exc:
        exc.files = successful
        raise
    return {"aweme_id": identity, "status": "completed", "delivery_mode": "image_composition",
            "files": [*successful, video], "video": video,
            "pages": [{"index": index+1, "kind": page["kind"], "path": page["path"], "duration": duration}
                      for index, (page, duration) in enumerate(zip(pages, video["page_durations"]))]}
