"""在子进程中替换外部 HTTP 响应，业务逻辑仍使用真实内核"""
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from curl_cffi.requests import AsyncSession, Response

fixture_file = os.environ.get("DOUYIN_TEST_RESPONSES")
if fixture_file:
    import socket
    original_resolve = socket.getaddrinfo

    def getaddrinfo(host, *args, **kwargs):
        if host in {"v.douyin.com", "www.douyin.com", "douyin.com", "www.iesdouyin.com", "media.example.test"}:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        return original_resolve(host, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo

    async def request(self, method, url, **kwargs):
        fixtures = json.loads(Path(fixture_file).read_text(encoding="utf-8"))
        parsed = urlsplit(url)
        query = parse_qs(parsed.query)
        cursor = query.get("max_cursor", query.get("cursor", ["0"]))[0]
        target = query.get("aweme_id", query.get("sec_user_id", query.get("comment_id", [""])))[0]
        key = "|".join((parsed.path, target, str(cursor)))
        entry = fixtures.get(key, fixtures.get(parsed.path))
        if entry is None:
            raise AssertionError(f"未声明的外部请求: {parsed.path} target={target} cursor={cursor}")
        counter = os.environ.get("DOUYIN_TEST_CALLS")
        if counter:
            with Path(counter).open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"path": parsed.path, "target": target, "cursor": cursor, "time": time.time(), "range": kwargs.get("headers", {}).get("Range")}) + "\n")
        response = Response()
        response.status_code = entry.get("http_status", 200)
        response.url = url
        response.headers.update(entry.get("headers", {"Content-Type": "application/json"}))
        response.content = entry.get("text", json.dumps(entry.get("body", entry))).encode()
        async def close():
            pass
        response.aclose = close
        if "media_file" in entry:
            response.content = Path(entry["media_file"]).read_bytes()
            response.headers["Content-Length"] = str(len(response.content))
            start = int(kwargs.get("headers", {}).get("Range", "bytes=0-").split("=", 1)[1].split("-", 1)[0])
            if start and not entry.get("ignore_range"):
                response.status_code = 206
                response.headers["Content-Range"] = entry.get("bad_content_range", f"bytes {start}-{len(response.content)-1}/{len(response.content)}")
                response.content = response.content[start:]
                response.headers["Content-Length"] = str(len(response.content))
            if start and entry.get("range_status"):
                response.status_code = entry["range_status"]
            if entry.get("length_override"):
                response.headers["Content-Length"] = str(entry["length_override"])
            async def chunks(chunk_size=65536):
                import asyncio
                if entry.get("delay"):
                    await asyncio.sleep(entry["delay"])
                content = response.content
                if entry.get("fail_after"):
                    from curl_cffi.requests.exceptions import RequestException
                    yield content[:entry["fail_after"]]
                    raise RequestException("模拟外部传输中断")
                for offset in range(0, len(content), chunk_size):
                    yield content[offset:offset+chunk_size]
            async def close():
                pass
            response.aiter_content = chunks
            response.aclose = close
        return response

    AsyncSession.request = request
