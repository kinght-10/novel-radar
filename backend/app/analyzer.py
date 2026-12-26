from __future__ import annotations

import json
import math
import re
import urllib.request
from collections import Counter, defaultdict
from itertools import combinations
from typing import Any

from .config import LLM_API_KEY, LLM_BASE_URL, LLM_MODEL, PLATFORMS, STANDARD_GENRES

# Domain-curated male webnovel trope / golden-finger taxonomy
TROPE_RULES: list[tuple[str, str, list[str]]] = [
    ("系统流", "金手指", ["系统", "面板", "属性", "加点", "熟练度", "任务", "签到", "打卡", "词条", "天赋树"]),
    ("家族群像", "结构", ["家族", "仙族", "宗族", "世家", "老祖", "宗门", "传道", "群像", "香火"]),
    ("长生苟道", "流派", ["长生", "苟", "稳健", "熬死", "寿元", "幕后", "低调", "不死", "万年"]),
    ("诡异规则", "题材", ["诡异", "规则", "怪谈", "惊悚", "恐怖", "邪祟", "诡", "克苏鲁", "民俗", "丧尸", "永夜"]),
    ("无限副本", "结构", ["副本", "无限流", "游戏入侵", "惊悚游戏", "求生游戏", "轮回", "通关", "玩家"]),
    ("重生逆袭", "开篇", ["重生", "回到", "重活", "前世", "逆袭", "悔婚", "退婚", "翻身"]),
    ("离婚反杀", "开篇", ["离婚", "净身出户", "前妻", "换亲", "出狱", "后悔", "全家慌", "火葬场"]),
    ("穿越历史", "题材", ["大明", "大唐", "大宋", "秦始皇", "三国", "汉末", "洪武", "知青", "197", "198", "年代", "世子", "朝堂", "造反"]),
    ("高武进化", "体系", ["高武", "武神", "武道", "气血", "宗师", "肉身", "霸体", "拳", "进化", "觉醒"]),
    ("灵气复苏", "世界观", ["灵气复苏", "异能", "妖魔", "现代社会", "渡劫", "都市修真", "修仙", "炼炁"]),
    ("领主种田", "流派", ["领主", "领地", "种田", "基建", "屯粮", "开荒", "发展", "经营", "暴富", "县城"]),
    ("聊天群诸天", "金手指", ["聊天群", "诸天", "万界", "双穿", "两界", "次元", "位面"]),
    ("二次元衍生", "题材", ["方舟", "咒回", "奥特", "贝利亚", "海贼", "火影", "漫威", "原神", "崩坏", "乐队", "轻小说", "同人", "星穹"]),
    ("无敌爽文", "节奏", ["无敌", "开局", "满级", "秒杀", "碾压", "神帝", "至尊", "龙婿", "战神", "镇压", "出重拳"]),
    ("神医鉴宝", "金手指", ["神医", "医武", "神农鼎", "丹", "炼丹", "透视", "鉴宝", "捡漏", "奇术"]),
    ("剑道修仙", "体系", ["剑仙", "剑尊", "剑道", "飞剑", "剑修", "仙门", "渡劫", "问道", "凡人"]),
    ("御兽召唤", "金手指", ["神宠", "御兽", "契约", "召唤", "魔兽", "怪兽", "卡牌"]),
    ("反套路轻喜", "风格", ["反派", "沙雕", "乐子", "搞笑", "佛系", "抽象", "不正经", "吐槽", "摆烂", "多女主"]),
    ("末日寒潮", "世界观", ["末日", "末世", "寒潮", "冰河", "废土", "灾变", "丧尸", "求生"]),
    ("学霸黑科技", "金手指", ["学霸", "黑科技", "科研", "芯片", "光刻", "机甲", "星际", "文明"]),
]

TROPE_CATEGORY_MAP = {name: cat for name, cat, _ in TROPE_RULES}


def _call_llm_json(prompt: str, timeout: int = 25) -> dict[str, Any]:
    payload = json.dumps(
        {
            "model": LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{LLM_BASE_URL}/chat/completions",
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {LLM_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["choices"][0]["message"]["content"])


def extract_ai_tags(book: dict[str, Any]) -> list[str]:
    """Extract normalized male-webnovel tropes and hooks from title, tags, and abstract."""
    corpus = " ".join(
        [
            str(book.get("title", "")),
            str(book.get("raw_category", "")),
            str(book.get("sub_category", "")),
            " ".join(book.get("tags", []) or []),
            str(book.get("abstract", "")),
        ]
    )
    matched: list[str] = []
    for trope_name, _, keywords in TROPE_RULES:
        if any(kw in corpus for kw in keywords):
            matched.append(trope_name)
    if not matched:
        genre = book.get("genre") or "玄幻奇幻"
        fallback_map = {
            "仙侠武侠": ["剑道修仙"],
            "都市现言": ["领主种田"],
            "历史军事": ["穿越历史"],
            "科幻末世": ["末日寒潮"],
            "悬疑灵异": ["诡异规则"],
            "轻小说衍生": ["二次元衍生"],
            "游戏体育": ["无限副本"],
        }
        matched.extend(fallback_map.get(genre, ["高武进化"]))
    return matched[:5]


def compute_book_scores(
    book: dict[str, Any],
    *,
    genre_share: float,
    board_count: int,
    rank_pos: int,
    is_new_board: bool,
    ai_tags: list[str],
) -> dict[str, Any]:
    """Compute transparent 5-dimensional AI radar scores for a book."""
    title = book.get("title", "")
    abstract = book.get("abstract", "")
    word_num = float(book.get("word_count_num") or 0)
    heat_val = float(book.get("heat_value") or 0)

    rank_factor = max(0.0, 1.0 - (rank_pos - 1) / 40.0)
    market_heat = min(99, round(58 + genre_share * 90 + rank_factor * 26 + min(board_count - 1, 2) * 5))

    hook_pts = 56
    if any(ch in title for ch in ["：", ":", "？", "！", "，"]):
        hook_pts += 11
    if re.search(r"开局|重生|系统|离婚|穿越|苟|无敌|觉醒|降临|曝光|聊天群|规则", title + abstract[:60]):
        hook_pts += 12
    if re.search(r"\d+", title + abstract[:120]):
        hook_pts += 6
    if len(abstract) >= 60:
        hook_pts += 7
    elif len(abstract) >= 20:
        hook_pts += 4
    hook_pts += min(len(ai_tags), 3) * 3
    hook_strength = min(98, hook_pts)

    broad_tropes = {"系统流", "无敌爽文", "重生逆袭", "高武进化", "灵气复苏", "穿越历史", "离婚反杀", "领主种田"}
    overlap = len(set(ai_tags) & broad_tropes)
    audience_reach = min(
        97,
        round(62 + overlap * 8 + (6 if book.get("platform") in ("fanqie", "qidian", "qimao") else 2) + rank_factor * 12),
    )

    ser_pts = 60
    if word_num >= 1_500_000:
        ser_pts += 22
    elif word_num >= 500_000:
        ser_pts += 16
    elif word_num >= 150_000:
        ser_pts += 10
    elif is_new_board:
        ser_pts += 14
    if set(ai_tags) & {"家族群像", "长生苟道", "领主种田", "剑道修仙", "聊天群诸天", "学霸黑科技"}:
        ser_pts += 10
    serialization_potential = min(98, ser_pts)

    heat_bonus = min(14, round(math.log10(max(heat_val, 10)) * 2.1)) if heat_val > 0 else 6
    commercial_index = min(99, round(54 + rank_factor * 26 + min(board_count - 1, 3) * 6 + heat_bonus))

    overall = round(
        market_heat * 0.22
        + hook_strength * 0.22
        + audience_reach * 0.18
        + serialization_potential * 0.16
        + commercial_index * 0.22,
        1,
    )
    return {
        "overall": overall,
        "dimensions": {
            "market_heat": int(market_heat),
            "hook_strength": int(hook_strength),
            "audience_reach": int(audience_reach),
            "serialization_potential": int(serialization_potential),
            "commercial_index": int(commercial_index),
        },
    }


def _infer_golden_finger(title: str, abstract: str, ai_tags: list[str]) -> str:
    text = f"{title} {abstract}"
    if "铜镜" in text or "宝镜" in text:
        return "器物传承型外挂（残破铜镜/至宝引导家族崛起，弱化个人无脑开挂，强化代际接力）"
    if "系统" in text or "面板" in text or "词条" in text:
        return "量化反馈系统/面板词条（即时正反馈明确，数值与阶段升级可视化极强）"
    if "聊天群" in text or "诸天" in text or "两界" in text or "双穿" in text:
        return "跨界信息差/资源套利外挂（利用两界或次元信息差实现降维打击与高频爽点）"
    if "神农鼎" in text or "小鼎" in text or "神医" in text:
        return "传承器物+医武双绝设定（开局具备解决危机与打脸的双重功能性手段）"
    if "副本" in text or "游戏" in text or "提示" in text:
        return "规则洞察/未来提示型金手指（在高压死亡规则中握有唯一信息优势，悬念与爽感兼备）"
    if "重生" in text or "197" in text or "198" in text or "洪武" in text or "大明" in text:
        return "先知记忆+时代红利外挂（借历史/未来走势提前布局，节奏紧凑、代入感高）"
    if "无敌" in text or "满级" in text or "神通骨" in text or "霸体" in text:
        return "顶级天赋/血脉体质型金手指（起点高、上限深，适合大世界观逐层破局）"
    return f"以「{' + '.join(ai_tags[:2])}」为核心驱动的差异化人设与处境反差"


def _infer_pleasure_loop(platform: str, ai_tags: list[str], genre: str) -> str:
    if platform == "fanqie":
        return "「开篇3秒抛出核心反差 → 金手指即时兑现 → 高频小高潮打脸/获利 → 脑洞升级换地图」快节奏免费读循环"
    if platform == "qimao":
        return "「极致压抑/退婚离婚开局 → 亮出隐藏底牌强势反杀 → 收获情绪认可与资源 → 逐级攀升权势阶梯」强情绪爽感循环"
    if platform == "ciweimao":
        return "「高浓度梗文化/原作名场面重构 → 主角脑洞破局引发角色反差反应 → 社区二创讨论反哺追更」轻小说互动循环"
    if "家族群像" in ai_tags:
        return "「底层求生立族 → 关键资源争夺与牺牲 → 几代人接力破局 → 宗族跃迁与格局升维」长线史诗追读循环"
    if genre in ("仙侠武侠", "玄幻奇幻"):
        return "「境界压制/危机伏笔 → 机缘破境或智斗反制 → 阵营势力洗牌 → 更高维世界观展开」经典男频升级循环"
    return "「现实痛点切入 → 独特视角/能力破局 → 连续阶段性爽点兑现 → 主线悬念牵引」复合追更循环"


def analyze_book_heuristic(
    book: dict[str, Any],
    *,
    scores: dict[str, Any],
    ai_tags: list[str],
    boards_on: list[str],
    comparables: list[dict[str, Any]],
) -> dict[str, Any]:
    platform_name = next((p["name"] for p in PLATFORMS if p["key"] == book["platform"]), book["platform"])
    genre = book.get("genre") or "男频"
    title = book.get("title", "")
    abstract = book.get("abstract", "")
    word_text = book.get("word_count_text") or "连载更新中"

    golden_finger = _infer_golden_finger(title, abstract, ai_tags)
    pleasure_loop = _infer_pleasure_loop(book["platform"], ai_tags, genre)

    tag_str = " / ".join(ai_tags[:3])
    one_liner = (
        f"《{title}》定位{platform_name}「{genre}」赛道的【{tag_str}】热门标的，"
        f"当前综合雷达分 {scores['overall']}，以高辨识度开篇钩子切入核心男频读者的情绪痛点。"
    )

    audience_map = {
        "qidian": "偏好扎实世界观、人物智商在线、愿意长期付费追更的中重度男频核心读者",
        "fanqie": "追求开篇即高能、脑洞新奇、碎片化阅读即时爽感强的年轻向免费男频用户",
        "qimao": "注重强情绪冲突、直给爽点、反转解气与高频稳定更新的大众男频受众",
        "zongheng": "偏爱传统热血玄幻、剑道升级、杀伐果断与宏大江湖格局的资深老白读者",
        "ciweimao": "熟悉二次元动漫/游戏世界观、喜欢玩梗吐槽与角色互动的 Z 世代轻小说读者",
    }

    strengths = [
        f"赛道契合度高：精准命中{platform_name}当下高景气标签「{'、'.join(ai_tags[:2])}」",
        f"榜单势能突出：已进入「{'、'.join(boards_on[:3])}」，具备稳定的自然流量池与推荐转化",
    ]
    if scores["dimensions"]["hook_strength"] >= 80:
        strengths.append("书名与简介信息密度高，具备较强的点击转化率与前三章留存基础")
    if float(book.get("word_count_num") or 0) >= 800_000:
        strengths.append(f"体量已达 {word_text}，验证了题材的长线承重能力与核心读者粘性")

    risks = []
    if 0 < float(book.get("word_count_num") or 0) < 200_000:
        risks.append("目前处于前期冲榜阶段，中后期需警惕设定膨胀与爽点重复导致的留存回落")
    else:
        risks.append("同赛道头部竞争激烈，跟风创作时需避免核心金手指同质化，建议做微创新融合")
    if not abstract or len(abstract) < 35:
        risks.append("公开简介信息偏少，建议直接粘贴前 3 章正文至下方拆书器检验开篇节奏与人设张力")

    writer_takeaway = (
        f"若对标《{title}》切入创作，建议保留其「{ai_tags[0]}」的底层爽感引擎，"
        f"并在开篇前 3000 字用「强处境反差 + 具象金手指首次兑现」建立记忆点，"
        f"同时叠加一个蓝海次级标签形成差异化辨识度。"
    )

    return {
        "engine": "radar-heuristic-v2",
        "one_liner": one_liner,
        "golden_finger": golden_finger,
        "pleasure_loop": pleasure_loop,
        "reader_profile": audience_map.get(book["platform"], "主流男频网文核心读者群"),
        "ai_tags": ai_tags,
        "scores": scores,
        "strengths": strengths,
        "risks": risks,
        "writer_takeaway": writer_takeaway,
        "comparables": comparables[:4],
    }


def analyze_book_with_llm(book: dict[str, Any], base_analysis: dict[str, Any]) -> dict[str, Any]:
    if not LLM_API_KEY:
        return base_analysis
    prompt = (
        "你是资深中国男频网文主编与数据拆书专家。请根据以下热榜小说信息输出严格 JSON（不要 markdown 代码块），字段包括："
        "one_liner(一句话市场定位), golden_finger(核心金手指/设定机制), pleasure_loop(爽点循环拆解), "
        "reader_profile(目标读者画像), strengths(数组,3条优势), risks(数组,2条风险/避坑), writer_takeaway(给网文作者的借鉴建议)。\n"
        f"书名：{book.get('title')}\n作者：{book.get('author')}\n平台：{book.get('platform')}\n"
        f"分类：{book.get('raw_category')}/{book.get('sub_category')}\n字数：{book.get('word_count_text')}\n"
        f"标签：{', '.join(base_analysis.get('ai_tags', []))}\n简介：{book.get('abstract', '')[:500]}"
    )
    parsed = _call_llm_json(prompt)
    merged = {**base_analysis}
    for k in ("one_liner", "golden_finger", "pleasure_loop", "reader_profile", "strengths", "risks", "writer_takeaway"):
        if parsed.get(k):
            merged[k] = parsed[k]
    merged["engine"] = f"llm:{LLM_MODEL}"
    return merged


def compute_blue_ocean_combos(books_list: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Compute Tag Co-Occurrence & Blue-Ocean Niche Index:
    High average AI score & strong average rank with relatively low supply (2..12 books)
    reveals emerging high-opportunity trope combinations.
    """
    pair_books: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for b in books_list:
        tags = sorted(set(b.get("ai_tags") or []))
        if len(tags) < 2:
            continue
        for a, c in combinations(tags, 2):
            pair_books[(a, c)].append(b)

    combos: list[dict[str, Any]] = []
    for (ta, tb), blist in pair_books.items():
        cnt = len(blist)
        if cnt < 2:
            continue
        avg_score = round(sum(b["ai_score"] for b in blist) / cnt, 1)
        avg_rank = round(sum(b["rank_pos"] for b in blist) / cnt, 1)
        plat_counter = Counter(b["platform_short"] for b in blist)
        genre_counter = Counter(b["genre"] for b in blist)
        top_plat = plat_counter.most_common(1)[0][0]
        top_genre = genre_counter.most_common(1)[0][0]

        # Scarcity sweet spot: 2-8 books scores highest scarcity bonus; >15 becomes red-ocean
        if cnt <= 4:
            scarcity_bonus = 14
            competition = "低供给蓝海"
        elif cnt <= 9:
            scarcity_bonus = 9
            competition = "成长期风口"
        elif cnt <= 16:
            scarcity_bonus = 3
            competition = "热门主赛道"
        else:
            scarcity_bonus = -4
            competition = "高竞争红海"

        rank_bonus = max(0.0, 14.0 - avg_rank * 0.45)
        blue_ocean_index = min(99, max(55, round(avg_score * 0.72 + scarcity_bonus + rank_bonus)))

        sorted_b = sorted(blist, key=lambda x: (-x["ai_score"], x["rank_pos"]))
        combos.append(
            {
                "pair": f"{ta} + {tb}",
                "tags": [ta, tb],
                "supply_count": cnt,
                "avg_ai_score": avg_score,
                "avg_rank": avg_rank,
                "blue_ocean_index": blue_ocean_index,
                "competition_label": competition,
                "dominant_platform": top_plat,
                "dominant_genre": top_genre,
                "benchmarks": [
                    {
                        "book_uid": b["book_uid"],
                        "title": b["title"],
                        "platform_short": b["platform_short"],
                        "rank_pos": b["rank_pos"],
                        "ai_score": b["ai_score"],
                    }
                    for b in sorted_b[:3]
                ],
            }
        )

    combos.sort(key=lambda x: (-x["blue_ocean_index"], -x["avg_ai_score"], x["supply_count"]))
    return combos[:12]


def generate_ai_pitches(
    books_list: list[dict[str, Any]],
    trope_radar: list[dict[str, Any]],
    blue_ocean_combos: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Dynamically synthesize 6 daily male-webnovel story pitches directly from today's
    live Blue-Ocean tag combinations and top benchmark books.
    """
    hook_blueprints = {
        "诡异规则": "第1章全员卷入致命规则异常事件，主角意外看穿规则条款漏洞；第2章反向利用条款收编/反制首个高危诡异；第3章建立安全据点并揭露更高维规则棋局。",
        "家族群像": "第1章边陲微末家族濒临覆灭，主角携残破传承至宝唤醒初代子弟灵根；第2章借信息差反杀上门逼债的恶势力保住祖地；第3章立下百年兴族大计，多代人命运线展开。",
        "系统流": "第1章底层开局遭遇极端困境，绑定具象化可量化系统面板；第2章完成首个反常规任务实现属性暴涨并当场打脸反派；第3章解锁隐藏词条，拉开与同龄人的维度差距。",
        "穿越历史": "第1章穿越至风云激荡的历史/年代关键节点，手握现代工业或先知视野；第2章用低成本高价值物资破局解决生存危机并收服核心班底；第3章搅动地方格局，埋下改写历史主线。",
        "离婚反杀": "第1章多年隐忍付出却遭背刺离婚/退婚，主角干脆签字转身亮出真实底牌；第2章前妻/旧家族靠山当晚崩塌、顶级权贵登门求助；第3章主角踏入更高层次舞台，开启强势逆袭。",
        "聊天群诸天": "第1章主角意外接入跨次元聊天群/两界通道，手握全知剧本与资源套利权；第2章精准剧透并指点群友改写必死名场面，引发集体震撼与脑补；第3章收获跨界馈赠实力跃升。",
        "领主种田": "第1章接手荒芜边陲领地/濒危产业，面临外敌与资源双重绝境；第2章凭核心外挂打通第一条高收益基建循环；第3章领地初成规模并击退试探强敌，开启滚雪球式扩张。",
        "高武进化": "第1章气血/天赋检测垫底遭轻视，绝境中觉醒突破上限的进化机制；第2章越阶反杀强敌震惊全场，夺得核心修炼资源；第3章高武学院/异界战场大门敞开，战力体系全面升级。",
        "二次元衍生": "第1章穿入热门二次元世界成为边缘人物，携带打破原作悲剧的独特机制；第2章在经典名场面当场截胡/整活，引发高人气角色剧烈反差；第3章撬动主线剧情，高密度梗与燃点并行。",
        "剑道修仙": "第1章凡尘微末问剑求生，于绝境顿悟无上剑意或得古剑残魂；第2章宗门小比/生死斗一剑破万法震动四方；第3章引出上古剑道隐秘与庞大修真势力博弈。",
    }

    loop_by_plat = {
        "起点": "扎实世界观铺陈 → 阶段性智斗破局 → 势力/境界大跃迁 → 伏笔回收拉高格局",
        "番茄": "3秒抛出核心反差 → 金手指即时兑现 → 高频打脸/暴富小高潮 → 脑洞升级换新地图",
        "七猫": "极致情绪蓄力 → 隐藏身份/底牌逐层曝光 → 强势反转解气 → 权势与实力持续攀升",
        "纵横": "热血困境磨砺 → 绝境悟道破境 → 杀伐果断平强敌 → 江湖/大世界逐层展开",
        "刺猬猫": "原作名场面重构 → 骚操作引发角色迪化脑补 → 高频玩梗互动 → 跨世界联动高燃收束",
    }

    pitches: list[dict[str, Any]] = []
    used_pairs: set[str] = set()
    hot_tags_str = "、".join(t["tag"] for t in trope_radar[:5])

    # Prioritize diverse dominant platforms & genres across top blue-ocean combos
    candidates = sorted(
        blue_ocean_combos,
        key=lambda c: (-c["blue_ocean_index"], c["supply_count"]),
    )

    seen_platforms: Counter[str] = Counter()
    chosen_combos: list[dict[str, Any]] = []
    for c in candidates:
        if seen_platforms[c["dominant_platform"]] >= 2 and len(candidates) > 6:
            continue
        chosen_combos.append(c)
        seen_platforms[c["dominant_platform"]] += 1
        if len(chosen_combos) >= 6:
            break
    if len(chosen_combos) < 6:
        for c in candidates:
            if c not in chosen_combos:
                chosen_combos.append(c)
            if len(chosen_combos) >= 6:
                break

    for idx, combo in enumerate(chosen_combos, start=1):
        t1, t2 = combo["tags"]
        pair_key = combo["pair"]
        if pair_key in used_pairs:
            continue
        used_pairs.add(pair_key)

        plat_short = combo["dominant_platform"]
        genre = combo["dominant_genre"]
        # Pick a third complementary rising tag for differentiation
        third_tag = next(
            (t["tag"] for t in trope_radar if t["tag"] not in (t1, t2) and t["tag_type"] in ("风格", "节奏", "流派")),
            "反套路轻喜",
        )
        formula = f"{t1} + {t2}（微创新叠加：{third_tag}）"
        title = f"【{combo['competition_label']}】{genre}新切口：「{t1}」×「{t2}」反差破局"

        hook = hook_blueprints.get(t1) or hook_blueprints.get(t2) or (
            f"第1章用高反差生存危机切入{genre}世界，主角立刻激活「{t1}」底层机制；"
            f"第2章借「{t2}」打出第一波预期违背与高能反杀；第3章抛出更大世界观悬念锁定追读。"
        )
        core_loop = loop_by_plat.get(plat_short, "现实/危机痛点切入 → 金手指破局 → 连续阶段性爽点兑现 → 主线悬念升维")
        risk_note = (
            f"当前该组合全网仅 {combo['supply_count']} 本在榜（均分 {combo['avg_ai_score']}），属于「{combo['competition_label']}」；"
            f"创作时需在前 3 万字立住「{t1}」与「{t2}」的强绑定规则，避免两条设定割裂。"
        )

        benchmarks = combo["benchmarks"][:3]
        bench_names = "、".join(f"《{b['title']}》" for b in benchmarks)
        prompt = (
            f"请作为资深男频网文主编，结合今日实况榜单蓝海组合【{t1} × {t2}】（在榜 {combo['supply_count']} 本，AI均分 {combo['avg_ai_score']}，"
            f"全网最热风向：{hot_tags_str}）及对标热书{bench_names}，围绕目标平台【{plat_short} · {genre}】策划一部原创爆款：\n"
            f"融合公式：{formula}\n"
            f"请输出：1）5个高点击书名与150字爆款简介；2）主角人设与金手指三级成长规则及代价约束；"
            f"3）黄金前三章逐章细纲（含章末断章钩子）；4）前10万字核心爽点节奏表。"
        )

        pitches.append(
            {
                "id": f"dynamic-pitch-{idx}",
                "title": title,
                "target_platform": f"{plat_short} · {genre}",
                "opportunity_score": combo["blue_ocean_index"],
                "competition_label": combo["competition_label"],
                "supply_count": combo["supply_count"],
                "formula": formula,
                "tags": [t1, t2, third_tag],
                "hook_3ch": hook,
                "core_loop": core_loop,
                "risk_note": risk_note,
                "benchmarks": benchmarks,
                "prompt": prompt,
            }
        )

    return pitches


def synthesize_daily_ai_brief(
    snapshot_date: str,
    kpis: dict[str, Any],
    insights: dict[str, Any],
    *,
    use_llm: bool = False,
) -> dict[str, Any]:
    """Synthesize daily editorial radar headline & takeaways (heuristic by default, optional 1-call LLM upgrade)."""
    top_genres = insights.get("genre_distribution", [])[:3]
    top_tropes = insights.get("trope_radar", [])[:4]
    top_blue = insights.get("blue_ocean_combos", [])[:3]
    doms = insights.get("cross_board_dominators", [])[:3]

    g_str = "、".join(f"{g['genre']}({g['share']}%)" for g in top_genres)
    t_str = "、".join(t["tag"] for t in top_tropes)
    b_str = "、".join(f"「{c['pair']}」(机会分{c['blue_ocean_index']})" for c in top_blue)
    d_str = "、".join(f"《{d['title']}》" for d in doms)

    brief = {
        "engine": "radar-heuristic-v2",
        "snapshot_date": snapshot_date,
        "headline": f"{snapshot_date} 男频大盘：{top_genres[0]['genre'] if top_genres else '玄幻'}领跑，蓝海聚焦{top_blue[0]['pair'] if top_blue else '跨标签融合'}",
        "market_pulse": (
            f"今日共追踪 {kpis['active_platforms']} 大男频平台 {kpis['total_books']} 本去重在榜热书（{kpis['total_entries']} 条实况记录）。"
            f"题材前三为 {g_str}；高频核心卖点集中在 {t_str}。"
        ),
        "opportunity_call": (
            f"数据共现雷达识别出今日高性价比蓝海切口：{b_str} —— 在榜供给相对稀缺但均分与排位表现强劲，适合作为新书差异化开篇方向。"
        ),
        "benchmark_watch": f"今日多榜霸屏焦点书：{d_str}，建议打开单书拆解抽屉研究其开篇钩子与留存循环。" if d_str else "持续每日采集后将高亮连续霸屏焦点作品。",
    }

    if use_llm and LLM_API_KEY:
        try:
            prompt = (
                "你是顶级中国男频网文行业首席分析师。请根据以下今日五大男频平台真实榜单汇总数据，输出严格 JSON（不含 markdown 代码块），包含："
                "headline(25字内今日市场标题), market_pulse(80字内大盘脉搏总结), opportunity_call(90字内创作者蓝海入局建议), benchmark_watch(70字内焦点热书拆解观察)。\n"
                f"日期：{snapshot_date}\n总去重书数：{kpis['total_books']}，记录数：{kpis['total_entries']}\n"
                f"题材前三：{g_str}\n高频标签：{t_str}\n蓝海组合：{b_str}\n霸屏焦点：{d_str}"
            )
            parsed = _call_llm_json(prompt)
            for k in ("headline", "market_pulse", "opportunity_call", "benchmark_watch"):
                if parsed.get(k):
                    brief[k] = parsed[k]
            brief["engine"] = f"llm:{LLM_MODEL}"
        except Exception:
            pass
    return brief


def analyze_chapter_sample(
    text: str,
    book_context: dict[str, Any] | None = None,
    *,
    use_llm: bool = False,
) -> dict[str, Any]:
    """
    Golden 3-Chapter Webnovel Opening Text Analyzer (粘贴前3章正文深拆).
    Computes quantitative pacing, readability, dialogue ratio, hook timing,
    golden-finger reveal point, and cliffhanger strength + actionable rewrite tips.
    """
    raw = (text or "").strip()
    clean = re.sub(r"\r\n?", "\n", raw)
    total_chars = len(re.sub(r"\s+", "", clean))
    paragraphs = [p.strip() for p in clean.split("\n") if p.strip()]
    para_count = max(len(paragraphs), 1)
    avg_para_chars = round(total_chars / para_count, 1)

    # Detect chapter headers
    chap_matches = list(re.finditer(r"(?:^|\n)\s*第[一二三四五六七八九十百千0-9]+[章回节].*", clean))
    chapter_count = max(len(chap_matches), 1)

    # Dialogue ratio (Chinese quotes “...” / 「...」 / "...")
    dialogue_spans = re.findall(r"[“「\"]([^”」\"\n]{2,300})[”」\"]", clean)
    dialogue_chars = sum(len(s) for s in dialogue_spans)
    dialogue_ratio = round((dialogue_chars / max(total_chars, 1)) * 100, 1)

    # Opening conflict density in first 300 / 1000 / 3000 chars
    compact = re.sub(r"\s+", "", clean)
    conflict_re = re.compile(r"杀|死|血|退婚|离婚|羞辱|滚|跪|危机|绝境|倒计时|追杀|冷笑|怒|崩溃|爆发|惨|灭门|债|警告|诡异|怪物|异变|审判")
    gf_re = re.compile(r"系统|面板|提示|叮|属性|词条|铜镜|宝鼎|觉醒|天赋|空间|聊天群|记忆|重生|金手指|熟练度|签到|神通|血脉|绑定")
    payoff_re = re.compile(r"震惊|骇然|不可能|倒吸|跪下|秒杀|反杀|碾压|暴涨|突破|大喜|爽|赚|打脸|愣住|骇|颤抖")
    cliff_re = re.compile(r"就在此时|忽然|猛地|门外|身后|低语|冷光|声音响起|瞳孔骤缩|竟然是|明天|倒计时|还没结束|……|？！|\?!")

    first_300 = compact[:300]
    first_1000 = compact[:1000]
    first_3000 = compact[:3000]

    hook_300_hits = len(conflict_re.findall(first_300))
    hook_1000_hits = len(conflict_re.findall(first_1000))
    payoff_hits = len(payoff_re.findall(compact))

    # Locate golden-finger first appearance char position
    m_gf = gf_re.search(compact)
    gf_pos = m_gf.start() if m_gf else -1
    gf_keyword = m_gf.group(0) if m_gf else ""
    if gf_pos == -1:
        gf_verdict = "未在样章中检测到显性金手指/核心异能触发词（若走写实/慢热流需靠极强情绪冲突托底）"
        gf_score = 58
    elif gf_pos <= 1200:
        gf_verdict = f"约第 {gf_pos} 字即触发核心卖点「{gf_keyword}」—— 极速亮挂，高度契合番茄/七猫快节奏留存模型"
        gf_score = 94
    elif gf_pos <= 3000:
        gf_verdict = f"约第 {gf_pos} 字亮出核心机制「{gf_keyword}」—— 落在黄金前三章理想窗口，兼顾铺垫与期待感"
        gf_score = 88
    else:
        gf_verdict = f"第 {gf_pos} 字才出现核心机制「{gf_keyword}」—— 偏晚，建议前移至前 2500 字内避免流失免费/试读读者"
        gf_score = 68

    # Mobile readability score (ideal Chinese webnovel avg paragraph = 25-65 chars)
    if 22 <= avg_para_chars <= 65:
        readability_score = 92
        readability_verdict = f"平均段长 {avg_para_chars} 字，分段轻盈，非常适合手机端竖屏快读"
    elif avg_para_chars < 22:
        readability_score = 82
        readability_verdict = f"平均段长 {avg_para_chars} 字，短句极碎，节奏快但需避免缺乏画面沉浸感"
    elif avg_para_chars <= 100:
        readability_score = 76
        readability_verdict = f"平均段长 {avg_para_chars} 字，偏传统实体/老白风格，建议在动作与冲突处适当拆段"
    else:
        readability_score = 60
        readability_verdict = f"平均段长 {avg_para_chars} 字，大段文字偏密，移动端压迫感强，建议切分至 50 字以内"

    # Opening hook score
    hook_score = min(98, 56 + hook_300_hits * 9 + min(hook_1000_hits, 8) * 3)
    # Cliffhanger score (inspect last 250 chars of each detected chapter or tail of sample)
    tail_sample = compact[-260:]
    cliff_hits = len(cliff_re.findall(tail_sample))
    cliff_score = min(96, 60 + cliff_hits * 10 + (8 if tail_sample.endswith(("？", "！", "……", "?", "!")) else 0))
    # Pacing & tension score
    pacing_score = min(97, round(58 + min(payoff_hits, 10) * 2.5 + (14 if 18 <= dialogue_ratio <= 48 else 6)))

    overall_score = round(hook_score * 0.30 + gf_score * 0.25 + readability_score * 0.20 + cliff_score * 0.15 + pacing_score * 0.10, 1)

    style_tags: list[str] = []
    if dialogue_ratio >= 32:
        style_tags.append("强对话驱动")
    elif dialogue_ratio <= 14:
        style_tags.append("强叙述/旁白感")
    else:
        style_tags.append("叙事对话均衡")
    if avg_para_chars <= 55:
        style_tags.append("手机端快读节奏")
    if hook_300_hits >= 2:
        style_tags.append("300字极速入戏")
    if payoff_hits >= 4:
        style_tags.append("高密度情绪爽点")
    if cliff_hits >= 2:
        style_tags.append("强断章钩子")

    suggestions: list[str] = []
    if hook_300_hits == 0:
        suggestions.append("【前300字提速】开篇前 300 字缺少直接冲突或处境反差，建议删减静态背景铺垫，直接从「危机发生/羞辱现场/异变降临」切入。")
    if gf_pos == -1 or gf_pos > 3000:
        suggestions.append("【金手指前移】读者判断弃书的关键阈值在 2000–3000 字内，建议在第 1–2 章就完成金手指的首次小额兑现。")
    if avg_para_chars > 75:
        suggestions.append(f"【视觉减压】当前平均段长 {avg_para_chars} 字偏长，建议将说明性段落拆成 2–3 句短段，提升手机屏滑动流畅度。")
    if dialogue_ratio < 15:
        suggestions.append(f"【增强画面交互】当前对话占比仅 {dialogue_ratio}%，建议用人物对白替代部分心理独白与设定说明，让冲突更立体。")
    if cliff_score < 72:
        suggestions.append("【强化章末钩子】结尾张力偏平，建议在章末留下未解悬念、强敌现身或金手指异动，驱动读者点击下一章。")
    if not suggestions:
        suggestions.append("【整体节奏优秀】开篇钩子、分段节奏与金手指触发点都处于高留存区间，下一步重点打磨配角辨识度与 3 万字大高潮布局。")

    result = {
        "engine": "chapter-xray-v1",
        "overall_score": overall_score,
        "stats": {
            "total_chars": total_chars,
            "chapter_count": chapter_count,
            "para_count": para_count,
            "avg_para_chars": avg_para_chars,
            "dialogue_ratio": dialogue_ratio,
            "gf_char_pos": gf_pos,
            "gf_keyword": gf_keyword,
            "opening_conflict_hits": hook_1000_hits,
            "payoff_hits": payoff_hits,
        },
        "scores": {
            "hook_score": hook_score,
            "gf_score": gf_score,
            "readability_score": readability_score,
            "cliff_score": cliff_score,
            "pacing_score": pacing_score,
        },
        "style_tags": style_tags,
        "gf_verdict": gf_verdict,
        "readability_verdict": readability_verdict,
        "suggestions": suggestions,
    }

    if use_llm and LLM_API_KEY and total_chars >= 100:
        try:
            ctx = f"参考书名：{(book_context or {}).get('title', '用户自贴样章')}\n"
            prompt = (
                "你是起点/番茄资深男频审稿编辑，请对以下小说开篇样章做精准毒舌且可落地的拆书诊断，返回严格 JSON（不要 markdown 代码块），包含："
                "gf_verdict(金手指与核心卖点触发点评), readability_verdict(节奏与文风点评), suggestions(数组, 3-4条具体可执行的修改建议)。\n"
                f"{ctx}样章正文：\n{clean[:4500]}"
            )
            parsed = _call_llm_json(prompt)
            for k in ("gf_verdict", "readability_verdict", "suggestions"):
                if parsed.get(k):
                    result[k] = parsed[k]
            result["engine"] = f"llm:{LLM_MODEL}"
        except Exception:
            pass
    return result


def build_radar_insights(
    enriched_rows: list[dict[str, Any]],
    *,
    prev_genre_shares: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Compute cross-platform genre distribution (with 7d delta), trope radar, blue-ocean combos, matrix, dominators, dark horses, and dynamic pitches."""
    unique_books: dict[str, dict[str, Any]] = {}
    book_boards: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for row in enriched_rows:
        uid = row["book_uid"]
        book_boards[uid].append(
            {
                "platform": row["platform"],
                "board_key": row["board_key"],
                "board_name": row["board_name"],
                "rank_pos": row["rank_pos"],
                "rank_delta": row["rank_delta"],
                "delta_status": row["delta_status"],
            }
        )
        if uid not in unique_books or row["rank_pos"] < unique_books[uid]["rank_pos"]:
            unique_books[uid] = row

    books_list = list(unique_books.values())
    total_unique = max(len(books_list), 1)

    # 1. Genre Distribution + 7-day Share Delta
    genre_counts: Counter[str] = Counter()
    genre_scores: dict[str, list[float]] = defaultdict(list)
    genre_platforms: dict[str, Counter[str]] = defaultdict(Counter)
    for b in books_list:
        g = b["genre"]
        genre_counts[g] += 1
        genre_scores[g].append(b["ai_score"])
        genre_platforms[g][b["platform"]] += 1

    genre_distribution = []
    for g in STANDARD_GENRES:
        cnt = genre_counts.get(g, 0)
        if cnt == 0:
            continue
        share = round(cnt / total_unique * 100, 1)
        share_delta = round(share - prev_genre_shares[g], 1) if (prev_genre_shares and g in prev_genre_shares) else None
        top_plat = genre_platforms[g].most_common(1)[0][0]
        top_plat_name = next((p["short"] for p in PLATFORMS if p["key"] == top_plat), top_plat)
        genre_distribution.append(
            {
                "genre": g,
                "count": cnt,
                "share": share,
                "share_delta_7d": share_delta,
                "avg_ai_score": round(sum(genre_scores[g]) / cnt, 1),
                "dominant_platform": top_plat_name,
            }
        )
    genre_distribution.sort(key=lambda x: (-x["count"], -x["avg_ai_score"]))

    # 2. Trope / Golden-Finger Radar
    trope_counts: Counter[str] = Counter()
    trope_ranks: dict[str, list[int]] = defaultdict(list)
    trope_plats: dict[str, Counter[str]] = defaultdict(Counter)
    trope_samples: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for b in books_list:
        for tag in b.get("ai_tags", []):
            trope_counts[tag] += 1
            trope_ranks[tag].append(b["rank_pos"])
            trope_plats[tag][b["platform"]] += 1
            if len(trope_samples[tag]) < 3:
                trope_samples[tag].append(
                    {"book_uid": b["book_uid"], "title": b["title"], "platform_short": b["platform_short"], "rank_pos": b["rank_pos"]}
                )

    trope_radar = []
    for tag, cnt in trope_counts.most_common(16):
        avg_rank = round(sum(trope_ranks[tag]) / cnt, 1)
        top_p = trope_plats[tag].most_common(1)[0][0]
        top_p_short = next((p["short"] for p in PLATFORMS if p["key"] == top_p), top_p)
        heat_index = min(99, round(52 + (cnt / total_unique) * 180 + max(0, 18 - avg_rank) * 1.3))
        trope_radar.append(
            {
                "tag": tag,
                "tag_type": TROPE_CATEGORY_MAP.get(tag, "风向"),
                "count": cnt,
                "share": round(cnt / total_unique * 100, 1),
                "avg_rank": avg_rank,
                "heat_index": heat_index,
                "top_platform": top_p_short,
                "samples": trope_samples[tag],
            }
        )

    # 3. Blue-Ocean Tag Co-Occurrence Matrix
    blue_ocean_combos = compute_blue_ocean_combos(books_list)

    # 4. Platform x Genre Affinity Matrix (all active genres)
    top_genres = [g["genre"] for g in genre_distribution]
    platform_genre_matrix = []
    for p in PLATFORMS:
        p_books = [b for b in books_list if b["platform"] == p["key"]]
        p_total = max(len(p_books), 1)
        p_counts = Counter(b["genre"] for b in p_books)
        cells = []
        for g in top_genres:
            c = p_counts.get(g, 0)
            cells.append({"genre": g, "count": c, "pct": round(c / p_total * 100, 1)})
        platform_genre_matrix.append(
            {
                "platform": p["key"],
                "platform_name": p["name"],
                "platform_short": p["short"],
                "total_books": len(p_books),
                "cells": cells,
            }
        )

    # 5. Cross-board Dominators
    dominators = []
    for uid, boards in book_boards.items():
        if len(boards) >= 2:
            b = unique_books[uid]
            dominators.append(
                {
                    "book_uid": uid,
                    "title": b["title"],
                    "author": b["author"],
                    "platform": b["platform"],
                    "platform_short": b["platform_short"],
                    "genre": b["genre"],
                    "ai_score": b["ai_score"],
                    "ai_tags": b["ai_tags"],
                    "board_count": len(boards),
                    "boards": [x["board_name"] for x in boards],
                    "best_rank": min(x["rank_pos"] for x in boards),
                    "streak_days": b.get("streak_days", 1),
                    "heat_text": b["heat_text"],
                }
            )
    dominators.sort(key=lambda x: (-x["board_count"], x["best_rank"], -x["ai_score"]))

    # 6. Dark Horses / Movers Spotlight
    dark_horses = [
        row
        for row in enriched_rows
        if row["delta_status"] in ("up", "new") or row["signal_badge"] in ("飙升黑马", "新晋黑马", "新书领跑")
    ]
    dark_horses.sort(
        key=lambda r: (
            -(r["rank_delta"] if isinstance(r["rank_delta"], int) else 0),
            0 if r["is_new_board"] else 1,
            r["rank_pos"],
            -r["ai_score"],
        )
    )
    seen_dh: set[str] = set()
    unique_dh = []
    for row in dark_horses:
        if row["book_uid"] in seen_dh:
            continue
        seen_dh.add(row["book_uid"])
        unique_dh.append(
            {
                "book_uid": row["book_uid"],
                "title": row["title"],
                "author": row["author"],
                "platform": row["platform"],
                "platform_short": row["platform_short"],
                "board_name": row["board_name"],
                "rank_pos": row["rank_pos"],
                "rank_delta": row["rank_delta"],
                "delta_status": row["delta_status"],
                "signal_badge": row["signal_badge"],
                "genre": row["genre"],
                "heat_text": row["heat_text"],
                "ai_score": row["ai_score"],
                "ai_tags": row["ai_tags"],
            }
        )
        if len(unique_dh) >= 12:
            break

    # 7. Dynamic AI Story Pitches anchored to today's Blue-Ocean combos
    ai_pitches = generate_ai_pitches(books_list, trope_radar, blue_ocean_combos)

    return {
        "genre_distribution": genre_distribution,
        "trope_radar": trope_radar,
        "blue_ocean_combos": blue_ocean_combos,
        "platform_genre_matrix": {
            "genres": top_genres,
            "rows": platform_genre_matrix,
        },
        "cross_board_dominators": dominators[:10],
        "dark_horses": unique_dh,
        "ai_pitches": ai_pitches,
    }


def build_custom_pitch(platform: str, genre: str, tags: list[str], books_list: list[dict[str, Any]]) -> dict[str, Any]:
    plat_name = next((p["name"] for p in PLATFORMS if p["key"] == platform), "全平台男频")
    chosen_tags = [t for t in tags if t][:3] or ["系统流", "反套路轻喜"]
    formula = " + ".join(chosen_tags)
    benchmarks = []
    for b in sorted(books_list, key=lambda x: -x["ai_score"]):
        if (platform == "all" or b["platform"] == platform) and (
            b["genre"] == genre or any(t in b.get("ai_tags", []) for t in chosen_tags)
        ):
            benchmarks.append(
                {
                    "book_uid": b["book_uid"],
                    "title": b["title"],
                    "platform_short": b["platform_short"],
                    "rank_pos": b["rank_pos"],
                }
            )
        if len(benchmarks) >= 3:
            break

    bench_str = "、".join(f"《{b['title']}》" for b in benchmarks) if benchmarks else "当前热榜头部作品"
    title = f"【定制脑洞】{genre}新风口：当「{chosen_tags[0]}」撞上「{chosen_tags[-1]}」"
    hook = (
        f"第1章用高反差生存危机切入{genre}核心舞台，让主角在绝境中激活「{chosen_tags[0]}」核心机制；"
        f"第2章借「{chosen_tags[-1]}」制造预期违背与第一波高能反杀；"
        f"第3章抛出远超初始认知的更大世界观悬念，锁定次日追读留存。"
    )
    prompt = (
        f"请帮我策划一部面向【{plat_name}】的【{genre}】男频爆款小说。\n"
        f"核心融合标签：{formula}\n"
        f"市场对标热书：{bench_str}\n"
        f"请输出：1）5个高点击书名与150字简介；2）核心金手指设定与限制代价；"
        f"3）主角与首位强反派的人物小传；4）黄金前三章冲突与爽点细纲。"
    )
    return {
        "title": title,
        "target_platform": f"{plat_name} · {genre}",
        "formula": formula,
        "tags": chosen_tags,
        "hook_3ch": hook,
        "benchmarks": benchmarks,
        "prompt": prompt,
    }
