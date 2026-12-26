/**
 * Main interactive frontend controller for 炼字雷达 v2.
 */
(() => {
  const { esc, renderSparkline, renderTrendChart, renderRadarPentagon, renderGenreDistribution } = RadarCharts;
  const WATCHLIST_KEY = "novel_radar_watchlist_v1";

  const SAMPLE_CHAPTER_TEXT = `第一章 物业费三百块，红衣厉鬼请扫码

凌晨三点零七分，整栋宏远写字楼的灯光猛地熄灭，窗外不再是城市的霓虹，而是翻涌着血雾的永夜深渊。

冰冷的机械广播在走廊炸响：“欢迎进入S级诡异副本【永夜写字楼】，存活七日即可回归。规则一：听到敲门声绝对不要应答。”

走廊里瞬间爆发出撕心裂肺的尖叫，几名年轻白领吓得浑身发抖、抱头鼠窜。

唯独坐在保安室里的陈默，皱着眉低头看了眼突然跳出来的泛黄面板。

【叮！检测到本楼已被诡异强行接管，您的「永夜物业收费系统」已激活！】
【新手任务：向第1位欠费诡异追缴三年物业费，奖励：物理超度铁棍×1、安全屋结界权限！】

“搞什么鬼，异界入侵就算了，还不交物业费？”

话音刚落，保安室铁门外响起指甲刮擦铁皮的刺耳声响，一双惨白滴血的绣花鞋缓缓停在门缝前。

隔壁躲在桌底的新人玩家脸色惨白，压低声音崩溃道：“完了！那是红衣女鬼，千万别出声，应一声就必死无疑！”

陈默却反手抄起欠费通知单，一把拉开了铁门。

红衣女鬼森冷的笑声戛然而止，连带着空气都凝固了一秒。

“姑娘，你是14楼新搬来的？”陈默亮出收款二维码，语气平静得可怕，“三年物业费加滞纳金一共三千六，微信还是支付宝？不交的话，按本楼新规则，今晚我就得把你挂到门口当保安。”

红衣女鬼瞳孔骤缩，走廊深处却忽然传来一阵更为沉重的铁链拖地声……`;

  function loadWatchlist() {
    try {
      const raw = localStorage.getItem(WATCHLIST_KEY);
      return new Set(JSON.parse(raw || "[]"));
    } catch (_) {
      return new Set();
    }
  }

  function saveWatchlist(set) {
    try {
      localStorage.setItem(WATCHLIST_KEY, JSON.stringify(Array.from(set)));
    } catch (_) {
      // ignore storage quota errors
    }
  }

  const state = {
    payload: null,
    activeView: "rankings", // rankings | radar | pitches
    platform: "all",
    board: "all",
    genre: "all",
    signal: "all", // all | starred | mover | multi | newbook
    tagFilter: "",
    search: "",
    sortBy: "rank",
    studioTags: [],
    activeBookUid: null,
    watchlist: loadWatchlist(),
    calendarYear: null,
    calendarMonth: null, // 0-indexed (0..11)
  };

  const els = {
    tabs: document.querySelectorAll(".nav-tab"),
    views: {
      rankings: document.getElementById("view-rankings"),
      radar: document.getElementById("view-radar"),
      pitches: document.getElementById("view-pitches"),
    },
    calendarPicker: document.getElementById("calendar-picker"),
    datePickerTrigger: document.getElementById("date-picker-trigger"),
    datePickerLabel: document.getElementById("date-picker-label"),
    calendarPopover: document.getElementById("calendar-popover"),
    calPrevMonth: document.getElementById("cal-prev-month"),
    calNextMonth: document.getElementById("cal-next-month"),
    calMonthTitle: document.getElementById("cal-month-title"),
    calGrid: document.getElementById("cal-grid"),
    calJumpLatest: document.getElementById("cal-jump-latest"),
    btnRefresh: document.getElementById("btn-refresh"),
    refreshLabel: document.getElementById("refresh-label"),
    btnExportToggle: document.getElementById("btn-export-toggle"),
    exportMenu: document.getElementById("export-menu"),
    btnExportMd: document.getElementById("btn-export-md"),
    btnExportCsv: document.getElementById("btn-export-csv"),
    btnExportJson: document.getElementById("btn-export-json"),
    scrapeTimeChip: document.getElementById("scrape-time-chip"),
    healthStrip: document.getElementById("platform-health-strip"),
    kpiTotalBooks: document.getElementById("kpi-total-books"),
    kpiTotalEntries: document.getElementById("kpi-total-entries"),
    kpiMovers: document.getElementById("kpi-movers"),
    kpiMoversNote: document.getElementById("kpi-movers-note"),
    kpiTopTrend: document.getElementById("kpi-top-trend"),
    kpiTopTrope: document.getElementById("kpi-top-trope"),
    kpiHistoryDays: document.getElementById("kpi-history-days"),
    kpiHistoryNote: document.getElementById("kpi-history-note"),
    dailyBriefStrip: document.getElementById("daily-brief-strip"),
    briefEngineBadge: document.getElementById("brief-engine-badge"),
    briefHeadline: document.getElementById("brief-headline"),
    briefSub: document.getElementById("brief-sub"),
    platformPills: document.getElementById("platform-pills"),
    boardRow: document.getElementById("board-row"),
    boardPills: document.getElementById("board-pills"),
    genrePills: document.getElementById("genre-pills"),
    signalFilters: document.getElementById("signal-filters"),
    btnFilterStarred: document.getElementById("btn-filter-starred"),
    searchInput: document.getElementById("search-input"),
    searchClear: document.getElementById("search-clear"),
    sortSelect: document.getElementById("sort-select"),
    activeTagBar: document.getElementById("active-tag-bar"),
    activeTagText: document.getElementById("active-tag-text"),
    clearTagBtn: document.getElementById("clear-tag-btn"),
    listSummary: document.getElementById("list-summary"),
    rankingTbody: document.getElementById("ranking-tbody"),
    genreChartContainer: document.getElementById("genre-chart-container"),
    tropeRadarList: document.getElementById("trope-radar-list"),
    blueOceanGrid: document.getElementById("blue-ocean-grid"),
    platformMatrixWrap: document.getElementById("platform-matrix-wrap"),
    dominatorsList: document.getElementById("dominators-list"),
    darkhorsesList: document.getElementById("darkhorses-list"),
    droppedList: document.getElementById("dropped-list"),
    studioPlatform: document.getElementById("studio-platform"),
    studioGenre: document.getElementById("studio-genre"),
    studioTagPicker: document.getElementById("studio-tag-picker"),
    btnGeneratePitch: document.getElementById("btn-generate-pitch"),
    customPitchOutput: document.getElementById("custom-pitch-output"),
    pitchesGrid: document.getElementById("pitches-grid"),
    standaloneChapterInput: document.getElementById("standalone-chapter-input"),
    standaloneChapterCount: document.getElementById("standalone-chapter-count"),
    btnFillSampleChapter: document.getElementById("btn-fill-sample-chapter"),
    btnRunStandaloneXray: document.getElementById("btn-run-standalone-xray"),
    standaloneXrayResult: document.getElementById("standalone-xray-result"),
    drawerBackdrop: document.getElementById("drawer-backdrop"),
    bookDrawer: document.getElementById("book-drawer"),
    drawerClose: document.getElementById("drawer-close"),
    drawerPlatformBadge: document.getElementById("drawer-platform-badge"),
    drawerBookTitle: document.getElementById("drawer-book-title"),
    drawerBody: document.getElementById("drawer-body"),
    reportModalBackdrop: document.getElementById("report-modal-backdrop"),
    reportModalClose: document.getElementById("report-modal-close"),
    reportMdContent: document.getElementById("report-md-content"),
    btnCopyMd: document.getElementById("btn-copy-md"),
    btnDownloadMd: document.getElementById("btn-download-md"),
    toast: document.getElementById("toast"),
  };

  let toastTimer = null;
  function showToast(msg) {
    els.toast.textContent = msg;
    els.toast.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => els.toast.classList.add("hidden"), 2800);
  }

  function buildFixedPrompt(p) {
    const tags = ((state.payload?.insights?.trope_radar) || []).slice(0, 5).map((t) => t.tag).join("、");
    const bench = (p.benchmarks || []).slice(0, 3).map((b) => `《${b.title}》`).join("、");
    return `请作为资深男频网文主编，基于今日实时榜风向（热门标签：${tags}）与对标热书${bench}，围绕选题《${p.title}》（目标平台：${p.target_platform}，融合公式：${p.formula}），输出：1）高转化书名3个与150字爆款简介；2）主角人设与金手指三级成长规则；3）黄金前三章逐章细纲（含章末断章钩子）；4）前10万字核心爽点节奏表。`;
  }

  async function copyText(text, okMsg = "已复制到剪贴板") {
    try {
      await navigator.clipboard.writeText(text);
      showToast(okMsg);
    } catch (_) {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(okMsg);
    }
  }

  function switchView(view) {
    state.activeView = view;
    els.tabs.forEach((btn) => btn.classList.toggle("active", btn.dataset.view === view));
    Object.entries(els.views).forEach(([k, sec]) => {
      sec.classList.toggle("hidden", k !== view);
    });
  }

  function toggleStar(bookUid) {
    if (state.watchlist.has(bookUid)) {
      state.watchlist.delete(bookUid);
      showToast("已移出星标盯盘书单");
    } else {
      state.watchlist.add(bookUid);
      showToast("已加入 ★ 星标盯盘，可在顶部一键筛选追踪");
    }
    saveWatchlist(state.watchlist);
    updateWatchlistBadges();
    renderRankingTable();
  }

  function updateWatchlistBadges() {
    const cnt = state.watchlist.size;
    if (els.btnFilterStarred) {
      els.btnFilterStarred.textContent = `★ 星标盯盘 (${cnt})`;
    }
    if (state.payload) {
      const prev = state.payload.meta?.prev_snapshot_date;
      els.kpiHistoryNote.textContent = prev
        ? `对比昨日 (${prev}) · 已星标 ${cnt} 本`
        : `已星标 ${cnt} 本竞品 · 每日自动累积曲线`;
    }
  }

  async function loadData(snapshotDate = "") {
    try {
      const data = await RadarAPI.fetchDashboard(snapshotDate);
      state.payload = data;
      if (!state.studioTags.length && data.insights?.trope_radar?.length) {
        state.studioTags = data.insights.trope_radar.slice(0, 2).map((t) => t.tag);
      }
      renderAll();
    } catch (err) {
      els.rankingTbody.innerHTML = `<tr><td colspan="7" class="empty-cell">数据加载失败：${esc(err.message)}</td></tr>`;
      showToast("加载榜单数据失败，请检查后端服务或静态快照");
    }
  }

  function renderAll() {
    renderHeaderAndKpis();
    renderFilters();
    renderRankingTable();
    renderRadarView();
    renderPitchView();
  }

  function parseIsoDateParts(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ""));
    if (!m) {
      const now = new Date();
      return { year: now.getFullYear(), month: now.getMonth(), day: now.getDate() };
    }
    return { year: Number(m[1]), month: Number(m[2]) - 1, day: Number(m[3]) };
  }

  function formatIsoDate(year, monthIndex, day) {
    return `${year}-${String(monthIndex + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  }

  function renderCalendarPicker() {
    if (!state.payload) return;
    const { meta } = state.payload;
    const activeDate = meta.snapshot_date;
    const availableList = meta.available_dates && meta.available_dates.length ? meta.available_dates : [activeDate];
    const availableSet = new Set(availableList);

    els.datePickerLabel.textContent = activeDate;

    if (state.calendarYear === null || state.calendarMonth === null) {
      const parts = parseIsoDateParts(activeDate);
      state.calendarYear = parts.year;
      state.calendarMonth = parts.month;
    }

    const year = state.calendarYear;
    const month = state.calendarMonth;
    els.calMonthTitle.textContent = `${year}年 ${month + 1}月`;

    const firstWeekday = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    const cells = [];
    for (let i = 0; i < firstWeekday; i++) {
      cells.push(`<span class="cal-day empty" aria-hidden="true"></span>`);
    }
    for (let day = 1; day <= daysInMonth; day++) {
      const iso = formatIsoDate(year, month, day);
      const hasSnapshot = availableSet.has(iso);
      const isSelected = iso === activeDate;
      if (hasSnapshot) {
        cells.push(
          `<button type="button" class="cal-day available ${isSelected ? "selected" : ""}" data-cal-date="${iso}" title="${iso}（有快照，点击切换）">${day}</button>`
        );
      } else {
        cells.push(
          `<button type="button" class="cal-day unavailable" disabled title="${iso}（无快照数据）">${day}</button>`
        );
      }
    }
    els.calGrid.innerHTML = cells.join("");
  }

  function closeCalendarPopover() {
    els.calendarPopover.classList.add("hidden");
    els.datePickerTrigger.setAttribute("aria-expanded", "false");
  }

  function renderHeaderAndKpis() {
    const { meta, kpis, platforms, daily_brief } = state.payload;
    const modeLabel = RadarAPI.getMode() === "dynamic" ? "实时后端模式" : "分片静态快照";
    const timeStr = meta.last_scrape_at ? meta.last_scrape_at.replace("T", " ").replace("Z", " UTC") : meta.snapshot_date;
    els.scrapeTimeChip.textContent = `${modeLabel} · 快照 ${meta.snapshot_date} · 更新 ${timeStr}`;
    els.refreshLabel.textContent = RadarAPI.getMode() === "static" ? "定时自动更新" : "立即刷新";

    const parts = parseIsoDateParts(meta.snapshot_date);
    state.calendarYear = parts.year;
    state.calendarMonth = parts.month;
    renderCalendarPicker();

    const health = meta.platform_health || {};
    els.healthStrip.innerHTML = (platforms || [])
      .map((p) => {
        const h = health[p.key] || { ok: false, unique_books: 0, entries: 0 };
        return `
          <button class="health-pill" data-jump-platform="${esc(p.key)}" title="点击筛选${esc(p.name)}">
            <span class="health-dot ${h.ok ? "" : "offline"}"></span>
            <strong>${esc(p.short)}</strong>
            <span>${h.unique_books} 本 / ${h.entries} 条</span>
          </button>
        `;
      })
      .join("");

    els.kpiTotalBooks.textContent = `${kpis.total_books} 本`;
    els.kpiTotalEntries.textContent = `覆盖 ${kpis.active_platforms} 大男频平台 · ${kpis.total_entries} 条实况记录`;
    els.kpiMovers.textContent = `${kpis.movers_up} 项`;
    els.kpiMoversNote.textContent = meta.prev_snapshot_date
      ? `上升 ${kpis.movers_up} · 新上榜 ${kpis.new_entries} · 掉榜 ${kpis.dropped_count || 0}`
      : "首日基准已建立 · 含新书领跑与多榜黑马";
    els.kpiTopTrend.textContent = kpis.top_genre || "-";
    els.kpiTopTrope.textContent = `第一飙升卖点：${kpis.top_trope || "-"}`;
    els.kpiHistoryDays.textContent = `${meta.history_days} 天`;
    updateWatchlistBadges();

    // Daily AI Editorial Brief Strip
    if (daily_brief && daily_brief.headline) {
      els.dailyBriefStrip.classList.remove("hidden");
      const eng = daily_brief.engine || "";
      els.briefEngineBadge.textContent = eng.startsWith("antigravity")
        ? "Antigravity 云端 AI 速递"
        : eng.startsWith("llm:")
        ? "AI 大模型每日速递"
        : "AI 每日风向速递";
      els.briefHeadline.textContent = daily_brief.headline;
      els.briefSub.textContent = `${daily_brief.market_pulse || ""} ${daily_brief.opportunity_call || ""}`;
    } else {
      els.dailyBriefStrip.classList.add("hidden");
    }
  }

  function renderFilters() {
    const { platforms, entries } = state.payload;
    const platCounts = {};
    entries.forEach((e) => {
      platCounts[e.platform] = (platCounts[e.platform] || 0) + 1;
    });
    els.platformPills.innerHTML = [
      `<button class="pill-btn ${state.platform === "all" ? "active" : ""}" data-platform="all">全部男频 <span class="pill-count">${entries.length}</span></button>`,
      ...platforms.map(
        (p) => `
          <button class="pill-btn ${state.platform === p.key ? "active" : ""}" data-platform="${esc(p.key)}">
            <span class="plat-dot" style="background:${esc(p.badge_color)}"></span>
            ${esc(p.name)}
            <span class="pill-count">${platCounts[p.key] || 0}</span>
          </button>
        `
      ),
    ].join("");

    if (state.platform === "all") {
      els.boardRow.classList.add("hidden");
    } else {
      els.boardRow.classList.remove("hidden");
      const activePlat = platforms.find((p) => p.key === state.platform);
      const boards = activePlat ? activePlat.boards : [];
      const bCounts = {};
      entries.filter((e) => e.platform === state.platform).forEach((e) => {
        bCounts[e.board_key] = (bCounts[e.board_key] || 0) + 1;
      });
      els.boardPills.innerHTML = [
        `<button class="pill-btn ${state.board === "all" ? "active" : ""}" data-board="all">全部榜单</button>`,
        ...boards.map(
          (b) => `
            <button class="pill-btn ${state.board === b.key ? "active" : ""}" data-board="${esc(b.key)}">
              ${esc(b.name)} <span class="pill-count">${bCounts[b.key] || 0}</span>
            </button>
          `
        ),
      ].join("");
    }

    const genreList = (state.payload.insights?.genre_distribution || []).map((g) => g.genre);
    els.genrePills.innerHTML = [
      `<button class="pill-btn ${state.genre === "all" ? "active" : ""}" data-genre="all">全部题材</button>`,
      ...genreList.map(
        (g) => `<button class="pill-btn ${state.genre === g ? "active" : ""}" data-genre="${esc(g)}">${esc(g)}</button>`
      ),
    ].join("");

    if (state.tagFilter) {
      els.activeTagBar.classList.remove("hidden");
      els.activeTagText.textContent = state.tagFilter;
    } else {
      els.activeTagBar.classList.add("hidden");
    }
  }

  function getFilteredEntries() {
    let list = [...(state.payload?.entries || [])];
    if (state.platform !== "all") {
      list = list.filter((e) => e.platform === state.platform);
      if (state.board !== "all") {
        list = list.filter((e) => e.board_key === state.board);
      }
    }
    if (state.genre !== "all") {
      list = list.filter((e) => e.genre === state.genre);
    }
    if (state.signal === "starred") {
      list = list.filter((e) => state.watchlist.has(e.book_uid));
    } else if (state.signal === "mover") {
      list = list.filter(
        (e) => e.delta_status === "up" || e.delta_status === "new" || ["飙升黑马", "新晋黑马", "新书领跑"].includes(e.signal_badge)
      );
    } else if (state.signal === "multi") {
      list = list.filter((e) => (e.board_count || 1) >= 2);
    } else if (state.signal === "newbook") {
      list = list.filter((e) => e.is_new_board);
    }
    if (state.tagFilter) {
      list = list.filter((e) => (e.ai_tags || []).includes(state.tagFilter));
    }
    if (state.search.trim()) {
      const q = state.search.trim().toLowerCase();
      list = list.filter((e) =>
        `${e.title} ${e.author} ${e.genre} ${e.raw_category} ${(e.ai_tags || []).join(" ")} ${e.abstract}`
          .toLowerCase()
          .includes(q)
      );
    }

    if (state.platform === "all" && state.board === "all") {
      const bestMap = new Map();
      for (const e of list) {
        const cur = bestMap.get(e.book_uid);
        if (!cur || e.rank_pos < cur.rank_pos || (e.rank_pos === cur.rank_pos && e.ai_score > cur.ai_score)) {
          bestMap.set(e.book_uid, e);
        }
      }
      list = Array.from(bestMap.values());
    }

    if (state.sortBy === "ai_score") {
      list.sort((a, b) => b.ai_score - a.ai_score || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "delta") {
      list.sort((a, b) => {
        const da = a.delta_status === "new" ? 999 : (a.rank_delta ?? -999);
        const db = b.delta_status === "new" ? 999 : (b.rank_delta ?? -999);
        return db - da || a.rank_pos - b.rank_pos;
      });
    } else if (state.sortBy === "streak") {
      list.sort((a, b) => (b.streak_days || 1) - (a.streak_days || 1) || a.rank_pos - b.rank_pos);
    } else if (state.sortBy === "heat") {
      list.sort((a, b) => (b.heat_value || 0) - (a.heat_value || 0) || a.rank_pos - b.rank_pos);
    } else {
      list.sort((a, b) => a.rank_pos - b.rank_pos || b.ai_score - a.ai_score);
    }
    return list;
  }

  function renderDeltaBadge(e) {
    if (e.delta_status === "new") return `<span class="delta-badge delta-new">NEW</span>`;
    if (e.delta_status === "up") return `<span class="delta-badge delta-up">↑ +${e.rank_delta}</span>`;
    if (e.delta_status === "down") return `<span class="delta-badge delta-down">↓ ${e.rank_delta}</span>`;
    if (e.delta_status === "same") return `<span class="delta-badge delta-flat">持平</span>`;
    return `<span class="delta-badge delta-flat">首日基准</span>`;
  }

  function isValidCover(url) {
    if (!url) return false;
    if (url.includes("5cb03bd354145bc7815a5e09d4b15cfc") || url.includes("transparent.png")) return false;
    return true;
  }

  function renderCover(url, title) {
    const ch = (title || "书").slice(0, 1);
    if (!isValidCover(url)) {
      return `<div class="book-cover"><span class="cover-fallback">${esc(ch)}</span></div>`;
    }
    return `
      <div class="book-cover">
        <img src="${esc(url)}" alt="${esc(title)}" loading="lazy" referrerpolicy="no-referrer"
          onerror="this.style.display='none';this.nextElementSibling.style.display='block';" />
        <span class="cover-fallback" style="display:none;">${esc(ch)}</span>
      </div>
    `;
  }

  function renderRankingTable() {
    const rows = getFilteredEntries();
    const scopeLabel =
      state.platform === "all"
        ? "全平台聚合去重"
        : `${(state.payload.platforms.find((p) => p.key === state.platform) || {}).name || state.platform}`;
    els.listSummary.textContent = `${scopeLabel} · 共匹配 ${rows.length} 部在榜作品`;

    if (!rows.length) {
      const msg =
        state.signal === "starred"
          ? "您还没有星标关注的竞品热书，点击任意作品右侧的 ☆ 按钮即可加入星标盯盘。"
          : "当前筛选条件下暂无匹配小说，试试放宽题材或清空搜索词。";
      els.rankingTbody.innerHTML = `<tr><td colspan="7" class="empty-cell">${msg}</td></tr>`;
      return;
    }

    els.rankingTbody.innerHTML = rows
      .map((e, idx) => {
        const displayRank = state.platform === "all" ? idx + 1 : e.rank_pos;
        const rankCls = displayRank <= 3 ? `top-${displayRank}` : "";
        const sigCls = e.signal_badge === "多榜霸屏" ? "multi" : ["飙升黑马", "新晋黑马"].includes(e.signal_badge) ? "surge" : "";
        const scoreCls = e.ai_score >= 86 ? "high" : "";
        const isStarred = state.watchlist.has(e.book_uid);
        const streakHtml = (e.streak_days || 1) >= 2 ? `<span class="streak-badge">连霸${e.streak_days}天</span>` : "";

        return `
          <tr>
            <td>
              <div class="rank-cell">
                <span class="rank-num ${rankCls}">${String(displayRank).padStart(2, "0")}</span>
                ${renderDeltaBadge(e)}
                ${streakHtml}
              </div>
            </td>
            <td>
              <div class="book-cell">
                ${renderCover(e.cover_url, e.title)}
                <div class="book-meta">
                  <div class="book-title-row">
                    <button class="book-title-btn" data-open-book="${esc(e.book_uid)}">${esc(e.title)}</button>
                    ${e.signal_badge ? `<span class="signal-tag ${sigCls}">${esc(e.signal_badge)}</span>` : ""}
                  </div>
                  <div class="book-subline">
                    <span>${esc(e.author || "平台签约作者")}</span>
                    ${e.word_count_text ? `<span>· ${esc(e.word_count_text)}</span>` : ""}
                    <span>· ${esc(e.status || "连载中")}</span>
                    ${e.board_count >= 2 ? `<span>· 在榜 ${e.board_count} 个细分榜</span>` : ""}
                  </div>
                  ${e.abstract ? `<p class="book-abstract">${esc(e.abstract)}</p>` : ""}
                  <div class="tag-row">
                    ${(e.ai_tags || [])
                      .map((t) => `<button class="trope-chip" data-filter-tag="${esc(t)}"># ${esc(t)}</button>`)
                      .join("")}
                  </div>
                </div>
              </div>
            </td>
            <td>
              <div class="plat-badge">
                <span class="plat-dot" style="background:${esc(e.platform_color)}"></span>
                ${esc(e.platform_short)}
              </div>
              <div class="board-sub">${esc(e.board_name)} #${e.rank_pos}</div>
              <span class="genre-badge">${esc(e.genre)}</span>
            </td>
            <td>
              <div class="heat-val">${esc(e.heat_text || `TOP ${e.rank_pos}`)}</div>
              <div class="heat-sub">${esc(e.metric_label || "实时热度")}</div>
            </td>
            <td>
              ${renderSparkline(e.history, e.rank_pos, e.delta_status)}
            </td>
            <td>
              <span class="score-pill ${scoreCls}">${Number(e.ai_score || 0).toFixed(1)}</span>
            </td>
            <td>
              <div class="action-cell">
                <button class="star-btn ${isStarred ? "starred" : ""}" data-star-book="${esc(e.book_uid)}" title="${isStarred ? "移出星标盯盘" : "加入星标盯盘"}" aria-label="星标关注">${isStarred ? "★" : "☆"}</button>
                <button class="btn-inspect" data-open-book="${esc(e.book_uid)}">AI 拆解</button>
                ${e.book_url ? `<a class="ext-link" href="${esc(e.book_url)}" target="_blank" rel="noopener noreferrer" title="打开原平台作品页">↗</a>` : ""}
              </div>
            </td>
          </tr>
        `;
      })
      .join("");
  }

  function renderRadarView() {
    const ins = state.payload.insights || {};

    els.genreChartContainer.innerHTML = renderGenreDistribution(ins.genre_distribution || []);

    const tropes = ins.trope_radar || [];
    const maxCnt = Math.max(...tropes.map((t) => t.count), 1);
    els.tropeRadarList.innerHTML = tropes
      .slice(0, 10)
      .map((t) => {
        const pct = Math.max(10, Math.round((t.count / maxCnt) * 100));
        const samples = (t.samples || []).map((s) => `《${s.title}》`).join("、");
        return `
          <div class="trope-row" data-jump-tag="${esc(t.tag)}" title="点击在实时热榜中筛选此卖点标签">
            <div class="trope-name-col">
              <span class="trope-name">${esc(t.tag)}</span>
              <span class="trope-type">${esc(t.tag_type)} · 主阵地 ${esc(t.top_platform)}</span>
            </div>
            <div>
              <div class="trope-bar-track"><div class="trope-bar-fill" style="width:${pct}%"></div></div>
              <div class="trope-samples">${esc(samples)}</div>
            </div>
            <div class="trope-stat">${t.count} 本<br/><span style="font-size:11px;color:#71717A;">热度 ${t.heat_index}</span></div>
          </div>
        `;
      })
      .join("");

    // Blue-Ocean Tag Co-Occurrence Cards
    const combos = ins.blue_ocean_combos || [];
    els.blueOceanGrid.innerHTML = combos
      .slice(0, 9)
      .map(
        (c) => `
          <div class="blue-card">
            <div class="blue-card-top">
              <span class="signal-tag ${c.competition_label === "低供给蓝海" ? "surge" : ""}">${esc(c.competition_label)}</span>
              <span class="pitch-score">机会 ${c.blue_ocean_index}</span>
            </div>
            <div class="blue-pair">${esc(c.pair)}</div>
            <div class="blue-meta">在榜供给 ${c.supply_count} 本 · AI均分 ${c.avg_ai_score} · 主阵地 ${esc(c.dominant_platform)} (${esc(c.dominant_genre)})</div>
            <div class="blue-bench-row">
              ${(c.benchmarks || [])
                .slice(0, 2)
                .map((b) => `<button class="bench-btn" data-open-book="${esc(b.book_uid)}">《${esc(b.title)}》</button>`)
                .join("")}
            </div>
            <div style="margin-top:auto;padding-top:4px;">
              <button class="link-btn" data-use-combo="${esc(c.tags.join(","))}" data-use-genre="${esc(c.dominant_genre)}">带入选题工坊生成方案 →</button>
            </div>
          </div>
        `
      )
      .join("") || `<div style="color:#71717A;font-size:13px;">暂无共现组合数据</div>`;

    // Platform x Genre Matrix (all 8 genres)
    const mat = ins.platform_genre_matrix || { genres: [], rows: [] };
    if (mat.genres.length && mat.rows.length) {
      els.platformMatrixWrap.innerHTML = `
        <table class="matrix-table">
          <thead>
            <tr>
              <th>男频平台</th>
              ${mat.genres.map((g) => `<th>${esc(g)}</th>`).join("")}
            </tr>
          </thead>
          <tbody>
            ${mat.rows
              .map(
                (r) => `
                  <tr>
                    <td><strong>${esc(r.platform_name)}</strong><span class="matrix-sub">在榜 ${r.total_books} 本</span></td>
                    ${r.cells
                      .map((c) => {
                        const alpha = c.pct === 0 ? 0.03 : Math.min(0.88, 0.12 + (c.pct / 55) * 0.76);
                        const bg = c.pct === 0 ? "#F4F4F5" : `rgba(234, 88, 12, ${alpha.toFixed(2)})`;
                        const color = alpha > 0.48 ? "#FFFFFF" : "#18181B";
                        return `<td style="background:${bg};color:${color};">${c.pct}%<span class="matrix-sub" style="color:${alpha > 0.48 ? "rgba(255,255,255,0.85)" : "#71717A"}">${c.count}本</span></td>`;
                      })
                      .join("")}
                  </tr>
                `
              )
              .join("")}
          </tbody>
        </table>
      `;
    }

    els.dominatorsList.innerHTML = (ins.cross_board_dominators || [])
      .slice(0, 7)
      .map(
        (d) => `
          <div class="spotlight-item" data-open-book="${esc(d.book_uid)}">
            <div style="min-width:0;">
              <div class="spotlight-title">《${esc(d.title)}》 <span class="signal-tag multi">${d.board_count} 榜霸屏</span></div>
              <div class="spotlight-meta">${esc(d.platform_short)} · 连霸 ${d.streak_days || 1} 天 · ${esc((d.boards || []).join(" / "))}</div>
            </div>
            <span class="score-pill high">${Number(d.ai_score).toFixed(1)}</span>
          </div>
        `
      )
      .join("") || `<div style="color:#71717A;font-size:13px;">暂无跨榜作品</div>`;

    els.darkhorsesList.innerHTML = (ins.dark_horses || [])
      .slice(0, 7)
      .map(
        (d) => `
          <div class="spotlight-item" data-open-book="${esc(d.book_uid)}">
            <div style="min-width:0;">
              <div class="spotlight-title">《${esc(d.title)}》 <span class="signal-tag surge">${esc(d.signal_badge || "焦点黑马")}</span></div>
              <div class="spotlight-meta">${esc(d.platform_short)} · ${esc(d.board_name)} #${d.rank_pos} · ${esc(d.heat_text)}</div>
            </div>
            <span class="score-pill">${Number(d.ai_score).toFixed(1)}</span>
          </div>
        `
      )
      .join("") || `<div style="color:#71717A;font-size:13px;">持续每日快照后自动高亮黑马</div>`;

    // Dropped Books List
    const dropped = ins.dropped_books || [];
    els.droppedList.innerHTML = dropped.length
      ? dropped
          .slice(0, 7)
          .map(
            (dr) => `
              <div class="spotlight-item">
                <div style="min-width:0;">
                  <div class="spotlight-title">《${esc(dr.title)}》 <span class="delta-badge delta-down">掉榜</span></div>
                  <div class="spotlight-meta">${esc(dr.platform_short)} · ${esc(dr.board_name)} 昨日 #${dr.prev_rank} · ${esc(dr.genre)}</div>
                </div>
                ${dr.book_url ? `<a class="ext-link" href="${esc(dr.book_url)}" target="_blank" rel="noopener noreferrer" title="打开原站">↗</a>` : ""}
              </div>
            `
          )
          .join("")
      : `<div style="color:#71717A;font-size:13px;line-height:1.6;">当前为首日基准快照；当积累 2 天及以上历史快照后，此处自动列出「昨日在榜、今日跌出」的作品，辅助分析题材后劲与留存拐点。</div>`;
  }

  function renderPitchView() {
    const ins = state.payload.insights || {};
    const tropes = (ins.trope_radar || []).slice(0, 14);

    els.studioTagPicker.innerHTML = tropes
      .map((t) => {
        const selected = state.studioTags.includes(t.tag);
        return `<button class="studio-tag-btn ${selected ? "selected" : ""}" data-studio-tag="${esc(t.tag)}">${esc(t.tag)}</button>`;
      })
      .join("");

    els.pitchesGrid.innerHTML = (ins.ai_pitches || [])
      .map(
        (p, i) => `
          <article class="pitch-card">
            <div class="pitch-card-top">
              <span class="pitch-plat">${esc(p.target_platform)}</span>
              <span class="pitch-score">机会指数 ${p.opportunity_score}${p.supply_count ? ` · 在榜仅${p.supply_count}本` : ""}</span>
            </div>
            <h3 class="pitch-title">${esc(p.title)}</h3>
            <div class="pitch-formula">融合公式：${esc(p.formula)}</div>
            <div>
              <div class="pitch-block-label">黄金前三章开篇钩子</div>
              <p class="pitch-body-text">${esc(p.hook_3ch)}</p>
            </div>
            <div>
              <div class="pitch-block-label">核心爽点循环</div>
              <p class="pitch-body-text">${esc(p.core_loop)}</p>
            </div>
            <div>
              <div class="pitch-block-label">避坑与风险提示</div>
              <p class="pitch-body-text">${esc(p.risk_note)}</p>
            </div>
            <div class="pitch-benchmarks">
              <span style="font-size:12px;color:#71717A;font-weight:600;">今日对标在榜热书：</span>
              ${(p.benchmarks || [])
                .map(
                  (b) =>
                    `<button class="bench-btn" data-open-book="${esc(b.book_uid)}">《${esc(b.title)}》· ${esc(b.platform_short)} #${b.rank_pos}</button>`
                )
                .join("")}
            </div>
            <div class="pitch-actions">
              <button class="btn btn-secondary btn-sm" data-fixed-idx="${i}">复制固定AI 大纲Prompt</button>
              <button class="btn btn-secondary btn-sm" data-copy-prompt="${esc(p.prompt)}">复制动态AI 大纲Prompt</button>
            </div>
          </article>
        `
      )
      .join("");
  }

  function renderXrayResultHtml(res) {
    const st = res.stats || {};
    const sc = res.scores || {};
    const gfText = st.gf_char_pos >= 0 ? `第 ${st.gf_char_pos} 字` : "未显性触发";
    return `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="score-pill high">开篇综合 ${res.overall_score}</span>
          ${(res.style_tags || []).map((t) => `<span class="signal-tag">${esc(t)}</span>`).join("")}
        </div>
        <span style="font-size:11.5px;color:#71717A;">引擎：${esc(res.engine)}</span>
      </div>
      <div class="xray-metrics">
        <div class="xray-metric-box"><div class="xray-metric-label">开篇钩子分</div><div class="xray-metric-val">${sc.hook_score} / 100</div></div>
        <div class="xray-metric-box"><div class="xray-metric-label">金手指亮挂点</div><div class="xray-metric-val">${esc(gfText)}</div></div>
        <div class="xray-metric-box"><div class="xray-metric-label">手机端平均段长</div><div class="xray-metric-val">${st.avg_para_chars} 字</div></div>
        <div class="xray-metric-box"><div class="xray-metric-label">对话占比 / 断章分</div><div class="xray-metric-val">${st.dialogue_ratio}% · ${sc.cliff_score}</div></div>
      </div>
      <div class="analysis-kv">
        <div class="kv-block"><h4>金手指与卖点节奏诊断</h4><p>${esc(res.gf_verdict)}</p></div>
        <div class="kv-block"><h4>移动端阅读体验诊断</h4><p>${esc(res.readability_verdict)}</p></div>
        <div class="kv-block"><h4>可执行精修建议</h4><ul>${(res.suggestions || []).map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>
      </div>
    `;
  }

  async function openBookDrawer(bookUid) {
    const entries = state.payload?.entries || [];
    const book = entries.find((e) => e.book_uid === bookUid);
    if (!book) return;

    state.activeBookUid = bookUid;
    els.drawerPlatformBadge.textContent = `${book.platform_name} · ${book.board_name} #${book.rank_pos}`;
    els.drawerBookTitle.textContent = book.title;
    els.drawerBody.innerHTML = `<div style="padding:36px 0;text-align:center;color:#71717A;">正在加载 AI 深度拆解数据...</div>`;
    els.drawerBackdrop.classList.remove("hidden");
    els.bookDrawer.classList.remove("hidden");
    document.body.style.overflow = "hidden";

    const analysis = await RadarAPI.fetchBookAnalysis(bookUid, state.payload);
    if (!analysis) {
      els.drawerBody.innerHTML = `<div style="padding:24px;color:#71717A;">暂未找到该书拆解数据。</div>`;
      return;
    }

    const dims = analysis.scores?.dimensions || book.scores?.dimensions || {};
    const dimLabels = [
      ["market_heat", "题材景气度"],
      ["hook_strength", "开篇钩子力"],
      ["audience_reach", "受众泛化度"],
      ["serialization_potential", "长线连载力"],
      ["commercial_index", "商业变现指数"],
    ];
    const isStarred = state.watchlist.has(bookUid);
    const eng = analysis.engine || "radar-heuristic-v2";
    const engineLabel = eng.startsWith("antigravity")
      ? `<span class="signal-tag">Antigravity 云端 AI 精析</span>`
      : RadarAPI.getMode() === "dynamic" && state.payload.meta?.llm_enabled
      ? `<button class="btn btn-primary btn-sm" id="btn-llm-deep" data-uid="${esc(bookUid)}">调用大模型精析</button>`
      : `<span style="font-size:11.5px;color:#71717A;">引擎：内置雷达规则引擎（可由 Antigravity 每日云端任务增量精析）</span>`;
    const llmBtnHtml = engineLabel;

    els.drawerBody.innerHTML = `
      <div class="drawer-hero">
        <div class="drawer-cover">
          ${isValidCover(book.cover_url) ? `<img src="${esc(book.cover_url)}" alt="${esc(book.title)}" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='block';" /><span class="cover-fallback" style="display:none;">${esc(book.title.slice(0, 1))}</span>` : `<span class="cover-fallback">${esc(book.title.slice(0, 1))}</span>`}
        </div>
        <div style="flex:1;min-width:0;">
          <div style="font-size:13px;color:#52525B;display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
            <strong>${esc(book.author || "签约作者")}</strong>
            <span>· ${esc(book.genre)}</span>
            ${book.word_count_text ? `<span>· ${esc(book.word_count_text)}</span>` : ""}
            <span>· ${esc(book.status)}</span>
            ${(book.streak_days || 1) >= 2 ? `<span class="streak-badge">连霸${book.streak_days}天</span>` : ""}
          </div>
          <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
            <span class="score-pill high">AI 雷达分 ${Number(book.ai_score).toFixed(1)}</span>
            <span class="delta-badge delta-new">${esc(book.heat_text || `TOP ${book.rank_pos}`)}</span>
            <button class="btn btn-secondary btn-sm" id="drawer-star-btn" data-star-book="${esc(bookUid)}">${isStarred ? "★ 已星标盯盘" : "☆ 加入星标盯盘"}</button>
            ${book.book_url ? `<a class="btn btn-secondary btn-sm" href="${esc(book.book_url)}" target="_blank" rel="noopener noreferrer">前往原站 ↗</a>` : ""}
          </div>
          <div class="tag-row" style="margin-top:10px;">
            ${(book.ai_tags || []).map((t) => `<span class="trope-chip"># ${esc(t)}</span>`).join("")}
          </div>
          ${book.abstract ? `<p style="margin:10px 0 0;font-size:12.5px;color:#52525B;line-height:1.6;">${esc(book.abstract)}</p>` : ""}
        </div>
      </div>

      <section class="drawer-section">
        <h3 class="drawer-section-title">
          <span>排名走势追踪（${esc(book.board_name)}）</span>
          <span style="font-size:12px;font-weight:600;color:#71717A;">共 ${(book.history || []).length} 个快照点</span>
        </h3>
        ${renderTrendChart(book.history || [{ date: book.snapshot_date, rank: book.rank_pos }], book.board_name)}
      </section>

      <section class="drawer-section">
        <h3 class="drawer-section-title">
          <span>五维 AI 潜力雷达</span>
          ${llmBtnHtml}
        </h3>
        <div class="radar-score-layout">
          <div>${renderRadarPentagon(dims)}</div>
          <div class="dim-bar-list">
            ${dimLabels
              .map(([k, lbl]) => {
                const v = dims[k] || 70;
                return `
                  <div class="dim-row">
                    <div class="dim-row-top"><span>${lbl}</span><span style="font-family:monospace;color:#B45309;">${v}</span></div>
                    <div class="dim-track"><div class="dim-fill" style="width:${v}%"></div></div>
                  </div>
                `;
              })
              .join("")}
          </div>
        </div>
      </section>

      <section class="drawer-section">
        <h3 class="drawer-section-title"><span>AI 单书深度拆解报告</span></h3>
        <div class="analysis-kv">
          <div class="kv-block"><h4>一句话市场定位</h4><p>${esc(analysis.one_liner)}</p></div>
          <div class="kv-block"><h4>核心金手指 / 设定机制</h4><p>${esc(analysis.golden_finger)}</p></div>
          <div class="kv-block"><h4>爽点循环与节奏模型</h4><p>${esc(analysis.pleasure_loop)}</p></div>
          <div class="kv-block"><h4>目标读者画像</h4><p>${esc(analysis.reader_profile)}</p></div>
          <div class="kv-block"><h4>核心竞争优势</h4><ul>${(analysis.strengths || []).map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>
          <div class="kv-block"><h4>潜在风险与避坑提示</h4><ul>${(analysis.risks || []).map((r) => `<li>${esc(r)}</li>`).join("")}</ul></div>
          <div class="kv-block"><h4>给创作者的对标借鉴建议</h4><p>${esc(analysis.writer_takeaway)}</p></div>
        </div>
      </section>

      <section class="drawer-section">
        <h3 class="drawer-section-title">
          <span>粘贴前 3 章正文深度 X-Ray 拆书</span>
          <button class="link-btn" id="btn-drawer-fill-sample">填入示范样章</button>
        </h3>
        <textarea id="drawer-chapter-input" class="chapter-textarea" rows="4" placeholder="复制本书前 1–3 章试读正文贴到这里，立即诊断开篇300字冲突密度、金手指触发点与断章钩子..."></textarea>
        <div class="chapter-tool-bar">
          <span class="chapter-char-hint" id="drawer-chapter-hint">支持离线秒级诊断${state.payload.meta?.llm_enabled ? " + 大模型精析" : ""}</span>
          <button class="btn btn-primary btn-sm" id="btn-drawer-run-xray" data-uid="${esc(bookUid)}">诊断前 3 章节奏</button>
        </div>
        <div id="drawer-xray-output" class="xray-result hidden"></div>
      </section>

      ${
        (analysis.comparables || []).length
          ? `
        <section class="drawer-section">
          <h3 class="drawer-section-title"><span>同赛道在榜对标热书</span></h3>
          <div class="comp-grid">
            ${analysis.comparables
              .map(
                (c) => `
                  <button class="comp-card" data-open-book="${esc(c.book_uid)}">
                    <div style="font-weight:750;font-size:13.5px;color:#18181B;">《${esc(c.title)}》</div>
                    <div style="font-size:12px;color:#71717A;margin-top:3px;">${esc(c.platform_short)} #${c.rank_pos} · AI分 ${Number(c.ai_score).toFixed(1)}</div>
                  </button>
                `
              )
              .join("")}
          </div>
        </section>`
          : ""
      }
    `;
  }

  function closeBookDrawer() {
    els.drawerBackdrop.classList.add("hidden");
    els.bookDrawer.classList.add("hidden");
    document.body.style.overflow = "";
  }

  // Event Bindings
  els.tabs.forEach((btn) => btn.addEventListener("click", () => switchView(btn.dataset.view)));
  document.getElementById("brand-home").addEventListener("click", () => switchView("rankings"));

  // Snapshot Calendar Popover Interactions
  els.datePickerTrigger.addEventListener("click", (e) => {
    e.stopPropagation();
    els.exportMenu.classList.add("hidden");
    const isHidden = els.calendarPopover.classList.toggle("hidden");
    els.datePickerTrigger.setAttribute("aria-expanded", String(!isHidden));
    if (!isHidden) renderCalendarPicker();
  });

  els.calendarPopover.addEventListener("click", (e) => e.stopPropagation());

  els.calPrevMonth.addEventListener("click", () => {
    if (state.calendarMonth === 0) {
      state.calendarYear -= 1;
      state.calendarMonth = 11;
    } else {
      state.calendarMonth -= 1;
    }
    renderCalendarPicker();
  });

  els.calNextMonth.addEventListener("click", () => {
    if (state.calendarMonth === 11) {
      state.calendarYear += 1;
      state.calendarMonth = 0;
    } else {
      state.calendarMonth += 1;
    }
    renderCalendarPicker();
  });

  els.calGrid.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-cal-date]");
    if (!btn) return;
    const chosenDate = btn.dataset.calDate;
    closeCalendarPopover();
    if (chosenDate && chosenDate !== state.payload?.meta?.snapshot_date) {
      loadData(chosenDate);
    }
  });

  els.calJumpLatest.addEventListener("click", () => {
    const latest = state.payload?.meta?.available_dates?.[0];
    closeCalendarPopover();
    if (latest) {
      const parts = parseIsoDateParts(latest);
      state.calendarYear = parts.year;
      state.calendarMonth = parts.month;
      if (latest !== state.payload?.meta?.snapshot_date) {
        loadData(latest);
      } else {
        renderCalendarPicker();
      }
    }
  });

  els.btnRefresh.addEventListener("click", async () => {
    if (RadarAPI.getMode() === "static") {
      showToast("当前为静态托管站点，每日由 GitHub Actions 自动抓取最新榜单");
      return;
    }
    els.btnRefresh.disabled = true;
    els.refreshLabel.textContent = "正在采集 5 平台...";
    try {
      const res = await RadarAPI.triggerLiveRefresh();
      await loadData();
      showToast(`刷新完成：共入库 ${res.total_records} 条最新男频榜单记录`);
    } catch (err) {
      showToast(err.message);
    } finally {
      els.btnRefresh.disabled = false;
      els.refreshLabel.textContent = "立即刷新";
    }
  });

  // Export Menu
  els.btnExportToggle.addEventListener("click", (e) => {
    e.stopPropagation();
    closeCalendarPopover();
    const isHidden = els.exportMenu.classList.toggle("hidden");
    els.btnExportToggle.setAttribute("aria-expanded", String(!isHidden));
  });
  document.addEventListener("click", () => {
    els.exportMenu.classList.add("hidden");
    closeCalendarPopover();
  });

  els.btnExportMd.addEventListener("click", () => {
    if (!state.payload) return;
    els.reportMdContent.textContent = RadarAPI.buildMarkdownFromPayload(state.payload);
    els.reportModalBackdrop.classList.remove("hidden");
  });
  els.btnCopyMd.addEventListener("click", () => copyText(els.reportMdContent.textContent, "已复制 Markdown 每日简报"));
  els.btnDownloadMd.addEventListener("click", () => {
    const dt = state.payload?.meta?.snapshot_date || "today";
    const blob = new Blob([els.reportMdContent.textContent], { type: "text/markdown;charset=utf-8;" });
    RadarAPI.triggerDownload(blob, `novel-radar-report-${dt}.md`);
  });
  els.reportModalClose.addEventListener("click", () => els.reportModalBackdrop.classList.add("hidden"));
  els.reportModalBackdrop.addEventListener("click", (e) => {
    if (e.target === els.reportModalBackdrop) els.reportModalBackdrop.classList.add("hidden");
  });

  els.btnExportCsv.addEventListener("click", () => {
    if (!state.payload) return;
    const dt = state.payload.meta?.snapshot_date || "today";
    RadarAPI.exportCSVBlob(getFilteredEntries(), `novel-radar-${dt}.csv`);
    showToast("已导出 Excel 兼容 CSV 榜单文件");
  });

  els.btnExportJson.addEventListener("click", () => {
    if (!state.payload) return;
    const dt = state.payload.meta?.snapshot_date || "today";
    const blob = new Blob([JSON.stringify(state.payload, null, 2)], { type: "application/json;charset=utf-8;" });
    RadarAPI.triggerDownload(blob, `novel-radar-${dt}.json`);
    showToast("已下载完整 JSON 数据快照");
  });

  // Standalone 3-Chapter X-Ray Analyzer
  els.standaloneChapterInput.addEventListener("input", () => {
    const len = els.standaloneChapterInput.value.replace(/\s+/g, "").length;
    els.standaloneChapterCount.textContent = `当前字数：${len} 字`;
  });

  els.btnFillSampleChapter.addEventListener("click", () => {
    els.standaloneChapterInput.value = SAMPLE_CHAPTER_TEXT;
    const len = SAMPLE_CHAPTER_TEXT.replace(/\s+/g, "").length;
    els.standaloneChapterCount.textContent = `当前字数：${len} 字`;
  });

  els.btnRunStandaloneXray.addEventListener("click", async () => {
    const txt = els.standaloneChapterInput.value.trim();
    if (txt.replace(/\s+/g, "").length < 30) {
      showToast("请至少输入 30 字以上样章，或点击「填入示范开篇样章」体验");
      return;
    }
    els.btnRunStandaloneXray.disabled = true;
    try {
      const res = await RadarAPI.analyzeChapters(txt, "", Boolean(state.payload?.meta?.llm_enabled));
      els.standaloneXrayResult.innerHTML = renderXrayResultHtml(res);
      els.standaloneXrayResult.classList.remove("hidden");
      showToast("前三章 X-Ray 结构化诊断已完成");
    } finally {
      els.btnRunStandaloneXray.disabled = false;
    }
  });

  // Delegated clicks
  document.addEventListener("click", async (e) => {
    const starBtn = e.target.closest("[data-star-book]");
    if (starBtn) {
      e.stopPropagation();
      const uid = starBtn.dataset.starBook;
      toggleStar(uid);
      if (starBtn.id === "drawer-star-btn") {
        starBtn.textContent = state.watchlist.has(uid) ? "★ 已星标盯盘" : "☆ 加入星标盯盘";
      }
      return;
    }

    const platBtn = e.target.closest("[data-platform]");
    if (platBtn) {
      state.platform = platBtn.dataset.platform;
      state.board = "all";
      renderFilters();
      renderRankingTable();
      return;
    }

    const jumpPlat = e.target.closest("[data-jump-platform]");
    if (jumpPlat) {
      state.platform = jumpPlat.dataset.jumpPlatform;
      state.board = "all";
      switchView("rankings");
      renderFilters();
      renderRankingTable();
      return;
    }

    const boardBtn = e.target.closest("[data-board]");
    if (boardBtn) {
      state.board = boardBtn.dataset.board;
      renderFilters();
      renderRankingTable();
      return;
    }

    const genreBtn = e.target.closest("[data-genre]");
    if (genreBtn) {
      state.genre = genreBtn.dataset.genre;
      renderFilters();
      renderRankingTable();
      return;
    }

    const sigBtn = e.target.closest("[data-signal]");
    if (sigBtn) {
      state.signal = sigBtn.dataset.signal;
      els.signalFilters.querySelectorAll(".chip-btn").forEach((b) => b.classList.toggle("active", b === sigBtn));
      renderRankingTable();
      return;
    }

    const tagBtn = e.target.closest("[data-filter-tag]");
    if (tagBtn) {
      state.tagFilter = tagBtn.dataset.filterTag;
      renderFilters();
      renderRankingTable();
      return;
    }

    const jumpTag = e.target.closest("[data-jump-tag]");
    if (jumpTag) {
      state.tagFilter = jumpTag.dataset.jumpTag;
      state.platform = "all";
      state.board = "all";
      state.genre = "all";
      switchView("rankings");
      renderFilters();
      renderRankingTable();
      showToast(`已筛选包含「${state.tagFilter}」的在榜热书`);
      return;
    }

    const useCombo = e.target.closest("[data-use-combo]");
    if (useCombo) {
      state.studioTags = useCombo.dataset.useCombo.split(",").filter(Boolean).slice(0, 3);
      if (useCombo.dataset.useGenre) {
        els.studioGenre.value = useCombo.dataset.useGenre;
      }
      switchView("pitches");
      renderPitchView();
      els.btnGeneratePitch.click();
      return;
    }

    const openBook = e.target.closest("[data-open-book]");
    if (openBook) {
      openBookDrawer(openBook.dataset.openBook);
      return;
    }

    const studioTagBtn = e.target.closest("[data-studio-tag]");
    if (studioTagBtn) {
      const t = studioTagBtn.dataset.studioTag;
      if (state.studioTags.includes(t)) {
        state.studioTags = state.studioTags.filter((x) => x !== t);
      } else if (state.studioTags.length < 3) {
        state.studioTags = [...state.studioTags, t];
      } else {
        showToast("最多选择 3 个融合风向标签");
        return;
      }
      renderPitchView();
      return;
    }

    const fixedBtn = e.target.closest("[data-fixed-idx]");
    if (fixedBtn) {
      const p = (state.payload?.insights?.ai_pitches || [])[Number(fixedBtn.dataset.fixedIdx)];
      if (p) copyText(buildFixedPrompt(p), "已复制固定四段式 Prompt");
      return;
    }

    const copyBtn = e.target.closest("[data-copy-prompt]");
    if (copyBtn) {
      copyText(copyBtn.dataset.copyPrompt, "已复制创作 Prompt，可直接粘贴给 AI 写作");
      return;
    }

    if (e.target.closest("#btn-drawer-fill-sample")) {
      const ta = document.getElementById("drawer-chapter-input");
      if (ta) ta.value = SAMPLE_CHAPTER_TEXT;
      return;
    }

    const drawerXrayBtn = e.target.closest("#btn-drawer-run-xray");
    if (drawerXrayBtn) {
      const ta = document.getElementById("drawer-chapter-input");
      const out = document.getElementById("drawer-xray-output");
      const txt = (ta?.value || "").trim();
      if (txt.replace(/\s+/g, "").length < 30) {
        showToast("请先粘贴至少 30 字正文，或点右上角「填入示范样章」");
        return;
      }
      drawerXrayBtn.disabled = true;
      try {
        const res = await RadarAPI.analyzeChapters(txt, drawerXrayBtn.dataset.uid || "", Boolean(state.payload?.meta?.llm_enabled));
        if (out) {
          out.innerHTML = renderXrayResultHtml(res);
          out.classList.remove("hidden");
        }
        showToast("本书前 3 章 X-Ray 拆书已完成");
      } finally {
        drawerXrayBtn.disabled = false;
      }
      return;
    }

    const llmBtn = e.target.closest("#btn-llm-deep");
    if (llmBtn) {
      const uid = llmBtn.dataset.uid;
      llmBtn.disabled = true;
      llmBtn.textContent = "大模型精析中...";
      try {
        const res = await RadarAPI.enhanceBookWithLLM(uid);
        if (res) {
          openBookDrawer(uid);
          showToast("大模型单书深度精析已更新并缓存");
        }
      } catch (err) {
        showToast(err.message);
      }
    }
  });

  els.clearTagBtn.addEventListener("click", () => {
    state.tagFilter = "";
    renderFilters();
    renderRankingTable();
  });

  els.searchInput.addEventListener("input", (e) => {
    state.search = e.target.value;
    els.searchClear.classList.toggle("hidden", !state.search);
    renderRankingTable();
  });

  els.searchClear.addEventListener("click", () => {
    state.search = "";
    els.searchInput.value = "";
    els.searchClear.classList.add("hidden");
    renderRankingTable();
  });

  els.sortSelect.addEventListener("change", (e) => {
    state.sortBy = e.target.value;
    renderRankingTable();
  });

  els.btnGeneratePitch.addEventListener("click", async () => {
    const plat = els.studioPlatform.value;
    const genre = els.studioGenre.value;
    const tags = state.studioTags.length ? state.studioTags : ["系统流", "反套路轻喜"];
    els.btnGeneratePitch.disabled = true;
    try {
      const res = await RadarAPI.generateCustomPitch(plat, genre, tags, state.payload?.entries || []);
      els.customPitchOutput.classList.remove("hidden");
      els.customPitchOutput.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
          <span style="font-size:12px;font-weight:700;color:#FBBF24;">${esc(res.target_platform)} · 融合公式：${esc(res.formula)}</span>
          <button class="btn btn-primary btn-sm" data-copy-prompt="${esc(res.prompt)}">复制定制 Prompt</button>
        </div>
        <h3 style="margin:8px 0 6px;font-size:17px;color:#FFFFFF;">${esc(res.title)}</h3>
        <p style="margin:0;font-size:13.5px;color:#D4D4D8;line-height:1.65;">${esc(res.hook_3ch)}</p>
        <div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
          <span style="font-size:12px;color:#A1A1AA;">匹配在榜参考：</span>
          ${(res.benchmarks || [])
            .map(
              (b) =>
                `<button class="studio-tag-btn" data-open-book="${esc(b.book_uid)}">《${esc(b.title)}》(${esc(b.platform_short)} #${b.rank_pos})</button>`
            )
            .join("")}
        </div>
      `;
      showToast("已生成定制融合选题方案");
    } finally {
      els.btnGeneratePitch.disabled = false;
    }
  });

  els.drawerClose.addEventListener("click", closeBookDrawer);
  els.drawerBackdrop.addEventListener("click", closeBookDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeBookDrawer();
      closeCalendarPopover();
      els.reportModalBackdrop.classList.add("hidden");
    }
  });

  loadData();
})();
