/**
 * Dual-mode API adapter (v2):
 * - Fast lightweight initial boot (/api/dashboard?light=true or ./data/summary.json)
 * - Lazy-loaded sharded book analyses (/api/books/{uid}/analysis or ./data/books/{platform}.json)
 * - Golden 3-Chapter X-Ray Analyzer (live backend + full offline JS engine fallback)
 */
const RadarAPI = (() => {
  let runtimeMode = "unknown"; // "dynamic" | "static"
  let cachedStaticSummary = null;
  const bookShardCache = {}; // platform -> { book_uid: analysis }
  const singleAnalysisCache = {}; // book_uid -> analysis

  async function fetchDashboard(snapshotDate = "") {
    const params = new URLSearchParams({ light: "true" });
    if (snapshotDate) params.set("date", snapshotDate);

    if (runtimeMode !== "static") {
      try {
        const res = await fetch(`./api/dashboard?${params.toString()}`, { cache: "no-store" });
        if (res.ok) {
          const ct = res.headers.get("content-type") || "";
          if (ct.includes("application/json")) {
            runtimeMode = "dynamic";
            return await res.json();
          }
        }
      } catch (_) {
        // Fall back to static mode below
      }
    }

    // Static sharded mode: prefer lightweight summary.json, fallback to radar.json
    runtimeMode = "static";
    if (!cachedStaticSummary || snapshotDate) {
      const target = snapshotDate ? `./data/snapshots/${snapshotDate}.json` : "./data/summary.json";
      let res = await fetch(target, { cache: "no-store" });
      if (!res.ok && !snapshotDate) {
        res = await fetch("./data/radar.json", { cache: "no-store" });
      } else if (!res.ok && snapshotDate) {
        res = await fetch("./data/summary.json", { cache: "no-store" });
      }
      if (!res.ok) {
        throw new Error(`无法加载榜单数据 (${res.status})`);
      }
      const data = await res.json();
      if (!snapshotDate) cachedStaticSummary = data;
      return data;
    }
    return cachedStaticSummary;
  }

  async function fetchBookAnalysis(bookUid, payload) {
    if (singleAnalysisCache[bookUid]) return singleAnalysisCache[bookUid];
    if (payload?.book_analyses?.[bookUid]) {
      singleAnalysisCache[bookUid] = payload.book_analyses[bookUid];
      return singleAnalysisCache[bookUid];
    }

    if (runtimeMode === "dynamic") {
      const res = await fetch(`./api/books/${encodeURIComponent(bookUid)}/analysis`, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        singleAnalysisCache[bookUid] = data;
        return data;
      }
    }

    // Static platform shard lazy-load
    const platform = String(bookUid).split(":")[0];
    if (!bookShardCache[platform]) {
      try {
        const res = await fetch(`./data/books/${encodeURIComponent(platform)}.json`, { cache: "no-store" });
        if (res.ok) {
          bookShardCache[platform] = await res.json();
        }
      } catch (_) {
        bookShardCache[platform] = {};
      }
    }
    const fromShard = bookShardCache[platform]?.[bookUid];
    if (fromShard) {
      singleAnalysisCache[bookUid] = fromShard;
      return fromShard;
    }
    return null;
  }

  async function triggerLiveRefresh() {
    if (runtimeMode !== "dynamic") {
      return { staticMode: true };
    }
    const res = await fetch("./api/refresh", { method: "POST" });
    if (!res.ok) {
      throw new Error(`实时刷新失败 (${res.status})`);
    }
    Object.keys(singleAnalysisCache).forEach((k) => delete singleAnalysisCache[k]);
    return await res.json();
  }

  async function enhanceBookWithLLM(bookUid) {
    if (runtimeMode !== "dynamic") return null;
    const res = await fetch(`./api/books/${encodeURIComponent(bookUid)}/analyze?use_llm=true`, {
      method: "POST",
    });
    if (!res.ok) throw new Error(`大模型精析请求失败 (${res.status})`);
    const data = await res.json();
    singleAnalysisCache[bookUid] = data;
    return data;
  }

  async function analyzeChapters(text, bookUid = "", useLLM = false) {
    if (runtimeMode === "dynamic") {
      try {
        const res = await fetch("./api/chapters/analyze", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text, book_uid: bookUid, use_llm: useLLM }),
        });
        if (res.ok) return await res.json();
      } catch (_) {
        // Fallback to local JS analyzer
      }
    }
    return analyzeChaptersClient(text);
  }

  function analyzeChaptersClient(text) {
    const clean = String(text || "").replace(/\r\n?/g, "\n").trim();
    const compact = clean.replace(/\s+/g, "");
    const totalChars = compact.length;
    const paragraphs = clean.split("\n").map((s) => s.trim()).filter(Boolean);
    const paraCount = Math.max(paragraphs.length, 1);
    const avgParaChars = Math.round((totalChars / paraCount) * 10) / 10;
    const chapMatches = clean.match(/(?:^|\n)\s*第[一二三四五六七八九十百千0-9]+[章回节].*/g) || [];
    const chapterCount = Math.max(chapMatches.length, 1);

    const dialogueMatches = clean.match(/[“「"]([^”」"\n]{2,300})[”」"]/g) || [];
    const dialogueChars = dialogueMatches.reduce((acc, s) => acc + Math.max(0, s.length - 2), 0);
    const dialogueRatio = Math.round((dialogueChars / Math.max(totalChars, 1)) * 1000) / 10;

    const conflictRe = /杀|死|血|退婚|离婚|羞辱|滚|跪|危机|绝境|倒计时|追杀|冷笑|怒|崩溃|爆发|惨|灭门|债|警告|诡异|怪物|异变|审判/g;
    const gfRe = /系统|面板|提示|叮|属性|词条|铜镜|宝鼎|觉醒|天赋|空间|聊天群|记忆|重生|金手指|熟练度|签到|神通|血脉|绑定/;
    const payoffRe = /震惊|骇然|不可能|倒吸|跪下|秒杀|反杀|碾压|暴涨|突破|大喜|爽|赚|打脸|愣住|骇|颤抖/g;
    const cliffRe = /就在此时|忽然|猛地|门外|身后|低语|冷光|声音响起|瞳孔骤缩|竟然是|明天|倒计时|还没结束|……|？！|\?!/g;

    const hook300 = (compact.slice(0, 300).match(conflictRe) || []).length;
    const hook1000 = (compact.slice(0, 1000).match(conflictRe) || []).length;
    const payoffHits = (compact.match(payoffRe) || []).length;

    const mGf = gfRe.exec(compact);
    const gfPos = mGf ? mGf.index : -1;
    const gfKw = mGf ? mGf[0] : "";
    let gfVerdict = "未在样章中检测到显性金手指触发词（若走写实/慢热流需靠极强情绪冲突托底）";
    let gfScore = 58;
    if (gfPos >= 0 && gfPos <= 1200) {
      gfVerdict = `约第 ${gfPos} 字即触发核心卖点「${gfKw}」—— 极速亮挂，高度契合免费端快节奏留存模型`;
      gfScore = 94;
    } else if (gfPos > 1200 && gfPos <= 3000) {
      gfVerdict = `约第 ${gfPos} 字亮出核心机制「${gfKw}」—— 落在黄金前三章理想窗口，兼顾铺垫与期待感`;
      gfScore = 88;
    } else if (gfPos > 3000) {
      gfVerdict = `第 ${gfPos} 字才出现核心机制「${gfKw}」—— 偏晚，建议前移至前 2500 字内避免读者流失`;
      gfScore = 68;
    }

    let readScore = 76;
    let readVerdict = `平均段长 ${avgParaChars} 字，偏传统风格，建议在动作与冲突处适当拆段`;
    if (avgParaChars >= 22 && avgParaChars <= 65) {
      readScore = 92;
      readVerdict = `平均段长 ${avgParaChars} 字，分段轻盈，非常适合手机端竖屏快读`;
    } else if (avgParaChars < 22) {
      readScore = 82;
      readVerdict = `平均段长 ${avgParaChars} 字，短句极碎，节奏快但需避免画面感单薄`;
    } else if (avgParaChars > 100) {
      readScore = 60;
      readVerdict = `平均段长 ${avgParaChars} 字，大段偏密，移动端压迫感强，建议切分至 50 字以内`;
    }

    const hookScore = Math.min(98, 56 + hook300 * 9 + Math.min(hook1000, 8) * 3);
    const tail = compact.slice(-260);
    const cliffHits = (tail.match(cliffRe) || []).length;
    const cliffScore = Math.min(96, 60 + cliffHits * 10 + (/[？！?!…]$/.test(tail) ? 8 : 0));
    const pacingScore = Math.min(97, Math.round(58 + Math.min(payoffHits, 10) * 2.5 + (dialogueRatio >= 18 && dialogueRatio <= 48 ? 14 : 6)));
    const overall = Math.round((hookScore * 0.3 + gfScore * 0.25 + readScore * 0.2 + cliffScore * 0.15 + pacingScore * 0.1) * 10) / 10;

    const styleTags = [];
    if (dialogueRatio >= 32) styleTags.push("强对话驱动");
    else if (dialogueRatio <= 14) styleTags.push("强叙述/旁白感");
    else styleTags.push("叙事对话均衡");
    if (avgParaChars <= 55) styleTags.push("手机端快读节奏");
    if (hook300 >= 2) styleTags.push("300字极速入戏");
    if (payoffHits >= 4) styleTags.push("高密度情绪爽点");
    if (cliffHits >= 2) styleTags.push("强断章钩子");

    const suggestions = [];
    if (hook300 === 0) suggestions.push("【前300字提速】开篇前 300 字缺少直接冲突或处境反差，建议删减静态背景铺垫，直接从危机现场切入。");
    if (gfPos === -1 || gfPos > 3000) suggestions.push("【金手指前移】读者弃书阈值在 2000–3000 字内，建议在第 1–2 章就完成金手指的首次小额兑现。");
    if (avgParaChars > 75) suggestions.push(`【视觉减压】当前平均段长 ${avgParaChars} 字偏长，建议拆分说明段落提升手机屏滑动流畅度。`);
    if (dialogueRatio < 15) suggestions.push(`【增强画面交互】当前对话占比仅 ${dialogueRatio}%，建议用人物对白替代部分心理独白。`);
    if (cliffScore < 72) suggestions.push("【强化章末钩子】结尾张力偏平，建议留下未解悬念、强敌现身或金手指异动驱动点下一章。");
    if (!suggestions.length) suggestions.push("【整体节奏优秀】开篇钩子、分段节奏与金手指触发点均处于高留存区间，可重点打磨 3 万字大高潮。");

    return {
      engine: "chapter-xray-client-v1",
      overall_score: overall,
      stats: {
        total_chars: totalChars,
        chapter_count: chapterCount,
        para_count: paraCount,
        avg_para_chars: avgParaChars,
        dialogue_ratio: dialogueRatio,
        gf_char_pos: gfPos,
        gf_keyword: gfKw,
        opening_conflict_hits: hook1000,
        payoff_hits: payoffHits,
      },
      scores: {
        hook_score: hookScore,
        gf_score: gfScore,
        readability_score: readScore,
        cliff_score: cliffScore,
        pacing_score: pacingScore,
      },
      style_tags: styleTags,
      gf_verdict: gfVerdict,
      readability_verdict: readVerdict,
      suggestions,
    };
  }

  async function generateCustomPitch(platform, genre, tags, allEntries) {
    if (runtimeMode === "dynamic") {
      try {
        const qs = new URLSearchParams({ platform, genre, tags: (tags || []).join(",") });
        const res = await fetch(`./api/pitches/custom?${qs.toString()}`, { cache: "no-store" });
        if (res.ok) return await res.json();
      } catch (_) {
        // Fallback to client-side generator below
      }
    }
    return buildClientCustomPitch(platform, genre, tags, allEntries || []);
  }

  function buildClientCustomPitch(platform, genre, tags, entries) {
    const platNames = {
      qidian: "起点中文网",
      fanqie: "番茄小说",
      qimao: "七猫中文网",
      zongheng: "纵横中文网",
      ciweimao: "刺猬猫",
    };
    const platName = platNames[platform] || "全平台男频";
    const chosen = tags.length ? tags.slice(0, 3) : ["系统流", "反套路轻喜"];
    const formula = chosen.join(" + ");
    const seen = new Set();
    const benchmarks = [];
    const sorted = [...entries].sort((a, b) => (b.ai_score || 0) - (a.ai_score || 0));
    for (const e of sorted) {
      if (seen.has(e.book_uid)) continue;
      if ((platform === "all" || e.platform === platform) && (e.genre === genre || (e.ai_tags || []).some((t) => chosen.includes(t)))) {
        seen.add(e.book_uid);
        benchmarks.push({
          book_uid: e.book_uid,
          title: e.title,
          platform_short: e.platform_short,
          rank_pos: e.rank_pos,
        });
      }
      if (benchmarks.length >= 3) break;
    }
    const benchStr = benchmarks.length ? benchmarks.map((b) => `《${b.title}》`).join("、") : "当前头部爆款";
    return {
      title: `【定制脑洞】${genre}新风口：当「${chosen[0]}」撞上「${chosen[chosen.length - 1]}」`,
      target_platform: `${platName} · ${genre}`,
      formula,
      tags: chosen,
      hook_3ch: `第1章用高反差生存危机切入${genre}核心舞台，主角在绝境中激活「${chosen[0]}」核心机制；第2章借「${chosen[chosen.length - 1]}」制造预期违背与第一波高能反杀；第3章抛出远超初始认知的更大世界观悬念，锁定次日追读留存。`,
      benchmarks,
      prompt: `请帮我策划一部面向【${platName}】的【${genre}】男频爆款小说。\n核心融合标签：${formula}\n市场对标热书：${benchStr}\n请输出：1）5个高点击书名与150字简介；2）核心金手指设定与限制代价；3）主角与首位强反派的人物小传；4）黄金前三章冲突与爽点细纲。`,
    };
  }

  function buildMarkdownFromPayload(payload) {
    const meta = payload.meta || {};
    const kpis = payload.kpis || {};
    const ins = payload.insights || {};
    const brief = payload.daily_brief || {};
    const lines = [
      `# 炼字雷达 · 男频小说每日热书数据简报（${meta.snapshot_date || "-"}）`,
      "",
      brief.headline ? `> **${brief.headline}**\n> ${brief.market_pulse || ""}\n` : "",
      `- 覆盖活跃平台：**${kpis.active_platforms || 0}** 个（起点 / 番茄 / 七猫 / 纵横 / 刺猬猫）`,
      `- 监控在榜去重热书：**${kpis.total_books || 0}** 本（共 ${kpis.total_entries || 0} 条榜单记录）`,
      `- 今日异动/黑马：**${kpis.movers_up || 0}** 项 ｜ 新上榜：**${kpis.new_entries || 0}** ｜ 今日掉榜：**${kpis.dropped_count || 0}**`,
      `- 当日最热题材：**${kpis.top_genre || "-"}** ｜ 最热卖点标签：**${kpis.top_trope || "-"}**`,
      "",
      "## 一、热门题材风向分布",
      "",
      "| 题材 | 在榜书数 | 占比 | 7日变化 | 平均AI雷达分 | 主导平台 |",
      "|---|---:|---:|---:|---:|---|",
    ];
    (ins.genre_distribution || []).forEach((g) => {
      const d7 = g.share_delta_7d != null ? (g.share_delta_7d > 0 ? `+${g.share_delta_7d}%` : `${g.share_delta_7d}%`) : "-";
      lines.push(`| ${g.genre} | ${g.count} | ${g.share}% | ${d7} | ${g.avg_ai_score} | ${g.dominant_platform} |`);
    });
    lines.push("", "## 二、蓝海标签共现组合 Top 6", "");
    (ins.blue_ocean_combos || []).slice(0, 6).forEach((c, i) => {
      const samples = (c.benchmarks || []).slice(0, 2).map((b) => `《${b.title}》`).join("、");
      lines.push(`${i + 1}. **${c.pair}**（${c.competition_label} · 机会分 ${c.blue_ocean_index} · 仅 ${c.supply_count} 本 · 主阵地：${c.dominant_platform}）— 对标：${samples}`);
    });
    lines.push("", "## 三、多榜霸屏与高势能焦点书", "");
    (ins.cross_board_dominators || []).slice(0, 8).forEach((d) => {
      lines.push(`- **《${d.title}》**（${d.author || "签约作者"} · ${d.platform_short} · 最高第 ${d.best_rank} 名 · 连霸 ${d.streak_days || 1} 天 · AI分 ${d.ai_score}）— 登榜：${(d.boards || []).join(" / ")}`);
    });
    lines.push("", "## 四、动态 AI 爆款选题建议", "");
    (ins.ai_pitches || []).slice(0, 4).forEach((p) => {
      lines.push(`### ${p.title}（${p.target_platform} · 机会分 ${p.opportunity_score}）`);
      lines.push(`- **融合公式**：${p.formula}`);
      lines.push(`- **前三章钩子**：${p.hook_3ch}`, "");
    });
    return lines.filter((x) => x !== null).join("\n");
  }

  function exportCSVBlob(entries, filename) {
    const header = ["日期", "平台", "榜单", "排名", "日涨跌", "连霸天数", "信号标识", "书名", "作者", "标准题材", "AI标签", "状态", "字数", "实时热度", "AI雷达分", "链接"];
    const escapeCell = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
    const rows = [header.map(escapeCell).join(",")];
    entries.forEach((e) => {
      const deltaStr = e.delta_status === "new" ? "NEW" : (e.rank_delta > 0 ? `+${e.rank_delta}` : (e.rank_delta || "-"));
      rows.push(
        [
          e.snapshot_date, e.platform_name, e.board_name, e.rank_pos, deltaStr, e.streak_days || 1, e.signal_badge || "",
          e.title, e.author, e.genre, (e.ai_tags || []).join(" / "), e.status, e.word_count_text,
          e.heat_text, e.ai_score, e.book_url,
        ].map(escapeCell).join(",")
      );
    });
    const blob = new Blob(["\ufeff" + rows.join("\n")], { type: "text/csv;charset=utf-8;" });
    triggerDownload(blob, filename);
  }

  function triggerDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return {
    getMode: () => runtimeMode,
    fetchDashboard,
    fetchBookAnalysis,
    triggerLiveRefresh,
    enhanceBookWithLLM,
    analyzeChapters,
    generateCustomPitch,
    buildMarkdownFromPayload,
    exportCSVBlob,
    triggerDownload,
  };
})();
