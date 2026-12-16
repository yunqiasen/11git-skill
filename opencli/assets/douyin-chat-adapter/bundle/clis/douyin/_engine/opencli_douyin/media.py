from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
from types import SimpleNamespace
from urllib.parse import urljoin, urlsplit
import uuid

from .config import atomic_json, read_object
from .errors import AdapterError
from .kernel import public_host


def digest_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def safe_child(root, *parts):
    target = root.joinpath(*parts)
    current = root
    for part in target.relative_to(root).parts:
        current /= part
        if current.is_symlink():
            raise AdapterError("PATH_UNSAFE", "受管输出路径包含符号链接，拒绝越界写入", 2)
    if not target.resolve().is_relative_to(root.resolve()):
        raise AdapterError("PATH_UNSAFE", "输出路径越出指定目录", 2)
    return target


async def process(args, *, timeout=300):
    try:
        child = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    except OSError as exc:
        raise AdapterError("CONFIG", "媒体工具不可执行", 78) from exc
    try:
        stdout, stderr = await asyncio.wait_for(child.communicate(), timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        child.kill()
        await child.wait()
        raise
    return child.returncode, stdout, stderr


async def inspect_media(path, kind, config, *, decode=True):
    if not path.is_file() or path.stat().st_size == 0:
        raise AdapterError("MEDIA_INVALID", "媒体文件为空或缺失")
    code, out, _ = await process([config["ffprobe"], "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    try:
        info = json.loads(out)
    except ValueError:
        info = {}
    streams = info.get("streams", [])
    wanted = "audio" if kind == "audio" else "video"
    selected = [s for s in streams if s.get("codec_type") == wanted]
    if code or not selected:
        raise AdapterError("MEDIA_INVALID", f"资源不是有效的{wanted}媒体")
    if kind in {"video", "dynamic"} and selected[0].get("codec_name") in {"mjpeg", "png", "webp", "gif"}:
        raise AdapterError("MEDIA_INVALID", "预期视频但返回静态图片或动图，需要明确类型")
    if decode:
        code, _, _ = await process([config["ffmpeg"], "-v", "error", "-xerror", "-i", str(path),
                                    "-map", "0", "-f", "null", "-"], timeout=1800)
        if code:
            raise AdapterError("MEDIA_INVALID", "媒体无法完整解码")
    duration = info.get("format", {}).get("duration", selected[0].get("duration", 0))
    effective_kind = "dynamic" if kind == "image" and selected[0].get("codec_name") in {"gif", "apng", "webp"} and int(selected[0].get("nb_frames", 0) or 0) > 1 else kind
    sar = selected[0].get("sample_aspect_ratio", "1:1")
    try:
        numerator, denominator = (int(value) for value in sar.split(":"))
        sample_ratio = numerator / denominator if numerator > 0 and denominator > 0 else 1.0
    except (ValueError, AttributeError, ZeroDivisionError):
        sample_ratio = 1.0
    return {"size": path.stat().st_size, "sha256": digest_file(path), "kind": effective_kind,
            "duration": float(duration or 0), "width": selected[0].get("width"),
            "height": selected[0].get("height"), "sample_aspect_ratio": sample_ratio,
            "has_audio": any(s.get("codec_type") == "audio" for s in streams)}


@asynccontextmanager
async def media_lock(path, timeout=30):
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    stream = os.fdopen(descriptor, "r+b")
    end = time.monotonic() + timeout
    acquired = False
    try:
        if os.name == "nt":
            import msvcrt
            if path.stat().st_size == 0:
                stream.write(b"0")
                stream.flush()
        else:
            import fcntl
        while not acquired:
            try:
                if os.name == "nt":
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except (BlockingIOError, OSError):
                if time.monotonic() >= end:
                    raise AdapterError("MEDIA_BUSY", "同一媒体正在由另一任务处理", 75)
                await asyncio.sleep(0.1)
        yield
    finally:
        if acquired:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        stream.close()


class NoCompletionRecorder:
    async def update_id(self, identity):
        pass

    async def delete_id(self, identity):
        pass


class MediaStore:
    def __init__(self, kernel, directory):
        self.kernel = kernel
        self.config = kernel.config
        self.root = Path(directory).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.cache = safe_child(self.root, ".douyin-state")
        self.cache.mkdir(exist_ok=True)
        self.semaphore = asyncio.Semaphore(self.config["concurrency"])
        from src.downloader.download import Downloader
        params = SimpleNamespace(**vars(kernel.params))
        params.__dict__.update(client_tiktok=kernel.client, headers_download={"Referer": "https://www.douyin.com/", "User-Agent": kernel.params.user_agent},
                               headers_download_tiktok={}, user_agent_tiktok=kernel.params.user_agent,
                               root=self.root, folder_name="", name_format=["id"], desc_length=80, name_length=120,
                               split="_", folder_mode=False, music=False, dynamic_cover=False, static_cover=False,
                               proxy=None, proxy_tiktok=None, download=True, max_size=0, chunk=1024*1024,
                               recorder=NoCompletionRecorder(), ffmpeg=None, cache=self.cache, truncate=80)
        self.writer = Downloader(params, server_mode=True)
        self.writer.WRITE_BUFFER_SIZE = 1024 * 1024

    def paths(self, identity):
        key = fingerprint(identity)
        return key, safe_child(self.cache, f"{key}.json"), safe_child(self.cache, f"{key}.lock")

    def valid_record(self, record):
        value = record.get("file")
        if not isinstance(value, dict):
            return None
        path = Path(value.get("path", ""))
        if not path.is_absolute() or not path.is_relative_to(self.root):
            raise AdapterError("STATE_INVALID", "受管记录指向目标目录之外")
        safe_child(self.root, *path.relative_to(self.root).parts)
        if path.is_file() and path.stat().st_size == value.get("size") and digest_file(path) == value.get("sha256"):
            return {**value, "reused": True}
        return None

    def destination(self, work_id, role, extension):
        if not re.fullmatch(r"\d{5,24}", str(work_id)) or not re.fullmatch(r"[A-Za-z0-9_-]+", role):
            raise AdapterError("PATH_UNSAFE", "媒体标识不能用作安全文件名", 2)
        folder = safe_child(self.root, str(work_id))
        folder.mkdir(exist_ok=True)
        path = safe_child(folder, f"{work_id}_{role}.{extension}")
        if path.exists():
            path = path.with_name(f"{path.stem}_repair-{uuid.uuid4().hex[:10]}{path.suffix}")
        return path

    async def response(self, url, offset, validator=None):
        current = url
        for _ in range(6):
            try:
                parsed = urlsplit(current)
                if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
                    raise ValueError()
            except ValueError as exc:
                raise AdapterError("MEDIA_URL", "媒体地址不安全", 2) from exc
            await public_host(parsed.hostname)
            headers = {"Referer": "https://www.douyin.com/", "User-Agent": self.kernel.params.user_agent,
                       "Range": f"bytes={offset}-"}
            if offset and validator:
                headers["If-Range"] = validator
            response = await self.kernel.client.get(current, headers=headers, stream=True, allow_redirects=False)
            if response.status_code not in {301, 302, 303, 307, 308}:
                return response
            location = response.headers.get("Location")
            await response.aclose()
            if not location:
                break
            current = urljoin(current, location)
        raise AdapterError("MEDIA_URL", "媒体跳转无法完成")

    async def fetch(self, work_id, role, kind, candidates):
        if not candidates:
            raise AdapterError("MEDIA_MISSING", f"作品{work_id}缺少{role}资源")
        quality = candidates[0].get("quality", "available")
        identity = {"platform": "douyin", "work": work_id, "role": role, "kind": kind, "quality": quality}
        key, state_path, lock_path = self.paths(identity)
        async with self.semaphore, media_lock(lock_path):
            record = read_object(state_path, optional=True)
            current = self.valid_record(record)
            if current and current.get("quality") == quality:
                return current
            part = safe_child(self.cache, f"{key}.part")
            transport_state = safe_child(self.cache, f"{key}.transfer.json")
            choices = [(candidate.get("quality", "available"), url) for candidate in candidates for url in candidate.get("urls", [])]
            choices = list(dict.fromkeys(choices))
            if not choices:
                raise AdapterError("MEDIA_MISSING", "媒体候选没有可用地址")
            last_error = None
            expired_error = None
            from curl_cffi.requests.exceptions import RequestException
            for actual_quality, url in choices:
                if current and current.get("quality") == actual_quality:
                    return current
                for attempt in range(self.config["retry"] + 1):
                    response = None
                    staged = safe_child(self.cache, f"{key}-{uuid.uuid4().hex}.ready")
                    try:
                        transfer = read_object(transport_state, optional=True)
                        offset = part.stat().st_size if part.exists() else 0
                        if offset and not transfer.get("validator"):
                            part.unlink()
                            offset = 0
                        response = await self.response(url, offset, transfer.get("validator"))
                        status = response.status_code
                        if status == 429:
                            raise AdapterError("RATE_LIMITED", "媒体请求被限流", 75)
                        if status in {401, 403}:
                            raise AdapterError("MEDIA_EXPIRED", "媒体地址失效，需要重新解析", 75)
                        if status == 416:
                            part.unlink(missing_ok=True)
                            transport_state.unlink(missing_ok=True)
                            raise AdapterError("RANGE_INVALID", "断点范围失效，重新下载")
                        if status not in {200, 206}:
                            raise AdapterError("MEDIA_HTTP", f"媒体响应失败：HTTP {status}")
                        validator = response.headers.get("ETag") or response.headers.get("Last-Modified")
                        if status == 200 and offset:
                            part.unlink(missing_ok=True)
                            offset = 0
                        if status == 206:
                            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                            if not match or int(match[1]) != offset or int(match[2]) < offset or int(match[3]) <= int(match[2]):
                                part.unlink(missing_ok=True)
                                raise AdapterError("RANGE_INVALID", "媒体断点响应不匹配")
                            total = int(match[3])
                            if offset and transfer.get("validator") != validator:
                                part.unlink(missing_ok=True)
                                raise AdapterError("RANGE_INVALID", "媒体内容已变化，重新下载")
                        else:
                            total = int(response.headers.get("Content-Length", 0) or 0)
                        atomic_json(transport_state, {"validator": validator, "total": total}, private=True)
                        atomic_json(state_path, {**record, "identity": identity, "status": "fetching"}, private=True)
                        count = SimpleNamespace(downloaded_image=set(), downloaded_video=set(), downloaded_live=set())
                        with self.writer.general_progress_object() as progress:
                            ok = await self.writer.download_file(part, staged, f"【video】{work_id}", key,
                                                                 response, total, offset, count, progress)
                        if not ok:
                            raise AdapterError("MEDIA_NETWORK", "媒体传输中断", 75)
                        if total and staged.stat().st_size != total:
                            raise AdapterError("MEDIA_LENGTH", "媒体实际长度与响应长度不一致")
                        info = await inspect_media(staged, kind, self.config)
                        extension = "mp4" if kind in {"video", "dynamic"} else ("m4a" if kind == "audio" and "mp4" in response.headers.get("Content-Type", "") else "mp3" if kind == "audio" else self.writer.CONTENT_TYPE_MAP.get(response.headers.get("Content-Type", "").split(";", 1)[0], "img"))
                        if kind == "image" and response.headers.get("Content-Type", "").split(";", 1)[0] == "image/gif":
                            extension = "gif"
                        destination = self.destination(work_id, role, extension)
                        staged.replace(destination)
                        info.update(path=str(destination), role=role, quality=actual_quality, reused=False)
                        atomic_json(state_path, {"identity": identity, "status": "completed", "file": info,
                                                 "previous": record.get("file")}, private=True)
                        transport_state.unlink(missing_ok=True)
                        return info
                    except (RequestException, OSError, ValueError) as exc:
                        last_error = AdapterError("MEDIA_NETWORK", f"媒体传输未完成（{type(exc).__name__}）", 75)
                    except AdapterError as exc:
                        last_error = exc
                        if exc.code in {"RATE_LIMITED", "MEDIA_URL"}:
                            raise
                        if exc.code == "MEDIA_EXPIRED":
                            expired_error = exc
                            break
                    finally:
                        if response is not None:
                            await response.aclose()
                        staged.unlink(missing_ok=True)
                    if attempt < self.config["retry"]:
                        await asyncio.sleep(2 ** attempt)
            last_error = expired_error or last_error
            atomic_json(state_path, {**record, "identity": identity, "status": "failed",
                                     "error": last_error.as_dict()}, private=True)
            raise last_error
