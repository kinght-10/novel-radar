from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from .base import clean_text, fetch_url, make_record

BOARD_HEADING_MAP = {
    "点击榜": ("clicks", "点击"),
    "收藏榜": ("collect", "收藏"),
    "推荐榜": ("recom", "推荐"),
    "订阅榜": ("subscribe", "订阅"),
}


def parse_ciweimao_detail_html(html: str) -> dict[str, Any]:
    """Extract clean synopsis, word count, tags, and real cover from ciweimao.com/book/{id}."""
    abstract = ""
    m_meta = re.search(r'<meta name="description" content="([^"]+)"', html, re.S)
    if m_meta:
        abstract = clean_text(m_meta.group(1))

    word_count_text = ""
    m_wc = re.search(r"总字数[：:\s]*([0-9,]+)", html)
    if m_wc:
        num = int(m_wc.group(1).replace(",", ""))
        word_count_text = f"{num / 10000:.1f}万字" if num >= 10000 else f"{num}字"

    tags: list[str] = []
    m_lbl = re.search(r'class="label-box[^"]*"[^>]*>(.*?)</div>', html, re.S)
    if m_lbl:
        tags = [
            clean_text(x)
            for x in re.findall(r"<(?:span|a)[^>]*>([^<]+)</(?:span|a)>", m_lbl.group(1))
            if clean_text(x)
        ]

    status = "已完结" if ("完本" in html[:4000] or "已完结" in html[:4000]) else "连载中"

    cover_url = ""
    m_cov = re.search(r'class="cover[^"]*"[^>]*>.*?<img[^>]+src="(https?://[^"]+)"', html, re.S)
    if m_cov and "tmp/cover" not in m_cov.group(1) and "transparent.png" not in m_cov.group(1):
        cover_url = m_cov.group(1)

    m_author = re.search(r'class="title"[^>]*>.*?<span>\s*<a[^>]*>([^<]+)</a>', html, re.S)
    author = clean_text(m_author.group(1)) if m_author else ""

    return {
        "abstract": abstract,
        "word_count_text": word_count_text,
        "tags": list(dict.fromkeys(["轻小说"] + tags))[:6],
        "status": status,
        "cover_url": cover_url,
        "author": author,
    }


def parse_ciweimao_html(html: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for cn_name, (board_key, unit) in BOARD_HEADING_MAP.items():
        m_sec = re.search(
            rf"<h3[^>]*>\s*{re.escape(cn_name)}\s*</h3>(.*?)(?:<h3[^>]*>\s*(?:点击榜|收藏榜|推荐榜|订阅榜|月票榜|畅销榜|新书榜|打赏榜|土豪粉丝榜)\s*</h3>|</section>|<div class=\"footer\"|$)",
            html,
            re.S,
        )
        if not m_sec:
            continue
        sec_html = m_sec.group(1)
        li_blocks = re.findall(r"<li[^>]*>(.*?)</li>", sec_html, re.S)
        pos = 1
        seen_ids: set[str] = set()
        for li in li_blocks:
            m_book = re.search(
                r'href="(https://www\.ciweimao\.com/book/(\d+))"[^>]*title="([^"]+)"',
                li,
            )
            if not m_book:
                m_book = re.search(
                    r'href="(https://www\.ciweimao\.com/book/(\d+))"[^>]*>([^<]+)</a>',
                    li,
                )
            if not m_book:
                continue
            book_url, book_id, title = m_book.group(1), m_book.group(2), clean_text(m_book.group(3))
            if not title or book_id in seen_ids:
                continue
            seen_ids.add(book_id)

            m_author = re.search(r'class="author"[^>]*>.*?<a[^>]*>([^<]+)</a>', li, re.S)
            author = clean_text(m_author.group(1)) if m_author else ""

            m_img = re.search(r'data-original="([^"]+)"', li) or re.search(r'<img[^>]+src="(https?://[^"]+)"', li)
            cover_url = m_img.group(1) if m_img and "transparent.png" not in m_img.group(1) else ""

            m_num = re.search(r'class="num"[^>]*>(.*?)</p>', li, re.S) or re.search(r"<span>([^<]+)</span>", li)
            heat_text = clean_text(m_num.group(1)) if m_num else f"TOP {pos}"
            if heat_text and unit not in heat_text and not heat_text.startswith("TOP"):
                heat_text = f"{heat_text}{unit}"

            records.append(
                make_record(
                    platform="ciweimao",
                    board_key=board_key,
                    rank_pos=pos,
                    external_id=book_id,
                    title=title,
                    author=author,
                    raw_category="轻小说",
                    sub_category="二次元衍生",
                    tags=["轻小说", "二次元男频"],
                    status="连载中",
                    cover_url=cover_url,
                    book_url=book_url,
                    heat_text=heat_text,
                )
            )
            pos += 1
            if pos > 20:
                break
    return records


def _fetch_detail(book_id: str) -> tuple[str, dict[str, Any]]:
    html = fetch_url(f"https://www.ciweimao.com/book/{book_id}", referer="https://www.ciweimao.com/rank-index")
    return book_id, parse_ciweimao_detail_html(html)


def scrape_ciweimao(
    cached_lookup: Callable[[str], dict[str, Any] | None] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    try:
        html = fetch_url("https://www.ciweimao.com/rank-index", referer="https://www.ciweimao.com/")
        records = parse_ciweimao_html(html)
    except Exception as exc:
        return [], [f"ciweimao: {exc}"]

    need_detail: set[str] = set()
    detail_map: dict[str, dict[str, Any]] = {}
    for r in records:
        bid = r["external_id"]
        if bid in detail_map or bid in need_detail:
            continue
        if cached_lookup:
            cached = cached_lookup(f"ciweimao:{bid}")
            if cached and cached.get("abstract") and cached.get("word_count_text"):
                detail_map[bid] = {
                    "abstract": cached["abstract"],
                    "word_count_text": cached.get("word_count_text", ""),
                    "tags": json.loads(cached.get("tags_json") or "[]") if isinstance(cached.get("tags_json"), str) else [],
                    "status": cached.get("status", "连载中"),
                    "cover_url": cached.get("cover_url", ""),
                    "author": cached.get("author", ""),
                }
                continue
        need_detail.add(bid)

    if need_detail:
        with ThreadPoolExecutor(max_workers=5) as pool:
            futs = {pool.submit(_fetch_detail, bid): bid for bid in need_detail}
            for fut in as_completed(futs):
                bid = futs[fut]
                try:
                    _, meta = fut.result()
                    detail_map[bid] = meta
                except Exception as exc:
                    errors.append(f"ciweimao/book/{bid}: {exc}")

    enriched: list[dict[str, Any]] = []
    for r in records:
        meta = detail_map.get(r["external_id"])
        if meta:
            enriched.append(
                make_record(
                    platform="ciweimao",
                    board_key=r["board_key"],
                    rank_pos=r["rank_pos"],
                    external_id=r["external_id"],
                    title=r["title"],
                    author=r["author"] or meta.get("author", ""),
                    raw_category="轻小说",
                    sub_category=meta["tags"][1] if len(meta.get("tags", [])) > 1 else "二次元衍生",
                    tags=meta.get("tags") or r["tags"],
                    status=meta.get("status") or r["status"],
                    word_count_text=meta.get("word_count_text", ""),
                    abstract=meta.get("abstract", ""),
                    cover_url=r["cover_url"] or meta.get("cover_url", ""),
                    book_url=r["book_url"],
                    heat_text=r["heat_text"],
                    heat_value=r["heat_value"],
                )
            )
        else:
            enriched.append(r)

    return enriched, errors
