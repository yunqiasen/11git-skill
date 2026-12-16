from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import hashlib
import importlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import sys
import time
from types import SimpleNamespace
from urllib.parse import urljoin, urlsplit

from .config import load_config, read_object
from .errors import AdapterError

OFFICIAL_HOSTS = {"www.douyin.com", "douyin.com", "v.douyin.com", "www.iesdouyin.com", "iesdouyin.com"}


class QuietLog:
    def info(self, *args, **kwargs):
        pass

    warning = error = print = info


class NullRecord:
    field_keys = ()

    async def save(self, values):
        pass


def vendor_imports(config):
    engine = Path(__file__).resolve().parents[1]
    os.environ["OPENCLI_DOUYIN_STATE_DIR"] = str(Path(config["state_dir"]).expanduser().resolve() / "kernel")
    sys.path.insert(0, str(engine / "vendor" / "tiktokdownloader"))
    try:
        from src import custom
        from src.encrypt import DouYinParams
        from src.extract import Extractor
        from src.tools import Cleaner
        return custom, DouYinParams, Extractor, Cleaner
    except (ImportError, OSError) as exc:
        raise AdapterError("CONFIG", "抖音内核依赖不可用，请检查 status 与统一安装器", 78) from exc


def credentials(config) -> str:
    path = Path(config["credentials_file"]).expanduser()
    value = read_object(path, optional=True)
    cookie = value.get("cookie", "")
    if not isinstance(cookie, str) or "\r" in cookie or "\n" in cookie:
        raise AdapterError("CONFIG", "凭据文件中的 Cookie 格式无效", 78)
    return cookie


def official_url(url: str):
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in {"https", "http"} or parsed.hostname not in OFFICIAL_HOSTS or parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
            raise ValueError()
    except ValueError as exc:
        raise AdapterError("ARGUMENT", "仅接受抖音官方作品或用户链接", 2) from exc
    return parsed


async def public_host(host: str):
    try:
        addresses = await asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise AdapterError("NETWORK", "无法解析官方链接主机", 75) from exc
    if not addresses or any(not ipaddress.ip_address(row[4][0]).is_global for row in addresses):
        raise AdapterError("ARGUMENT", "拒绝解析到本机或私网的链接", 2)


async def resolve_target(value: str, client, *, user=False):
    value = str(value or "").strip()
    if not user and re.fullmatch(r"\d{5,24}", value):
        return value
    if user and re.fullmatch(r"[A-Za-z0-9_-]{8,256}", value):
        return value
    current = value
    for _ in range(6):
        parsed = official_url(current)
        match = re.search(r"/(?:user)/([A-Za-z0-9_-]{8,256})(?:/|$)" if user else r"/(?:video|note)/(\d{5,24})(?:/|$)", parsed.path)
        if match:
            return match.group(1)
        if parsed.hostname != "v.douyin.com" and current == value:
            raise AdapterError("ARGUMENT", "链接未包含有效的作品或用户标识", 2)
        await public_host(parsed.hostname)
        response = await client.request("GET", current, allow_redirects=False, headers={"User-Agent": "Mozilla/5.0"})
        if response.status_code not in {301, 302, 303, 307, 308} or not response.headers.get("Location"):
            raise AdapterError("LINK_RESOLVE", "短链未返回可验证的官方跳转")
        current = urljoin(current, response.headers["Location"])
    raise AdapterError("LINK_RESOLVE", "短链跳转次数超过上限")


class Kernel:
    def __init__(self, config=None):
        self.config = config or load_config()
        custom, signer, extractor, cleaner = vendor_imports(self.config)
        from curl_cffi.requests import AsyncSession
        self.client = AsyncSession(timeout=self.config["timeout"], verify=True, allow_redirects=False,
                                   proxy=self.config["proxy"] or None, impersonate=custom.IMPERSONATE)
        self.cookie = credentials(self.config)
        self.auth_profile = read_object(Path(self.config["credentials_file"]).expanduser(), optional=True).get("browser_profile", "")
        if not isinstance(self.auth_profile, str):
            raise AdapterError("CONFIG", "凭据绑定的浏览器 profile 无效", 78)
        self.headers = {**custom.DATA_HEADERS, "User-Agent": custom.USERAGENT}
        if self.cookie:
            self.headers["Cookie"] = self.cookie
        self.cookie_values = dict(part.strip().split("=", 1) for part in self.cookie.split(";") if "=" in part)
        self.params = SimpleNamespace(headers=self.headers, logger=QuietLog(), console=QuietLog(),
                                      douyin_params=signer(), client=self.client, max_retry=0,
                                      timeout=self.config["timeout"], impersonate=custom.IMPERSONATE,
                                      user_agent=custom.USERAGENT, max_pages=self.config["max_pages"],
                                      date_format="%Y-%m-%dT%H:%M:%S", CLEANER=cleaner(), download=False,
                                      original_quality=False)
        self.extractor = extractor(self.params)
        self.last_request = 0.0
        self.used_browser = False
        self.browser_endpoints = set()
        self.request_control = {"interval_seconds": self.config["request_interval"], "http": 0, "browser": 0}
        self._request_lock = asyncio.Lock()
        self._browser = None
        self._browser_lock = asyncio.Lock()

    @asynccontextmanager
    async def request_slot(self, transport):
        async with self._request_lock:
            delay = self.config["request_interval"] - (time.monotonic() - self.last_request)
            if delay > 0:
                await asyncio.sleep(delay)
            self.request_control[transport] += 1
            try:
                yield
            finally:
                # 浏览器初始化时长不固定，间隔从上一请求完成时起算。
                self.last_request = time.monotonic()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        try:
            await self.client.close()
        finally:
            await self.close_browser()

    async def close_browser(self):
        child, self._browser = self._browser, None
        if child is None:
            return
        if child.stdin:
            child.stdin.close()
        try:
            await asyncio.wait_for(child.wait(), 3)
        except asyncio.TimeoutError:
            if child.returncode is None:
                child.terminate()
            try:
                await asyncio.wait_for(child.wait(), 3)
            except asyncio.TimeoutError:
                if child.returncode is None:
                    child.kill()
                await child.wait()

    def api(self, operation, target, cursor=0, count=18, work_id=None):
        kinds = {"detail": ("detail", "Detail", {"detail_id": target}),
                 "user": ("user", "User", {"sec_user_id": target}),
                 "works": ("account", "Account", {"sec_user_id": target, "cursor": cursor, "count": count}),
                 "comments": ("comment", "Comment", {"detail_id": target, "cursor": cursor, "count": count}),
                 "replies": ("comment", "Reply", {"detail_id": work_id, "comment_id": target, "cursor": cursor, "count": count})}
        module, name, args = kinds[operation]
        api_type = getattr(importlib.import_module(f"src.interface.{module}"), name)
        instance = api_type(self.params, cookie=self.cookie, **args)
        instance.params = instance.params.copy()
        instance.params.update(msToken=self.cookie_values.get("msToken", ""), uifid=self.cookie_values.get("uifid", ""))
        return instance

    async def browser_page(self, api, query):
        import shutil
        configured = self.config["browser_profile"]
        if self.auth_profile and configured and self.auth_profile != configured:
            raise AdapterError("AUTH_CONTEXT_MISMATCH", "认证来源与当前浏览器 profile 不一致，请确认目标账号后重新同步", 77)
        session = self.cookie_values.get("sessionid") or self.cookie_values.get("sessionid_ss")
        if not session:
            raise AdapterError("AUTH_REQUIRED", "没有可核对的抖音认证会话，请显式同步目标账号", 77)
        node = shutil.which("node")
        if not node:
            raise AdapterError("CONFIG", "浏览器兼容请求需要现有 Node.js", 78)
        script = Path(__file__).resolve().parents[1] / "browser-request.mjs"
        clean_query = {key: value for key, value in query.items() if key not in {"msToken", "uifid", "a_bogus", "x-secsdk-web-signature"}}
        request = {"path": urlsplit(api.api).path, "query": clean_query,
                   "profile": self.auth_profile or configured,
                   "session_hash": hashlib.sha256(session.encode()).hexdigest()}
        async with self._browser_lock:
            try:
                if self._browser is None:
                    self._browser = await asyncio.create_subprocess_exec(
                        node, str(script), stdin=asyncio.subprocess.PIPE,
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                        limit=64 * 1024 * 1024,
                    )
                child = self._browser
                async with self.request_slot("browser"):
                    child.stdin.write((json.dumps(request) + "\n").encode())
                    await child.stdin.drain()
                    output = await asyncio.wait_for(child.stdout.readline(), 60)
                result = json.loads(output)
                if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
                    raise ValueError("invalid browser response")
                if not result["ok"]:
                    error = result.get("error", {})
                    if not isinstance(error, dict):
                        raise ValueError("invalid browser error")
                    code = error.get("exit_code", 69)
                    raise AdapterError(error.get("code", "BROWSER_FAILED"), error.get("message", "浏览器请求未完成"),
                                       code if type(code) is int and code in {1, 2, 66, 69, 75, 77, 78, 130} else 69)
                if not isinstance(result.get("data"), dict):
                    raise ValueError("invalid browser payload")
            except asyncio.CancelledError:
                await self.close_browser()
                raise
            except asyncio.TimeoutError as exc:
                await self.close_browser()
                raise AdapterError("BROWSER_TIMEOUT", "浏览器兼容请求超时", 75) from exc
            except (OSError, ValueError) as exc:
                await self.close_browser()
                raise AdapterError("BROWSER_FAILED", "浏览器兼容请求未返回有效结构化结果", 69) from exc
            except AdapterError:
                await self.close_browser()
                raise
        self.used_browser = True
        self.browser_endpoints.add(api.api)
        return result["data"]

    async def page(self, operation, target, cursor=0, count=18, work_id=None):
        api = self.api(operation, target, cursor, count, work_id)
        query = api.generate_params()
        if api.api in self.browser_endpoints:
            return await self.browser_page(api, query)
        signed = api.deal_url_params(api.api, query)
        url = f"{api.api}?{signed}"
        from curl_cffi.requests.exceptions import RequestException, Timeout
        for attempt in range(self.config["retry"] + 1):
            try:
                async with self.request_slot("http"):
                    response = await self.client.get(url, headers=api.headers)
            except (RequestException, Timeout) as exc:
                if attempt < self.config["retry"]:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise AdapterError("NETWORK", "抖音请求超时或暂时不可用", 75) from exc
            if response.status_code == 403 and "Signature Not Found" in response.text[:300]:
                return await self.browser_page(api, query)
            if response.status_code in {401, 403}:
                raise AdapterError("AUTH_REQUIRED", "抖音登录失效、校验或权限不足，请检查授权会话", 77)
            if response.status_code == 429:
                raise AdapterError("RATE_LIMITED", "抖音请求被限流，停止继续采集并稍后重试", 75)
            if response.status_code == 404:
                raise AdapterError("NOT_FOUND", "目标作品或用户不存在", 66)
            if response.status_code >= 500 and attempt < self.config["retry"]:
                await asyncio.sleep(2 ** attempt)
                continue
            if response.status_code != 200:
                raise AdapterError("HTTP_ERROR", f"抖音接口响应异常：HTTP {response.status_code}")
            if response.status_code == 200 and not response.content:
                return await self.browser_page(api, query)
            try:
                payload = response.json()
            except (ValueError, UnicodeError) as exc:
                raise AdapterError("LOGIN_WALL", "抖音接口未返回 JSON，登录或平台校验需要处理", 77) from exc
            if not isinstance(payload, dict):
                raise AdapterError("RESPONSE_INVALID", "抖音接口返回结构异常")
            code = payload.get("status_code", 0)
            if code not in {0, None}:
                text = str(payload.get("status_msg", payload.get("message", "")))
                if re.search(r"login|auth|captcha|verify|forbidden|登录|权限|验证", text, re.I):
                    raise AdapterError("AUTH_REQUIRED", "抖音接口要求登录或权限确认", 77)
                if re.search(r"频繁|限流|rate.?limit", text, re.I):
                    raise AdapterError("RATE_LIMITED", "抖音接口要求降低请求频率", 75)
                raise AdapterError("API_ERROR", f"抖音接口返回错误码：{code}")
            return payload
        raise AdapterError("NETWORK", "抖音请求未完成", 75)

    async def extract(self, data, kind="detail"):
        return await self.extractor.run(data, NullRecord(), type_=kind)

    async def detail(self, value):
        identity = await resolve_target(value, self.client)
        payload = await self.page("detail", identity)
        item = payload.get("aweme_detail")
        if not isinstance(item, dict) or not item.get("aweme_id"):
            raise AdapterError("NOT_FOUND", "作品详情为空或不可访问", 66)
        return item

    async def user(self, value):
        identity = await resolve_target(value, self.client, user=True)
        payload = await self.page("user", identity)
        item = payload.get("user")
        if not isinstance(item, dict) or not item.get("sec_uid"):
            raise AdapterError("NOT_FOUND", "用户资料为空或不可访问", 66)
        return item
