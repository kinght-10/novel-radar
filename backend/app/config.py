from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("NOVEL_RADAR_DATA_DIR", str(ROOT_DIR / "data")))
AI_DIR = Path(os.getenv("NOVEL_RADAR_AI_DIR", str(ROOT_DIR / "ai")))
DB_PATH = Path(os.getenv("NOVEL_RADAR_DB_PATH", str(DATA_DIR / "novel_radar.db")))
FRONTEND_DIR = ROOT_DIR / "frontend"

# Primary AI insights come from Antigravity Cloud Automated Tasks writing JSON to ai/.
# Optional OpenAI-compatible env vars remain supported only for local self-hosted override.
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or ""
LLM_BASE_URL = (os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"

HTTP_TIMEOUT = int(os.getenv("NOVEL_RADAR_TIMEOUT", "12"))

PLATFORMS = [
    {
        "key": "qidian",
        "name": "起点中文网",
        "short": "起点",
        "badge_color": "#D93829",
        "channel": "男频旗舰",
        "tagline": "头部精品订阅与月票风向标",
        "boards": [
            {"key": "yuepiao", "name": "月票榜", "metric_label": "月票", "is_new": False},
            {"key": "hotsales", "name": "畅销榜", "metric_label": "畅销指数", "is_new": False},
            {"key": "readindex", "name": "阅读指数榜", "metric_label": "阅读指数", "is_new": False},
            {"key": "newbook", "name": "新书榜", "metric_label": "新书热度", "is_new": True},
            {"key": "newfans", "name": "书友新锐榜", "metric_label": "新锐热度", "is_new": True},
        ],
    },
    {
        "key": "fanqie",
        "name": "番茄小说",
        "short": "番茄",
        "badge_color": "#EA580C",
        "channel": "免费男频龙头",
        "tagline": "高转化脑洞题材与海量在读趋势",
        "boards": [
            {"key": "read_hot", "name": "男频阅读总榜", "metric_label": "在读人数", "is_new": False},
            {"key": "new_hot", "name": "男频新书榜", "metric_label": "新书在读", "is_new": True},
            {"key": "brainhole", "name": "脑洞风向榜", "metric_label": "在读人数", "is_new": False},
        ],
    },
    {
        "key": "qimao",
        "name": "七猫中文网",
        "short": "七猫",
        "badge_color": "#D97706",
        "channel": "免费男频大盘",
        "tagline": "下沉市场强爽感与高频追更风向",
        "boards": [
            {"key": "hot", "name": "男频大热榜", "metric_label": "热度值", "is_new": False},
            {"key": "new", "name": "男频新书榜", "metric_label": "新书热度", "is_new": True},
            {"key": "update", "name": "更新追更榜", "metric_label": "追更热度", "is_new": False},
            {"key": "collect", "name": "男频收藏榜", "metric_label": "收藏热度", "is_new": False},
            {"key": "over", "name": "完结口碑榜", "metric_label": "完结热度", "is_new": False},
        ],
    },
    {
        "key": "zongheng",
        "name": "纵横中文网",
        "short": "纵横",
        "badge_color": "#B45309",
        "channel": "老牌男频玄幻",
        "tagline": "传统玄幻剑道与硬核热血男频",
        "boards": [
            {"key": "yuepiao", "name": "月票热榜", "metric_label": "月票", "is_new": False},
            {"key": "hotsales", "name": "24小时畅销榜", "metric_label": "畅销热度", "is_new": False},
            {"key": "newbook", "name": "男频新书榜", "metric_label": "新书热度", "is_new": True},
            {"key": "clicks", "name": "人气总榜", "metric_label": "总人气", "is_new": False},
        ],
    },
    {
        "key": "ciweimao",
        "name": "刺猬猫",
        "short": "刺猬猫",
        "badge_color": "#2563EB",
        "channel": "轻小说 / 二次元男频",
        "tagline": "二次元同人、聊天群与轻小说脑洞前哨",
        "boards": [
            {"key": "clicks", "name": "点击榜", "metric_label": "点击", "is_new": False},
            {"key": "collect", "name": "收藏榜", "metric_label": "收藏", "is_new": False},
            {"key": "recom", "name": "推荐榜", "metric_label": "推荐", "is_new": False},
            {"key": "subscribe", "name": "订阅榜", "metric_label": "订阅", "is_new": False},
        ],
    },
]

PLATFORM_MAP = {p["key"]: p for p in PLATFORMS}
BOARD_META = {
    (p["key"], b["key"]): {**b, "platform_name": p["name"], "platform_short": p["short"]}
    for p in PLATFORMS
    for b in p["boards"]
}

STANDARD_GENRES = [
    "玄幻奇幻",
    "仙侠武侠",
    "都市现言",
    "历史军事",
    "科幻末世",
    "悬疑灵异",
    "游戏体育",
    "轻小说衍生",
]


def normalize_genre(raw_cat: str, sub_cat: str = "", title: str = "", abstract: str = "") -> str:
    """Map platform-specific categories into unified male-webnovel genres."""
    text = f"{raw_cat} {sub_cat}".strip()
    rules = [
        ("轻小说衍生", ["轻小说", "衍生", "动漫", "二次元", "同人", "原生幻想", "聊天群", "方舟", "咒回", "综漫"]),
        ("仙侠武侠", ["仙侠", "修真", "修仙", "武侠", "剑道", "古典仙侠", "东方仙侠", "幻想修仙"]),
        ("玄幻奇幻", ["玄幻", "奇幻", "西方奇幻", "异世", "高武", "传统玄幻", "玄幻脑洞", "东方玄幻"]),
        ("历史军事", ["历史", "军事", "抗战", "谍战", "架空历史", "古代", "两宋", "大明", "大唐", "三国", "秦汉"]),
        ("科幻末世", ["科幻", "末世", "星际", "机甲", "诸天无限", "时空穿梭", "未来", "进化变异", "黑科技"]),
        ("悬疑灵异", ["悬疑", "灵异", "诡异", "惊悚", "侦探", "规则怪谈", "克苏鲁", "恐怖", "盗墓"]),
        ("游戏体育", ["游戏", "体育", "电竞", "网游", "虚拟网游", "篮球", "足球", "全职"]),
        ("都市现言", ["都市", "现实", "职场", "神医", "战神", "赘婿", "种田", "商战", "文娱", "年代", "日常"]),
    ]
    for genre, kws in rules:
        if any(k in text for k in kws):
            return genre
    # Fallback using title/abstract cues
    extra = f"{title} {abstract}"
    for genre, kws in rules:
        if any(k in extra for k in kws):
            return genre
    return "玄幻奇幻"
