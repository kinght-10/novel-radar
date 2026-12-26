/**
 * Zero-dependency pure SVG data visualization helpers for 炼字雷达.
 */
const RadarCharts = (() => {
  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /**
   * Compact table sparkline for 7d/30d rank history (inverted Y: rank 1 is top).
   */
  function renderSparkline(history, currentRank, deltaStatus) {
    const w = 94;
    const h = 28;
    const pts = (history || []).slice(-10);

    if (pts.length <= 1) {
      const y = Math.max(5, Math.min(23, 5 + ((Math.min(currentRank, 25) - 1) / 24) * 18));
      return `
        <svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" class="sparkline-svg" aria-label="首日基准点">
          <line x1="8" y1="${y.toFixed(1)}" x2="${w - 14}" y2="${y.toFixed(1)}" stroke="#E4E4E7" stroke-width="1.5" stroke-dasharray="3 3" />
          <circle cx="${w - 12}" cy="${y.toFixed(1)}" r="3.5" fill="#F59E0B" />
          <text x="8" y="25" font-size="9" fill="#A1A1AA" font-family="monospace">Day 1</text>
        </svg>
      `;
    }

    const ranks = pts.map((p) => p.rank);
    const minR = Math.min(...ranks, 1);
    const maxR = Math.max(...ranks, minR + 4);
    const padX = 6;
    const padY = 5;
    const coords = pts.map((p, i) => {
      const x = padX + (i / (pts.length - 1)) * (w - padX * 2);
      const ratio = (p.rank - minR) / Math.max(maxR - minR, 1);
      const y = padY + ratio * (h - padY * 2);
      return { x, y, rank: p.rank };
    });

    const stroke = deltaStatus === "up" ? "#059669" : deltaStatus === "down" ? "#E11D48" : "#EA580C";
    const poly = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
    const last = coords[coords.length - 1];
    return `
      <svg width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" class="sparkline-svg" aria-label="近期排名走势">
        <polyline fill="none" stroke="${stroke}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="${poly}" />
        <circle cx="${last.x.toFixed(1)}" cy="${last.y.toFixed(1)}" r="3" fill="${stroke}" />
      </svg>
    `;
  }

  /**
   * Full drawer rank trend SVG chart (inverted rank axis so #1 sits at top).
   */
  function renderTrendChart(history, boardName) {
    const pts = (history || []).slice(-30);
    if (!pts.length) {
      return `<div style="color:#71717A;font-size:13px;padding:10px 0;">暂无该榜单快照记录。</div>`;
    }

    const w = 520;
    const h = 164;
    const padL = 38;
    const padR = 18;
    const padT = 18;
    const padB = 28;
    const innerW = w - padL - padR;
    const innerH = h - padT - padB;

    const ranks = pts.map((p) => p.rank);
    const minR = Math.max(1, Math.min(...ranks) - 1);
    const maxR = Math.max(Math.max(...ranks) + 2, minR + 5);

    const coords = pts.map((p, idx) => {
      const x = pts.length === 1 ? padL + innerW * 0.5 : padL + (idx / (pts.length - 1)) * innerW;
      const y = padT + ((p.rank - minR) / Math.max(maxR - minR, 1)) * innerH;
      return { x, y, rank: p.rank, date: p.date };
    });

    const yTicks = [minR, Math.round((minR + maxR) / 2), maxR];
    const gridLines = yTicks
      .map((tick) => {
        const y = padT + ((tick - minR) / Math.max(maxR - minR, 1)) * innerH;
        return `
          <line x1="${padL}" y1="${y.toFixed(1)}" x2="${w - padR}" y2="${y.toFixed(1)}" stroke="#E4E4E7" stroke-dasharray="3 3" />
          <text x="${padL - 8}" y="${(y + 4).toFixed(1)}" text-anchor="end" font-size="10.5" fill="#71717A" font-family="monospace">#${tick}</text>
        `;
      })
      .join("");

    let pathHtml = "";
    if (coords.length > 1) {
      const linePts = coords.map((c) => `${c.x.toFixed(1)},${c.y.toFixed(1)}`).join(" ");
      const areaPts = `${coords[0].x.toFixed(1)},${h - padB} ${linePts} ${coords[coords.length - 1].x.toFixed(1)},${h - padB}`;
      pathHtml = `
        <polygon points="${areaPts}" fill="url(#trendFill)" />
        <polyline fill="none" stroke="#EA580C" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" points="${linePts}" />
      `;
    }

    const dotsHtml = coords
      .map((c) => {
        const shortDate = c.date.slice(5);
        return `
          <circle cx="${c.x.toFixed(1)}" cy="${c.y.toFixed(1)}" r="4.2" fill="#FFFFFF" stroke="#EA580C" stroke-width="2.2">
            <title>${esc(c.date)} · ${esc(boardName)} 第 ${c.rank} 名</title>
          </circle>
          <text x="${c.x.toFixed(1)}" y="${(c.y - 9).toFixed(1)}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#B45309" font-family="monospace">#${c.rank}</text>
          ${coords.length <= 8 ? `<text x="${c.x.toFixed(1)}" y="${h - 8}" text-anchor="middle" font-size="10" fill="#71717A" font-family="monospace">${esc(shortDate)}</text>` : ""}
        `;
      })
      .join("");

    const xAxisLabels =
      coords.length > 8
        ? `
          <text x="${padL}" y="${h - 8}" text-anchor="start" font-size="10" fill="#71717A" font-family="monospace">${esc(coords[0].date.slice(5))}</text>
          <text x="${w - padR}" y="${h - 8}" text-anchor="end" font-size="10" fill="#71717A" font-family="monospace">${esc(coords[coords.length - 1].date.slice(5))}</text>
        `
        : "";

    const singleDayHint =
      pts.length === 1
        ? `<div style="margin-top:6px;font-size:12px;color:#71717A;">当前为第 1 天实况基准快照；开启每日定时采集（GitHub Actions / Cron）后将自动连续绘制 7 日 / 30 日真实排名曲线。</div>`
        : "";

    return `
      <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;" role="img" aria-label="排名历史走势图">
        <defs>
          <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#F59E0B" stop-opacity="0.22" />
            <stop offset="100%" stop-color="#F59E0B" stop-opacity="0.01" />
          </linearGradient>
        </defs>
        ${gridLines}
        ${pathHtml}
        ${dotsHtml}
        ${xAxisLabels}
      </svg>
      ${singleDayHint}
    `;
  }

  /**
   * 5-dimensional AI potential pentagon radar chart.
   */
  function renderRadarPentagon(dimensions) {
    const cx = 108;
    const cy = 104;
    const maxR = 68;
    const axes = [
      { key: "market_heat", label: "题材景气" },
      { key: "hook_strength", label: "开篇钩子" },
      { key: "audience_reach", label: "受众泛化" },
      { key: "serialization_potential", label: "长线连载" },
      { key: "commercial_index", label: "商业变现" },
    ];

    const pointAt = (idx, scale) => {
      const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / axes.length;
      return {
        x: cx + Math.cos(angle) * maxR * scale,
        y: cy + Math.sin(angle) * maxR * scale,
      };
    };

    const rings = [0.33, 0.66, 1.0]
      .map((s) => {
        const pts = axes.map((_, i) => {
          const p = pointAt(i, s);
          return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
        }).join(" ");
        return `<polygon points="${pts}" fill="none" stroke="#E4E4E7" stroke-width="1" />`;
      })
      .join("");

    const spokes = axes
      .map((ax, i) => {
        const outer = pointAt(i, 1.0);
        const lbl = pointAt(i, 1.26);
        return `
          <line x1="${cx}" y1="${cy}" x2="${outer.x.toFixed(1)}" y2="${outer.y.toFixed(1)}" stroke="#E4E4E7" stroke-width="1" />
          <text x="${lbl.x.toFixed(1)}" y="${(lbl.y + 4).toFixed(1)}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#52525B">${esc(ax.label)}</text>
        `;
      })
      .join("");

    const dataPts = axes.map((ax, i) => {
      const val = Math.max(0, Math.min(100, Number((dimensions || {})[ax.key] || 60))) / 100;
      return pointAt(i, val);
    });
    const polyStr = dataPts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const dots = dataPts
      .map((p) => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.4" fill="#EA580C" stroke="#FFFFFF" stroke-width="1.5" />`)
      .join("");

    return `
      <svg viewBox="0 0 216 208" style="width:100%;max-width:216px;height:auto;display:block;margin:0 auto;" role="img" aria-label="五维AI潜力雷达图">
        ${rings}
        ${spokes}
        <polygon points="${polyStr}" fill="rgba(245, 158, 11, 0.24)" stroke="#EA580C" stroke-width="2" />
        ${dots}
      </svg>
    `;
  }

  /**
   * Horizontal genre distribution chart for the Radar view.
   */
  function renderGenreDistribution(genres) {
    if (!genres || !genres.length) {
      return `<div style="color:#71717A;font-size:13px;">暂无题材统计数据</div>`;
    }
    const maxShare = Math.max(...genres.map((g) => g.share), 1);
    return `
      <div style="display:flex;flex-direction:column;gap:13px;">
        ${genres
          .map((g) => {
            const widthPct = Math.max(8, Math.round((g.share / maxShare) * 100));
            let deltaHtml = "";
            if (g.share_delta_7d !== null && g.share_delta_7d !== undefined) {
              const cls = g.share_delta_7d > 0 ? "delta-up" : g.share_delta_7d < 0 ? "delta-down" : "delta-flat";
              const sign = g.share_delta_7d > 0 ? `+${g.share_delta_7d}%` : `${g.share_delta_7d}%`;
              deltaHtml = `<span class="delta-badge ${cls}" style="margin-left:6px;padding:1px 5px;font-size:10.5px;">7日 ${sign}</span>`;
            }
            return `
              <div style="display:flex;flex-direction:column;gap:5px;">
                <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:13px;gap:8px;flex-wrap:wrap;">
                  <span style="font-weight:750;color:#18181B;">${esc(g.genre)}
                    <span style="font-weight:500;font-size:11.5px;color:#71717A;margin-left:6px;">主力：${esc(g.dominant_platform)}</span>
                    ${deltaHtml}
                  </span>
                  <span style="font-family:monospace;font-size:12.5px;color:#52525B;">
                    <strong style="color:#B45309;">${g.share}%</strong> · ${g.count}本 · AI均分 ${g.avg_ai_score}
                  </span>
                </div>
                <div style="height:10px;border-radius:999px;background:#F4F4F5;overflow:hidden;">
                  <div style="height:100%;width:${widthPct}%;border-radius:999px;background:linear-gradient(90deg,#F59E0B,#EA580C);"></div>
                </div>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  }

  return {
    esc,
    renderSparkline,
    renderTrendChart,
    renderRadarPentagon,
    renderGenreDistribution,
  };
})();
