#!/usr/bin/env python3
"""
一个最小可跑的 TikTok Creator API demo：
调用 https://www.tiktok.com/api/creator/item_list/ 获取用户视频列表（分页）。

实现思路参考 yt-dlp 的 TikTokUserIE._build_web_query()：
https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/tiktok.py

重要说明：
- TikTok 的风控/反爬策略会频繁变化；是否能跑通取决于你的网络环境、账号状态、cookies 是否有效等。
- 这个 demo 不实现 X-Bogus/_signature 这类浏览器侧签名逻辑；如遇 403/空数据，通常需要更完整的浏览器环境或签名参数。
"""

from __future__ import annotations

import argparse
import json
import random
import re
import string
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from http.cookiejar import CookieJar, MozillaCookieJar
from typing import Any


API_BASE_URL = "https://www.tiktok.com/api/creator/item_list/"


def _rand_device_id() -> str:
    # 对齐 yt-dlp: random.randint(7250000000000000000, 7325099899999994577)
    return str(random.randint(7_250_000_000_000_000_000, 7_325_099_899_999_994_577))


def _rand_verify_fp() -> str:
    return f'verify_{"".join(random.choices(string.hexdigits, k=7))}'


def _default_web_headers(referer: str | None = None) -> dict[str, str]:
    # 尽量用“普通浏览器”头，避免过于异常
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    if referer:
        headers["Referer"] = referer
    return headers


def _default_api_headers(referer: str | None = None) -> dict[str, str]:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Cache-Control": "no-cache",
        "Pragma": "no-cache",
    }
    if referer:
        headers["Referer"] = referer
    return headers


def _build_web_query(*, sec_uid: str, cursor_ms: int, device_id: str, count: int) -> dict[str, str]:
    # 基本对齐 yt-dlp 的 TikTokUserIE._build_web_query()
    return {
        "aid": "1988",
        "app_language": "en",
        "app_name": "tiktok_web",
        "browser_language": "en-US",
        "browser_name": "Mozilla",
        "browser_online": "true",
        "browser_platform": "Win32",
        "browser_version": "5.0 (Windows)",
        "channel": "tiktok_web",
        "cookie_enabled": "true",
        "count": str(count),
        "cursor": str(cursor_ms),
        "device_id": device_id,
        "device_platform": "web_pc",
        "focus_state": "true",
        "from_page": "user",
        "history_len": "2",
        "is_fullscreen": "false",
        "is_page_visible": "true",
        "language": "en",
        "os": "windows",
        "priority_region": "",
        "referer": "",
        "region": "US",
        "screen_height": "1080",
        "screen_width": "1920",
        "secUid": sec_uid,
        "type": "1",  # 0=oldest->newest, 1=newest->oldest
        "tz_name": "UTC",
        "verifyFp": _rand_verify_fp(),
        "webcast_language": "en",
    }


def _load_cookies(cookie_file: str | None) -> CookieJar:
    if not cookie_file:
        return CookieJar()
    jar = MozillaCookieJar(cookie_file)
    jar.load(ignore_discard=True, ignore_expires=True)
    return jar


@dataclass
class TikTokClient:
    cookie_jar: CookieJar
    device_id: str

    @classmethod
    def from_cookie_file(cls, cookie_file: str | None, device_id: str | None = None) -> "TikTokClient":
        return cls(cookie_jar=_load_cookies(cookie_file), device_id=device_id or _rand_device_id())

    def _open_json(self, url: str, headers: dict[str, str]) -> Any:
        req = urllib.request.Request(url, headers=headers)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie_jar))
        with opener.open(req, timeout=30) as resp:
            data = resp.read()
        # TikTok 返回一般为 UTF-8
        return json.loads(data.decode("utf-8", errors="replace"))

    def _open_text(self, url: str, headers: dict[str, str]) -> str:
        req = urllib.request.Request(url, headers=headers)
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cookie_jar))
        with opener.open(req, timeout=30) as resp:
            data = resp.read()
        return data.decode("utf-8", errors="replace")

    def resolve_sec_uid(self, username: str) -> str:
        """
        尝试从用户主页的 __UNIVERSAL_DATA_FOR_REHYDRATION__ 里提取 secUid。
        """
        profile_url = f"https://www.tiktok.com/@{username}"
        html = self._open_text(profile_url, headers=_default_web_headers(referer="https://www.tiktok.com/"))

        # 1) 优先解析 __UNIVERSAL_DATA_FOR_REHYDRATION__
        m = re.search(
            r'id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>\s*(\{.*?\})\s*</script>',
            html,
            flags=re.DOTALL,
        )
        if m:
            try:
                data = json.loads(m.group(1))
                # 大概结构：{"__DEFAULT_SCOPE__": {"webapp.user-detail": {...}}}
                scope = data.get("__DEFAULT_SCOPE__") or {}
                detail = scope.get("webapp.user-detail") or {}
                user_info = (detail.get("userInfo") or {})
                user = (user_info.get("user") or {})
                sec_uid = user.get("secUid")
                if isinstance(sec_uid, str) and sec_uid:
                    return sec_uid
            except json.JSONDecodeError:
                pass

        # 2) 兜底：粗暴正则（可能匹配到别的字段，demo 场景先够用）
        m2 = re.search(r'"secUid"\s*:\s*"([^"]+)"', html)
        if m2:
            return m2.group(1)

        raise RuntimeError("无法从用户主页解析 secUid；可能需要登录 cookies 或该账号不可访问")

    def creator_item_list(self, *, sec_uid: str, cursor_ms: int, count: int, username: str | None = None) -> dict[str, Any]:
        query = _build_web_query(sec_uid=sec_uid, cursor_ms=cursor_ms, device_id=self.device_id, count=count)
        url = f"{API_BASE_URL}?{urllib.parse.urlencode(query)}"
        referer = f"https://www.tiktok.com/@{username}" if username else "https://www.tiktok.com/"
        return self._open_json(url, headers=_default_api_headers(referer=referer))


def _pick_next_cursor_ms(resp: dict[str, Any], old_cursor_ms: int) -> int | None:
    """
    对齐 yt-dlp 的逻辑：拿 itemList 最后一个 createTime * 1000 作为 cursor；
    如果缺失/不变，就向前回退一周。
    """
    items = resp.get("itemList") or []
    if isinstance(items, list) and items:
        last = items[-1]
        if isinstance(last, dict):
            ct = last.get("createTime")
            try:
                # createTime 通常是秒级时间戳
                cursor = int(float(ct) * 1000)
                if cursor and cursor != old_cursor_ms:
                    return cursor
            except (TypeError, ValueError):
                pass
    # fallback: 往前一周
    return old_cursor_ms - 7 * 86_400_000


def main() -> int:
    ap = argparse.ArgumentParser(description="TikTok /api/creator/item_list/ demo（参考 yt-dlp tiktok.py）")
    ap.add_argument("--cookies", help="浏览器导出的 Netscape cookies 文件路径（推荐提供）")
    ap.add_argument("--username", help="TikTok 用户名（@ 后面的部分）。提供后可自动解析 secUid")
    ap.add_argument("--secuid", help="secUid（有它就不需要 --username）")
    ap.add_argument("--pages", type=int, default=1, help="拉取页数（默认 1）")
    ap.add_argument("--count", type=int, default=15, help="每页条数（默认 15）")
    ap.add_argument("--cursor", type=int, default=0, help="起始 cursor（毫秒）。默认用当前时间")
    ap.add_argument("--dump-json", action="store_true", help="直接输出原始 JSON 响应")
    args = ap.parse_args()

    if not args.secuid and not args.username:
        ap.error("需要提供 --secuid 或 --username 其中一个")

    client = TikTokClient.from_cookie_file(args.cookies)
    sec_uid = args.secuid or client.resolve_sec_uid(args.username)  # type: ignore[arg-type]

    cursor_ms = args.cursor or int(time.time() * 1000)
    for page in range(1, max(1, args.pages) + 1):
        resp = client.creator_item_list(
            sec_uid=sec_uid,
            cursor_ms=cursor_ms,
            count=max(1, args.count),
            username=args.username,
        )

        if args.dump_json:
            print(json.dumps(resp, ensure_ascii=False, indent=2))
        else:
            items = resp.get("itemList") or []
            has_more = resp.get("hasMorePrevious")
            print(f"page={page} items={len(items) if isinstance(items, list) else 'N/A'} hasMorePrevious={has_more} cursor={cursor_ms}")
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict):
                        vid = it.get("id")
                        desc = (it.get("desc") or "").strip()
                        create_time = it.get("createTime")
                        print(f"- id={vid} createTime={create_time} desc={desc[:60]}")

        cursor_ms = _pick_next_cursor_ms(resp, cursor_ms) or cursor_ms
        if not resp.get("hasMorePrevious"):
            break

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

