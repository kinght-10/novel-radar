#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.service import NovelRadarService


def main() -> int:
    parser = argparse.ArgumentParser(description="抓取五大男频平台公开小说排行榜并写入每日快照")
    parser.add_argument("--date", default=None, help="指定快照日期 YYYY-MM-DD（默认北京时间今日）")
    args = parser.parse_args()

    service = NovelRadarService()
    result = service.run_live_scrape(snapshot_date=args.date)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["total_records"] > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
