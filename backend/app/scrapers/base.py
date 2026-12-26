from __future__ import annotations

import gzip
import html
import re
import time
import urllib.error
import urllib.request
from typing import Any

from ..config import HTTP_TIMEOUT, normalize_genre

UA_PC = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
UA_MOBILE = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
)


def fetch_url(
    url: str,
    *,
    mobile: bool = False,
    referer: str | None = None,
    timeout: int = HTTP_TIMEOUT,
    retries: int = 2,
) -> str:
    headers = {
        "User-Agent": UA_MOBILE if mobile else UA_PC,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
        "Accept-Encoding": "gzip, deflate",
    }
    if referer:
        headers["Referer"] = referer

    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", errors="ignore")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    s = html.unescape(str(text))
    s = re.sub(r"<[^>]+>", "", s)
    s = re.sub(r"[\r\t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    s = re.sub(r"[ ]{2,}", " ", s)
    return s.strip()


def parse_cn_number(text: str | None) -> float:
    """Convert strings like '7.82万月票', '233.9万', '671.97万字', '18944' to numeric float."""
    if not text:
        return 0.0
    s = str(text).replace(",", "").strip()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(亿|万|千|k|w)?", s, re.I)
    if not m:
        return 0.0
    val = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit == "亿":
        return val * 1e8
    if unit in ("万", "w"):
        return val * 1e4
    if unit in ("千", "k"):
        return val * 1e3
    return val


def make_record(
    *,
    platform: str,
    board_key: str,
    rank_pos: int,
    external_id: str,
    title: str,
    author: str = "",
    raw_category: str = "",
    sub_category: str = "",
    tags: list[str] | None = None,
    status: str = "连载中",
    word_count_text: str = "",
    abstract: str = "",
    cover_url: str = "",
    book_url: str = "",
    latest_chapter: str = "",
    updated_text: str = "",
    heat_text: str = "",
    heat_value: float | None = None,
) -> dict[str, Any]:
    t = clean_text(title)
    a = clean_text(author)
    rc = clean_text(raw_category)
    sc = clean_text(sub_category)
    ab = clean_text(abstract)
    wc_text = clean_text(word_count_text)
    ht = clean_text(heat_text)
    hv = float(heat_value) if heat_value is not None else parse_cn_number(ht)
    clean_tags = [clean_text(x) for x in (tags or []) if clean_text(x)]
    genre = normalize_genre(rc, sc, t, ab)
    if cover_url.startswith("//"):
        cover_url = "https:" + cover_url
    if book_url.startswith("//"):
        book_url = "https:" + book_url
    return {
        "book_uid": f"{platform}:{external_id}",
        "platform": platform,
        "board_key": board_key,
        "rank_pos": int(rank_pos),
        "external_id": str(external_id),
        "title": t,
        "author": a,
        "raw_category": rc,
        "sub_category": sc,
        "genre": genre,
        "tags": clean_tags,
        "status": clean_text(status) or "连载中",
        "word_count_text": wc_text,
        "word_count_num": parse_cn_number(wc_text),
        "abstract": ab,
        "cover_url": cover_url.strip(),
        "book_url": book_url.strip(),
        "latest_chapter": clean_text(latest_chapter),
        "updated_text": clean_text(updated_text),
        "heat_text": ht,
        "heat_value": hv,
    }
