#!/usr/bin/env python3
"""
Export a compact, token-efficient JSON context file (data/ai_context.json)
for Antigravity Cloud Automated Tasks to synthesize:
  1) ai/daily_brief.json
  2) ai/daily_pitches.json
  3) ai/book_analyses.json (incremental: only newly entered or unanalyzed top books)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.config import AI_DIR, DATA_DIR
from backend.app.service import NovelRadarService


def export_ai_context(output_path: Path, *, max_new_books: int = 30) -> dict[str, Any]:
    svc = NovelRadarService()
    payload = svc.build_dashboard_payload(include_analyses=False)
    ins = payload["insights"]

    # Load existing Antigravity book analyses to avoid re-analyzing already covered books
    existing_books: dict[str, Any] = {}
    book_file = AI_DIR / "book_analyses.json"
    if book_file.exists():
        try:
            existing_books = json.loads(book_file.read_text(encoding="utf-8"))
        except Exception:
            existing_books = {}

    # Deduplicate entries by book_uid keeping best rank
    unique_books: dict[str, dict[str, Any]] = {}
    for e in payload["entries"]:
        uid = e["book_uid"]
        if uid not in unique_books or e["rank_pos"] < unique_books[uid]["rank_pos"]:
            unique_books[uid] = e

    # Prioritize: 1) new/surging dark horses, 2) top-ranked per platform, 3) highest AI score
    candidates = sorted(
        unique_books.values(),
        key=lambda b: (
            0 if b["delta_status"] in ("new", "up") else 1,
            b["rank_pos"],
            -b["ai_score"],
        ),
    )

    needing_analysis = []
    for b in candidates:
        if b["book_uid"] in existing_books:
            continue
        needing_analysis.append(
            {
                "book_uid": b["book_uid"],
                "title": b["title"],
                "author": b["author"],
                "platform": b["platform"],
                "platform_name": b["platform_name"],
                "board_name": b["board_name"],
                "rank_pos": b["rank_pos"],
                "rank_delta": b["rank_delta"],
                "delta_status": b["delta_status"],
                "streak_days": b.get("streak_days", 1),
                "genre": b["genre"],
                "raw_category": b["raw_category"],
                "sub_category": b["sub_category"],
                "ai_tags": b["ai_tags"],
                "word_count_text": b["word_count_text"],
                "heat_text": b["heat_text"],
                "ai_score": b["ai_score"],
                "boards_on": b["boards_on"],
                "abstract": (b.get("abstract") or "")[:360],
            }
        )
        if len(needing_analysis) >= max_new_books:
            break

    # Balanced top sample across all 5 platforms for macro brief & pitches
    top_by_platform: dict[str, list[dict[str, Any]]] = {}
    for b in sorted(unique_books.values(), key=lambda x: (x["rank_pos"], -x["ai_score"])):
        lst = top_by_platform.setdefault(b["platform"], [])
        if len(lst) < 6:
            lst.append(
                {
                    "book_uid": b["book_uid"],
                    "title": b["title"],
                    "author": b["author"],
                    "platform_short": b["platform_short"],
                    "board_name": b["board_name"],
                    "rank_pos": b["rank_pos"],
                    "genre": b["genre"],
                    "heat_text": b["heat_text"],
                    "ai_tags": b["ai_tags"],
                    "ai_score": b["ai_score"],
                }
            )

    context = {
        "snapshot_date": payload["meta"]["snapshot_date"],
        "prev_snapshot_date": payload["meta"]["prev_snapshot_date"],
        "history_days": payload["meta"]["history_days"],
        "kpis": payload["kpis"],
        "genre_distribution": ins["genre_distribution"],
        "trope_radar_top12": [
            {k: t[k] for k in ("tag", "tag_type", "count", "share", "heat_index", "top_platform")}
            for t in ins["trope_radar"][:12]
        ],
        "blue_ocean_combos": ins["blue_ocean_combos"][:8],
        "cross_board_dominators": ins["cross_board_dominators"][:8],
        "dark_horses": ins["dark_horses"][:10],
        "dropped_books": ins.get("dropped_books", [])[:8],
        "top_by_platform": top_by_platform,
        "already_analyzed_count": len(existing_books),
        "books_needing_deep_analysis": needing_analysis,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"[export_ai_context] wrote {output_path} "
        f"(date={context['snapshot_date']}, already_analyzed={len(existing_books)}, new_targets={len(needing_analysis)})"
    )
    return context


def main() -> int:
    parser = argparse.ArgumentParser(description="导出供 Antigravity 云端自动化任务读取的精简榜单 AI 上下文")
    parser.add_argument("--output", default=str(DATA_DIR / "ai_context.json"), help="输出文件路径")
    parser.add_argument("--max-books", type=int, default=30, help="本次最多导出多少本待深拆新书")
    args = parser.parse_args()
    export_ai_context(Path(args.output), max_new_books=args.max_books)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
