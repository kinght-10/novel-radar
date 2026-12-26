# 炼字雷达 v2 · AI 驱动实时小说数据雷达与男频排行榜

覆盖 **5 大主流男频平台**（起点中文网、番茄小说、七猫中文网、纵横中文网、刺猬猫）的全栈自动化小说排行榜与 AI 数据雷达系统。

核心架构采用 **「Antigravity 云端自动化任务直出 AI 深度洞察（零外部 LLM API Key）」+「GitHub Actions + Git `data` 分支永久历史留存 + GitHub Pages 零成本托管」**，同时也支持本地 FastAPI + Docker 自托管。

## 核心能力

1. **五大男频公开榜单深度采集（纯 Python 标准库，零外部爬虫依赖）**
   - **起点中文网**：月票榜、畅销榜、阅读指数榜、新书榜、书友新锐榜（100 条）
   - **番茄小说**：覆盖 15 个男频细分频道，聚合阅读总榜 Top 45 / 新书榜 Top 35 / 脑洞风向榜 Top 35，全明文元数据 + 真实高清封面
   - **七猫中文网**：男频大热榜、新书榜、更新追更榜、收藏榜、完结口碑榜（100 条）
   - **纵横中文网**：月票热榜、24小时畅销榜、男频新书榜、人气总榜（带缓存详情补全简介与分类）
   - **刺猬猫**：点击榜、收藏榜、推荐榜、订阅榜 Top 20（带缓存详情补全简介与真实封面）
2. **每日热书变化全维追踪**：每日排名涨跌 `↑+Δ / ↓-Δ / NEW`、连续霸榜天数、今日掉榜监测、7 日题材份额变化 Δ、7/30 日 SVG 排名走势图、本地持久化 **★ 星标盯盘**。
3. **Antigravity 云端 AI 数据雷达（零外接 API Key）**：
   - 通过 [export_ai_context.py](backend/scripts/export_ai_context.py) 与 [import_ai_insights.py](backend/scripts/import_ai_insights.py) 对接 **Antigravity 云端定时自动化任务**，每日自动产出 `ai/daily_brief.json`（每日风向速递）、`ai/daily_pitches.json`（6 大原创动态选题）与 `ai/book_analyses.json`（重点热书单书深度拆书），完整配置指南见 [docs/ANTIGRAVITY_AUTOMATION.md](docs/ANTIGRAVITY_AUTOMATION.md)。
   - 内置 **蓝海标签共现矩阵** 与 **黄金前三章正文 X-Ray 拆书诊断器**（粘贴前 1–3 章即可离线量化诊断开篇 300 字冲突密度、金手指触发字数位、手机端平均段长、对话占比与断章钩子）。
4. **永久历史与分片极速加载**：
   - [update-and-deploy.yml](.github/workflows/update-and-deploy.yml) 自动将压缩历史库 `novel_radar.db.gz` 持久化提交至独立 `data` 分支，历史走势永不丢失；
   - [build_static_site.py](backend/scripts/build_static_site.py) 导出轻量 `summary.json` + 5 平台分片 `books/{platform}.json`，确保静态站首屏秒开；
   - [notify_webhook.py](backend/scripts/notify_webhook.py) 支持飞书、钉钉、企业微信、Telegram 每日自动推送热书黑马日报。

---

## 快速上线与使用

### 1. GitHub Pages 自动更新（零服务器成本）
1. 打开仓库 **Settings → Pages → Build and deployment → Source**，选择 **GitHub Actions**。
2. 每次推送到 `main`（包括 Antigravity 云端自动化任务提交 `ai/`）或每日北京时间 **08:30 / 20:30** 都会自动抓取并部署 Pages。
3. 按 [docs/ANTIGRAVITY_AUTOMATION.md](docs/ANTIGRAVITY_AUTOMATION.md) 在 Antigravity 中配置每日云端定时任务即可实现零外部 API Key 的全自动 AI 研报与拆书更新。

### 2. 本地 FastAPI 实时模式
```bash
pip install -r requirements.txt
python3 backend/scripts/run_scrape.py
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

### 3. 运行自动化测试
```bash
python3 -m unittest discover -s tests -v
```
