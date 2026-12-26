from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.analyzer import analyze_chapter_sample, build_custom_pitch, extract_ai_tags
from backend.app.db import NovelRadarDB
from backend.app.scrapers.base import make_record, parse_cn_number
from backend.app.scrapers.ciweimao import parse_ciweimao_detail_html, parse_ciweimao_html
from backend.app.scrapers.fanqie import parse_fanqie_book_page, parse_fanqie_rank_cards
from backend.app.scrapers.qidian import parse_qidian_ssr
from backend.app.scrapers.qimao import parse_qimao_html
from backend.app.scrapers.zongheng import parse_zongheng_detail_html, parse_zongheng_rank_html
from backend.app.service import NovelRadarService
from backend.scripts.notify_webhook import build_push_summary


class TestNovelRadarV2(unittest.TestCase):
    def test_parse_cn_number(self) -> None:
        self.assertAlmostEqual(parse_cn_number("7.82万月票"), 78200.0)
        self.assertAlmostEqual(parse_cn_number("233.9万"), 2339000.0)
        self.assertAlmostEqual(parse_cn_number("1.5亿"), 150000000.0)
        self.assertAlmostEqual(parse_cn_number("18944"), 18944.0)
        self.assertAlmostEqual(parse_cn_number(""), 0.0)

    def test_qidian_ssr_parser(self) -> None:
        sample_ctx = {
            "pageContext": {
                "pageProps": {
                    "pageData": {
                        "records": [
                            {
                                "bid": "1035420986",
                                "bName": "玄鉴仙族",
                                "bAuth": "季越人",
                                "cat": "仙侠",
                                "subCat": "修真文明",
                                "cnt": "671.97万字",
                                "rankNum": 1,
                                "rankCnt": "7.82万月票",
                                "desc": "残魂附身青铜镜，开启小家族修仙时代。",
                            }
                        ]
                    }
                }
            }
        }
        html = f'<script id="vite-plugin-ssr_pageContext">{json.dumps(sample_ctx, ensure_ascii=False)}</script>'
        recs = parse_qidian_ssr(html, "yuepiao")
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["title"], "玄鉴仙族")
        self.assertEqual(recs[0]["genre"], "仙侠武侠")
        self.assertAlmostEqual(recs[0]["heat_value"], 78200.0)

    def test_fanqie_parsers_and_real_cover(self) -> None:
        rank_html = (
            '<div class="rank-book-item"><a href="/page/7665193065501445145">x</a>'
            '<img src="https://p1-tt.byteimg.com/origin/novel-static/5cb03bd354145bc7815a5e09d4b15cfc"/>'
            '<span class="book-item-footer-status">连载中</span>'
            '<span class="book-item-count">在读：233.9万</span>'
            '<span class="book-item-footer-last">最近更新：第285章</span>'
            '<span class="book-item-footer-time">2026-12-25 18:00</span></div>'
        )
        cards = parse_fanqie_rank_cards(rank_html, "传统玄幻")
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["cover_url"], "")  # Placeholder filtered out
        self.assertAlmostEqual(cards[0]["heat_value"], 2339000.0)

        page_html = (
            "<title>神通者完整版在线免费阅读_番茄小说官网</title>"
            '<span class="author-name-text">天蚕土豆</span>'
            '<span class="info-label-yellow">连载中</span>'
            '<span class="info-label-grey">传统玄幻</span><span class="info-label-grey">东方玄幻</span>'
            '<div class="info-count-word">76.2万字</div>'
            '<div class="page-abstract-content">世间生灵，体生异骨。</div>'
            '{"thumbUri":"https:\\u002F\\u002Fp6-novel-sign.byteimg.com\\u002Fnovel-pic\\u002Fabc~tplv-resize:225:300.image"}'
        )
        meta = parse_fanqie_book_page(page_html, "传统玄幻")
        self.assertEqual(meta["title"], "神通者")
        self.assertEqual(meta["author"], "天蚕土豆")
        self.assertTrue(meta["cover_url"].startswith("https://p6-novel-sign.byteimg.com/novel-pic/"))

    def test_qimao_zongheng_ciweimao_and_details(self) -> None:
        qm_html = (
            '<li class="rank-list-item"><img src="https://cdn.qimao.com/1.jpg">'
            '<a href="https://www.qimao.com/shuku/195958/" class="s-book-title">盖世神医</a>'
            '<span class="s-book-info"><a>狐颜乱语</a><a>都市</a><a>都市高武</a><em>连载中</em><em>956.91万字</em></span>'
            '<span class="s-book-intro">我是叶秋，能救你的命。</span></li>'
        )
        self.assertEqual(parse_qimao_html(qm_html, "hot")[0]["author"], "狐颜乱语")

        zh_html = (
            '<div class="zh-modules-rank-box"><div class="zh-modules-rank-book">'
            '<a href="//www.zongheng.com/detail/1336976" title="无敌天命">无敌天命</a>'
            '<a href="//home.zongheng.com/show/userInfo/12763884.html">青鸾峰上</a>'
            '<div class="rank-content-default__rank-text">16709</div><span>月票</span></div></div>'
        )
        self.assertEqual(parse_zongheng_rank_html(zh_html)[0]["title"], "无敌天命")

        zh_detail = (
            'description:"谁言天命天注定？\\u003Cbr\\u003E我命由我不由天！",cateName:"东方玄幻",wordCount:2450000'
            '<div class="book-info--tags"><span>已签约</span><span>连载中</span><span>玄幻奇幻</span></div>'
        )
        zd = parse_zongheng_detail_html(zh_detail)
        self.assertIn("我命由我不由天", zd["abstract"])
        self.assertEqual(zd["sub_category"], "东方玄幻")
        self.assertEqual(zd["word_count_text"], "245.0万字")

        cwm_html = (
            '<h3>点击榜</h3><ul><li><a href="https://www.ciweimao.com/book/100514788" title="聊天群，我给她们指了条新路">x</a>'
            '<p class="author"><a>随猿更新</a></p><p class="num"><span>49.5万</span>点击</p></li></ul>'
        )
        self.assertEqual(parse_ciweimao_html(cwm_html)[0]["board_key"], "clicks")

        cwm_detail = (
            '<meta name="description" content="穿越星穹铁道世界，绑定诸天聊天群。">'
            '<div class="label-box"><span>多女主</span><span>聊天群</span></div>'
            '<div>总字数：164345</div>'
            '<div class="cover"><img src="https://e1.kuangxiangit.com/uploads/c1.jpg"/></div>'
        )
        cd = parse_ciweimao_detail_html(cwm_detail)
        self.assertIn("聊天群", cd["abstract"])
        self.assertEqual(cd["word_count_text"], "16.4万字")
        self.assertEqual(cd["cover_url"], "https://e1.kuangxiangit.com/uploads/c1.jpg")

    def test_v2_streaks_dropped_blue_ocean_and_webhook(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            db = NovelRadarDB(Path(td) / "test.db")
            svc = NovelRadarService(db)

            day1 = [
                make_record(
                    platform="qidian", board_key="yuepiao", rank_pos=5, external_id="1001",
                    title="玄鉴仙族", author="季越人", raw_category="仙侠", sub_category="修真文明",
                    word_count_text="600万字", abstract="家族群像修仙，青铜镜传道长生。", heat_text="5.0万月票",
                ),
                make_record(
                    platform="qidian", board_key="yuepiao", rank_pos=8, external_id="1009",
                    title="昨日掉榜测试书", author="测试作者", raw_category="玄幻",
                    word_count_text="50万字", abstract="高武系统升级。", heat_text="1.2万月票",
                ),
                make_record(
                    platform="fanqie", board_key="read_hot", rank_pos=2, external_id="2001",
                    title="骇夜：我在恐怖游戏里暴富", author="阿一", raw_category="悬疑脑洞",
                    word_count_text="80万字", abstract="无限流规则怪谈副本里搞基建暴富。", heat_text="300万在读",
                ),
            ]
            day2 = [
                make_record(
                    platform="qidian", board_key="yuepiao", rank_pos=1, external_id="1001",
                    title="玄鉴仙族", author="季越人", raw_category="仙侠", sub_category="修真文明",
                    word_count_text="605万字", abstract="家族群像修仙，青铜镜传道长生。", heat_text="7.8万月票",
                ),
                make_record(
                    platform="qidian", board_key="yuepiao", rank_pos=2, external_id="1002",
                    title="请勿高考时渡劫", author="最白的乌鸦", raw_category="都市", sub_category="都市异能",
                    word_count_text="80万字", abstract="现代社会妖魔鬼怪与修士并存，反套路搞笑。", heat_text="7.0万月票",
                ),
                make_record(
                    platform="fanqie", board_key="read_hot", rank_pos=3, external_id="2001",
                    title="骇夜：我在恐怖游戏里暴富", author="阿一", raw_category="悬疑脑洞",
                    word_count_text="82万字", abstract="无限流规则怪谈副本里搞基建暴富。", heat_text="290万在读",
                ),
                make_record(
                    platform="fanqie", board_key="read_hot", rank_pos=4, external_id="2002",
                    title="规则怪谈：我在无限副本搞经营", author="黑桃", raw_category="悬疑脑洞",
                    word_count_text="60万字", abstract="诡异规则无限副本里开安全屋暴富。", heat_text="180万在读",
                ),
            ]
            db.upsert_books_and_snapshots("2026-12-24", day1)
            db.upsert_books_and_snapshots("2026-12-25", day2)

            payload = svc.build_dashboard_payload("2026-12-25")
            by_uid = {e["book_uid"]: e for e in payload["entries"]}

            # Streak days & delta
            self.assertEqual(by_uid["qidian:1001"]["rank_delta"], 4)
            self.assertEqual(by_uid["qidian:1001"]["streak_days"], 2)
            self.assertEqual(by_uid["qidian:1002"]["delta_status"], "new")
            self.assertEqual(by_uid["qidian:1002"]["streak_days"], 1)

            # Dropped book detection
            dropped = payload["insights"]["dropped_books"]
            self.assertEqual(len(dropped), 1)
            self.assertEqual(dropped[0]["title"], "昨日掉榜测试书")
            self.assertEqual(dropped[0]["prev_rank"], 8)

            # Blue-ocean combos & dynamic pitches & daily brief
            self.assertTrue(len(payload["insights"]["blue_ocean_combos"]) >= 1)
            self.assertTrue(len(payload["insights"]["ai_pitches"]) >= 1)
            self.assertIsNotNone(payload["daily_brief"])

            # 7d genre delta computed
            self.assertTrue(any(g["share_delta_7d"] is not None for g in payload["insights"]["genre_distribution"]))

            # Webhook push summary
            title, body = build_push_summary(payload, site_url="https://example.github.io/novel-radar/")
            self.assertIn("2026-12-25", title)
            self.assertIn("昨日掉榜测试书", body)

    def test_golden_3_chapter_xray_analyzer(self) -> None:
        sample = (
            "第一章 危机降临\n"
            "凌晨三点，血雾吞没整栋写字楼，走廊里尖叫声不断，怪物正在疯狂追杀玩家。\n"
            "“快跑！再不躲起来就必死无疑！”新人绝望喊道。\n"
            "就在此时，陈默眼前跳出一块泛黄的【系统面板】：绑定永夜物业收费系统成功！\n"
            "他一把推开铁门，冷笑着把账单拍在红衣厉鬼脸上，全场玩家瞬间震惊！\n"
            "忽然，走廊尽头传来了沉重的铁链拖地声……"
        )
        res = analyze_chapter_sample(sample)
        self.assertGreater(res["overall_score"], 75)
        self.assertGreaterEqual(res["stats"]["gf_char_pos"], 0)
        self.assertTrue(len(res["style_tags"]) >= 2)
        self.assertTrue(len(res["suggestions"]) >= 1)

        # Tag extraction & custom pitch sanity
        tags = extract_ai_tags({"title": "规则怪谈无限副本", "abstract": "系统觉醒暴富"})
        self.assertIn("诡异规则", tags)
        pitch = build_custom_pitch("qidian", "仙侠武侠", ["家族群像", "长生苟道"], [])
        self.assertIn("家族群像", pitch["formula"])

    def test_antigravity_ai_pipeline_export_import(self) -> None:
        from backend.scripts.import_ai_insights import validate_and_import

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ai_dir = td_path / "ai"
            ai_dir.mkdir()
            (ai_dir / "daily_brief.json").write_text(
                json.dumps(
                    {
                        "snapshot_date": "2026-12-26",
                        "engine": "antigravity-cloud-agent",
                        "headline": "测试云端AI标题",
                        "market_pulse": "测试大盘脉搏",
                        "opportunity_call": "测试蓝海建议",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (ai_dir / "daily_pitches.json").write_text(
                json.dumps(
                    {
                        "snapshot_date": "2026-12-26",
                        "pitches": [
                            {
                                "id": "p1",
                                "title": "测试选题",
                                "target_platform": "起点 · 仙侠",
                                "opportunity_score": 95,
                                "formula": "家族 + 系统",
                                "hook_3ch": "前3章钩子",
                                "core_loop": "核心循环",
                                "prompt": "创作Prompt",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (ai_dir / "book_analyses.json").write_text(
                json.dumps(
                    {
                        "qidian:1001": {
                            "engine": "antigravity-cloud-agent",
                            "one_liner": "云端精析定位",
                            "golden_finger": "云端金手指解析",
                            "pleasure_loop": "云端爽点循环",
                            "reader_profile": "起点核心读者",
                            "strengths": ["优势1"],
                            "risks": ["风险1"],
                            "writer_takeaway": "借鉴建议",
                        }
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            db = NovelRadarDB(td_path / "test.db")
            counts = validate_and_import(ai_dir=ai_dir, db=db)
            self.assertEqual(counts, {"daily_brief": 1, "daily_pitches": 1, "book_analyses": 1})
            self.assertEqual(db.get_daily_brief("2026-12-26")["headline"], "测试云端AI标题")
            self.assertEqual(db.get_cached_ai_analysis("qidian:1001")["one_liner"], "云端精析定位")


if __name__ == "__main__":
    unittest.main()
