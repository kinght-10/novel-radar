from __future__ import annotations

import json
import re
from typing import Any

from .base import fetch_url, make_record

QIDIAN_BOARDS = [
    ("yuepiao", "https://m.qidian.com/rank/yuepiao"),
    ("hotsales", "https://m.qidian.com/rank/hotsales"),
    ("readindex", "https://m.qidian.com/rank/readindex"),
    ("newbook", "https://m.qidian.com/rank/newbook"),
    ("newfans", "https://m.qidian.com/rank/newfans"),
]


def parse_qidian_ssr(html: str, board_key: str) -> list[dict[str, Any]]:
    m = re.search(
        r'<script id="vite-plugin-ssr_pageContext"[^>]*>(.*?)</script>',
        html,
        re.S,
    )
    if not m:
        return []
    ctx = json.loads(m.group(1))
    records = (
        ctx.get("pageContext", {})
        .get("pageProps", {})
        .get("pageData", {})
        .get("records", [])
    )
    items: list[dict[str, Any]] = []
    for idx, rec in enumerate(records, start=1):
        bid = str(rec.get("bid", "")).strip()
        title = rec.get("bName", "")
        if not bid or not title:
            continue
        rank_pos = int(rec.get("rankNum") or idx)
        cat = rec.get("cat", "")
        sub_cat = rec.get("subCat", "")
        heat_text = str(rec.get("rankCnt") or "").strip()
        if not heat_text:
            # Estimate relative index display when board omits raw counter
            heat_text = f"TOP {rank_pos}"
        tags = [t for t in [cat, sub_cat] if t]
        items.append(
            make_record(
                platform="qidian",
                board_key=board_key,
                rank_pos=rank_pos,
                external_id=bid,
                title=title,
                author=rec.get("bAuth", ""),
                raw_category=cat,
                sub_category=sub_cat,
                tags=tags,
                status="连载中",
                word_count_text=rec.get("cnt", ""),
                abstract=rec.get("desc", ""),
                cover_url=f"https://bookcover.yuewen.com/qdbimg/349573/{bid}/180",
                book_url=f"https://www.qidian.com/book/{bid}/",
                heat_text=heat_text,
            )
        )
    return items


def scrape_qidian() -> tuple[list[dict[str, Any]], list[str]]:
    all_records: list[dict[str, Any]] = []
    errors: list[str] = []
    for board_key, url in QIDIAN_BOARDS:
        try:
            html = fetch_url(url, mobile=True, referer="https://m.qidian.com/rank")
            rows = parse_qidian_ssr(html, board_key)
            all_records.extend(rows)
        except Exception as exc:
            errors.append(f"qidian/{board_key}: {exc}")
    return all_records, errors
