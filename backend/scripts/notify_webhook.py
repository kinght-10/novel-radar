#!/usr/bin/env python3
"""
Daily Webhook Push Notifier for 炼字雷达.
Supports Feishu (飞书), DingTalk (钉钉), WeCom (企业微信), and Telegram via pure stdlib urllib.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.app.service import NovelRadarService


def build_push_summary(payload: dict[str, Any], site_url: str = "") -> tuple[str, str]:
    meta = payload["meta"]
    kpis = payload["kpis"]
    ins = payload["insights"]
    brief = payload.get("daily_brief") or {}

    title = f"炼字雷达 · 男频热书日报 ({meta['snapshot_date']})"
    lines = [
        f"【{brief.get('headline', title)}】",
        f"覆盖 {kpis['active_platforms']} 大男频平台 · {kpis['total_books']} 本去重热书（{kpis['total_entries']} 条榜单记录）",
        f"异动/黑马：{kpis['movers_up']} ｜ 新上榜：{kpis['new_entries']} ｜ 掉榜：{kpis['dropped_count']}",
        f"领跑题材：{kpis['top_genre']} ｜ 第一卖点：{kpis['top_trope']}",
        "",
        "🔥 今日蓝海切口 Top 3：",
    ]
    for i, c in enumerate(ins.get("blue_ocean_combos", [])[:3], start=1):
        lines.append(f"  {i}. {c['pair']}（{c['competition_label']} · 机会分 {c['blue_ocean_index']} · {c['dominant_platform']}）")

    lines.append("")
    lines.append("🚀 焦点黑马 / 霸屏热书：")
    for d in ins.get("dark_horses", [])[:5]:
        delta_s = "NEW" if d["delta_status"] == "new" else (f"↑+{d['rank_delta']}" if (d.get("rank_delta") or 0) > 0 else d.get("signal_badge", ""))
        lines.append(f"  • 《{d['title']}》[{d['platform_short']}·{d['board_name']} #{d['rank_pos']}] {delta_s} {d['heat_text']}")

    if ins.get("dropped_books"):
        lines.append("")
        lines.append("⚠️ 今日掉榜提醒：")
        for dr in ins["dropped_books"][:3]:
            lines.append(f"  • 《{dr['title']}》（{dr['platform_short']}·{dr['board_name']} 昨日#{dr['prev_rank']}）")

    if site_url:
        lines.extend(["", f"👉 在线查看完整雷达：{site_url}"])

    return title, "\n".join(lines)


def _post_json(url: str, body: dict[str, Any]) -> tuple[int, str]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.status, resp.read().decode("utf-8", errors="ignore")[:200]


def send_notifications(title: str, content: str) -> dict[str, Any]:
    results: dict[str, Any] = {}

    feishu = os.getenv("FEISHU_WEBHOOK_URL", "").strip()
    if feishu:
        try:
            code, resp = _post_json(feishu, {"msg_type": "text", "content": {"text": f"{title}\n\n{content}"}})
            results["feishu"] = {"ok": 200 <= code < 300, "status": code, "resp": resp}
        except Exception as exc:
            results["feishu"] = {"ok": False, "error": str(exc)}

    dingtalk = os.getenv("DINGTALK_WEBHOOK_URL", "").strip()
    if dingtalk:
        try:
            code, resp = _post_json(
                dingtalk,
                {"msgtype": "markdown", "markdown": {"title": title, "text": f"### {title}\n\n{content.replace(chr(10), '  \n')}"}},
            )
            results["dingtalk"] = {"ok": 200 <= code < 300, "status": code, "resp": resp}
        except Exception as exc:
            results["dingtalk"] = {"ok": False, "error": str(exc)}

    wecom = os.getenv("WECOM_WEBHOOK_URL", "").strip()
    if wecom:
        try:
            code, resp = _post_json(wecom, {"msgtype": "markdown", "markdown": {"content": f"**{title}**\n{content}"}})
            results["wecom"] = {"ok": 200 <= code < 300, "status": code, "resp": resp}
        except Exception as exc:
            results["wecom"] = {"ok": False, "error": str(exc)}

    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if tg_token and tg_chat:
        try:
            tg_url = f"https://api.telegram.org/bot{tg_token}/sendMessage"
            code, resp = _post_json(tg_url, {"chat_id": tg_chat, "text": f"{title}\n\n{content}"})
            results["telegram"] = {"ok": 200 <= code < 300, "status": code, "resp": resp}
        except Exception as exc:
            results["telegram"] = {"ok": False, "error": str(exc)}

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="推送每日男频热书雷达简报至飞书/钉钉/企微/Telegram")
    parser.add_argument("--site-url", default=os.getenv("NOVEL_RADAR_SITE_URL", ""), help="静态站或服务访问链接")
    parser.add_argument("--dry-run", action="store_true", help="仅打印推送文本，不实际发送请求")
    args = parser.parse_args()

    svc = NovelRadarService()
    payload = svc.build_dashboard_payload(include_analyses=False)
    title, content = build_push_summary(payload, site_url=args.site_url)

    if args.dry_run:
        print(f"=== {title} ===\n{content}")
        return 0

    results = send_notifications(title, content)
    if not results:
        print("[notify] 未配置任何 Webhook 环境变量，跳过推送。")
        return 0
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
