from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from .base import clean_text, fetch_url, make_record

# Map rank-box indices on zongheng.com/rank.html to distinct male boards
# Box 0: 月票热榜, Box 2: 24小时畅销榜, Box 3: 男频新书榜, Box 5: 人气总榜
BOX_BOARD_MAPPING = [
    (0, "yuepiao"),
    (2, "hotsales"),
    (3, "newbook"),
    (5, "clicks"),
]


def parse_zongheng_detail_html(html: str) -> dict[str, Any]:
    """Extract clean synopsis, category, status, author, and word count from /detail/{id}."""
    abstract = ""
    m_desc = re.search(r'description:"((?:[^"\\]|\\.)*)"', html)
    if m_desc:
        try:
            raw_d = json.loads(f'"{m_desc.group(1)}"')
        except Exception:
            raw_d = m_desc.group(1).replace("\\u003Cbr\\u003E", "\n")
        abstract = clean_text(raw_d)

    m_cat = re.search(r'cateName:"([^"]+)"', html)
    sub_cat = clean_text(m_cat.group(1)) if m_cat else ""

    raw_cat = ""
    status = "连载中"
    m_tags = re.search(r'class="book-info--tags"[^>]*>(.*?)</div>', html, re.S)
    tags: list[str] = []
    if m_tags:
        tag_items = [clean_text(x) for x in re.findall(r"<(?:span|a)[^>]*>([^<]+)</(?:span|a)>", m_tags.group(1))]
        tag_items = [t for t in tag_items if t and t not in ("已签约", "签约")]
        for t in tag_items:
            if "完结" in t or "连载" in t:
                status = t
            else:
                tags.append(t)
        if tags:
            raw_cat = tags[0]

    word_count_text = ""
    m_nums = re.search(r'class="book-info--nums"[^>]*>(.*?)</div>', html, re.S)
    if m_nums:
        nums_txt = clean_text(m_nums.group(1))
        m_w = re.search(r"([0-9]+(?:\.[0-9]+)?\s*万?字)", nums_txt)
        if m_w:
            word_count_text = m_w.group(1).replace(" ", "")
    if not word_count_text:
        m_wc = re.search(r'wordCount:(\d+)', html)
        if m_wc:
            w = int(m_wc.group(1))
            word_count_text = f"{w / 10000:.1f}万字" if w >= 10000 else f"{w}字"

    m_author = re.search(r'authorName:"([^"]+)"', html)
    author = clean_text(m_author.group(1)) if m_author else ""

    m_cover = re.search(r'https?://static\.zongheng\.com/upload/s_image/cover/[^"\'\s<>]+', html)
    cover_url = m_cover.group(0) if m_cover else ""

    return {
        "abstract": abstract,
        "raw_category": raw_cat or sub_cat or "玄幻奇幻",
        "sub_category": sub_cat,
        "tags": list(dict.fromkeys([t for t in tags + ([sub_cat] if sub_cat else []) if t]))[:5],
        "status": status,
        "word_count_text": word_count_text,
        "author": author,
        "cover_url": cover_url,
    }


def _parse_single_box(box: str, board_key: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    cards = box.split('class="zh-modules-rank-book')
    pos = 1
    seen_ids: set[str] = set()
    for card in cards[1:]:
        m_id = re.search(r'href="(?://|https?://)www\.zongheng\.com/detail/(\d+)"[^>]*title="([^"]+)"', card)
        if not m_id:
            m_id = re.search(r'title="([^"]+)"[^>]*href="(?://|https?://)www\.zongheng\.com/detail/(\d+)"', card)
            if not m_id:
                continue
            title, book_id = m_id.group(1), m_id.group(2)
        else:
            book_id, title = m_id.group(1), m_id.group(2)

        if book_id in seen_ids:
            continue
        seen_ids.add(book_id)

        authors = [clean_text(x) for x in re.findall(r'userInfo/\d+\.html"[^>]*>([^<]+)</a>', card) if clean_text(x)]
        author = authors[0] if authors else ""

        m_cover = re.search(r'<img[^>]+src="(https?://static\.zongheng\.com/upload/[^"]+)"', card)
        cover_url = m_cover.group(1) if m_cover else ""

        m_num = re.search(r'class="rank-content-default__rank-text"[^>]*>([^<]+)<', card)
        m_desc_num = re.search(r'class="rank-content-default--desc[^"]*"[^>]*>.*?<em[^>]*>([^<]+)</em>', card, re.S)
        raw_num = clean_text(m_num.group(1)) if m_num else (clean_text(m_desc_num.group(1)) if m_desc_num else "")
        unit = "月票" if "月票" in card else ("热度" if raw_num else "")
        heat_text = f"{raw_num}{unit}" if raw_num else f"TOP {pos}"

        records.append(
            make_record(
                platform="zongheng",
                board_key=board_key,
                rank_pos=pos,
                external_id=book_id,
                title=title,
                author=author,
                raw_category="男频玄幻",
                sub_category="",
                tags=["纵横男频"],
                status="连载中",
                cover_url=cover_url,
                book_url=f"https://www.zongheng.com/detail/{book_id}",
                heat_text=heat_text,
            )
        )
        pos += 1
        if pos > 20:
            break
    return records


def parse_zongheng_rank_html(html: str) -> list[dict[str, Any]]:
    """Parse rank modules on www.zongheng.com/rank.html into up to 4 distinct male boards."""
    boxes = html.split('class="zh-modules-rank-box"')[1:]
    if not boxes:
        return []
    records: list[dict[str, Any]] = []
    if len(boxes) == 1:
        return _parse_single_box(boxes[0], "yuepiao")

    for box_idx, board_key in BOX_BOARD_MAPPING:
        if box_idx < len(boxes):
            records.extend(_parse_single_box(boxes[box_idx], board_key))
    return records


def _fetch_detail(book_id: str) -> tuple[str, dict[str, Any]]:
    html = fetch_url(f"https://www.zongheng.com/detail/{book_id}", referer="https://www.zongheng.com/rank.html")
    return book_id, parse_zongheng_detail_html(html)


def scrape_zongheng(
    cached_lookup: Callable[[str], dict[str, Any] | None] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    try:
        html = fetch_url("https://www.zongheng.com/rank.html", referer="https://www.zongheng.com/")
        records = parse_zongheng_rank_html(html)
    except Exception as exc:
        return [], [f"zongheng: {exc}"]

    # Enrich unique books with synopsis, real category, status, word count (using SQLite cache)
    need_detail: set[str] = set()
    detail_map: dict[str, dict[str, Any]] = {}
    for r in records:
        bid = r["external_id"]
        if bid in detail_map or bid in need_detail:
            continue
        if cached_lookup:
            cached = cached_lookup(f"zongheng:{bid}")
            if cached and cached.get("abstract") and cached.get("raw_category") != "男频玄幻":
                detail_map[bid] = {
                    "abstract": cached["abstract"],
                    "raw_category": cached.get("raw_category", ""),
                    "sub_category": cached.get("sub_category", ""),
                    "tags": json.loads(cached.get("tags_json") or "[]") if isinstance(cached.get("tags_json"), str) else [],
                    "status": cached.get("status", "连载中"),
                    "word_count_text": cached.get("word_count_text", ""),
                    "author": cached.get("author", ""),
                    "cover_url": cached.get("cover_url", ""),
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
                    errors.append(f"zongheng/detail/{bid}: {exc}")

    enriched: list[dict[str, Any]] = []
    for r in records:
        meta = detail_map.get(r["external_id"])
        if meta:
            enriched.append(
                make_record(
                    platform="zongheng",
                    board_key=r["board_key"],
                    rank_pos=r["rank_pos"],
                    external_id=r["external_id"],
                    title=r["title"],
                    author=r["author"] or meta.get("author", ""),
                    raw_category=meta.get("raw_category") or r["raw_category"],
                    sub_category=meta.get("sub_category", ""),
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
