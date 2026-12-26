from __future__ import annotations

import re
from typing import Any

from .base import clean_text, fetch_url, make_record

QIMAO_BOARDS = [
    ("hot", "https://www.qimao.com/paihang/boy/hot/date/"),
    ("new", "https://www.qimao.com/paihang/boy/new/date/"),
    ("update", "https://www.qimao.com/paihang/boy/update/date/"),
    ("collect", "https://www.qimao.com/paihang/boy/collect/date/"),
    ("over", "https://www.qimao.com/paihang/boy/over/date/"),
]


def parse_qimao_html(html: str, board_key: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    chunks = html.split('class="rank-list-item"')
    for idx, chunk in enumerate(chunks[1:], start=1):
        m_link = re.search(r'href="(https://www\.qimao\.com/shuku/(\d+)/)"[^>]*class="s-book-title"[^>]*>([^<]+)</a>', chunk)
        if not m_link:
            continue
        book_url, book_id, title = m_link.group(1), m_link.group(2), m_link.group(3)
        m_img = re.search(r'<img[^>]+src="([^"]+)"', chunk)
        m_info = re.search(r'class="s-book-info[^"]*"[^>]*>(.*?)</span>', chunk, re.S)
        info_html = m_info.group(1) if m_info else ""
        links = [clean_text(x) for x in re.findall(r"<a[^>]*>([^<]+)</a>", info_html)]
        ems = [clean_text(x) for x in re.findall(r"<em[^>]*>([^<]+)</em>", info_html) if clean_text(x)]

        author = links[0] if len(links) >= 1 else ""
        raw_cat = links[1] if len(links) >= 2 else ""
        sub_cat = links[2] if len(links) >= 3 else ""
        status = next((e for e in ems if ("连载" in e or "完结" in e)), "连载中")
        word_count_text = next((e for e in ems if "字" in e), "")

        m_intro = re.search(r'class="s-book-intro"[^>]*>(.*?)</span>', chunk, re.S)
        abstract = clean_text(m_intro.group(1)) if m_intro else ""

        m_upd = re.search(r'class="s-book-update"[^>]*>(.*?)</span>', chunk, re.S)
        latest_chapter = ""
        updated_text = ""
        if m_upd:
            upd_html = m_upd.group(1)
            m_ch = re.search(r"<a[^>]*>(.*?)</a>", upd_html, re.S)
            if m_ch:
                latest_chapter = re.sub(r"^最近更新\s*", "", clean_text(m_ch.group(1)))
            m_tm = re.search(r"<em[^>]*>(.*?)</em>", upd_html, re.S)
            if m_tm:
                updated_text = clean_text(m_tm.group(1))

        # Heat metric if present on right side
        m_heat = re.search(r'class="s-book-hot[^"]*"[^>]*>(.*?)</span>', chunk, re.S)
        heat_text = clean_text(m_heat.group(1)) if m_heat else f"TOP {idx}"
        tags = [t for t in [raw_cat, sub_cat] if t]

        items.append(
            make_record(
                platform="qimao",
                board_key=board_key,
                rank_pos=idx,
                external_id=book_id,
                title=title,
                author=author,
                raw_category=raw_cat,
                sub_category=sub_cat,
                tags=tags,
                status=status,
                word_count_text=word_count_text,
                abstract=abstract,
                cover_url=m_img.group(1) if m_img else "",
                book_url=book_url,
                latest_chapter=latest_chapter,
                updated_text=updated_text,
                heat_text=heat_text,
            )
        )
    return items


def scrape_qimao() -> tuple[list[dict[str, Any]], list[str]]:
    all_records: list[dict[str, Any]] = []
    errors: list[str] = []
    for board_key, url in QIMAO_BOARDS:
        try:
            html = fetch_url(url, referer="https://www.qimao.com/paihang/")
            all_records.extend(parse_qimao_html(html, board_key))
        except Exception as exc:
            errors.append(f"qimao/{board_key}: {exc}")
    return all_records, errors
