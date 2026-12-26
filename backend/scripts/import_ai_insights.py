#!/usr/bin/env python3
"""
Validate and import Antigravity Cloud Automated Task AI outputs from ai/ into SQLite:
  - ai/daily_brief.json
  - ai/daily_pitches.json
  - ai/book_analyses.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.config import AI_DIR
from backend.app.db import NovelRadarDB


def validate_and_import(ai_dir: Path = AI_DIR, db: NovelRadarDB | None = None) -> dict[str, int]:
    repo = db or NovelRadarDB()
    counts = {"daily_brief": 0, "daily_pitches": 0, "book_analyses": 0}

    brief_path = ai_dir / "daily_brief.json"
    if brief_path.exists():
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        for req_key in ("snapshot_date", "headline", "market_pulse", "opportunity_call"):
            if not brief.get(req_key):
                raise ValueError(f"ai/daily_brief.json 缺少必填字段: {req_key}")
        brief.setdefault("engine", "antigravity-cloud-agent")
        repo.save_daily_brief(brief["snapshot_date"], brief["engine"], brief)
        counts["daily_brief"] = 1

    pitches_path = ai_dir / "daily_pitches.json"
    if pitches_path.exists():
        raw = json.loads(pitches_path.read_text(encoding="utf-8"))
        pitches = raw.get("pitches", raw) if isinstance(raw, dict) else raw
        if not isinstance(pitches, list) or not pitches:
            raise ValueError("ai/daily_pitches.json 必须包含非空 pitches 数组")
        for idx, p in enumerate(pitches):
            for req_key in ("title", "target_platform", "formula", "hook_3ch", "core_loop", "prompt"):
                if not p.get(req_key):
                    raise ValueError(f"ai/daily_pitches.json 第 {idx + 1} 条缺少字段: {req_key}")
        counts["daily_pitches"] = len(pitches)

    books_path = ai_dir / "book_analyses.json"
    if books_path.exists():
        books_map: dict[str, Any] = json.loads(books_path.read_text(encoding="utf-8"))
        if not isinstance(books_map, dict):
            raise ValueError("ai/book_analyses.json 必须是以 book_uid 为键的 JSON 对象")
        for uid, item in books_map.items():
            for req_key in ("one_liner", "golden_finger", "pleasure_loop", "reader_profile", "writer_takeaway"):
                if not item.get(req_key):
                    raise ValueError(f"ai/book_analyses.json [{uid}] 缺少字段: {req_key}")
            item.setdefault("engine", "antigravity-cloud-agent")
            repo.save_ai_analysis(uid, item["engine"], item)
            counts["book_analyses"] += 1

    print(f"[import_ai_insights] imported from {ai_dir}: {counts}")
    return counts


def main() -> int:
    parser = argparse.ArgumentParser(description="校验并导入 Antigravity 云端自动化产出的 AI 洞察 JSON")
    parser.add_argument("--ai-dir", default=str(AI_DIR), help="AI JSON 目录（默认 ai/）")
    args = parser.parse_args()
    validate_and_import(Path(args.ai_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
