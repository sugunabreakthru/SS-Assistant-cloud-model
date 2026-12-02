// Shared chart palettes, formatters, and ECharts option builders for Business Analytics.
// Used by both AnalyticsView.jsx (live UI) and analyticsPdf.js (PDF export).

import { fmtNum } from "./pdfCore.js";

export { fmtNum };

export const DISPOSAL_COLORS = {
  crushing: "#16a34a",
  balance: "#2563eb",
  perished: "#db2777",
  others: "#9333ea",
};

export const SUPPORT_COLORS = ["#2563eb", "#16a34a", "#9333ea", "#db2777"];

export const FUNNEL_PALETTE_LIGHT = [
  { fill: "#fdf2f8", stroke: "#9d174d", text: "#9d174d" },
  { fill: "#eff6ff", stroke: "#1e40af", text: "#1e40af" },
  { fill: "#faf5ff", stroke: "#6b21a8", text: "#6b21a8" },
  { fill: "#f0fdf4", stroke: "#166534", text: "#166534" },
  { fill: "#dcfce7", stroke: "#14532d", text: "#14532d" },
];

export const FUNNEL_PALETTE_DARK = [
  { fill: "rgba(219, 39, 119, 0.16)", stroke: "#ec4899", text: "#fbcfe8" },
  { fill: "rgba(37, 99, 235, 0.16)", stroke: "#3b82f6", text: "#bfdbfe" },
  { fill: "rgba(147, 51, 234, 0.18)", stroke: "#a855f7", text: "#e9d5ff" },
  { fill: "rgba(22, 163, 74, 0.16)", stroke: "#22c55e", text: "#bbf7d0" },
  { fill: "rgba(22, 101, 52, 0.32)", stroke: "#4ade80", text: "#dcfce7" },
];

export function fmtCompactMT(val) {
  const n = Number(val);
  if (!Number.isFinite(n) || n === 0) return "0";
  if (Math.abs(n) >= 100000) return `${(n / 100000).toFixed(2)}L`;
  if (Math.abs(n) >= 1000) return `${(n / 1000).toFixed(0)}K`;
  return n.toFixed(0);
}

export function fmtCompactTableCell(val, decimals = 0) {
  const n = Number(val);
  if (!Number.isFinite(n)) return "0";
  if (decimals > 0) return n.toFixed(decimals);
  if (Math.abs(n) >= 100000) return `${(n / 100000).toFixed(2)}L`;
  return fmtNum(n, 0);
}

/**
 * Return the YoY percentage change for season index `idx` relative to `idx - 1`,
 * preferring the backend-supplied `yoy_changes` array and falling back to values.
 */
export function getSeasonYoyPct(metric, idx) {
  if (!metric || idx <= 0) return null;
  const backendVal = metric.yoy_changes?.[idx];
  if (backendVal != null && Number.isFinite(Number(backendVal))) {
    return Number(backendVal);
  }
  const vals = metric.values || [];
  const cur = Number(vals[idx]);
  const prev = Number(vals[idx - 1]);
  if (!Number.isFinite(cur) || !Number.isFinite(prev) || prev === 0) return null;
  return Number((((cur - prev) / prev) * 100).toFixed(1));
}

export function achievementTone(pct) {
  const n = Number(pct);
  if (!Number.isFinite(n)) return "neutral";
  if (n >= 92) return "good";
  if (n >= 75) return "warn";
  return "low";
}

/**
 * Return the full multi-year sugar recovery series across all available years.
 * Prefers the complete company-wide Annual Report `recovery_annual` array (2021+)
 * over `yearly`, which only spans operational SQL weighment seasons.
 */
export function getRecoveryTrendPoints(crushingTrend) {
  if (!crushingTrend) return [];
  const annual = crushingTrend.recovery_annual || [];
  if (annual.length > 0) return annual;
  return (crushingTrend.yearly || []).filter((p) => p.recovery_pct != null);
}

export function buildAnalyticsTrendOption({
  data,
  trendGranularity = "monthly",
  trendMetric = "crushed",
  isDark = false,
  isExpanded = false,
}) {
  const ct = data?.crushing_trend;
  if (!ct) return null;

  const textColor = isDark ? "#cbd5e1" : "#334155";
  const mutedColor = isDark ? "#94a3b8" : "#64748b";
  const gridLineColor = isDark ? "rgba(148,163,184,0.14)" : "#eef2f6";
  const tooltipBg = isDark ? "#0f172a" : "#ffffff";
  const tooltipBorder = isDark ? "#334155" : "#e2e8f0";
  const axisFont = isExpanded ? 11.5 : 10;

  if (trendMetric === "recovery") {
    if (trendGranularity !== "yearly") return null;
    const recPts = getRecoveryTrendPoints(ct);
    if (!recPts.length) return null;
    return {
      animationDuration: 420,
      tooltip: {
        trigger: "axis",
        backgroundColor: tooltipBg,
        borderColor: tooltipBorder,
        textStyle: { color: textColor, fontSize: 12 },
        formatter: (items) => {
          const p = items?.[0];
          if (!p) return "";
          const pt = recPts[p.dataIndex];
          return `<strong>${pt?.full_label || p.axisValue}</strong><br/>${p.marker} Sugar Recovery: <b>${Number(pt?.recovery_pct ?? p.value).toFixed(2)}%</b>`;
        },
      },
      grid: { left: 48, right: 18, top: 22, bottom: 44 },
      xAxis: {
        type: "category",
        boundaryGap: false,
        data: recPts.map((p) => p.label),
        axisLine: { lineStyle: { color: gridLineColor } },
        axisLabel: {
          color: mutedColor,
          fontSize: axisFont,
          interval: recPts.length <= 10 ? 0 : "auto",
        },
      },
      yAxis: {
        type: "value",
        min: (v) => Math.max(6, Math.floor(v.min - 0.5)),
        max: (v) => Math.ceil(v.max + 0.5),
        splitLine: { lineStyle: { color: gridLineColor } },
        axisLabel: { color: mutedColor, fontSize: axisFont, formatter: "{value}%" },
      },
      legend: {
        bottom: 0,
        textStyle: { color: mutedColor, fontSize: isExpanded ? 12 : 10.5 },
        data: ["Sugar Recovery (%)"],
      },
      series: [
        {
          name: "Sugar Recovery (%)",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: isExpanded ? 8 : 7,
          connectNulls: true,
          data: recPts.map((p) => p.recovery_pct),
          itemStyle: { color: "#9333ea" },
          lineStyle: { width: isExpanded ? 3 : 2.5, color: "#9333ea" },
          areaStyle: {
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: isDark ? "rgba(168,85,247,0.28)" : "rgba(147,51,234,0.18)" },
                { offset: 1, color: "rgba(147,51,234,0.01)" },
              ],
            },
          },
        },
      ],
    };
  }

  const points = ct[trendGranularity] || [];
  if (!points.length) return null;

  let seriesName = "Cane Crushed (MT)";
  let seriesData = points.map((p) => p.crushed_mt);
  let areaColor = isDark ? "rgba(219,39,119,0.26)" : "rgba(219,39,119,0.18)";
  let lineColor = "#db2777";
  let yAxisLabel = "MT";
  let yAxisFormatter = fmtCompactMT;
  let yAxisMin;

  if (trendMetric === "supply") {
    seriesName = "Cane Supply (MT)";
    seriesData = points.map((p) => p.supply_mt);
    areaColor = isDark ? "rgba(37,99,235,0.26)" : "rgba(37,99,235,0.18)";
    lineColor = "#2563eb";
  } else if (trendMetric === "yield") {
    seriesName = "Plot Yield (T/Acre)";
    seriesData = points.map((p) => p.yield_ta);
    areaColor = isDark ? "rgba(22,163,74,0.26)" : "rgba(22,163,74,0.18)";
    lineColor = "#16a34a";
    yAxisLabel = "T/Acre";
    yAxisFormatter = (v) => `${Number(v).toFixed(0)}`;
    yAxisMin = (v) => Math.max(0, Math.floor(v.min - 5));
  }

  return {
    animationDuration: 420,
    tooltip: {
      trigger: "axis",
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: textColor, fontSize: 12 },
      formatter: (items) => {
        const item = items?.[0];
        if (!item || item.value == null) return "";
        const pt = points[item.dataIndex];
        const formatted =
          trendMetric === "yield"
            ? `${Number(item.value).toFixed(1)} T/Acre`
            : `${fmtNum(item.value, 0)} MT`;
        return `<strong>${pt?.full_label || item.axisValue}</strong><br/>${item.marker} ${item.seriesName}: <b>${formatted}</b>`;
      },
    },
    grid: {
      left: isExpanded ? 54 : 48,
      right: 20,
      top: isExpanded ? 32 : 30,
      bottom: 44,
    },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: points.map((p) => p.label),
      axisLine: { lineStyle: { color: gridLineColor } },
      axisLabel: {
        color: mutedColor,
        fontSize: axisFont,
        interval:
          trendGranularity === "weekly"
            ? Math.max(0, Math.floor(points.length / (isExpanded ? 12 : 7)) - 1)
            : 0,
      },
    },
    yAxis: {
      type: "value",
      ...(yAxisMin ? { min: yAxisMin } : {}),
      splitLine: { lineStyle: { color: gridLineColor } },
      axisLabel: { color: mutedColor, fontSize: axisFont, formatter: yAxisFormatter },
      name: yAxisLabel,
      nameTextStyle: { color: mutedColor, fontSize: 9.5, padding: [0, 0, 0, -16] },
    },
    legend: {
      bottom: 0,
      itemWidth: 12,
      itemHeight: 7,
      textStyle: { color: mutedColor, fontSize: isExpanded ? 12 : 10.5 },
      data: [seriesName],
    },
    series: [
      {
        name: seriesName,
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: trendGranularity === "weekly" ? (isExpanded ? 5 : 4) : isExpanded ? 7 : 6,
        connectNulls: true,
        data: seriesData,
        itemStyle: { color: lineColor },
        lineStyle: { width: isExpanded ? 3 : 2.5, color: lineColor },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: areaColor },
              { offset: 1, color: "rgba(0,0,0,0)" },
            ],
          },
        },
      },
    ],
  };
}

export function buildDisposalDonutOption({ data, isDark = false }) {
  const bd = data?.balance_disposal;
  if (!bd?.items?.length) return null;
  const textColor = isDark ? "#f8fafc" : "#0f172a";
  const mutedColor = isDark ? "#94a3b8" : "#64748b";
  const tooltipBg = isDark ? "#0f172a" : "#ffffff";
  const tooltipBorder = isDark ? "#334155" : "#e2e8f0";

  return {
    tooltip: {
      trigger: "item",
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: textColor, fontSize: 12 },
      formatter: (p) => `<b>${p.name}</b><br/>${fmtNum(p.value, 0)} Acres (${p.percent}%)`,
    },
    series: [
      {
        name: "Area Disposal",
        type: "pie",
        radius: ["58%", "84%"],
        center: ["50%", "50%"],
        avoidLabelOverlap: false,
        itemStyle: {
          borderColor: isDark ? "#151d2f" : "#ffffff",
          borderWidth: 2,
        },
        label: {
          show: true,
          position: "center",
          formatter: `{val|${fmtNum(bd.total_acres, 0)}}\n{lbl|Acres}`,
          rich: {
            val: { fontSize: 15, fontWeight: 700, color: textColor, lineHeight: 20 },
            lbl: { fontSize: 10.5, color: mutedColor, lineHeight: 14 },
          },
        },
        data: bd.items.map((it) => ({
          name: it.name,
          value: it.acres,
          itemStyle: { color: DISPOSAL_COLORS[it.key] || "#94a3b8" },
        })),
      },
    ],
  };
}

export function buildSupportDonutOption({ data, supportMode = "financing", isDark = false, asciiSafe = false }) {
  const so = data?.support_overview;
  if (!so) return null;
  const isFin = supportMode === "financing";
  const block = isFin ? so.financing : so.ops_spend;
  const items = block?.items || [];
  if (!items.length) return null;

  const textColor = isDark ? "#f8fafc" : "#0f172a";
  const mutedColor = isDark ? "#94a3b8" : "#64748b";
  const tooltipBg = isDark ? "#0f172a" : "#ffffff";
  const tooltipBorder = isDark ? "#334155" : "#e2e8f0";

  const currPrefix = asciiSafe ? "Rs." : "₹";
  const centerVal = isFin ? fmtNum(block.total_acres, 0) : `${currPrefix} ${Number(block.total_cr || 0).toFixed(1)} Cr`;
  const centerLbl = isFin ? "Total Acres" : "Total Spend";

  return {
    tooltip: {
      trigger: "item",
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: textColor, fontSize: 12 },
      formatter: (p) =>
        isFin
          ? `<b>${p.name}</b><br/>${fmtNum(p.value, 0)} Acres (${p.percent}%)`
          : `<b>${p.name}</b><br/>₹ ${Number(p.value).toFixed(2)} Cr (${p.percent}%)`,
    },
    series: [
      {
        name: isFin ? "Farmer Support" : "Ops Spend",
        type: "pie",
        radius: ["58%", "84%"],
        center: ["50%", "50%"],
        itemStyle: {
          borderColor: isDark ? "#151d2f" : "#ffffff",
          borderWidth: 2,
        },
        label: {
          show: true,
          position: "center",
          formatter: `{val|${centerVal}}\n{lbl|${centerLbl}}`,
          rich: {
            val: { fontSize: isFin ? 15 : 13.5, fontWeight: 700, color: textColor, lineHeight: 20 },
            lbl: { fontSize: 10.5, color: mutedColor, lineHeight: 14 },
          },
        },
        data: items.map((it, idx) => ({
          name: it.name,
          value: isFin ? it.acres : it.amount_cr,
          itemStyle: { color: SUPPORT_COLORS[idx % SUPPORT_COLORS.length] },
        })),
      },
    ],
  };
}
