from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

from .base import clean_text, fetch_url, make_record, parse_cn_number

PLACEHOLDER_COVER_HASH = "5cb03bd354145bc7815a5e09d4b15cfc"

# Expanded male-oriented Fanqie category rank pages (15 reading boards + 10 new-book boards)
FANQIE_READ_SOURCES = [
    ("https://fanqienovel.com/rank/1_2_258", "传统玄幻"),
    ("https://fanqienovel.com/rank/1_2_257", "玄幻脑洞"),
    ("https://fanqienovel.com/rank/1_2_262", "都市脑洞"),
    ("https://fanqienovel.com/rank/1_2_1014", "都市高武"),
    ("https://fanqienovel.com/rank/1_2_261", "都市日常"),
    ("https://fanqienovel.com/rank/1_2_124", "都市修真"),
    ("https://fanqienovel.com/rank/1_2_263", "都市种田"),
    ("https://fanqienovel.com/rank/1_2_272", "历史脑洞"),
    ("https://fanqienovel.com/rank/1_2_273", "历史古代"),
    ("https://fanqienovel.com/rank/1_2_1140", "东方仙侠"),
    ("https://fanqienovel.com/rank/1_2_1141", "西方奇幻"),
    ("https://fanqienovel.com/rank/1_2_8", "科幻末世"),
    ("https://fanqienovel.com/rank/1_2_539", "悬疑脑洞"),
    ("https://fanqienovel.com/rank/1_2_751", "悬疑灵异"),
    ("https://fanqienovel.com/rank/1_2_746", "游戏体育"),
]

FANQIE_NEW_SOURCES = [
    ("https://fanqienovel.com/rank/1_1_257", "玄幻脑洞"),
    ("https://fanqienovel.com/rank/1_1_262", "都市脑洞"),
    ("https://fanqienovel.com/rank/1_1_272", "历史脑洞"),
    ("https://fanqienovel.com/rank/1_1_1140", "东方仙侠"),
    ("https://fanqienovel.com/rank/1_1_8", "科幻末世"),
    ("https://fanqienovel.com/rank/1_1_258", "传统玄幻"),
    ("https://fanqienovel.com/rank/1_1_1014", "都市高武"),
    ("https://fanqienovel.com/rank/1_1_539", "悬疑脑洞"),
    ("https://fanqienovel.com/rank/1_1_261", "都市日常"),
    ("https://fanqienovel.com/rank/1_1_746", "游戏体育"),
]

BRAINHOLE_CATS = {"玄幻脑洞", "都市脑洞", "历史脑洞", "悬疑脑洞"}


def parse_fanqie_rank_cards(html: str, default_category: str) -> list[dict[str, Any]]:
    """Extract ordered book_id, cover, read_count, status, and latest chapter from rank SSR HTML."""
    chunks = html.split('class="rank-book-item"')
    items: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks[1:], start=1):
        m_id = re.search(r'href="/page/(\d+)"', chunk)
        if not m_id:
            continue
        book_id = m_id.group(1)
        m_img = re.search(r'<img[^>]+src="([^"]+)"', chunk)
        cover_url = m_img.group(1) if m_img else ""
        if PLACEHOLDER_COVER_HASH in cover_url:
            cover_url = ""
        m_status = re.search(r'class="book-item-footer-status"[^>]*>([^<]+)<', chunk)
        m_cnt = re.search(r'class="book-item-count"[^>]*>(.*?)</span>', chunk, re.S)
        m_chap = re.search(r'class="book-item-footer-last"[^>]*>(.*?)</span>', chunk, re.S)
        m_time = re.search(r'class="book-item-footer-time"[^>]*>([^<]+)<', chunk)

        count_text = clean_text(m_cnt.group(1)) if m_cnt else ""
        count_text = re.sub(r"^在读[：:]\s*", "", count_text)
        latest_chapter = clean_text(m_chap.group(1)) if m_chap else ""
        latest_chapter = re.sub(r"^最近更新[：:]\s*", "", latest_chapter)

        items.append(
            {
                "external_id": book_id,
                "category_hint": default_category,
                "sub_rank": idx,
                "cover_url": cover_url,
                "status": clean_text(m_status.group(1)) if m_status else "连载中",
                "heat_text": f"{count_text}在读" if count_text and "在读" not in count_text else count_text,
                "heat_value": parse_cn_number(count_text),
                "latest_chapter": latest_chapter,
                "updated_text": clean_text(m_time.group(1)) if m_time else "",
            }
        )
    return items


def _extract_real_cover_from_page(html: str) -> str:
    """Extract real signed cover URL from Fanqie book page thumbUri or img metadata."""
    m_thumb = re.search(r'thumb[Uu]ri["\']?\s*[:=]\s*["\']([^"\']+)["\']', html)
    if m_thumb:
        raw = m_thumb.group(1)
        try:
            url = json.loads(f'"{raw}"')
        except Exception:
            url = raw.replace("\\u002F", "/").replace("\\/", "/")
        if url.startswith("http") and PLACEHOLDER_COVER_HASH not in url:
            return url
    for m_img in re.finditer(r'https?://[^\s"\'<>]+(?:fqnovelpic|novel-sign\.byteimg)[^\s"\'<>]+', html):
        u = m_img.group(0).replace("\\u002F", "/")
        if PLACEHOLDER_COVER_HASH not in u and "novel-pic" in u:
            return u
    return ""


def parse_fanqie_book_page(html: str, default_category: str = "") -> dict[str, Any]:
    """Read standard un-obfuscated public SEO, cover, and detail metadata from /page/{book_id}."""
    title = ""
    m_title = re.search(r"<title>(.*?)</title>", html, re.S)
    if m_title:
        raw_t = clean_text(m_title.group(1))
        title = re.sub(r"(完整版在线免费阅读|在线免费阅读|小说).*$", "", raw_t).strip(" _-|")

    m_author = re.search(r'class="author-name-text"[^>]*>([^<]+)<', html)
    author = clean_text(m_author.group(1)) if m_author else ""

    labels_yellow = [clean_text(x) for x in re.findall(r'class="info-label-yellow"[^>]*>([^<]+)<', html)]
    labels_grey = [clean_text(x) for x in re.findall(r'class="info-label-grey"[^>]*>([^<]+)<', html)]
    status = labels_yellow[0] if labels_yellow else "连载中"

    m_wc = re.search(r'class="info-count-word"[^>]*>(.*?)</div>', html, re.S)
    word_count_text = clean_text(m_wc.group(1)) if m_wc else ""

    m_abs = re.search(r'class="page-abstract-content"[^>]*>(.*?)</div>', html, re.S)
    abstract = clean_text(m_abs.group(1)) if m_abs else ""
    if not abstract:
        m_meta = re.search(r'<meta name="description" content="([^"]+)"', html)
        if m_meta:
            abstract = clean_text(m_meta.group(1))

    cover_url = _extract_real_cover_from_page(html)

    primary_cat = labels_grey[0] if labels_grey else default_category
    sub_cat = labels_grey[1] if len(labels_grey) > 1 else default_category
    tags = list(dict.fromkeys([t for t in labels_grey + [default_category] if t]))
    return {
        "title": title,
        "author": author,
        "status": status,
        "raw_category": primary_cat,
        "sub_category": sub_cat,
        "tags": tags[:6],
        "word_count_text": word_count_text,
        "abstract": abstract,
        "cover_url": cover_url,
    }


def _fetch_book_meta(book_id: str, category_hint: str) -> tuple[str, dict[str, Any]]:
    html = fetch_url(f"https://fanqienovel.com/page/{book_id}", referer="https://fanqienovel.com/rank/")
    return book_id, parse_fanqie_book_page(html, default_category=category_hint)


def scrape_fanqie(
    cached_lookup: Callable[[str], dict[str, Any] | None] | None = None,
    per_cat_limit: int = 6,
) -> tuple[list[dict[str, Any]], list[str]]:
    errors: list[str] = []
    read_candidates: dict[str, dict[str, Any]] = {}
    new_candidates: dict[str, dict[str, Any]] = {}
    brainhole_candidates: dict[str, dict[str, Any]] = {}

    # Fetch category rank pages concurrently for speed
    def _fetch_rank(url: str, cat: str, kind: str) -> tuple[str, str, list[dict[str, Any]]]:
        html = fetch_url(url, referer="https://fanqienovel.com/")
        return kind, cat, parse_fanqie_rank_cards(html, cat)[:per_cat_limit]

    jobs = [(u, c, "read") for u, c in FANQIE_READ_SOURCES] + [(u, c, "new") for u, c in FANQIE_NEW_SOURCES]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(_fetch_rank, u, c, k): (k, c) for u, c, k in jobs}
        for fut in as_completed(futs):
            kind, cat = futs[fut]
            try:
                _, _, items = fut.result()
                for item in items:
                    bid = item["external_id"]
                    if kind == "read":
                        if bid not in read_candidates or item["heat_value"] > read_candidates[bid]["heat_value"]:
                            read_candidates[bid] = item
                        if cat in BRAINHOLE_CATS:
                            if bid not in brainhole_candidates or item["heat_value"] > brainhole_candidates[bid]["heat_value"]:
                                brainhole_candidates[bid] = item
                    else:
                        if bid not in new_candidates or item["heat_value"] > new_candidates[bid]["heat_value"]:
                            new_candidates[bid] = item
            except Exception as exc:
                errors.append(f"fanqie/{kind}/{cat}: {exc}")

    # Expanded board depths (Top 45 read_hot, Top 35 new_hot, Top 35 brainhole)
    ordered_read = sorted(
        read_candidates.values(),
        key=lambda x: (-x["heat_value"], x["sub_rank"]),
    )[:45]
    ordered_new = sorted(
        new_candidates.values(),
        key=lambda x: (-x["heat_value"], x["sub_rank"]),
    )[:35]
    ordered_brainhole = sorted(
        brainhole_candidates.values(),
        key=lambda x: (-x["heat_value"], x["sub_rank"]),
    )[:35]

    need_meta: dict[str, str] = {}
    meta_map: dict[str, dict[str, Any]] = {}
    for entry in ordered_read + ordered_new + ordered_brainhole:
        bid = entry["external_id"]
        if bid in meta_map or bid in need_meta:
            continue
        if cached_lookup:
            cached = cached_lookup(f"fanqie:{bid}")
            cached_cover = (cached or {}).get("cover_url") or ""
            has_real_cover = bool(cached_cover) and PLACEHOLDER_COVER_HASH not in cached_cover
            if cached and cached.get("title") and cached.get("author") and has_real_cover:
                meta_map[bid] = {
                    "title": cached["title"],
                    "author": cached["author"],
                    "status": cached.get("status") or entry["status"],
                    "raw_category": cached.get("raw_category") or entry["category_hint"],
                    "sub_category": cached.get("sub_category") or "",
                    "tags": json.loads(cached.get("tags_json") or "[]") if isinstance(cached.get("tags_json"), str) else [],
                    "word_count_text": cached.get("word_count_text") or "",
                    "abstract": cached.get("abstract") or "",
                    "cover_url": cached_cover,
                }
                continue
        need_meta[bid] = entry["category_hint"]

    if need_meta:
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = {
                pool.submit(_fetch_book_meta, bid, cat): bid
                for bid, cat in need_meta.items()
            }
            for fut in as_completed(futs):
                bid = futs[fut]
                try:
                    _, meta = fut.result()
                    if meta.get("title"):
                        meta_map[bid] = meta
                except Exception as exc:
                    errors.append(f"fanqie/book/{bid}: {exc}")

    records: list[dict[str, Any]] = []
    for board_key, ordered in [
        ("read_hot", ordered_read),
        ("new_hot", ordered_new),
        ("brainhole", ordered_brainhole),
    ]:
        pos = 1
        for entry in ordered:
            bid = entry["external_id"]
            meta = meta_map.get(bid)
            if not meta or not meta.get("title"):
                continue
            final_cover = meta.get("cover_url") or entry.get("cover_url", "")
            if PLACEHOLDER_COVER_HASH in final_cover:
                final_cover = ""
            records.append(
                make_record(
                    platform="fanqie",
                    board_key=board_key,
                    rank_pos=pos,
                    external_id=bid,
                    title=meta["title"],
                    author=meta.get("author", ""),
                    raw_category=meta.get("raw_category") or entry["category_hint"],
                    sub_category=meta.get("sub_category") or entry["category_hint"],
                    tags=meta.get("tags") or [entry["category_hint"]],
                    status=entry.get("status") or meta.get("status", "连载中"),
                    word_count_text=meta.get("word_count_text", ""),
                    abstract=meta.get("abstract", ""),
                    cover_url=final_cover,
                    book_url=f"https://fanqienovel.com/page/{bid}",
                    latest_chapter=entry.get("latest_chapter", ""),
                    updated_text=entry.get("updated_text", ""),
                    heat_text=entry.get("heat_text") or f"TOP {pos}",
                    heat_value=entry.get("heat_value", 0.0),
                )
            )
            pos += 1

    return records, errors
