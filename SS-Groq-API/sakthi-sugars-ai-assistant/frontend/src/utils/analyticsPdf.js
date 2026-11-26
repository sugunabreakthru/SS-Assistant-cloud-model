// Multi-page Landscape A4 PDF 1.4 generator for Sakthi Sugars Business Analytics.
// Faithfully replicates the Analytics UI: Season Progress & Target Achievement banner,
// live ECharts Trend Chart, vector Cane Conversion Funnel, Key Insights, Donut charts + legends,
// and styled operational tables (plus full division appendix when > 5 rows).

import {
  CONTENT_W,
  MARGIN_X,
  PdfDocBuilder,
  fitText,
  fmtNum,
  hexToRgb,
  measureTextWidth,
  renderEChartToJpeg,
  triggerBlobDownload,
  wrapText,
} from "./pdfCore.js";
import {
  DISPOSAL_COLORS,
  FUNNEL_PALETTE_LIGHT,
  SUPPORT_COLORS,
  achievementTone,
  buildAnalyticsTrendOption,
  buildDisposalDonutOption,
  buildSupportDonutOption,
  fmtCompactTableCell,
} from "./analyticsCharts.js";

function drawCardShell(doc, x, topY, w, h, title, rightBadge = null) {
  doc.roundedCard(x, topY, w, h, 7, [1, 1, 1], hexToRgb("#e2e8f0"), 0.8);
  doc.text(fitText(title, w - (rightBadge ? 96 : 20), 9.4, true), x + 10, topY - 16, {
    size: 9.4,
    bold: true,
    color: hexToRgb("#0f172a"),
  });
  if (rightBadge && rightBadge.text) {
    const bw = Math.max(40, measureTextWidth(rightBadge.text, 6.8, true) + 12);
    doc.pill(rightBadge.text, x + w - bw - 10, topY - 6, {
      h: 14,
      r: 3.5,
      fixedW: bw,
      bgRgb: rightBadge.bgRgb || hexToRgb("#dcfce7"),
      borderRgb: rightBadge.borderRgb || hexToRgb("#bbf7d0"),
      textRgb: rightBadge.textRgb || hexToRgb("#15803d"),
      fontSize: 6.8,
      bold: true,
    });
  }
}

function drawSeasonBanner(doc, data) {
  const sp = data?.season_progress || {};
  const ta = data?.target_achievement || {};
  const isFyMode = data?.filters?.calendar_mode === "fy" || sp.calendar_mode === "fy";
  const progressTitle = isFyMode ? "Financial Year Progress" : "Season Progress";
  const spQuarters = sp.quarters || [];
  const taQuarters = ta.quarters || [];
  const hasQuarters = spQuarters.length > 0 || taQuarters.length > 0;
  const bannerH = hasQuarters ? 90 : 56;

  doc.ensureSpace(bannerH + 10);
  const topY = doc.y;

  // Orange-outlined banner card matching .an-banner-card
  doc.roundedCard(MARGIN_X, topY, CONTENT_W, bannerH, 7, [1, 1, 1], hexToRgb("#f05a22"), 1.2);

  // Left section: Season / FY Progress (57% width)
  const leftW = CONTENT_W * 0.57;
  const lx = MARGIN_X + 14;
  doc.text(progressTitle, lx, topY - 16, {
    size: 9.8,
    bold: true,
    color: hexToRgb("#0f172a"),
  });
  if (sp.subtitle) {
    const tW = measureTextWidth(progressTitle, 9.8, true);
    doc.text(fitText(sp.subtitle, leftW - tW - 155, 7.6), lx + tW + 8, topY - 15.5, {
      size: 7.6,
      bold: true,
      color: hexToRgb("#64748b"),
    });
  }

  const daysTxt = `${sp.elapsed_days || 0} / ${sp.total_days || 365} Days (${sp.progress_pct ?? 0}%)`;
  const daysW = measureTextWidth(daysTxt, 7.3, true) + 14;
  doc.pill(daysTxt, MARGIN_X + leftW - daysW - 10, topY - 6, {
    h: 15,
    r: 7.5,
    fixedW: daysW,
    bgRgb: hexToRgb("#ffedd5"),
    borderRgb: hexToRgb("#fdba74"),
    textRgb: hexToRgb("#c2410c"),
    fontSize: 7.3,
  });

  // Progress track & fill & knob
  const trackX = lx;
  const trackY = topY - 28;
  const trackW = leftW - 24;
  const trackH = 7;
  doc.roundedCard(trackX, trackY, trackW, trackH, 3.5, hexToRgb("#e2e8f0"), hexToRgb("#cbd5e1"), 0.5);
  const pct = Math.max(2, Math.min(100, Number(sp.progress_pct || 0)));
  const fillW = (trackW * pct) / 100;
  doc.roundedRectFill(trackX, trackY, fillW, trackH, 3.5, hexToRgb("#fb923c"));
  // Progress knob
  doc.circleFill(trackX + fillW, trackY - trackH / 2, 5.2, [1, 1, 1], hexToRgb("#fb923c"), 1.8);

  // Progress ticks 0% .. 100%
  ["0%", "25%", "50%", "75%", "100%"].forEach((lbl, idx) => {
    const frac = idx / 4;
    const tx = trackX + trackW * frac;
    const align = idx === 0 ? "left" : idx === 4 ? "right" : "center";
    const boxW = 24;
    const drawX = align === "left" ? tx : align === "right" ? tx - boxW : tx - boxW / 2;
    doc.text(lbl, drawX, topY - 45, {
      size: 6.8,
      bold: true,
      color: hexToRgb("#64748b"),
      align,
      boxW,
    });
  });

  // Left Quarters Row (Q1..Q4)
  if (spQuarters.length > 0) {
    const qGap = 6;
    const qW = (trackW - qGap * 3) / 4;
    const qTopY = topY - 52;
    const qH = 30;
    spQuarters.slice(0, 4).forEach((q, idx) => {
      const qx = trackX + idx * (qW + qGap);
      const isAct = q.status === "active";
      const isDone = q.status === "completed";
      doc.roundedCard(
        qx,
        qTopY,
        qW,
        qH,
        4,
        isAct ? hexToRgb("#fff7ed") : isDone ? hexToRgb("#fffaf5") : hexToRgb("#f8fafc"),
        isAct ? hexToRgb("#fb923c") : isDone ? hexToRgb("#fed7aa") : hexToRgb("#e2e8f0"),
        0.65
      );
      doc.text(`${q.label} ${q.months.replace("–", "-")}`, qx + 5, qTopY - 10.5, {
        size: 6.7,
        bold: true,
        color: hexToRgb("#0f172a"),
      });
      doc.text(`${q.progress_pct ?? 0}%`, qx, qTopY - 10.5, {
        size: 6.7,
        bold: true,
        color: hexToRgb("#c2410c"),
        align: "right",
        boxW: qW - 5,
      });
      const subTxt =
        q.crushed_mt > 0
          ? `${q.active_days}d | ${fmtCompactTableCell(q.crushed_mt, 0)} MT`
          : `${q.elapsed_days}/${q.total_days}d`;
      doc.text(fitText(subTxt, qW - 10, 6.2), qx + 5, qTopY - 22.5, {
        size: 6.2,
        color: hexToRgb("#64748b"),
      });
    });
  }

  // Vertical divider
  const divX = MARGIN_X + leftW + 4;
  doc.line(divX, topY - 10, divX, topY - bannerH + 10, hexToRgb("#e2e8f0"), 0.8);

  // Right section: Target Achievement
  const rx = divX + 14;
  const rightW = MARGIN_X + CONTENT_W - rx - 12;
  const iconX = rx;
  const iconY = topY - 12;
  doc.roundedCard(iconX, iconY, 26, 26, 6, hexToRgb("#faf5ff"), hexToRgb("#e9d5ff"), 0.7);
  // Target concentric rings + arrow
  doc.circleStroke(iconX + 13, iconY - 13, 7.0, hexToRgb("#9333ea"), 1.2);
  doc.circleStroke(iconX + 13, iconY - 13, 4.0, hexToRgb("#9333ea"), 1.1);
  doc.circleFill(iconX + 13, iconY - 13, 1.4, hexToRgb("#9333ea"));

  const mx = iconX + 34;
  doc.text("Target Achievement", mx, topY - 17, {
    size: 8.2,
    bold: true,
    color: hexToRgb("#475569"),
  });
  if (ta.target_acres > 0) {
    const lblW = measureTextWidth("Target Achievement", 8.2, true);
    doc.text(
      fitText(`${fmtNum(ta.actual_acres, 0)} / ${fmtNum(ta.target_acres, 0)} Acres`, rightW - 34 - lblW - 8, 7.2),
      mx + lblW + 6,
      topY - 16.5,
      { size: 7.2, color: hexToRgb("#64748b") }
    );
  }

  const pctStr = `${Number(ta.achievement_pct || 0).toFixed(1)}%`;
  doc.text(pctStr, mx, topY - 38, {
    size: 15,
    bold: true,
    color: hexToRgb("#0f172a"),
  });
  if (ta.delta_pct != null) {
    const isUp = Number(ta.delta_pct) >= 0;
    const pctW = measureTextWidth(pctStr, 15, true);
    const dStr = `${isUp ? "+" : "-"}${Math.abs(Number(ta.delta_pct)).toFixed(1)}% vs ${ta.prev_season_label || "prev"}`;
    const dw = Math.min(130, measureTextWidth(dStr, 7.0, true) + 12);
    doc.pill(fitText(dStr, dw - 6, 7.0, true), mx + pctW + 8, topY - 26, {
      h: 14,
      r: 3.5,
      fixedW: dw,
      bgRgb: isUp ? hexToRgb("#dcfce7") : hexToRgb("#fee2e2"),
      textRgb: isUp ? hexToRgb("#15803d") : hexToRgb("#b91c1c"),
      fontSize: 7.0,
    });
  }

  // Right Quarters Row (Q1..Q4 Target)
  if (taQuarters.length > 0) {
    const qGap = 5;
    const qW = (rightW - qGap * 3) / 4;
    const qTopY = topY - 52;
    const qH = 30;
    taQuarters.slice(0, 4).forEach((q, idx) => {
      const qx = rx + idx * (qW + qGap);
      const tone = achievementTone(q.achievement_pct);
      const toneFg =
        tone === "good" ? hexToRgb("#15803d") : tone === "warn" ? hexToRgb("#1d4ed8") : hexToRgb("#b91c1c");
      doc.roundedCard(qx, qTopY, qW, qH, 4, hexToRgb("#fafbfc"), hexToRgb("#e2e8f0"), 0.65);
      doc.text(`${q.label}`, qx + 5, qTopY - 10.5, {
        size: 6.7,
        bold: true,
        color: hexToRgb("#0f172a"),
      });
      doc.text(`${Number(q.achievement_pct || 0).toFixed(0)}%`, qx, qTopY - 10.5, {
        size: 6.7,
        bold: true,
        color: toneFg,
        align: "right",
        boxW: qW - 5,
      });
      doc.text(
        fitText(`${fmtCompactTableCell(q.actual_acres, 0)}/${fmtCompactTableCell(q.target_acres, 0)}`, qW - 8, 6.1),
        qx + 5,
        qTopY - 22.5,
        { size: 6.1, color: hexToRgb("#64748b") }
      );
    });
  }

  doc.y -= bannerH + 10;
}

function drawVectorFunnel(doc, stages, x, topY, w, h) {
  if (!stages?.length) {
    doc.text("No conversion stages available", x + 10, topY - h / 2, {
      size: 8.2,
      color: hexToRgb("#64748b"),
      align: "center",
      boxW: w - 20,
    });
    return;
  }

  // Replicate FunnelSvgChart viewBox 0..370 x 0..248 in PDF coordinates
  const scale = Math.min((w - 10) / 370, (h - 8) / 248);
  const ox = x + (w - 370 * scale) / 2;
  const oy = topY - (h - 248 * scale) / 2;
  const px = (sx) => ox + sx * scale;
  const py = (sy) => oy - sy * scale;

  const cx = 150;
  const rowH = 44;
  const gapY = 5;
  const startY = 4;
  const topWidths = [248, 222, 196, 170, 144];
  const botWidths = [226, 200, 174, 148, 124];
  const funnelBorder = hexToRgb("#1e293b");
  const arrowStroke = hexToRgb("#334155");

  stages.slice(0, 5).forEach((stage, idx) => {
    const y1 = startY + idx * (rowH + gapY);
    const y2 = y1 + rowH;
    const tw = topWidths[idx] ?? 144;
    const bw = botWidths[idx] ?? 124;
    const x1L = cx - tw / 2;
    const x1R = cx + tw / 2;
    const x2L = cx - bw / 2;
    const x2R = cx + bw / 2;
    const clr = FUNNEL_PALETTE_LIGHT[idx % FUNNEL_PALETTE_LIGHT.length];

    doc.polygon(
      [
        [px(x1L), py(y1)],
        [px(x1R), py(y1)],
        [px(x2R), py(y2)],
        [px(x2L), py(y2)],
      ],
      hexToRgb(clr.fill),
      funnelBorder,
      1.25
    );

    const textRgb = hexToRgb(clr.text);
    const labelFont = Math.max(6.2, 9.6 * scale);
    const valFont = Math.max(6.8, 10.6 * scale);
    doc.text(fitText(stage.label, bw * scale - 6, labelFont, true), px(x2L), py(y1 + 17), {
      size: labelFont,
      bold: true,
      color: textRgb,
      align: "center",
      boxW: bw * scale,
    });
    doc.text(`${fmtNum(stage.value, 0)} Acres`, px(x2L), py(y1 + 33), {
      size: valFont,
      bold: true,
      color: textRgb,
      align: "center",
      boxW: bw * scale,
    });

    if (idx > 0) {
      const prevYMid = startY + (idx - 1) * (rowH + gapY) + rowH / 2;
      const midY = (y1 + y2) / 2;
      const prevRight = cx + (topWidths[idx - 1] + botWidths[idx - 1]) / 4;
      const curRight = (x1R + x2R) / 2;
      const ctrlX = Math.max(prevRight, curRight) + 20;

      doc.bezierCurve(
        px(prevRight + 4),
        py(prevYMid),
        px(ctrlX),
        py(prevYMid),
        px(ctrlX),
        py(midY),
        px(curRight + 5),
        py(midY),
        arrowStroke,
        1.1
      );
      doc.polygon(
        [
          [px(curRight + 9), py(midY - 3)],
          [px(curRight + 3), py(midY)],
          [px(curRight + 9), py(midY + 3)],
        ],
        arrowStroke
      );

      const badgeTop = (prevYMid + midY) / 2 - 10;
      const convText = stage.conversion_pct != null ? `${stage.conversion_pct}%` : "Base";
      doc.pill(convText, px(292), py(badgeTop), {
        h: 20 * scale,
        r: 3 * scale,
        fixedW: 52 * scale,
        bgRgb: [1, 1, 1],
        borderRgb: hexToRgb("#334155"),
        textRgb: hexToRgb("#0f172a"),
        fontSize: Math.max(6.0, 9.2 * scale),
        bold: true,
      });
    }
  });
}

function drawInsightsList(doc, insights, x, topY, w, h) {
  if (!insights?.length) {
    doc.text("No key insights available", x + 10, topY - h / 2, {
      size: 8.2,
      color: hexToRgb("#64748b"),
      align: "center",
      boxW: w - 20,
    });
    return;
  }

  let cursorY = topY;
  const bottomLimit = topY - h + 4;
  for (const ins of insights) {
    const tone = ins.type || "info";
    const headlineLines = wrapText(ins.headline || "", w - 42, 7.6, true).slice(0, 2);
    const detailLines = wrapText(ins.detail || "", w - 42, 6.9, false).slice(0, 2);
    const itemH = Math.max(28, headlineLines.length * 9.5 + detailLines.length * 8.6 + 8);
    if (cursorY - itemH < bottomLimit) break;

    doc.roundedCard(x, cursorY, w, itemH, 5, [1, 1, 1], hexToRgb("#e2e8f0"), 0.65);

    const iconBg =
      tone === "up"
        ? hexToRgb("#dcfce7")
        : tone === "down"
          ? hexToRgb("#fce7f3")
          : hexToRgb("#dbeafe");
    const iconFg =
      tone === "up"
        ? hexToRgb("#15803d")
        : tone === "down"
          ? hexToRgb("#be185d")
          : hexToRgb("#1d4ed8");
    const iconTxt = tone === "up" ? "+" : tone === "down" ? "-" : "i";
    doc.pill(iconTxt, x + 7, cursorY - 6, {
      h: 15,
      r: 4,
      fixedW: 15,
      bgRgb: iconBg,
      textRgb: iconFg,
      fontSize: 8.2,
      bold: true,
    });

    let ty = cursorY - 12;
    headlineLines.forEach((ln) => {
      doc.text(ln, x + 28, ty, { size: 7.6, bold: true, color: hexToRgb("#0f172a") });
      ty -= 9.5;
    });
    detailLines.forEach((ln) => {
      doc.text(ln, x + 28, ty, { size: 6.9, color: hexToRgb("#475569") });
      ty -= 8.6;
    });

    cursorY -= itemH + 5;
  }
}

function drawDonutWithLegend(doc, donutOption, legendRows, centerEmptyMsg, x, topY, w, h) {
  if (!donutOption || !legendRows?.length) {
    doc.text(centerEmptyMsg, x + 10, topY - h / 2, {
      size: 8.0,
      color: hexToRgb("#64748b"),
      align: "center",
      boxW: w - 20,
    });
    return;
  }

  const donutSize = Math.min(116, h - 8);
  const jpeg = renderEChartToJpeg(donutOption, {
    width: 210,
    height: 210,
    pixelRatio: 3,
  });
  if (jpeg) {
    doc.drawJpeg(jpeg, x + 2, topY - (h - donutSize) / 2, donutSize, donutSize);
  }

  const legX = x + donutSize + 8;
  const legW = w - donutSize - 10;
  const rowH = Math.min(24, (h - (legendRows.length - 1) * 4) / Math.max(1, legendRows.length));
  const totalLegH = legendRows.length * rowH + Math.max(0, legendRows.length - 1) * 4;
  let ly = topY - (h - totalLegH) / 2;

  legendRows.forEach((row) => {
    doc.roundedCard(legX, ly, legW, rowH, 4, hexToRgb("#f8fafc"), hexToRgb("#e2e8f0"), 0.55);
    doc.roundedRectFill(legX + 5, ly - (rowH - 7) / 2, 7, 7, 2, hexToRgb(row.color));

    const valW = measureTextWidth(row.valText, 6.8, false);
    const pctW = measureTextWidth(row.pctText, 7.0, true);
    const nameMaxW = Math.max(30, legW - 22 - valW - pctW - 8);

    doc.text(fitText(row.name, nameMaxW, 7.0, true), legX + 15, ly - rowH / 2 - 2.4, {
      size: 7.0,
      bold: true,
      color: hexToRgb("#1e293b"),
    });
    doc.text(row.pctText, legX + legW - valW - pctW - 9, ly - rowH / 2 - 2.4, {
      size: 7.0,
      bold: true,
      color: hexToRgb("#0f172a"),
    });
    doc.text(row.valText, legX, ly - rowH / 2 - 2.4, {
      size: 6.8,
      color: hexToRgb("#475569"),
      align: "right",
      boxW: legW - 5,
    });

    ly -= rowH + 4;
  });
}

function drawCardTable(doc, x, topY, w, columns, rows, opts = {}) {
  const savedY = doc.y;
  doc.y = topY;
  doc.table(columns, rows, {
    startX: x,
    totalW: w,
    headerH: opts.headerH || 17,
    rowH: opts.rowH || 17,
    fontSize: opts.fontSize || 7.2,
    headerFontSize: opts.headerFontSize || 6.9,
    padX: opts.padX || 4,
    keepHeaderWithRows: false,
    rowBgFn: opts.rowBgFn || null,
  });
  doc.y = savedY;
}

export function buildAnalyticsPdfBlob(data, options = {}) {
  const {
    trendGranularity = "monthly",
    trendMetric = "crushed",
    supportMode = "financing",
    divRankTab = "top",
    filters = {},
  } = options;

  const doc = new PdfDocBuilder();
  const f = data?.filters || {};
  const isFyMode = f.calendar_mode === "fy" || filters.calendar_mode === "fy";
  const cycleLbl = isFyMode ? "Financial Year (Apr-Mar)" : "Season (Oct-Sep)";
  const seasonLbl = f.season_label || filters.year || filters.season || "";
  const unitLbl = f.unit_label || "All Units";
  const divLbl = f.division && f.division !== "ALL" ? f.division : "All Divisions";
  const periodLbl = f.active_period_label || "Full Period";

  // PAGE 1: Banner + Row 1 (Season/FY & Target Banner) + Row 2 (Trend, Funnel, Insights) + Row 3 (Target vs Actual, Top 3/5 or Bottom 5, Disposal Donut)
  doc.drawBanner({
    title: "SAKTHI SUGARS - PERFORMANCE ANALYTICS REPORT",
    meta: `Cycle: ${cycleLbl}  |  Year: ${seasonLbl}  |  Unit: ${unitLbl}  |  Division: ${divLbl}  |  Period: ${periodLbl}`,
    generated: `Generated ${new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}`,
  });

  drawSeasonBanner(doc, data);

  // ROW 2: 3-column grid (1.32 : 0.94 : 0.94)
  const gap = 10;
  const r2Unit = (CONTENT_W - gap * 2) / 3.2;
  const col1W = r2Unit * 1.32;
  const col2W = r2Unit * 0.94;
  const col3W = r2Unit * 0.94;
  const row2H = 212;
  const row2Y = doc.y;

  // Card 2.1: Cane Crushing Trend (ECharts)
  const metricLabelMap = {
    crushed: "Crushed",
    supply: "Supply",
    recovery: "Recovery",
    yield: "Yield",
  };
  const effectiveGranularity = trendMetric === "recovery" ? "yearly" : trendGranularity;
  const granLabel = effectiveGranularity.charAt(0).toUpperCase() + effectiveGranularity.slice(1);
  const metricBadge = `${metricLabelMap[trendMetric] || "Crushed"} | ${granLabel}`;
  drawCardShell(doc, MARGIN_X, row2Y, col1W, row2H, "Cane Crushing Trend", {
    text: metricBadge,
    bgRgb: hexToRgb("#fdf2f8"),
    borderRgb: hexToRgb("#fbcfe8"),
    textRgb: hexToRgb("#be185d"),
  });

  let trendTopY = row2Y - 26;
  let trendImgH = row2H - 32;
  if (trendMetric === "recovery") {
    doc.roundedCard(
      MARGIN_X + 10,
      trendTopY,
      col1W - 20,
      15,
      3.5,
      hexToRgb("#faf5ff"),
      hexToRgb("#e9d5ff"),
      0.55
    );
    doc.text("Company-wide Annual Report benchmark (Sugar_Data.xlsx)", MARGIN_X + 15, trendTopY - 10, {
      size: 6.8,
      bold: true,
      color: hexToRgb("#6b21a8"),
    });
    trendTopY -= 19;
    trendImgH -= 19;
  }

  const trendOption = buildAnalyticsTrendOption({
    data,
    trendGranularity: effectiveGranularity,
    trendMetric,
    isDark: false,
    isExpanded: false,
  });
  const trendJpeg = trendOption
    ? renderEChartToJpeg(trendOption, { width: 460, height: 245, pixelRatio: 3 })
    : null;
  if (trendJpeg) {
    doc.drawJpeg(trendJpeg, MARGIN_X + 8, trendTopY, col1W - 16, trendImgH);
  } else {
    doc.text(
      `No weighments for Season ${seasonLbl} in this window.`,
      MARGIN_X + 12,
      row2Y - row2H / 2,
      { size: 8.0, color: hexToRgb("#64748b"), align: "center", boxW: col1W - 24 }
    );
  }

  // Card 2.2: Cane Conversion Funnel (Vector Trapezoids)
  const col2X = MARGIN_X + col1W + gap;
  drawCardShell(doc, col2X, row2Y, col2W, row2H, "Cane Conversion Funnel", {
    text: `${data?.conversion_funnel?.overall_crushed_vs_registered_pct ?? 0}% Crushed`,
    bgRgb: hexToRgb("#dcfce7"),
    borderRgb: hexToRgb("#bbf7d0"),
    textRgb: hexToRgb("#15803d"),
  });
  drawVectorFunnel(
    doc,
    data?.conversion_funnel?.stages || [],
    col2X + 6,
    row2Y - 26,
    col2W - 12,
    row2H - 32
  );

  // Card 2.3: Key Insights
  const col3X = col2X + col2W + gap;
  drawCardShell(doc, col3X, row2Y, col3W, row2H, "Key Insights", {
    text: "AI Insights",
    bgRgb: hexToRgb("#faf5ff"),
    borderRgb: hexToRgb("#e9d5ff"),
    textRgb: hexToRgb("#9333ea"),
  });
  drawInsightsList(
    doc,
    data?.key_insights || [],
    col3X + 8,
    row2Y - 26,
    col3W - 16,
    row2H - 32
  );

  doc.y -= row2H + 10;

  // ROW 3: Uniform 3-Column Grid
  const col3EqW = (CONTENT_W - gap * 2) / 3;
  const row3H = 195;
  const row3Y = doc.y;

  // Card 3.1: Target vs Actual
  const tvaRows = data?.target_vs_actual?.rows || [];
  drawCardShell(doc, MARGIN_X, row3Y, col3EqW, row3H, "Target vs Actual", {
    text: `${data?.target_vs_actual?.season_label || seasonLbl} (Acres)`,
    bgRgb: hexToRgb("#dcfce7"),
    borderRgb: hexToRgb("#bbf7d0"),
    textRgb: hexToRgb("#15803d"),
  });
  if (tvaRows.length) {
    const innerW = col3EqW - 16;
    drawCardTable(
      doc,
      MARGIN_X + 8,
      row3Y - 28,
      innerW,
      [
        { label: "Metric", w: innerW * 0.37, bold: true },
        { label: "Actual", w: innerW * 0.21, align: "right" },
        { label: "Target", w: innerW * 0.21, align: "right" },
        { label: "Achieved", w: innerW * 0.21, align: "right" },
      ],
      tvaRows.slice(0, 7).map((r) => {
        const tone = achievementTone(r.achievement_pct);
        const pillColors =
          tone === "good"
            ? { bgRgb: hexToRgb("#dcfce7"), textRgb: hexToRgb("#15803d") }
            : tone === "warn"
              ? { bgRgb: hexToRgb("#eff6ff"), textRgb: hexToRgb("#1d4ed8") }
              : { bgRgb: hexToRgb("#fee2e2"), textRgb: hexToRgb("#b91c1c") };
        return [
          r.metric,
          fmtNum(r.actual, 0),
          fmtNum(r.target, 0),
          {
            pill: true,
            text: `${Number(r.achievement_pct || 0).toFixed(1)}%`,
            ...pillColors,
          },
        ];
      }),
      { rowH: 20, headerH: 18 }
    );
  }

  // Card 3.2: Unit Performance - Top 3 / Division Performance - Top 5 or Bottom 5
  const r3c2X = MARGIN_X + col3EqW + gap;
  const divPerf = data?.division_performance || {};
  const isUnitMode = divPerf.mode === "unit";
  const isBottomDivTab = !isUnitMode && divRankTab === "bottom";
  const topDivs = isUnitMode
    ? divPerf.top_3 || []
    : isBottomDivTab
      ? divPerf.bottom_5 || []
      : divPerf.top_5 || [];
  drawCardShell(
    doc,
    r3c2X,
    row3Y,
    col3EqW,
    row3H,
    isUnitMode
      ? "Unit Performance - Top 3"
      : isBottomDivTab
        ? "Division Performance - Bottom 5"
        : "Division Performance - Top 5",
    {
      text: `${divPerf.total_count || topDivs.length} Total`,
      bgRgb: hexToRgb("#eff6ff"),
      borderRgb: hexToRgb("#bfdbfe"),
      textRgb: hexToRgb("#1d4ed8"),
    }
  );
  if (topDivs.length) {
    const innerW = col3EqW - 16;
    drawCardTable(
      doc,
      r3c2X + 8,
      row3Y - 28,
      innerW,
      [
        { label: isUnitMode ? "Unit" : "Division (Unit)", w: innerW * 0.43, bold: true },
        { label: "Reg. (Ac)", w: innerW * 0.21, align: "right" },
        { label: "Crushed", w: innerW * 0.20, align: "right", bold: true },
        { label: "Yield", w: innerW * 0.16, align: "right" },
      ],
      topDivs.slice(0, 6).map((d) => [
        isUnitMode ? d.division : `${d.division} (${d.unit_code})`,
        fmtNum(d.registered_area, 0),
        fmtCompactTableCell(d.cane_crushed_mt, 0),
        Number(d.yield_ta || 0).toFixed(1),
      ]),
      { rowH: 20, headerH: 18 }
    );
  }

  // Card 3.3: Balance Area / Disposal Type Donut
  const r3c3X = r3c2X + col3EqW + gap;
  const dispItems = data?.balance_disposal?.items || [];
  drawCardShell(doc, r3c3X, row3Y, col3EqW, row3H, "Balance Area / Disposal Type", {
    text: `${fmtNum(data?.balance_disposal?.total_acres || 0, 0)} Ac`,
    bgRgb: hexToRgb("#fdf2f8"),
    borderRgb: hexToRgb("#fbcfe8"),
    textRgb: hexToRgb("#be185d"),
  });
  const disposalOption = buildDisposalDonutOption({ data, isDark: false });
  drawDonutWithLegend(
    doc,
    disposalOption,
    dispItems.map((it) => ({
      name: it.name,
      pctText: `${it.pct}%`,
      valText: fmtNum(it.acres, 0),
      color: DISPOSAL_COLORS[it.key] || "#94a3b8",
    })),
    "No disposal records found",
    r3c3X + 8,
    row3Y - 28,
    col3EqW - 16,
    row3H - 36
  );

  // PAGE 2: Row 4 (Season Comparison, Variety Performance, Crop Loan & Support / Ops Spend Donut) + Full Division Table
  doc.newPage();
  doc.drawBanner({
    title: "SAKTHI SUGARS - PERFORMANCE ANALYTICS (SEASON, VARIETY & SUPPORT)",
    meta: `Cycle: ${cycleLbl}  |  Year: ${seasonLbl}  |  Unit: ${unitLbl}  |  Division: ${divLbl}  |  Period: ${periodLbl}`,
    generated: `Generated ${new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}`,
  });

  const row4H = 210;
  const row4Y = doc.y;

  // Card 4.1: Season / FY Performance Comparison
  const compSeasons = data?.season_comparison?.seasons || [];
  const compMetrics = data?.season_comparison?.metrics || [];
  drawCardShell(
    doc,
    MARGIN_X,
    row4Y,
    col3EqW,
    row4H,
    isFyMode ? "FY Performance Comparison" : "Season Performance Comparison"
  );
  if (compMetrics.length && compSeasons.length) {
    const innerW = col3EqW - 16;
    const mW = innerW * 0.34;
    const chgW = innerW * 0.18;
    const sW = (innerW - mW - chgW) / compSeasons.length;
    drawCardTable(
      doc,
      MARGIN_X + 8,
      row4Y - 28,
      innerW,
      [
        { label: "Metric", w: mW, bold: true },
        ...compSeasons.map((s) => ({ label: s.label, w: sW, align: "right" })),
        { label: "2Y Chg", w: chgW, align: "right", bold: true },
      ],
      compMetrics.slice(0, 7).map((m) => {
        const dec = m.decimals || 0;
        const chg = m.change_pct;
        return [
          m.metric.replace(" (MT)", "").replace(" (Acres)", ""),
          ...(m.values || []).map((v) => fmtCompactTableCell(v, dec)),
          chg == null
            ? "-"
            : {
                text: `${chg >= 0 ? "+" : "-"}${Math.abs(chg).toFixed(1)}%`,
                bold: true,
                color: chg >= 0 ? hexToRgb("#15803d") : hexToRgb("#b91c1c"),
              },
        ];
      }),
      { rowH: 19, headerH: 18, fontSize: 6.9, headerFontSize: 6.7, padX: 3 }
    );
  }

  // Card 4.2: Variety Performance
  const r4c2X = MARGIN_X + col3EqW + gap;
  const varietyRows = data?.variety_performance?.rows || [];
  drawCardShell(doc, r4c2X, row4Y, col3EqW, row4H, "Variety Performance", {
    text: `${data?.variety_performance?.total_varieties || varietyRows.length} Varieties`,
    bgRgb: hexToRgb("#dcfce7"),
    borderRgb: hexToRgb("#bbf7d0"),
    textRgb: hexToRgb("#15803d"),
  });
  if (varietyRows.length) {
    const innerW = col3EqW - 16;
    drawCardTable(
      doc,
      r4c2X + 8,
      row4Y - 28,
      innerW,
      [
        { label: "Variety", w: innerW * 0.30, bold: true },
        { label: "Area", w: innerW * 0.19, align: "right" },
        { label: "Crushed", w: innerW * 0.19, align: "right" },
        { label: "Yield", w: innerW * 0.15, align: "right" },
        { label: "Share", w: innerW * 0.17, align: "right", bold: true },
      ],
      varietyRows.slice(0, 8).map((v) => [
        v.variety,
        fmtNum(v.area_acres, 0),
        v.crushed_mt > 0 ? fmtCompactTableCell(v.crushed_mt, 0) : "-",
        v.yield_ta > 0 ? v.yield_ta.toFixed(1) : "-",
        `${Number(v.share_pct || 0).toFixed(1)}%`,
      ]),
      { rowH: 18, headerH: 18, fontSize: 7.0, headerFontSize: 6.8, padX: 3 }
    );
  }

  // Card 4.3: Crop Loan & Support / Ops Spend Donut
  const r4c3X = r4c2X + col3EqW + gap;
  const isFin = supportMode === "financing";
  const supportBlock = isFin
    ? data?.support_overview?.financing
    : data?.support_overview?.ops_spend;
  const supportItems = supportBlock?.items || [];
  drawCardShell(
    doc,
    r4c3X,
    row4Y,
    col3EqW,
    row4H,
    isFin ? "Crop Loan & Support" : "Ops Spend Overview",
    {
      text: isFin ? "Financing" : "Ops Spend",
      bgRgb: hexToRgb("#faf5ff"),
      borderRgb: hexToRgb("#e9d5ff"),
      textRgb: hexToRgb("#9333ea"),
    }
  );
  const supportOption = buildSupportDonutOption({
    data,
    supportMode,
    isDark: false,
    asciiSafe: true,
  });
  drawDonutWithLegend(
    doc,
    supportOption,
    supportItems.map((it, idx) => ({
      name: it.name,
      pctText: `${it.pct}%`,
      valText: isFin
        ? `${fmtNum(it.acres, 0)} Ac`
        : `Rs.${Number(it.amount_cr || 0).toFixed(1)}Cr`,
      color: SUPPORT_COLORS[idx % SUPPORT_COLORS.length],
    })),
    "No operational spend recorded yet",
    r4c3X + 8,
    row4Y - 28,
    col3EqW - 16,
    row4H - 36
  );

  doc.y -= row4H + 12;

  // Full Unit / Division Performance Breakdown below Row 4
  const allRows = divPerf.all_divisions || [];
  if (allRows.length > 5) {
    doc.sectionTitle(
      isUnitMode ? "All Units Performance Breakdown" : "All Divisions Performance Breakdown",
      `${allRows.length} Total`
    );
    doc.table(
      [
        { label: "#", w: 34, align: "center" },
        { label: isUnitMode ? "Code" : "Unit", w: 62 },
        { label: isUnitMode ? "Unit Name" : "Division", w: 235.89, bold: true },
        { label: "Registered (Acres)", w: 115, align: "right" },
        { label: "Farmers", w: 95, align: "right" },
        { label: "Surveyed (Acres)", w: 105, align: "right" },
        { label: "Crushed (MT)", w: 120, align: "right", bold: true },
        { label: "Yield (T/Ac)", w: 70, align: "right" },
      ],
      allRows.map((d) => [
        d.rank,
        d.unit_code,
        d.division,
        fmtNum(d.registered_area, 0),
        fmtNum(d.farmers, 0),
        fmtNum(d.harvested_area, 0),
        fmtNum(d.cane_crushed_mt, 0),
        Number(d.yield_ta || 0).toFixed(1),
      ]),
      { rowH: 15.5, fontSize: 7.6 }
    );
  }

  const bytes = doc.toPdfUint8Array(
    `Sakthi Sugars Performance Analytics | Season ${seasonLbl} | ${unitLbl}`
  );
  return new Blob([bytes], { type: "application/pdf" });
}

export function downloadAnalyticsPdf(data, options = {}) {
  const blob = buildAnalyticsPdfBlob(data, options);
  const f = data?.filters || {};
  const seasonTag = f.season || options?.filters?.season || "season";
  const unitTag = f.unit || options?.filters?.unit || "ALL";
  triggerBlobDownload(blob, `sakthi_performance_analytics_season_${seasonTag}_${unitTag}.pdf`);
}
