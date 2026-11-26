// Shared chart helpers and ECharts option builder for Executive Dashboard
// Used by both DashboardReportCharts.jsx (live UI) and dashboardPdf.js (PDF export).

export function formatIndianMetric(val, forceDecimals = null) {
  const num = Number(val ?? 0);
  if (Number.isNaN(num)) return "0";
  const decimals =
    forceDecimals !== null
      ? forceDecimals
      : Math.abs(num) >= 100 || Number.isInteger(num)
        ? 0
        : 1;
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num);
}

function computeNiceYMax(rawMax) {
  if (!rawMax || rawMax <= 0) return 100;
  const target = rawMax * 1.28;
  const mag = Math.pow(10, Math.floor(Math.log10(target)));
  const norm = target / mag;
  let niceNorm = 10;
  if (norm <= 1.2) niceNorm = 1.2;
  else if (norm <= 1.5) niceNorm = 1.5;
  else if (norm <= 2) niceNorm = 2;
  else if (norm <= 2.5) niceNorm = 2.5;
  else if (norm <= 3) niceNorm = 3;
  else if (norm <= 4) niceNorm = 4;
  else if (norm <= 5) niceNorm = 5;
  else if (norm <= 6) niceNorm = 6;
  else if (norm <= 8) niceNorm = 8;
  return niceNorm * mag;
}

function boxesOverlap(a, b, pad = 2) {
  return !(
    a.x2 + pad <= b.x1 ||
    b.x2 + pad <= a.x1 ||
    a.y2 + pad <= b.y1 ||
    b.y2 + pad <= a.y1
  );
}

function boxOverlapArea(a, b, pad = 2) {
  const xOverlap = Math.max(0, Math.min(a.x2 + pad, b.x2) - Math.max(a.x1 - pad, b.x1));
  const yOverlap = Math.max(0, Math.min(a.y2 + pad, b.y2) - Math.max(a.y1 - pad, b.y1));
  return xOverlap * yOverlap;
}

function chooseLowestBadgePlacement({
  points,
  values,
  lowestIdx,
  peakIdx,
  peakDx,
  peakDy,
  peakW,
  peakH,
  lowW,
  lowH,
  yAxisMax,
  isPink,
  isExpanded,
  mode,
}) {
  const plotW = isExpanded ? 880 : 390;
  const gridTop = mode === "yoy" ? 42 : 68;
  const gridBottom = isPink && mode === "primary" ? 56 : 46;
  const plotH = (isExpanded ? 460 : 285) - gridTop - gridBottom;
  const leftMargin = isPink ? 78 : 62;
  const rightMargin = isPink ? 24 : 18;
  const colW = plotW / Math.max(1, points.length);

  const pxX = (idx) => (idx + 0.5) * colW;
  const pxY = (val) => plotH * (1 - val / Math.max(1, yAxisMax));

  const obstacles = [];
  let prevActiveIdx = -1;
  for (let i = 0; i < values.length; i += 1) {
    const val = values[i];
    if (val === null) continue;
    const x = pxX(i);
    const y = pxY(val);
    if (i === lowestIdx) {
      obstacles.push({ x1: x - 4, y1: y - 4, x2: x + 4, y2: y + 4, pad: 0 });
    } else {
      obstacles.push({ x1: x - 6, y1: y - 6, x2: x + 6, y2: y + 6, pad: 2 });
      const lblW = formatIndianMetric(val).length * 5.8 + 4;
      obstacles.push({
        x1: x - lblW / 2,
        y1: y - 22,
        x2: x + lblW / 2,
        y2: y - 4,
        pad: 2,
      });
    }

    if (prevActiveIdx >= 0) {
      const px = pxX(prevActiveIdx);
      const py = pxY(values[prevActiveIdx]);
      for (const t of [0.25, 0.5, 0.75]) {
        const sx = px + (x - px) * t;
        const sy = py + (y - py) * t;
        obstacles.push({ x1: sx - 4, y1: sy - 4, x2: sx + 4, y2: sy + 4, pad: 2 });
      }
    }
    prevActiveIdx = i;
  }

  if (peakIdx >= 0 && values[peakIdx] !== null) {
    const pkX = pxX(peakIdx) + peakDx;
    const pkY = pxY(values[peakIdx]) + peakDy;
    obstacles.push({
      x1: pkX - peakW / 2,
      y1: pkY - peakH / 2,
      x2: pkX + peakW / 2,
      y2: pkY + peakH / 2,
      pad: 3,
    });
  }

  const lowX = pxX(lowestIdx);
  const lowY = pxY(values[lowestIdx]);
  const halfW = lowW / 2;
  const halfH = lowH / 2;

  const candidates = [[0, 22], [0, -30]];
  if (lowestIdx === 0 || values[lowestIdx - 1] === null) {
    candidates.push([-28, -24], [-36, -24], [-36, -34]);
  }
  if (lowestIdx === points.length - 1 || values[lowestIdx + 1] === null) {
    candidates.push([28, -24], [36, -24], [36, -34]);
  }
  candidates.push(
    [-28, -34],
    [28, -34],
    [-36, -46],
    [36, -46],
    [0, -48],
    [0, -64],
    [0, -80],
    [0, -96],
    [0, -112],
    [0, -128],
    [0, -144]
  );

  const minX = -leftMargin + 6;
  const maxX = plotW + rightMargin - 6;
  const minY = -(gridTop - 10);
  const maxY = plotH + 2;

  let best = { dx: 0, dy: -30 };
  let bestScore = Infinity;

  for (let cIdx = 0; cIdx < candidates.length; cIdx += 1) {
    const [dx, dy] = candidates[cIdx];
    const box = {
      x1: lowX + dx - halfW,
      y1: lowY + dy - halfH,
      x2: lowX + dx + halfW,
      y2: lowY + dy + halfH,
    };
    if (box.x1 < minX || box.x2 > maxX || box.y1 < minY || box.y2 > maxY) {
      continue;
    }

    let overlap = 0;
    for (const obs of obstacles) {
      const p = obs.pad ?? 2;
      if (boxesOverlap(box, obs, p)) {
        overlap += boxOverlapArea(box, obs, p);
      }
    }

    if (overlap === 0) {
      return { dx, dy, plotH, lowY };
    }

    const score = overlap + cIdx * 0.1;
    if (score < bestScore) {
      bestScore = score;
      best = { dx, dy };
    }
  }

  return { ...best, plotH, lowY };
}

export function buildDashboardTrendOption({
  seriesCfg,
  mode = "primary",
  variant,
  isDark = false,
  isExpanded = false,
}) {
  const points = seriesCfg?.points || [];
  const xLabels = points.map((p) =>
    p.short_month && p.year ? `${p.short_month}\n${p.year}` : p.label
  );

  const isPink = variant === "crushing";
  const lineColor = isPink ? "#db2777" : "#16a34a";
  const areaTop = isPink ? "rgba(219, 39, 119, 0.24)" : "rgba(22, 163, 74, 0.22)";
  const areaBottom = isPink ? "rgba(219, 39, 119, 0.02)" : "rgba(22, 163, 74, 0.02)";
  const surfaceBg = isDark ? "#151d2f" : "#ffffff";
  const textColor = isDark ? "#cbd5e1" : "#475569";
  const strongText = isDark ? "#f8fafc" : "#1e293b";
  const splitLineColor = isDark ? "rgba(148, 163, 184, 0.14)" : "#eef2f6";
  const axisLineColor = isDark ? "rgba(148, 163, 184, 0.28)" : "#cbd5e1";

  const values = points.map((p) =>
    p.value !== null && p.value !== undefined ? Number(p.value) : null
  );
  const yoyValues = points.map((p) =>
    p.yoy_value !== null && p.yoy_value !== undefined ? Number(p.yoy_value) : null
  );
  const hasAnyYoy = yoyValues.some((v) => v !== null);

  const validPrimaryValues = values.filter((v) => v !== null);
  let maxVal = validPrimaryValues.length > 0 ? Math.max(0, ...validPrimaryValues) : 0;
  if (mode === "yoy") {
    const validYoyValues = yoyValues.filter((v) => v !== null);
    if (validYoyValues.length > 0) {
      maxVal = Math.max(maxVal, ...validYoyValues);
    }
  }
  const yAxisMax = maxVal > 0 ? computeNiceYMax(maxVal) : 100;

  let peakIdx = -1;
  let lowestIdx = -1;
  let lastActiveIdx = -1;
  let activeCount = 0;
  for (let idx = 0; idx < values.length; idx += 1) {
    const v = values[idx];
    if (v === null) continue;
    activeCount += 1;
    lastActiveIdx = idx;
    if (peakIdx === -1 || v > values[peakIdx]) peakIdx = idx;
    if (lowestIdx === -1 || v < values[lowestIdx]) lowestIdx = idx;
  }

  const hasLowestCallout =
    isPink &&
    mode === "primary" &&
    lowestIdx >= 0 &&
    activeCount > 1 &&
    lowestIdx !== peakIdx;

  const peakText =
    mode === "primary" && peakIdx >= 0
      ? `Peak\n${formatIndianMetric(points[peakIdx].value)} ${seriesCfg.unit}`
      : "";
  const peakW = peakText
    ? Math.max(98, peakText.split("\n")[1].length * 7.2 + 22)
    : 98;
  const peakH = 38;
  const peakDx = peakIdx >= points.length - 1 ? (!isPink ? -14 : -16) : 0;
  const peakDy = -44;

  const lowText = hasLowestCallout
    ? `Lowest\n${formatIndianMetric(points[lowestIdx].value)} ${seriesCfg.unit}`
    : "";
  const lowW = lowText
    ? Math.max(88, lowText.split("\n")[1].length * 6.4 + 18)
    : 88;
  const lowH = isExpanded ? 36 : 31;

  const lowestPlacement = hasLowestCallout
    ? chooseLowestBadgePlacement({
        points,
        values,
        lowestIdx,
        peakIdx,
        peakDx,
        peakDy,
        peakW,
        peakH,
        lowW,
        lowH,
        yAxisMax,
        isPink,
        isExpanded,
        mode,
      })
    : null;

  const hideLowestPointPlainLabel = Boolean(
    hasLowestCallout &&
      lowestPlacement &&
      lowestPlacement.dy < 0 &&
      Math.abs(lowestPlacement.dx) < 38
  );

  const primarySeriesData = points.map((pt, idx) => {
    const numVal = values[idx];
    if (numVal === null) {
      return null;
    }

    const isLastHighlight = !isPink && mode === "primary" && idx === lastActiveIdx;
    if (isLastHighlight) {
      return {
        value: numVal,
        itemStyle: {
          color: "#166534",
          borderColor: "#16a34a",
          borderWidth: 2,
        },
        label: {
          show: true,
          position: "top",
          distance: 7,
          formatter: () => formatIndianMetric(numVal),
          backgroundColor: "#166534",
          color: "#ffffff",
          borderRadius: 5,
          padding: [2, 6],
          fontSize: isExpanded ? 11 : 9.5,
          fontWeight: 700,
        },
      };
    }

    const hidePlainForLowest = idx === lowestIdx && hideLowestPointPlainLabel;

    const densePrevBottom =
      !isPink &&
      mode === "primary" &&
      points.length >= 10 &&
      idx === lastActiveIdx - 1 &&
      values[idx] !== null;

    return {
      value: numVal,
      label: {
        show: mode === "primary" && !hidePlainForLowest,
        position: densePrevBottom ? "bottom" : "top",
        distance: densePrevBottom ? 5 : 6,
        formatter: () => formatIndianMetric(numVal),
        color: strongText,
        fontSize: isExpanded ? 10.5 : points.length >= 10 ? 8.5 : 9.5,
        fontWeight: 700,
      },
    };
  });

  const markPoints = [];
  if (mode === "primary" && peakIdx >= 0) {
    const peakPt = points[peakIdx];
    markPoints.push({
      name: "Peak",
      coord: [peakIdx, peakPt.value],
      symbol: "roundRect",
      symbolSize: [peakW, peakH],
      symbolOffset: [peakDx, peakDy],
      itemStyle: {
        color: isDark
          ? isPink
            ? "#4a1230"
            : "#0f2e1f"
          : isPink
            ? "#fdf2f8"
            : "#f0fdf4",
        borderColor: isPink ? "#f472b6" : "#4ade80",
        borderWidth: 1.2,
      },
      label: {
        show: true,
        formatter: peakText,
        color: isDark
          ? isPink
            ? "#fbcfe8"
            : "#86efac"
          : isPink
            ? "#be185d"
            : "#15803d",
        fontSize: isExpanded ? 11 : 10,
        fontWeight: 700,
        lineHeight: 14,
      },
    });
  }

  let lowestLeaderLine = undefined;
  if (hasLowestCallout && lowestPlacement) {
    const lowPt = points[lowestIdx];
    markPoints.push({
      name: "Lowest",
      coord: [lowestIdx, lowPt.value],
      symbol: "roundRect",
      symbolSize: [lowW, lowH],
      symbolOffset: [lowestPlacement.dx, lowestPlacement.dy],
      itemStyle: {
        color: isDark ? "#4a1230" : "#fdf2f8",
        borderColor: "#f472b6",
        borderWidth: 1.2,
      },
      label: {
        show: true,
        formatter: lowText,
        color: isDark ? "#fbcfe8" : "#be185d",
        fontSize: isExpanded ? 10.5 : 9.5,
        fontWeight: 700,
        lineHeight: isExpanded ? 14 : 12.5,
      },
    });

    if (lowestPlacement.dy < -46 && lowestPlacement.dx === 0) {
      const badgeBottomY = lowestPlacement.lowY + lowestPlacement.dy + lowH / 2;
      const lineEndVal = Math.max(
        lowPt.value,
        yAxisMax * (1 - badgeBottomY / Math.max(1, lowestPlacement.plotH))
      );
      lowestLeaderLine = {
        silent: true,
        symbol: ["none", "none"],
        lineStyle: {
          color: "#f472b6",
          width: 1.2,
          type: "dashed",
        },
        label: { show: false },
        data: [
          [
            { coord: [lowestIdx, lowPt.value] },
            { coord: [lowestIdx, lineEndVal] },
          ],
        ],
      };
    }
  }

  const seriesList = [
    {
      name: mode === "yoy" ? "Selected Period" : seriesCfg.title,
      type: "line",
      smooth: 0.25,
      symbol: "circle",
      symbolSize: 7,
      showAllSymbol: true,
      connectNulls: false,
      lineStyle: {
        color: lineColor,
        width: 2.5,
      },
      itemStyle: {
        color: surfaceBg,
        borderColor: lineColor,
        borderWidth: 2,
      },
      areaStyle: {
        color: {
          type: "linear",
          x: 0,
          y: 0,
          x2: 0,
          y2: 1,
          colorStops: [
            { offset: 0, color: areaTop },
            { offset: 1, color: areaBottom },
          ],
        },
      },
      data: primarySeriesData,
      markPoint: markPoints.length > 0 ? { silent: true, data: markPoints } : undefined,
      markLine: lowestLeaderLine,
      z: 3,
    },
  ];

  if (mode === "yoy") {
    seriesList.push({
      name: "Prior Year (-1 Yr)",
      type: "line",
      smooth: 0.25,
      symbol: "diamond",
      symbolSize: 6,
      showAllSymbol: true,
      connectNulls: false,
      lineStyle: {
        color: isDark ? "#94a3b8" : "#64748b",
        width: 2,
        type: "dashed",
      },
      itemStyle: {
        color: isDark ? "#94a3b8" : "#64748b",
      },
      data: yoyValues,
      z: 2,
    });
  }

  return {
    animationDuration: 500,
    tooltip: {
      trigger: "axis",
      backgroundColor: isDark ? "#0f172a" : "#ffffff",
      borderColor: isDark ? "#334155" : "#e2e8f0",
      borderWidth: 1,
      textStyle: {
        color: isDark ? "#f8fafc" : "#0f172a",
        fontSize: 12,
      },
      formatter: (params) => {
        if (!Array.isArray(params) || params.length === 0) return "";
        const idx = params[0].dataIndex;
        const pt = points[idx];
        if (!pt) return "";
        const hasCurr = pt.value !== null && pt.value !== undefined;
        const currValHtml = hasCurr
          ? `<b>${formatIndianMetric(pt.value, 2)} ${seriesCfg.unit}</b>`
          : `<span style="color:${isDark ? "#94a3b8" : "#64748b"};">No data available</span>`;
        const rows = [
          `<div style="font-weight:700;margin-bottom:4px;">${pt.label}</div>`,
          `<div>${isPink ? "Cane Crushed" : "Closing Balance"}: ${currValHtml}</div>`,
        ];
        if (mode === "yoy") {
          if (pt.yoy_value !== null && pt.yoy_value !== undefined) {
            const pct =
              hasCurr && pt.yoy_value > 0
                ? (((pt.value - pt.yoy_value) / pt.yoy_value) * 100).toFixed(1)
                : null;
            const pctHtml =
              pct !== null
                ? ` (<span style="color:${Number(pct) >= 0 ? "#16a34a" : "#dc2626"};font-weight:600;">${Number(pct) >= 0 ? "+" : ""}${pct}%</span>)`
                : "";
            rows.push(
              `<div style="color:${isDark ? "#94a3b8" : "#64748b"};">${pt.yoy_label}: <b>${formatIndianMetric(pt.yoy_value, 2)} ${seriesCfg.unit}</b>${pctHtml}</div>`
            );
          } else {
            rows.push(`<div style="color:${isDark ? "#94a3b8" : "#64748b"};">${pt.yoy_label}: No prior-year data</div>`);
          }
        }
        return rows.join("");
      },
    },
    legend:
      mode === "yoy"
        ? {
            show: true,
            top: 4,
            right: 12,
            textStyle: { color: textColor, fontSize: 11 },
          }
        : { show: false },
    grid: {
      top: mode === "yoy" ? 42 : 68,
      left: isPink ? 78 : 62,
      right: isPink ? 24 : 18,
      bottom: isPink && mode === "primary" ? 56 : 46,
    },
    xAxis: {
      type: "category",
      boundaryGap: true,
      data: xLabels,
      axisLine: { lineStyle: { color: axisLineColor } },
      axisTick: { show: false },
      axisLabel: {
        color: textColor,
        fontSize: isExpanded ? 11.5 : 10,
        lineHeight: 14,
        interval: points.length > 16 ? "auto" : 0,
      },
    },
    yAxis: {
      type: "value",
      min: 0,
      max: hasAnyYoy || validPrimaryValues.length > 0 ? yAxisMax : undefined,
      name: seriesCfg.y_axis_label,
      nameLocation: "middle",
      nameGap: isPink ? 60 : 46,
      nameTextStyle: {
        color: textColor,
        fontSize: 11,
        fontWeight: 600,
      },
      axisLine: { show: true, lineStyle: { color: axisLineColor } },
      splitLine: { lineStyle: { color: splitLineColor } },
      axisLabel: {
        color: textColor,
        fontSize: 10.5,
        formatter: (v) => formatIndianMetric(v, 0),
      },
    },
    series: seriesList,
  };
}
