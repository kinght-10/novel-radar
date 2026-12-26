---
name: daily-novel-radar
description: Execute the daily Antigravity Cloud Automated Task for kinght-10/novel-radar — scrape live rankings across 5 male novel platforms, synthesize daily AI editorial brief, 6 dynamic story pitches, and incremental deep single-book breakdowns into ai/*.json (zero external LLM API keys), validate, and push to main to trigger GitHub Pages deployment.
---

# Daily Novel Radar — Antigravity Cloud Automation Workflow

Run this exact procedure whenever executing the scheduled daily update for `novel-radar`:

## Step 1: Sync Latest Code & Historical SQLite DB
```bash
git checkout main && git pull --rebase origin main
mkdir -p data
if git ls-remote --exit-code --heads origin data >/dev/null 2>&1; then
  git fetch origin data --depth=1
  git show origin/data:novel_radar.db.gz > data/novel_radar.db.gz
  gunzip -f data/novel_radar.db.gz
fi
```

## Step 2: Scrape Live Male Novel Rankings & Export Compact AI Context
```bash
python3 backend/scripts/run_scrape.py
python3 backend/scripts/export_ai_context.py --max-books 12
```

## Step 3: Synthesize AI Insights Using Your Own Reasoning (No External LLM API Keys)
Read `data/ai_context.json` carefully and update the 3 JSON files in `ai/`:

1. **`ai/daily_brief.json`**:
   - Fields: `snapshot_date`, `engine` (`"antigravity-cloud-agent"`), `headline` (<=38字，点出今日最显著跨平台异动), `market_pulse` (100字内大盘数据总结), `opportunity_call` (100字内蓝海切口与跨站趋势建议), `benchmark_watch` (80字内今日最值得拆解的 2-3 本标杆书).
2. **`ai/daily_pitches.json`**:
   - Top-level: `{"snapshot_date": "<today>", "engine": "antigravity-cloud-agent", "pitches": [...]}` (6 pitches).
   - Ground every pitch in today's `blue_ocean_combos`, `dark_horses`, and real `top_by_platform` benchmark books (using exact `book_uid`, `title`, `platform_short`, `rank_pos`).
   - Each pitch requires: `id`, `title`, `target_platform`, `opportunity_score`, `competition_label`, `supply_count`, `formula`, `tags`, `hook_3ch`, `core_loop`, `risk_note`, `benchmarks`, `prompt`.
3. **`ai/book_analyses.json`** (Incremental Merge — NEVER delete existing entries):
   - Read existing `ai/book_analyses.json` first, then ADD entries for the new books listed in `data/ai_context.json -> books_needing_deep_analysis` (up to 12 new books per day).
   - Each entry keyed by `book_uid` requires: `engine` (`"antigravity-cloud-agent"`), `one_liner`, `golden_finger`, `pleasure_loop`, `reader_profile`, `strengths` (2-3 items), `risks` (1-2 items), `writer_takeaway`.

## Step 4: Validate, Test & Push to Trigger GitHub Pages Deployment
```bash
python3 backend/scripts/import_ai_insights.py --ai-dir ai
python3 -m unittest discover -s tests -v
git add ai/daily_brief.json ai/daily_pitches.json ai/book_analyses.json
if ! git diff --cached --quiet; then
  git commit -m "chore(ai): daily Antigravity AI radar insights $(date -u +%Y-%m-%d)"
  git push origin main
fi
```

Pushing to `main` automatically triggers `.github/workflows/update-and-deploy.yml`, which persists `data/novel_radar.db.gz` to the `data` branch, builds sharded `dist/`, deploys GitHub Pages, and fires optional Webhook notifications.
