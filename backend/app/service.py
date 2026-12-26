from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .analyzer import (
    analyze_book_heuristic,
    analyze_book_with_llm,
    analyze_chapter_sample,
    build_custom_pitch,
    build_radar_insights,
    compute_book_scores,
    extract_ai_tags,
    synthesize_daily_ai_brief,
)
from .config import AI_DIR, BOARD_META, LLM_API_KEY, PLATFORMS, PLATFORM_MAP
from .db import NovelRadarDB, utc_now_iso
from .scrapers import scrape_ciweimao, scrape_fanqie, scrape_qidian, scrape_qimao, scrape_zongheng

BJ_TZ = timezone(timedelta(hours=8))


def today_bj() -> str:
    return datetime.now(BJ_TZ).strftime("%Y-%m-%d")


def _compute_streak_days(history: list[dict[str, Any]], available_dates_asc: list[str], target_date: str) -> int:
    """Count consecutive available snapshot dates ending on target_date where book stayed on this board."""
    present_dates = {h["date"] for h in history}
    if target_date not in present_dates:
        return 0
    try:
        idx = available_dates_asc.index(target_date)
    except ValueError:
        return 1
    streak = 0
    while idx >= 0 and available_dates_asc[idx] in present_dates:
        streak += 1
        idx -= 1
    return streak


class NovelRadarService:
    """High-level orchestration for scraping, daily delta/streak/dropped tracking, AI radar payloads, and exports."""

    def __init__(self, db: NovelRadarDB | None = None) -> None:
        self.db = db or NovelRadarDB()

    def run_live_scrape(self, snapshot_date: str | None = None, *, generate_llm_brief: bool = True) -> dict[str, Any]:
        snap_date = snapshot_date or today_bj()
        started_at = utc_now_iso()
        all_records: list[dict[str, Any]] = []
        platform_summary: dict[str, Any] = {}

        jobs = [
            ("qidian", lambda: scrape_qidian()),
            ("fanqie", lambda: scrape_fanqie(cached_lookup=self.db.get_cached_book)),
            ("qimao", lambda: scrape_qimao()),
            ("zongheng", lambda: scrape_zongheng(cached_lookup=self.db.get_cached_book)),
            ("ciweimao", lambda: scrape_ciweimao(cached_lookup=self.db.get_cached_book)),
        ]

        for pkey, fn in jobs:
            try:
                recs, errs = fn()
                all_records.extend(recs)
                boards_hit = sorted({r["board_key"] for r in recs})
                platform_summary[pkey] = {
                    "ok": len(recs) > 0,
                    "records": len(recs),
                    "boards": boards_hit,
                    "errors": errs[:5],
                }
            except Exception as exc:
                platform_summary[pkey] = {
                    "ok": False,
                    "records": 0,
                    "boards": [],
                    "errors": [str(exc)],
                }

        inserted = self.db.upsert_books_and_snapshots(snap_date, all_records)
        finished_at = utc_now_iso()
        status = "ok" if inserted > 0 else "failed"
        self.db.record_scrape_run(
            snapshot_date=snap_date,
            started_at=started_at,
            finished_at=finished_at,
            total_records=inserted,
            platform_summary=platform_summary,
            status=status,
        )

        # Persist daily AI editorial brief (optionally 1 LLM call if LLM_API_KEY configured)
        if inserted > 0:
            payload = self.build_dashboard_payload(snapshot_date=snap_date, include_analyses=False)
            brief = synthesize_daily_ai_brief(
                snap_date,
                payload["kpis"],
                payload["insights"],
                use_llm=generate_llm_brief and bool(LLM_API_KEY),
            )
            self.db.save_daily_brief(snap_date, brief.get("engine", "radar-heuristic-v2"), brief)

        return {
            "snapshot_date": snap_date,
            "total_records": inserted,
            "started_at": started_at,
            "finished_at": finished_at,
            "platform_summary": platform_summary,
            "status": status,
        }

    def build_dashboard_payload(
        self,
        snapshot_date: str | None = None,
        *,
        include_analyses: bool = True,
    ) -> dict[str, Any]:
        dates = self.db.get_snapshot_dates(limit=30)
        if not dates:
            return {
                "meta": {
                    "snapshot_date": snapshot_date or today_bj(),
                    "prev_snapshot_date": None,
                    "history_days": 0,
                    "available_dates": [],
                    "generated_at": utc_now_iso(),
                    "llm_enabled": bool(LLM_API_KEY),
                    "platform_health": {},
                },
                "kpis": {
                    "total_books": 0,
                    "total_entries": 0,
                    "movers_up": 0,
                    "new_entries": 0,
                    "dropped_count": 0,
                    "active_platforms": 0,
                    "top_genre": "-",
                    "top_trope": "-",
                },
                "platforms": PLATFORMS,
                "entries": [],
                "book_analyses": {} if include_analyses else None,
                "daily_brief": None,
                "insights": {
                    "genre_distribution": [],
                    "trope_radar": [],
                    "blue_ocean_combos": [],
                    "platform_genre_matrix": {"genres": [], "rows": []},
                    "cross_board_dominators": [],
                    "dark_horses": [],
                    "dropped_books": [],
                    "ai_pitches": [],
                },
            }

        target_date = snapshot_date if (snapshot_date and snapshot_date in dates) else dates[0]
        idx = dates.index(target_date)
        prev_date = dates[idx + 1] if idx + 1 < len(dates) else None
        dates_asc = list(reversed(dates))

        entries = self.db.get_snapshot_entries(target_date)
        prev_map = self.db.get_rank_map_for_date(prev_date) if prev_date else {}
        history_map = self.db.get_history_for_books(days=30)
        latest_run = self.db.get_latest_scrape_run()

        # 7-day genre share delta baseline (earliest available date within last 7 snapshots)
        prev_genre_shares: dict[str, float] | None = None
        if len(dates) > idx + 1:
            baseline_idx = min(len(dates) - 1, idx + 6)
            baseline_date = dates[baseline_idx]
            g_counts = self.db.get_genre_counts_for_date(baseline_date)
            g_tot = max(sum(g_counts.values()), 1)
            prev_genre_shares = {g: round(c / g_tot * 100, 1) for g, c in g_counts.items()}

        unique_book_genres: dict[str, str] = {}
        book_board_names: dict[str, list[str]] = defaultdict(list)
        for e in entries:
            unique_book_genres[e["book_uid"]] = e["genre"]
            bmeta = BOARD_META.get((e["platform"], e["board_key"]), {})
            bname = bmeta.get("name", e["board_key"])
            if bname not in book_board_names[e["book_uid"]]:
                book_board_names[e["book_uid"]].append(bname)

        genre_counter = Counter(unique_book_genres.values())
        total_unique_books = max(len(unique_book_genres), 1)

        enriched: list[dict[str, Any]] = []
        movers_up = 0
        new_entries = 0

        for e in entries:
            pkey = e["platform"]
            bkey = e["board_key"]
            uid = e["book_uid"]
            pmeta = PLATFORM_MAP.get(pkey, {"name": pkey, "short": pkey, "badge_color": "#EA580C"})
            bmeta = BOARD_META.get((pkey, bkey), {"name": bkey, "metric_label": "热度", "is_new": False})

            if prev_date:
                prev_info = prev_map.get((pkey, bkey, uid))
                if prev_info is None:
                    rank_delta: int | None = None
                    delta_status = "new"
                    new_entries += 1
                else:
                    rank_delta = prev_info["rank_pos"] - e["rank_pos"]
                    if rank_delta > 0:
                        delta_status = "up"
                        movers_up += 1
                    elif rank_delta < 0:
                        delta_status = "down"
                    else:
                        delta_status = "same"
            else:
                rank_delta = None
                delta_status = "baseline"

            ai_tags = extract_ai_tags(e)
            board_cnt = len(book_board_names[uid])
            g_share = genre_counter[e["genre"]] / total_unique_books
            scores = compute_book_scores(
                e,
                genre_share=g_share,
                board_count=board_cnt,
                rank_pos=e["rank_pos"],
                is_new_board=bool(bmeta.get("is_new")),
                ai_tags=ai_tags,
            )

            hist = history_map.get((pkey, bkey, uid), [])
            streak_days = _compute_streak_days(hist, dates_asc, target_date)

            signal_badge = ""
            if delta_status == "up" and (rank_delta or 0) >= 3:
                signal_badge = "飙升黑马"
            elif delta_status == "new":
                signal_badge = "新晋黑马"
            elif bmeta.get("is_new") and e["rank_pos"] <= 5:
                signal_badge = "新书领跑"
            elif board_cnt >= 3:
                signal_badge = "多榜霸屏"
            elif streak_days >= 7:
                signal_badge = f"连霸{streak_days}天"
            elif e["rank_pos"] <= 3:
                signal_badge = "头部标杆"

            enriched.append(
                {
                    **e,
                    "platform_name": pmeta["name"],
                    "platform_short": pmeta["short"],
                    "platform_color": pmeta["badge_color"],
                    "board_name": bmeta["name"],
                    "metric_label": bmeta["metric_label"],
                    "is_new_board": bool(bmeta.get("is_new")),
                    "rank_delta": rank_delta,
                    "delta_status": delta_status,
                    "streak_days": streak_days,
                    "total_days_on_board": len(hist),
                    "signal_badge": signal_badge,
                    "board_count": board_cnt,
                    "boards_on": book_board_names[uid],
                    "ai_tags": ai_tags,
                    "ai_score": scores["overall"],
                    "scores": scores,
                    "history": hist,
                }
            )

        insights = build_radar_insights(enriched, prev_genre_shares=prev_genre_shares)

        # Dropped books tracker (present yesterday on board, gone today)
        dropped_books: list[dict[str, Any]] = []
        if prev_date:
            raw_dropped = self.db.get_dropped_entries(prev_date, target_date)
            for d in raw_dropped[:30]:
                pmeta = PLATFORM_MAP.get(d["platform"], {"short": d["platform"], "name": d["platform"]})
                bmeta = BOARD_META.get((d["platform"], d["board_key"]), {"name": d["board_key"]})
                dropped_books.append(
                    {
                        **d,
                        "platform_short": pmeta["short"],
                        "platform_name": pmeta["name"],
                        "board_name": bmeta["name"],
                    }
                )
        insights["dropped_books"] = dropped_books

        # Unique book map & optional AI breakdown map
        unique_map: dict[str, dict[str, Any]] = {}
        for row in enriched:
            uid = row["book_uid"]
            if uid not in unique_map or row["rank_pos"] < unique_map[uid]["rank_pos"]:
                unique_map[uid] = row

        book_analyses: dict[str, dict[str, Any]] | None = None
        if include_analyses:
            book_analyses = self._build_book_analyses(unique_map)

        platform_counts = Counter(e["platform"] for e in enriched)
        platform_health = {}
        run_summary = (latest_run or {}).get("platform_summary", {})
        for p in PLATFORMS:
            pk = p["key"]
            unique_p = len({e["book_uid"] for e in enriched if e["platform"] == pk})
            platform_health[pk] = {
                "ok": platform_counts.get(pk, 0) > 0,
                "entries": platform_counts.get(pk, 0),
                "unique_books": unique_p,
                "errors": run_summary.get(pk, {}).get("errors", []),
            }

        top_genre = insights["genre_distribution"][0]["genre"] if insights["genre_distribution"] else "-"
        top_trope = insights["trope_radar"][0]["tag"] if insights["trope_radar"] else "-"
        kpis = {
            "total_books": len(unique_map),
            "total_entries": len(enriched),
            "movers_up": movers_up if prev_date else len(insights["dark_horses"]),
            "new_entries": new_entries,
            "dropped_count": len(dropped_books),
            "active_platforms": sum(1 for v in platform_health.values() if v["ok"]),
            "top_genre": top_genre,
            "top_trope": top_trope,
        }

        daily_brief = self._load_antigravity_daily_brief(target_date) or self.db.get_daily_brief(target_date)
        if not daily_brief:
            daily_brief = synthesize_daily_ai_brief(target_date, kpis, insights, use_llm=False)

        ag_pitches = self._load_antigravity_pitches()
        if ag_pitches:
            insights["ai_pitches"] = ag_pitches
            insights["pitches_engine"] = "antigravity-cloud-agent"
        else:
            insights["pitches_engine"] = "radar-heuristic-v2"

        ag_books_count = len(self._load_antigravity_book_analyses())
        payload: dict[str, Any] = {
            "meta": {
                "snapshot_date": target_date,
                "prev_snapshot_date": prev_date,
                "history_days": len(dates),
                "available_dates": dates,
                "generated_at": utc_now_iso(),
                "last_scrape_at": (latest_run or {}).get("finished_at"),
                "llm_enabled": bool(LLM_API_KEY),
                "ai_provider": "antigravity-cloud-automation" if (ag_books_count > 0 or (daily_brief or {}).get("engine", "").startswith("antigravity")) else "radar-heuristic-v2",
                "antigravity_books_count": ag_books_count,
                "platform_health": platform_health,
            },
            "kpis": kpis,
            "daily_brief": daily_brief,
            "platforms": PLATFORMS,
            "entries": enriched,
            "insights": insights,
        }
        if include_analyses:
            payload["book_analyses"] = book_analyses
        return payload

    def _load_json_safe(self, path: Path) -> Any:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _load_antigravity_daily_brief(self, target_date: str) -> dict[str, Any] | None:
        data = self._load_json_safe(AI_DIR / "daily_brief.json")
        if isinstance(data, dict) and data.get("headline"):
            data.setdefault("engine", "antigravity-cloud-agent")
            return data
        return None

    def _load_antigravity_pitches(self) -> list[dict[str, Any]] | None:
        data = self._load_json_safe(AI_DIR / "daily_pitches.json")
        if isinstance(data, dict) and isinstance(data.get("pitches"), list) and data["pitches"]:
            return data["pitches"]
        if isinstance(data, list) and data:
            return data
        return None

    def _load_antigravity_book_analyses(self) -> dict[str, dict[str, Any]]:
        data = self._load_json_safe(AI_DIR / "book_analyses.json")
        return data if isinstance(data, dict) else {}

    def _build_book_analyses(self, unique_map: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
        book_analyses: dict[str, dict[str, Any]] = {}
        all_unique_list = list(unique_map.values())
        ag_map = self._load_antigravity_book_analyses()
        for uid, b in unique_map.items():
            comps = [
                {
                    "book_uid": other["book_uid"],
                    "title": other["title"],
                    "author": other["author"],
                    "platform_short": other["platform_short"],
                    "rank_pos": other["rank_pos"],
                    "ai_score": other["ai_score"],
                    "heat_text": other["heat_text"],
                }
                for other in all_unique_list
                if other["book_uid"] != uid
                and (other["genre"] == b["genre"] or bool(set(other["ai_tags"]) & set(b["ai_tags"])))
            ]
            comps.sort(key=lambda x: (-x["ai_score"], x["rank_pos"]))

            base = analyze_book_heuristic(
                b,
                scores=b["scores"],
                ai_tags=b["ai_tags"],
                boards_on=b["boards_on"],
                comparables=comps[:4],
            )
            ag_item = ag_map.get(uid)
            if isinstance(ag_item, dict) and ag_item.get("one_liner"):
                merged = {**base, **ag_item}
                merged["scores"] = b["scores"]
                merged["ai_tags"] = b["ai_tags"]
                merged["comparables"] = comps[:4]
                merged["engine"] = ag_item.get("engine") or "antigravity-cloud-agent"
                book_analyses[uid] = merged
                continue

            cached_ai = self.db.get_cached_ai_analysis(uid)
            if cached_ai:
                merged = {**base, **cached_ai}
                merged["scores"] = b["scores"]
                merged["comparables"] = comps[:4]
                book_analyses[uid] = merged
                continue

            book_analyses[uid] = base
        return book_analyses

    def get_or_enhance_book_analysis(self, book_uid: str, use_llm: bool = False) -> dict[str, Any] | None:
        payload = self.build_dashboard_payload(include_analyses=True)
        analysis = (payload.get("book_analyses") or {}).get(book_uid)
        book = next((e for e in payload.get("entries", []) if e["book_uid"] == book_uid), None)
        if not book or not analysis:
            return None
        if use_llm and LLM_API_KEY:
            enhanced = analyze_book_with_llm(book, analysis)
            self.db.save_ai_analysis(book_uid, enhanced.get("engine", "llm"), enhanced)
            return enhanced
        return analysis

    def analyze_chapters(self, text: str, book_uid: str = "", use_llm: bool = False) -> dict[str, Any]:
        ctx = self.db.get_cached_book(book_uid) if book_uid else None
        return analyze_chapter_sample(text, book_context=ctx, use_llm=use_llm)

    def generate_custom_pitch(self, platform: str, genre: str, tags: list[str]) -> dict[str, Any]:
        payload = self.build_dashboard_payload(include_analyses=False)
        seen: dict[str, dict[str, Any]] = {}
        for e in payload.get("entries", []):
            if e["book_uid"] not in seen:
                seen[e["book_uid"]] = e
        return build_custom_pitch(platform, genre, tags, list(seen.values()))

    def export_csv(self, platform: str = "all", board: str = "all") -> str:
        payload = self.build_dashboard_payload(include_analyses=False)
        buf = io.StringIO()
        buf.write("\ufeff")
        writer = csv.writer(buf)
        writer.writerow(
            [
                "日期", "平台", "榜单", "排名", "日涨跌", "连霸天数", "信号标识",
                "书名", "作者", "标准题材", "原始分类", "AI标签",
                "状态", "字数", "实时热度", "AI雷达分", "链接",
            ]
        )
        for e in payload["entries"]:
            if platform != "all" and e["platform"] != platform:
                continue
            if board != "all" and e["board_key"] != board:
                continue
            delta_str = (
                "NEW"
                if e["delta_status"] == "new"
                else (f"+{e['rank_delta']}" if (e["rank_delta"] or 0) > 0 else (str(e["rank_delta"]) if e["rank_delta"] else "-"))
            )
            writer.writerow(
                [
                    e["snapshot_date"],
                    e["platform_name"],
                    e["board_name"],
                    e["rank_pos"],
                    delta_str,
                    e.get("streak_days", 1),
                    e["signal_badge"],
                    e["title"],
                    e["author"],
                    e["genre"],
                    e["raw_category"],
                    " / ".join(e["ai_tags"]),
                    e["status"],
                    e["word_count_text"],
                    e["heat_text"],
                    e["ai_score"],
                    e["book_url"],
                ]
            )
        return buf.getvalue()

    def export_markdown_report(self) -> str:
        payload = self.build_dashboard_payload(include_analyses=False)
        meta = payload["meta"]
        kpis = payload["kpis"]
        ins = payload["insights"]
        brief = payload.get("daily_brief") or {}
        lines = [
            f"# 炼字雷达 · 男频小说每日热书数据简报（{meta['snapshot_date']}）",
            "",
            f"> **{brief.get('headline', '')}**",
            f"> {brief.get('market_pulse', '')}",
            "",
            f"- 覆盖活跃平台：**{kpis['active_platforms']}** 个（起点 / 番茄 / 七猫 / 纵横 / 刺猬猫）",
            f"- 监控在榜去重热书：**{kpis['total_books']}** 本（共 {kpis['total_entries']} 条榜单记录）",
            f"- 今日异动/黑马：**{kpis['movers_up']}** 项 ｜ 新上榜：**{kpis['new_entries']}** ｜ 今日掉榜：**{kpis['dropped_count']}**",
            f"- 当日领跑题材：**{kpis['top_genre']}** ｜ 第一卖点标签：**{kpis['top_trope']}**",
            "",
            "## 一、热门题材风向分布",
            "",
            "| 题材 | 在榜书数 | 占比 | 7日份额变化 | 平均AI雷达分 | 主导平台 |",
            "|---|---:|---:|---:|---:|---|",
        ]
        for g in ins["genre_distribution"]:
            d7 = g.get("share_delta_7d")
            d7_s = f"+{d7}%" if (d7 is not None and d7 > 0) else (f"{d7}%" if d7 is not None else "-")
            lines.append(
                f"| {g['genre']} | {g['count']} | {g['share']}% | {d7_s} | {g['avg_ai_score']} | {g['dominant_platform']} |"
            )

        lines.extend(["", "## 二、蓝海标签共现组合 Top 6", ""])
        for i, c in enumerate(ins.get("blue_ocean_combos", [])[:6], start=1):
            samples = "、".join(f"《{b['title']}》" for b in c["benchmarks"][:2])
            lines.append(
                f"{i}. **{c['pair']}**（{c['competition_label']} · 机会分 {c['blue_ocean_index']} · 仅 {c['supply_count']} 本 · 主阵地：{c['dominant_platform']}）— 对标：{samples}"
            )

        lines.extend(["", "## 三、多榜霸屏与高势能焦点书", ""])
        for d in ins["cross_board_dominators"][:8]:
            lines.append(
                f"- **《{d['title']}》**（{d['author']} · {d['platform_short']} · 最高第 {d['best_rank']} 名 · 连霸 {d.get('streak_days', 1)} 天 · AI分 {d['ai_score']}）— 登榜：{' / '.join(d['boards'])}"
            )

        if ins.get("dropped_books"):
            lines.extend(["", "## 四、今日掉榜监测（昨日在榜、今日跌出）", ""])
            for dr in ins["dropped_books"][:8]:
                lines.append(f"- **《{dr['title']}》**（{dr['platform_short']}·{dr['board_name']} 昨日第 {dr['prev_rank']} 名 · {dr['genre']}）")

        lines.extend(["", "## 五、动态 AI 爆款选题建议", ""])
        for p in ins["ai_pitches"][:4]:
            lines.append(f"### {p['title']}（{p['target_platform']} · 机会分 {p['opportunity_score']}）")
            lines.append(f"- **融合公式**：{p['formula']}")
            lines.append(f"- **前三章钩子**：{p['hook_3ch']}")
            lines.append("")

        return "\n".join(lines)
