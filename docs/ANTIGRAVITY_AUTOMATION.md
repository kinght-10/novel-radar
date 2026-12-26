# Antigravity 云端自动化任务配置指南（零外部 LLM API Key）

本项目已全面去除了对外部付费 `LLM_API_KEY` 的依赖：所有 **AI 每日市场速递**、**6 大动态爆款选题** 与 **重点热书单书深度拆解** 均由 **Antigravity 云端定时自动化任务** 直接产出至仓库 `ai/` 目录，推送后自动触发 GitHub Actions 构建并发布到 GitHub Pages。

---

## 整体闭环架构

```text
Antigravity 云端定时任务（建议每日北京时间 08:20）
   ├─ 1. 拉取 main 分支 + 恢复 data 分支历史 SQLite 库
   ├─ 2. 运行 run_scrape.py 抓取五大男频平台最新实况榜单
   ├─ 3. 运行 export_ai_context.py 导出今日精简上下文 data/ai_context.json
   ├─ 4. Antigravity 云端 Agent 亲自阅读今日榜单与黑马，更新 ai/ 目录：
   │      • ai/daily_brief.json    （今日大盘脉搏与蓝海研判）
   │      • ai/daily_pitches.json  （6 大动态爆款原创选题）
   │      • ai/book_analyses.json  （增量精析当日新进/飙升重点热书）
   ├─ 5. 运行 import_ai_insights.py 校验并通过单元测试
   └─ 6. git push 到 main 分支
            ↓（自动触发 GitHub Actions）
GitHub Actions (.github/workflows/update-and-deploy.yml)
   ├─ 校验并导入 ai/*.json
   ├─ 持久化压缩历史库 novel_radar.db.gz 到永久 data 分支
   ├─ 构建分片静态站点 dist/ 并部署 GitHub Pages
   └─ （可选）推送今日黑马日报至飞书 / 钉钉 / 企业微信 / Telegram
```

---

## 如何在 Antigravity 中创建每日云端自动化任务

1. 在 Antigravity 中新建一个关联本仓库（`kinght-10/novel-radar`）的 **定时自动化任务 / Scheduled Task**。
2. 定时规则建议设为：**每日北京时间 08:20**（Cron：`20 0 * * *` UTC）。
3. 直接复制下方提示词作为自动化任务指令（仓库内已内置 `.agents/skills/daily-novel-radar/SKILL.md` 规范，Agent 会自动按步骤执行）：

```text
请严格按照本仓库 .agents/skills/daily-novel-radar/SKILL.md 的流程，执行今日（北京时间）的炼字雷达自动化更新任务：
1. 同步 main 最新代码并从 origin/data 分支恢复历史 SQLite 数据库；
2. 运行 python3 backend/scripts/run_scrape.py 与 python3 backend/scripts/export_ai_context.py --max-books 12；
3. 阅读 data/ai_context.json，基于今日五大男频平台的真实热书、飙升黑马、掉榜变化与蓝海标签组合，高质量更新 ai/daily_brief.json、ai/daily_pitches.json，并增量补充 ai/book_analyses.json（保留已有书籍，仅补充今日未分析的新进/飙升重点书）；
4. 运行 python3 backend/scripts/import_ai_insights.py --ai-dir ai 与 python3 -m unittest discover -s tests -v 校验通过；
5. 提交 ai/ 变更并推送到 origin main，触发 GitHub Actions 自动构建发布 Pages。
```

---

## 兜底保障机制

- **即使某天云端自动化任务未运行**：GitHub Actions 仍内置北京时间 `08:30` 与 `20:30` 定时任务，会自动抓榜、保留历史走势，并用内置网文雷达规则引擎为未覆盖的新书无缝兜底，网站永不空窗。
- **可选每日消息推送**：在 GitHub 仓库 `Settings → Secrets and variables → Actions` 中按需添加 `FEISHU_WEBHOOK_URL`、`DINGTALK_WEBHOOK_URL`、`WECOM_WEBHOOK_URL` 或 `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`，即可在每次自动发布后收到《今日男频热书黑马日报》。
