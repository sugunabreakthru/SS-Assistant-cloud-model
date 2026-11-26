// Multi-page Landscape A4 PDF 1.4 & CSV generator for Sakthi Sugars Executive Dashboard.
// Renders the full Dashboard UI faithfully: 4 colored KPI cards, live ECharts trend graphs,
// Area Abstract & Calculated tables (all months), Registration Progress grid, and Cane Harvest matrices.

import {
  CONTENT_W,
  MARGIN_BOTTOM,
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
import { buildDashboardTrendOption, formatIndianMetric } from "./dashboardCharts.js";

const KPI_THEMES = {
  pink: {
    border: hexToRgb("#fbcfe8"),
    accent: hexToRgb("#db2777"),
    bg: hexToRgb("#fdf4f8"),
    iconBg: hexToRgb("#fce7f3"),
  },
  green: {
    border: hexToRgb("#bbf7d0"),
    accent: hexToRgb("#16a34a"),
    bg: hexToRgb("#f2fdf6"),
    iconBg: hexToRgb("#dcfce7"),
  },
  blue: {
    border: hexToRgb("#bfdbfe"),
    accent: hexToRgb("#2563eb"),
    bg: hexToRgb("#f2f7ff"),
    iconBg: hexToRgb("#dbeafe"),
  },
  purple: {
    border: hexToRgb("#e9d5ff"),
    accent: hexToRgb("#9333ea"),
    bg: hexToRgb("#faf5ff"),
    iconBg: hexToRgb("#f3e8ff"),
  },
};

function drawKpiGlyph(doc, cx, cy, accent, iconOverride) {
  const col = (KPI_THEMES[accent] || KPI_THEMES.blue).accent;
  if (iconOverride === "clock") {
    doc.circleStroke(cx, cy, 5.5, col, 1.15);
    doc.line(cx, cy, cx, cy + 3.2, col, 1.1);
    doc.line(cx, cy, cx + 2.5, cy - 1.2, col, 1.1);
    return;
  }
  if (accent === "pink") {
    // Stylized twin cane stalks
    doc.line(cx - 2, cy - 5, cx - 2, cy + 5, col, 1.4);
    doc.line(cx + 2, cy - 5, cx + 2, cy + 5.5, col, 1.4);
    doc.line(cx - 3.5, cy - 1, cx - 0.5, cy - 1, col, 0.9);
    doc.line(cx + 0.5, cy + 1, cx + 3.5, cy + 1, col, 0.9);
    doc.line(cx - 2, cy + 2.5, cx - 5, cy + 4.2, col, 1.1);
    doc.line(cx + 2, cy + 3, cx + 5, cy + 4.8, col, 1.1);
  } else if (accent === "green") {
    // Stylized field & sprout
    doc.line(cx - 5.5, cy - 3.5, cx + 5.5, cy - 2, col, 1.2);
    doc.line(cx - 4.5, cy - 5.2, cx + 4.5, cy - 3.8, col, 1.1);
    doc.line(cx, cy - 2, cx, cy + 3.5, col, 1.2);
    doc.polygon(
      [
        [cx, cy + 0.5],
        [cx - 4.5, cy + 3.5],
        [cx - 1.2, cy + 4.2],
      ],
      col
    );
    doc.polygon(
      [
        [cx, cy + 1.5],
        [cx + 4.5, cy + 4.5],
        [cx + 1.2, cy + 5],
      ],
      col
    );
  } else if (accent === "purple") {
    // Map pin
    doc.circleStroke(cx, cy + 1.2, 4, col, 1.2);
    doc.circleFill(cx, cy + 1.2, 1.4, col);
    doc.polygon(
      [
        [cx - 3, cy - 1],
        [cx + 3, cy - 1],
        [cx, cy - 5.5],
      ],
      col
    );
  } else {
    // Trophy
    doc.rectStroke(cx - 3.5, cy + 4.8, 7, 5, col, 1.15);
    doc.line(cx, cy - 0.2, cx, cy - 3.5, col, 1.2);
    doc.line(cx - 3, cy - 3.8, cx + 3, cy - 3.8, col, 1.3);
  }
}

function drawExecutiveKpisRow(doc, kpis) {
  const list = (kpis || []).slice(0, 4);
  if (!list.length) return;

  const gap = 10;
  const cardW = (CONTENT_W - gap * (list.length - 1)) / list.length;
  const cardH = 62;
  const accentsOrder = ["pink", "green", "blue", "purple"];

  doc.ensureSpace(cardH + 12);
  const topY = doc.y;

  list.forEach((kpi, idx) => {
    const accent = kpi.accent || accentsOrder[idx % accentsOrder.length];
    const theme = KPI_THEMES[accent] || KPI_THEMES.blue;
    const x = MARGIN_X + idx * (cardW + gap);

    doc.roundedCard(x, topY, cardW, cardH, 6, theme.bg, theme.border, 0.75);
    // Left accent stripe matching .exec-kpi-card border-left-width: 4px
    doc.rectFill(x, topY - 2, 3.2, cardH - 4, theme.accent);

    // Icon badge
    const iconBoxX = x + 10;
    const iconBoxY = topY - 11;
    doc.roundedRectFill(iconBoxX, iconBoxY, 20, 20, 5, theme.iconBg);
    drawKpiGlyph(doc, iconBoxX + 10, iconBoxY - 10, accent, kpi.icon);

    // Title
    const titleX = x + 36;
    const titleW = cardW - 44;
    doc.text(fitText(kpi.title || kpi.label || "", titleW, 7.8, true), titleX, topY - 16, {
      size: 7.8,
      bold: true,
      color: hexToRgb("#475569"),
    });

    // Value + Unit
    const valText = formatIndianMetric(
      kpi.value,
      kpi.decimals ?? (kpi.is_integer ? 0 : null)
    );
    const valW = measureTextWidth(valText, 13.5, true);
    doc.text(valText, titleX, topY - 36, {
      size: 13.5,
      bold: true,
      color: hexToRgb("#0f172a"),
    });
    if (kpi.unit) {
      doc.text(fitText(kpi.unit, Math.max(20, titleW - valW - 55), 8.2, true), titleX + valW + 4, topY - 35.5, {
        size: 8.2,
        bold: true,
        color: hexToRgb("#1e293b"),
      });
    }

    // Subtitle
    if (kpi.subtitle || kpi.change) {
      doc.text(
        fitText(kpi.subtitle || kpi.change || "", titleW - 50, 7.2),
        titleX,
        topY - 49.5,
        {
          size: 7.2,
          color: hexToRgb("#64748b"),
        }
      );
    }

    // Delta pill on bottom right (matches .exec-kpi-delta-col)
    const hasDelta =
      kpi.delta_pct !== null &&
      kpi.delta_pct !== undefined &&
      !Number.isNaN(Number(kpi.delta_pct));
    if (hasDelta) {
      const deltaNum = Number(kpi.delta_pct);
      const isUp = deltaNum >= 0;
      const pillStr = `${isUp ? "+" : "-"}${Math.abs(deltaNum).toFixed(1)}%`;
      const pillW = Math.max(36, measureTextWidth(pillStr, 7.2, true) + 10);
      const pillX = x + cardW - 8 - pillW;
      doc.pill(pillStr, pillX, topY - 29, {
        h: 13,
        r: 3.5,
        fixedW: pillW,
        bgRgb: isUp ? hexToRgb("#dcfce7") : hexToRgb("#fee2e2"),
        textRgb: isUp ? hexToRgb("#15803d") : hexToRgb("#b91c1c"),
        fontSize: 7.2,
        bold: true,
      });
      if (kpi.delta_label) {
        doc.text(fitText(kpi.delta_label, 68, 6.6), x + cardW - 76, topY - 49.5, {
          size: 6.6,
          color: hexToRgb("#64748b"),
          align: "right",
          boxW: 68,
        });
      }
    }
  });

  doc.y -= cardH + 10;
}

function drawExecutiveTrendChartsPair(doc, executiveCharts, chartModes = {}) {
  if (!executiveCharts) return;
  const cards = [];
  if (executiveCharts.crushing) {
    cards.push({ cfg: executiveCharts.crushing, variant: "crushing" });
  }
  if (executiveCharts.closing_balance) {
    cards.push({ cfg: executiveCharts.closing_balance, variant: "closing_balance" });
  }
  if (!cards.length) return;

  const gap = 12;
  const cardW = cards.length === 2 ? (CONTENT_W - gap) / 2 : CONTENT_W;
  const headerH = 38;
  const chartImgW = cardW - 16;
  const chartImgH = 196;
  const cardH = headerH + chartImgH + 8;

  doc.ensureSpace(cardH + 10);
  const topY = doc.y;

  cards.forEach(({ cfg, variant }, idx) => {
    const x = MARGIN_X + idx * (cardW + gap);
    const isPink = variant === "crushing";
    const mode = chartModes?.[variant] || "primary";
    const points = cfg.points || [];

    doc.roundedCard(
      x,
      topY,
      cardW,
      cardH,
      7,
      [1, 1, 1],
      hexToRgb("#e2e8f0"),
      0.85
    );

    // Card header icon + title + subtitle
    const iconBg = isPink ? hexToRgb("#fdf2f8") : hexToRgb("#f0fdf4");
    doc.roundedRectFill(x + 10, topY - 9, 20, 20, 5, iconBg);
    drawKpiGlyph(doc, x + 20, topY - 19, isPink ? "pink" : "green");

    doc.text(fitText(cfg.title || "", cardW - 106, 9.5, true), x + 36, topY - 17, {
      size: 9.5,
      bold: true,
      color: hexToRgb("#0f172a"),
    });
    const subTxt = mode === "yoy" ? cfg.yoy_subtitle || cfg.subtitle : cfg.subtitle;
    doc.text(fitText(subTxt || "", cardW - 106, 7.2), x + 36, topY - 28, {
      size: 7.2,
      color: hexToRgb("#64748b"),
    });

    // Mode pill on top right (MoM / YoY) matching active toggle
    const modeLabel = mode === "yoy" ? "YoY View" : "MoM View";
    const badgeW = 46;
    doc.pill(modeLabel, x + cardW - badgeW - 10, topY - 10, {
      h: 14,
      r: 4,
      fixedW: badgeW,
      bgRgb: hexToRgb("#166534"),
      textRgb: [1, 1, 1],
      fontSize: 6.8,
    });

    // Render ECharts chart at 3x DPR matching card geometry
    if (points.length === 0) {
      doc.roundedCard(
        x + 10,
        topY - headerH,
        chartImgW,
        chartImgH,
        5,
        hexToRgb("#f8fafc"),
        hexToRgb("#cbd5e1"),
        0.6
      );
      doc.text(
        `No monthly ${isPink ? "weighment crushing" : "registered area closing balance"} records available.`,
        x + 16,
        topY - headerH - chartImgH / 2,
        {
          size: 8.2,
          color: hexToRgb("#64748b"),
          align: "center",
          boxW: chartImgW - 12,
        }
      );
    } else {
      const option = buildDashboardTrendOption({
        seriesCfg: cfg,
        mode,
        variant,
        isDark: false,
        isExpanded: false,
      });
      // Render at aspect matching chartImgW : chartImgH (~1.92:1, ~520x270)
      const jpeg = renderEChartToJpeg(option, {
        width: 520,
        height: 274,
        pixelRatio: 3,
      });
      if (jpeg) {
        doc.drawJpeg(jpeg, x + 8, topY - headerH, chartImgW, chartImgH);
      }
    }
  });

  doc.y -= cardH + 12;
}

function computeCalculatedTableFallback(areaAbstract) {
  if (!areaAbstract || !Array.isArray(areaAbstract.months) || areaAbstract.months.length === 0) {
    return null;
  }
  const ms = areaAbstract.months;
  const rows = areaAbstract.rows || [];
  const getRowVals = (key) => rows.find((r) => r.key === key)?.values || [];

  const plantVals = getRowVals("registered_plant");
  const ratoonVals = getRowVals("registered_ratoon");
  const plotOverVals = getRowVals("plot_over_harvested");
  const initialOpening = Number(
    ms[0]?.opening ?? rows.find((r) => r.key === "opening")?.values?.[0] ?? 0
  );

  const calcOpeningVals = [];
  const calcPlantVals = [];
  const calcRatoonVals = [];
  const calcPlotOverVals = [];
  const calcClosingVals = [];
  let runningOpening = initialOpening;

  for (let i = 0; i < ms.length; i++) {
    const pVal = Number(plantVals[i] ?? 0);
    const rVal = Number(ratoonVals[i] ?? 0);
    const poVal = Number(plotOverVals[i] ?? 0);
    const closingVal = Math.round((runningOpening + pVal + rVal - poVal) * 100) / 100;
    calcOpeningVals.push(runningOpening);
    calcPlantVals.push(pVal);
    calcRatoonVals.push(rVal);
    calcPlotOverVals.push(poVal);
    calcClosingVals.push(closingVal);
    runningOpening = closingVal;
  }

  return {
    title: "Calculated Table",
    months: ms,
    rows: [
      { key: "opening", label: "Opening", values: calcOpeningVals },
      { key: "registered_plant", label: "Registered Plant Crop *", values: calcPlantVals },
      { key: "registered_ratoon", label: "Registered Ratoon Crop *", values: calcRatoonVals },
      { key: "plot_over_harvested", label: "Plot Over / Harvested", values: calcPlotOverVals },
      { key: "closing", label: "Closing", values: calcClosingVals },
    ],
  };
}

function renderMonthMatrixTable(doc, title, subtitle, badge, months, rows, closingStyleKey = "closing") {
  if (!months?.length || !rows?.length) return;

  // In Landscape A4 (781.89 pt), up to 13 months fit cleanly alongside Particulars (128 pt)
  const chunkSize = 13;
  for (let start = 0; start < months.length; start += chunkSize) {
    const sliceMonths = months.slice(start, start + chunkSize);
    const rangeTag = `${sliceMonths[0].label || sliceMonths[0].period} - ${sliceMonths[sliceMonths.length - 1].label || sliceMonths[sliceMonths.length - 1].period}`;
    const secTitle = months.length > chunkSize ? `${title} (${rangeTag})` : title;

    doc.sectionTitle(secTitle, subtitle || rangeTag, start === 0 ? badge : null);

    const firstColW = Math.min(156, Math.max(122, CONTENT_W - sliceMonths.length * 49));
    const colW = (CONTENT_W - firstColW) / sliceMonths.length;
    const cols = [
      { label: "Particulars", w: firstColW, bold: true },
      ...sliceMonths.map((m) => ({
        label: m.label || m.period,
        w: colW,
        align: "right",
      })),
    ];

    const tRows = rows.map((row) => {
      const vals = (row.values || []).slice(start, start + chunkSize);
      const isHighlight = row.key === closingStyleKey || row.key === "closing";
      return [
        { text: row.label, bold: true },
        ...vals.map((v) => ({ text: fmtNum(v, 2), bold: isHighlight })),
      ];
    });

    doc.table(cols, tRows, {
      fontSize: sliceMonths.length > 10 ? 7.1 : 7.6,
      headerFontSize: sliceMonths.length > 10 ? 7.0 : 7.5,
      rowH: 16.5,
      padX: 3.5,
      rowBgFn: (_, idx) => {
        const key = rows[idx]?.key;
        if (key === "closing") {
          return closingStyleKey === "calculated" ? hexToRgb("#eff6ff") : hexToRgb("#f0fdf4");
        }
        if (key === "plot_over_harvested") return hexToRgb("#fff1f2");
        return idx % 2 === 1 ? [0.985, 0.99, 0.996] : null;
      },
    });
  }
}

function renderRegistrationProgressGrid(doc, regProg) {
  const tables = regProg?.tables || [];
  if (!tables.length) return;

  doc.sectionTitle("Registration Progress", regProg.fy_label || "");

  // Pair tables 2-per-row just like .cane-progress-grid
  for (let i = 0; i < tables.length; i += 2) {
    const pair = tables.slice(i, i + 2);
    const gap = 12;
    const tblW = pair.length === 2 ? (CONTENT_W - gap) / 2 : CONTENT_W;
    const maxRows = Math.max(...pair.map((t) => (t.rows?.length || 0) + (t.total ? 1 : 0)));
    const blockH = 22 + 18 + maxRows * 15.5 + 8;

    doc.ensureSpace(Math.min(blockH, 160));
    const startY = doc.y;
    let lowestY = startY;

    pair.forEach((tbl, pIdx) => {
      doc.y = startY;
      const sx = MARGIN_X + pIdx * (tblW + gap);

      // Mini card header
      doc.rectFill(sx, doc.y, tblW, 20, hexToRgb("#f8fafc"));
      doc.rectStroke(sx, doc.y, tblW, 20, hexToRgb("#cbd5e1"), 0.55);
      doc.text(fitText(tbl.title || "Progress", tblW - 80, 8.6, true), sx + 8, doc.y - 13, {
        size: 8.6,
        bold: true,
        color: hexToRgb("#0f172a"),
      });
      if (regProg.fy_label) {
        doc.text(regProg.fy_label, sx, doc.y - 13, {
          size: 7.4,
          color: hexToRgb("#64748b"),
          align: "right",
          boxW: tblW - 8,
        });
      }
      doc.y -= 20;

      const mW = tblW * 0.31;
      const numW = (tblW - mW) / 3;
      const pCols = [
        { label: "Month", w: mW, bold: true },
        { label: "Target", w: numW, align: "right" },
        { label: "Registration", w: numW, align: "right", bold: true },
        { label: "Achieved %", w: numW, align: "right" },
      ];
      const pRows = (tbl.rows || []).map((r) => [
        r.label,
        fmtNum(r.target, 2),
        fmtNum(r.registration, 2),
        `${fmtNum(r.achieved_pct, 2)}%`,
      ]);
      const footerRow = tbl.total
        ? [
            tbl.total.label || "Total",
            fmtNum(tbl.total.target, 2),
            fmtNum(tbl.total.registration, 2),
            `${fmtNum(tbl.total.achieved_pct, 2)}%`,
          ]
        : null;

      doc.table(pCols, pRows, {
        startX: sx,
        totalW: tblW,
        headerH: 17,
        rowH: 15,
        fontSize: 7.5,
        headerFontSize: 7.3,
        footerRow,
        keepHeaderWithRows: false,
      });

      if (doc.y < lowestY) lowestY = doc.y;
    });

    doc.y = lowestY;
  }
}

function renderGroupedMatrixSection(doc, title, metaLabel, firstColLabel, rows, totalRow, contributionRow, includeYield) {
  if (!rows?.length) return;
  const groups = [
    { key: "small", label: "Small Farmer (< 2.5 ac)" },
    { key: "medium", label: "Medium Farmer (2.5 - 5.0 ac)" },
    { key: "large", label: "Large Farmer (> 5.0 ac)" },
    { key: "total", label: "Total" },
  ];

  const subCols = includeYield
    ? [
        { label: "Count", weight: 28 },
        { label: "%", weight: 20.5 },
        { label: "Extent", weight: 29.5 },
        { label: "%", weight: 20.5 },
        { label: "Qty", weight: 39.5 },
        { label: "%", weight: 20.5 },
        { label: "Yield", weight: 24.5 },
      ]
    : [
        { label: "Count", weight: 31 },
        { label: "%", weight: 21.5 },
        { label: "Extent", weight: 33 },
        { label: "%", weight: 21.5 },
        { label: "Qty", weight: 42 },
        { label: "%", weight: 21.5 },
      ];

  const fontSize = includeYield ? 5.8 : 6.1;
  const headerFontSize = includeYield ? 5.8 : 6.0;
  const padX = includeYield ? 1.5 : 1.8;
  const rowH = 15;
  const headerH = 15.5;
  const superH = 16;

  // Size Particulars column to fit all row labels cleanly without truncation
  const allLabels = [
    firstColLabel,
    ...rows.map((r) => r.label || ""),
    totalRow?.label || "",
    contributionRow?.label || "",
  ];
  const maxLabelW = Math.max(
    ...allLabels.map((lbl) => measureTextWidth(lbl, fontSize, true))
  );
  const firstW = Math.min(108, Math.max(66, Math.ceil(maxLabelW + padX * 2 + 5)));
  const groupW = (CONTENT_W - firstW) / groups.length;
  const totalSubWeight = subCols.reduce((acc, c) => acc + c.weight, 0);
  const subColWidths = subCols.map((sc) => (sc.weight / totalSubWeight) * groupW);

  const totalRowsCount =
    rows.length + (totalRow ? 1 : 0) + (contributionRow ? 1 : 0);
  const fullBlockH = 21 + superH + headerH + totalRowsCount * rowH + 10;
  doc.ensureSpace(Math.min(fullBlockH, 480));

  doc.sectionTitle(title, metaLabel);

  // Super-header bar for all 4 Farmer Group titles side-by-side
  doc.ensureSpace(superH + headerH + rowH);
  doc.rectFill(MARGIN_X, doc.y, CONTENT_W, superH, hexToRgb("#eef2f6"));
  doc.rectStroke(MARGIN_X, doc.y, CONTENT_W, superH, hexToRgb("#cbd5e1"), 0.55);
  doc.text("Farmer Category", MARGIN_X + padX, doc.y - 11, {
    size: 6.4,
    bold: true,
    color: hexToRgb("#475569"),
  });
  groups.forEach((g, gIdx) => {
    const gx = MARGIN_X + firstW + gIdx * groupW;
    doc.line(gx, doc.y, gx, doc.y - superH, hexToRgb("#cbd5e1"), 0.6);
    doc.text(fitText(g.label, groupW - 4, 6.8, true), gx, doc.y - 11, {
      size: 6.8,
      bold: true,
      color: hexToRgb("#1e293b"),
      align: "center",
      boxW: groupW,
    });
  });
  doc.y -= superH;

  const cols = [{ label: firstColLabel, w: firstW, bold: true }];
  const groupDividerCols = [];
  groups.forEach((_, gIdx) => {
    groupDividerCols.push(1 + gIdx * subCols.length);
    subCols.forEach((sc, sIdx) =>
      cols.push({ label: sc.label, w: subColWidths[sIdx], align: "right" })
    );
  });

  const mapRowCells = (r, zeroMetrics = false) => {
    const cells = [{ text: r.label, bold: true }];
    groups.forEach((g) => {
      const d = r[g.key] || {};
      cells.push(zeroMetrics ? "0" : fmtNum(d.count, 0));
      cells.push(`${fmtNum(d.count_pct, 0)}%`);
      cells.push(zeroMetrics ? "0" : fmtNum(d.extent, 0));
      cells.push(`${fmtNum(d.extent_pct, 0)}%`);
      cells.push(zeroMetrics ? "0" : fmtNum(d.quantity, 0));
      cells.push(`${fmtNum(d.quantity_pct, 0)}%`);
      if (includeYield) cells.push(fmtNum(d.yield, 2));
    });
    return cells;
  };

  const bodyRows = rows.map((r) => mapRowCells(r, false));
  if (totalRow) bodyRows.push(mapRowCells(totalRow, false));
  if (contributionRow) bodyRows.push(mapRowCells(contributionRow, true));

  doc.table(cols, bodyRows, {
    headerH,
    rowH,
    fontSize,
    headerFontSize,
    padX,
    groupDividerCols,
    rowBgFn: (_, idx) => {
      if (idx >= rows.length) return hexToRgb("#f1f5f9");
      return idx % 2 === 1 ? [0.985, 0.99, 0.996] : null;
    },
  });
}

function renderCaneHarvestSections(doc, reportData) {
  const ho = reportData.harvest_overview;
  const ro = reportData.registration_overview;
  const fyMeta =
    ho?.period_label ||
    ro?.period_label ||
    (ho?.fy_label ? `FY ${ho.fy_label}` : ro?.fy_label ? `FY ${ro.fy_label}` : "");
  const asOnMeta = ho?.as_on_label ? `${fyMeta} | As on ${ho.as_on_label}` : fyMeta;

  if (ho) {
    if (ho.yield_by_farmer_type) {
      const yft = ho.yield_by_farmer_type;
      doc.sectionTitle("Harvest OverView - Yield By Farmer Type", fyMeta);
      doc.table(
        [
          { label: "Particulars", w: 241.89, bold: true },
          { label: "Small (< 2.5 ac)", w: 135, align: "right" },
          { label: "Medium (2.5 - 5.0 ac)", w: 135, align: "right" },
          { label: "Large (> 5.0 ac)", w: 135, align: "right" },
          { label: "Tonnage", w: 135, align: "right", bold: true },
        ],
        [
          [
            "Median Yield (In Tonnes)",
            fmtNum(yft.median_yield?.small, 2),
            fmtNum(yft.median_yield?.medium, 2),
            fmtNum(yft.median_yield?.large, 2),
            fmtNum(yft.median_yield?.total, 2),
          ],
          [
            "Average Yield (In Tonnes)",
            fmtNum(yft.average_yield?.small, 2),
            fmtNum(yft.average_yield?.medium, 2),
            fmtNum(yft.average_yield?.large, 2),
            fmtNum(yft.average_yield?.total, 2),
          ],
        ]
      );
    }

    renderGroupedMatrixSection(
      doc,
      "Categorisation (Avg.Yield)",
      asOnMeta,
      "Particulars",
      ho.categorisation_rows,
      ho.categorisation_total,
      ho.categorisation_contribution,
      false
    );

    if (ho.crop_life_cycle) {
      const clc = ho.crop_life_cycle;
      doc.sectionTitle("Crop Life Cycle by Farmer Type", fyMeta);
      doc.table(
        [
          { label: "Particulars", w: 241.89, bold: true },
          { label: "Small (< 2.5 ac)", w: 135, align: "right" },
          { label: "Medium (2.5 - 5.0 ac)", w: 135, align: "right" },
          { label: "Large (> 5.0 ac)", w: 135, align: "right" },
          { label: "Total Count", w: 135, align: "right", bold: true },
        ],
        [
          [
            "Median Crop Life Cycle (In Days)",
            fmtNum(clc.median_days?.small, 0),
            fmtNum(clc.median_days?.medium, 0),
            fmtNum(clc.median_days?.large, 0),
            fmtNum(clc.median_days?.total, 0),
          ],
          [
            "Average Crop Life Cycle (In Days)",
            fmtNum(clc.average_days?.small, 0),
            fmtNum(clc.average_days?.medium, 0),
            fmtNum(clc.average_days?.large, 0),
            fmtNum(clc.average_days?.total, 0),
          ],
        ]
      );
    }

    renderGroupedMatrixSection(
      doc,
      "Harvesting Cycle In Days",
      asOnMeta,
      "Particulars",
      ho.harvest_cycle_rows,
      ho.harvest_cycle_total,
      null,
      true
    );
  }

  if (ro) {
    const shareCards = [];
    if (ro.crop_rows?.length) {
      shareCards.push({ title: "Crop Registration", firstCol: "Crop", rows: ro.crop_rows });
    }
    if (ro.variety_rows?.length) {
      shareCards.push({ title: "Variety Registration", firstCol: "Variety", rows: ro.variety_rows });
    }
    if (shareCards.length) {
      doc.sectionTitle("Registration OverView - Crop & Variety Registration", fyMeta);
      const gap = 12;
      const tblW = shareCards.length === 2 ? (CONTENT_W - gap) / 2 : CONTENT_W;
      const startY = doc.y;
      let lowestY = startY;
      shareCards.forEach((sc, idx) => {
        doc.y = startY;
        const sx = MARGIN_X + idx * (tblW + gap);
        doc.rectFill(sx, doc.y, tblW, 18, hexToRgb("#f8fafc"));
        doc.rectStroke(sx, doc.y, tblW, 18, hexToRgb("#cbd5e1"), 0.55);
        doc.text(sc.title, sx + 8, doc.y - 12, { size: 8.5, bold: true, color: hexToRgb("#0f172a") });
        doc.y -= 18;
        const body = sc.rows.filter((r) => !r.is_total);
        const tot = sc.rows.find((r) => r.is_total);
        doc.table(
          [
            { label: sc.firstCol, w: tblW * 0.46, bold: true },
            { label: "Acre", w: tblW * 0.27, align: "right" },
            { label: "Percentage", w: tblW * 0.27, align: "right", bold: true },
          ],
          body.map((r) => [r.label, fmtNum(r.acre, 0), `${fmtNum(r.percentage, 0)}%`]),
          {
            startX: sx,
            totalW: tblW,
            headerH: 16,
            rowH: 15,
            fontSize: 7.5,
            footerRow: tot ? [tot.label, fmtNum(tot.acre, 0), `${fmtNum(tot.percentage, 0)}%`] : null,
            keepHeaderWithRows: false,
          }
        );
        if (doc.y < lowestY) lowestY = doc.y;
      });
      doc.y = lowestY;
    }

    if (ro.matrix_sections?.length && ro.farmer_categories?.length) {
      doc.sectionTitle("Category of Farmers", asOnMeta);
      const cats = ro.farmer_categories;
      const firstW = 160;
      const secW = 92;
      const catW = (CONTENT_W - firstW - secW) / cats.length;
      const cols = [
        { label: "Particulars", w: firstW, bold: true },
        { label: "Section", w: secW },
        ...cats.map((fc) => ({
          label: `${fc.label}${fc.sublabel ? ` ${fc.sublabel}` : ""}`,
          w: catW,
          align: "right",
        })),
      ];
      const mRows = [];
      ro.matrix_sections.forEach((sec) => {
        (sec.rows || []).forEach((r, rIdx) => {
          mRows.push([
            r.label,
            rIdx === 0 ? sec.section_title : "",
            ...cats.map((fc) => String(r.values?.[fc.key] ?? "-")),
          ]);
        });
      });
      doc.table(cols, mRows, { fontSize: 7.4, headerFontSize: 7.2, rowH: 15.5 });
    }

    if (ro.notes?.length) {
      ro.notes.forEach((n) => {
        const lines = wrapText(n, CONTENT_W - 12, 7.2);
        doc.ensureSpace(lines.length * 10 + 4);
        lines.forEach((ln) => {
          doc.text(ln, MARGIN_X + 6, doc.y - 8, { size: 7.2, color: hexToRgb("#475569") });
          doc.y -= 10;
        });
      });
    }
  }
}

/**
 * Builds the visual Landscape PDF Blob for the active Executive Dashboard report.
 */
export function buildDashboardPdfBlob(reportData, options = {}) {
  const doc = new PdfDocBuilder();
  const f = reportData?.filters || {};
  const reportTitle = reportData?.report_title || "Executive Dashboard Report";
  const unitLbl = options?.unitLabel || f.unit || "All Units";
  const divLbl = f.division === "ALL" ? "All Divisions" : f.division || "All Divisions";
  const startLbl = `${options?.startMonthLabel || f.start_month || 1} ${f.start_year || ""}`.trim();
  const endLbl = `${options?.endMonthLabel || f.end_month || 12} ${f.end_year || ""}`.trim();
  const periodLbl = `${startLbl} - ${endLbl}`;

  // 1. Top Executive Header Banner
  doc.drawBanner({
    title: "SAKTHI SUGARS LIMITED - EXECUTIVE DASHBOARD",
    meta: `Report: ${reportTitle}  |  Unit: ${unitLbl}  |  Division: ${divLbl}  |  Period: ${periodLbl}`,
    generated: `Generated: ${new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}`,
  });

  // 2. 4 Colored-Accent KPI Cards in 1 row (matches .exec-kpi-grid)
  const kpis =
    reportData.report_type === "cane_harvest"
      ? reportData.harvest_kpis || reportData.executive_kpis || []
      : reportData.executive_kpis || [];
  drawExecutiveKpisRow(doc, kpis);

  // 3. 2 Side-by-Side Live ECharts Trend Charts (Overview & Cane Review)
  if (reportData.report_type !== "cane_harvest" && reportData.executive_charts) {
    drawExecutiveTrendChartsPair(doc, reportData.executive_charts, options.chartModes);
  }

  // 4. Below-the-graph tables matching each report type
  if (reportData.report_type === "cane_review") {
    const areaAbstract = reportData.area_abstract;
    if (areaAbstract?.months?.length) {
      const dbRows = (areaAbstract.rows || []).filter((r) => r.key !== "calculated");
      renderMonthMatrixTable(
        doc,
        areaAbstract.title || "Area Abstract in Acres",
        `${areaAbstract.months[0].label} - ${areaAbstract.months[areaAbstract.months.length - 1].label}`,
        {
          text: "Direct Database",
          bgRgb: hexToRgb("#eff6ff"),
          borderRgb: hexToRgb("#bfdbfe"),
          textRgb: hexToRgb("#1d4ed8"),
        },
        areaAbstract.months,
        dbRows,
        "closing"
      );
    }

    const calcTable =
      reportData.calculated_table ||
      reportData.area_abstract?.calculated_table ||
      computeCalculatedTableFallback(areaAbstract);
    if (calcTable?.months?.length) {
      renderMonthMatrixTable(
        doc,
        calcTable.title || "Calculated Table",
        `${calcTable.months[0].label} - ${calcTable.months[calcTable.months.length - 1].label}`,
        {
          text: "Formula: Closing = Opening + Plant + Ratoon - Plot Over",
          bgRgb: hexToRgb("#f0fdf4"),
          borderRgb: hexToRgb("#bbf7d0"),
          textRgb: hexToRgb("#15803d"),
        },
        calcTable.months,
        calcTable.rows || [],
        "calculated"
      );
    }

    if (reportData.registration_progress?.tables?.length) {
      renderRegistrationProgressGrid(doc, reportData.registration_progress);
    }

    const notes = [];
    if (areaAbstract?.footnote) notes.push(areaAbstract.footnote);
    if (areaAbstract || calcTable) {
      notes.push(
        "Note : In Calculated Table, Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested. Each subsequent month's Opening equals the previous month's calculated Closing."
      );
    }
    notes.forEach((n) => {
      const lines = wrapText(n, CONTENT_W - 12, 7.2);
      doc.ensureSpace(lines.length * 10 + 4);
      lines.forEach((ln) => {
        doc.text(ln, MARGIN_X + 6, doc.y - 8, { size: 7.2, color: hexToRgb("#475569") });
        doc.y -= 10;
      });
    });
  } else if (reportData.report_type === "cane_harvest") {
    renderCaneHarvestSections(doc, reportData);
  } else if (Array.isArray(reportData.rows) && reportData.rows.length > 0) {
    const rawRows = reportData.rows;
    doc.sectionTitle(
      `${reportTitle} - Unit & Division Breakdown`,
      `${rawRows.length} ${rawRows.length === 1 ? "Record" : "Records"}`
    );

    const colsList = reportData.columns?.length
      ? reportData.columns
      : Object.keys(rawRows[0] || {});
    const selectedCols = colsList.slice(0, 10);
    if (selectedCols.length > 0) {
      const firstW = Math.min(130, CONTENT_W / selectedCols.length + 20);
      const restW =
        selectedCols.length > 1
          ? (CONTENT_W - firstW) / (selectedCols.length - 1)
          : 0;
      const cols = selectedCols.map((c, idx) => ({
        label: String(c)
          .replace(/_Acres|_Tonnes|PerAcre/g, "")
          .replace(/([A-Z])/g, " $1")
          .trim(),
        w: idx === 0 ? firstW : restW,
        align: typeof rawRows[0]?.[c] === "number" ? "right" : "left",
        bold: idx === 0,
      }));
      const rows = rawRows.map((r) =>
        selectedCols.map((c) => {
          const val = r[c];
          if (typeof val === "number") {
            return fmtNum(val, Number.isInteger(val) ? 0 : 2);
          }
          return String(val ?? "-");
        })
      );
      doc.table(cols, rows, {
        fontSize: selectedCols.length > 7 ? 7.2 : 7.8,
        headerFontSize: selectedCols.length > 7 ? 7.0 : 7.6,
      });
    }
  }

  const bytes = doc.toPdfUint8Array(
    `Sakthi Sugars Dashboard | ${reportTitle} | ${unitLbl} | ${periodLbl}`
  );
  return new Blob([bytes], { type: "application/pdf" });
}

/**
 * Download Executive Dashboard Report as a PDF file.
 */
export function downloadDashboardPdf(reportData, options = {}) {
  const blob = buildDashboardPdfBlob(reportData, options);
  const f = reportData?.filters || {};
  const reportType = (reportData?.report_type || "dashboard").replace(/\s+/g, "_");
  const unit = f.unit || "ALL";
  const startYr = f.start_year || "";
  const endYr = f.end_year || "";
  const period = startYr && endYr ? `${startYr}_${endYr}` : "report";
  triggerBlobDownload(blob, `sakthi_${reportType}_${unit}_${period}.pdf`);
}

/**
 * Download Executive Dashboard Data as a CSV file.
 */
export function downloadDashboardCsv(reportData, options = {}) {
  const f = reportData?.filters || {};
  const reportTitle = reportData?.report_title || "Executive Dashboard Report";
  const unitLbl = options?.unitLabel || f.unit || "ALL";
  const divLbl = f.division === "ALL" ? "All Divisions" : f.division || "ALL";
  const periodLbl = `${options?.startMonthLabel || f.start_month || 1} ${f.start_year || ""} - ${options?.endMonthLabel || f.end_month || 12} ${f.end_year || ""}`.trim();

  const lines = [];

  lines.push(`"SAKTHI SUGARS LIMITED - EXECUTIVE DASHBOARD REPORT"`);
  lines.push(`"Report Title","${reportTitle.replace(/"/g, '""')}"`);
  lines.push(`"Unit","${unitLbl.replace(/"/g, '""')}"`);
  lines.push(`"Division","${divLbl.replace(/"/g, '""')}"`);
  lines.push(`"Reporting Period","${periodLbl.replace(/"/g, '""')}"`);
  lines.push(`"Generated On","${new Date().toLocaleString("en-IN")}"`);
  lines.push("");

  const kpis =
    reportData.report_type === "cane_harvest"
      ? reportData.harvest_kpis || reportData.executive_kpis || []
      : reportData.executive_kpis || [];

  if (kpis.length > 0) {
    lines.push(`"--- EXECUTIVE KEY PERFORMANCE INDICATORS ---"`);
    lines.push(`"Metric","Value","Unit","Subtitle / Trend"`);
    for (const k of kpis) {
      const title = (k.title || k.label || "").replace(/"/g, '""');
      const val = k.value != null ? k.value : "";
      const unit = (k.unit || "").replace(/"/g, '""');
      const sub = (k.subtitle || k.change || "").replace(/"/g, '""');
      lines.push(`"${title}","${val}","${unit}","${sub}"`);
    }
    lines.push("");
  }

  const execCharts = reportData.executive_charts;
  if (execCharts?.crushing?.points?.length > 0 || execCharts?.closing_balance?.points?.length > 0) {
    const crushPts = execCharts?.crushing?.points || [];
    const closePts = execCharts?.closing_balance?.points || [];
    const ptLabels = [];
    const crushMap = {};
    const closeMap = {};
    for (const p of crushPts) {
      const lbl = p.label || p.period;
      if (lbl && !ptLabels.includes(lbl)) ptLabels.push(lbl);
      crushMap[lbl] = p.value;
    }
    for (const p of closePts) {
      const lbl = p.label || p.period;
      if (lbl && !ptLabels.includes(lbl)) ptLabels.push(lbl);
      closeMap[lbl] = p.value;
    }

    if (ptLabels.length > 0) {
      lines.push(`"--- MONTHLY TREND HIGHLIGHTS ---"`);
      lines.push(`"Period / Month","Cane Crushed (Tonnes)","Closing Balance Area (Acres)"`);
      for (const lbl of ptLabels) {
        lines.push(`"${lbl}","${crushMap[lbl] ?? ""}","${closeMap[lbl] ?? ""}"`);
      }
      lines.push("");
    }
  }

  const areaAbstract = reportData.area_abstract;
  if (areaAbstract && Array.isArray(areaAbstract.months) && areaAbstract.months.length > 0) {
    lines.push(`"--- MONTH-WISE CANE AREA ABSTRACT (ACRES) - DIRECT DATABASE ---"`);
    const months = areaAbstract.months;
    const headerCols = [`"Particulars"`, ...months.map((m) => `"${(m.label || m.period).replace(/"/g, '""')}"`)];
    lines.push(headerCols.join(","));
    const dbRows = (areaAbstract.rows || []).filter((r) => r.key !== "calculated");
    for (const r of dbRows) {
      const rowVals = [`"${r.label.replace(/"/g, '""')}"`, ...(r.values || []).map((v) => `"${v ?? ""}"`)];
      lines.push(rowVals.join(","));
    }
    lines.push("");
  }

  const calcTable = reportData.calculated_table || reportData.area_abstract?.calculated_table;
  if (calcTable && Array.isArray(calcTable.months) && calcTable.months.length > 0) {
    lines.push(`"--- CALCULATED TABLE (ACRES) - FORMULA BASED ---"`);
    lines.push(`"Formula: Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested"`);
    const months = calcTable.months;
    const headerCols = [`"Particulars"`, ...months.map((m) => `"${(m.label || m.period).replace(/"/g, '""')}"`)];
    lines.push(headerCols.join(","));
    for (const r of calcTable.rows || []) {
      const rowVals = [`"${r.label.replace(/"/g, '""')}"`, ...(r.values || []).map((v) => `"${v ?? ""}"`)];
      lines.push(rowVals.join(","));
    }
    lines.push("");
  }

  if (Array.isArray(reportData.rows) && reportData.rows.length > 0) {
    lines.push(`"--- DIVISION BREAKDOWN / OPERATIONAL RECORDS ---"`);
    const cols = reportData.columns || Object.keys(reportData.rows[0] || {});
    lines.push(cols.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(","));
    for (const r of reportData.rows) {
      const vals = cols.map((c) => {
        const val = r[c];
        if (val === null || val === undefined) return `""`;
        return `"${String(val).replace(/"/g, '""')}"`;
      });
      lines.push(vals.join(","));
    }
    lines.push("");
  }

  const csvContent = "\uFEFF" + lines.join("\r\n");
  const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });

  const reportType = (reportData?.report_type || "dashboard").replace(/\s+/g, "_");
  const unit = f.unit || "ALL";
  const startYr = f.start_year || "";
  const endYr = f.end_year || "";
  const period = startYr && endYr ? `${startYr}_${endYr}` : "report";

  triggerBlobDownload(blob, `sakthi_${reportType}_${unit}_${period}.csv`);
}
