import React, { useMemo, useRef, useEffect } from "react";
import ReactECharts from "echarts-for-react";

// Sakthi Sugars Brand Color Palette
const BRAND_PALETTE = [
  "#1e5f9e", // Sakthi Blue
  "#ea580c", // Sakthi Orange
  "#10b981", // Emerald Green
  "#8b5cf6", // Vibrant Purple
  "#06b6d4", // Cyan
  "#f59e0b", // Amber
  "#ec4899", // Pink
  "#3b82f6", // Electric Blue
  "#14b8a6", // Teal
  "#6366f1", // Indigo
];

// Helper to format numbers with commas and appropriate decimal places
const formatNumber = (num, unit = "") => {
  if (num === null || num === undefined || isNaN(num)) return "-";
  const n = Number(num);
  const formatted = n.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return unit ? (unit === "%" ? `${formatted}%` : `${formatted} ${unit}`) : formatted;
};

// Helper: Check if a column represents a temporal dimension (year, season, date, month)
const isTemporal = (colName, val) => {
  if (!colName) return false;
  const lower = colName.toLowerCase();
  if (/year|season|yr|date|month|day|period|weighment|time|fy/i.test(lower)) return true;
  const n = Number(val);
  if (!isNaN(n) && n >= 1990 && n <= 2100) return true;
  return false;
};

// Helper: Check if a column represents an ID or code
const isIdCol = (colName) => {
  if (!colName) return false;
  return /(_id|_uid|_cd|_code|_num|_no)$|^id$|^code$|^uid$/i.test(colName.toLowerCase());
};

// Robust resolver that maps columns to category (dimension) and metric (value)
// strictly guaranteeing that valKey != catKey and that year/season is never the Y value.
const resolveKeys = (vis, sampleRow) => {
  if (!sampleRow) return { catKey: "", valKey: "" };
  const keys = Object.keys(sampleRow);
  if (keys.length === 0) return { catKey: "", valKey: "" };
  if (keys.length === 1) return { catKey: keys[0], valKey: keys[0] };

  const isNum = (k) => sampleRow[k] !== null && sampleRow[k] !== "" && !isNaN(Number(sampleRow[k]));

  // Separate true numeric metrics from temporal dimensions and text dimensions
  const metricKeys = keys.filter(
    (k) => isNum(k) && !isTemporal(k, sampleRow[k]) && !isIdCol(k)
  );
  const temporalKeys = keys.filter((k) => isTemporal(k, sampleRow[k]));
  const textKeys = keys.filter((k) => !isNum(k) || isIdCol(k));
  const dimensionKeys = [...temporalKeys, ...textKeys];

  // 1. Resolve Category / Dimension Key (X-Axis)
  let catKey = vis?.categoryKey || vis?.nameKey;
  if (!catKey || !(catKey in sampleRow)) {
    if (vis?.xKey && vis.xKey in sampleRow && (!vis?.yKey || vis.xKey !== vis.yKey)) {
      catKey = vis.xKey;
    } else if (dimensionKeys.length > 0) {
      catKey = dimensionKeys[0];
    } else {
      catKey = keys[0];
    }
  }

  // 2. Resolve Numeric Value Key (Y-Axis / Bar Height)
  // CRITICAL RULE: valKey MUST NEVER equal catKey when multiple columns exist!
  let valKey = vis?.valueKey;
  if (!valKey || !(valKey in sampleRow) || valKey === catKey) {
    if (vis?.yKey && vis.yKey in sampleRow && vis.yKey !== catKey) {
      valKey = vis.yKey;
    } else if (vis?.yKeys && vis.yKeys.length > 0 && vis.yKeys[0] !== catKey) {
      valKey = vis.yKeys[0];
    } else {
      // Find the best numeric metric that is NOT catKey
      const candidateMetric = metricKeys.find((k) => k !== catKey);
      if (candidateMetric) {
        valKey = candidateMetric;
      } else {
        // Any column that is not catKey
        valKey = keys.find((k) => k !== catKey) || keys[0];
      }
    }
  }

  // Safety check: if somehow catKey still equals valKey and other columns exist
  if (catKey === valKey && keys.length > 1) {
    const otherKey = keys.find((k) => k !== catKey);
    if (metricKeys.includes(otherKey)) {
      valKey = otherKey;
    } else {
      catKey = otherKey;
    }
  }

  return { catKey, valKey };
};

export default function DynamicChart({
  visualization,
  data = [],
  activeType,
  height = 360,
}) {
  const chartRef = useRef(null);
  const containerRef = useRef(null);

  // Determine effective chart type (prop activeType takes precedence over visualization.type)
  const chartType = activeType || visualization?.type || "bar";
  const { catKey: resolvedCatKey, valKey: resolvedValKey } = resolveKeys(visualization, data[0]);
  let unit = visualization?.unit || "";
  if (!unit && resolvedValKey) {
    const vLower = resolvedValKey.toLowerCase();
    if (/tonnes?|weight|crush|qty|net|tare|gross|divert/i.test(vLower)) {
      unit = "Tonnes";
    } else if (/acres?|extent|area/i.test(vLower)) {
      unit = "Acres";
    } else if (/yield/i.test(vLower)) {
      unit = "Tonnes/Acre";
    } else if (/recovery|pct|percent|ratio|rate/i.test(vLower)) {
      unit = "%";
    }
  }

  // Auto-resize on container dimension changes
  useEffect(() => {
    const handleResize = () => {
      if (chartRef.current) {
        const instance = chartRef.current.getEchartsInstance();
        if (instance) {
          instance.resize();
        }
      }
    };

    window.addEventListener("resize", handleResize);
    const observer = new ResizeObserver(() => handleResize());
    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => {
      window.removeEventListener("resize", handleResize);
      observer.disconnect();
    };
  }, []);

  // Build ECharts option based on data and visualization config
  const option = useMemo(() => {
    if (!data || data.length === 0 || !visualization) {
      return null;
    }

    const baseTextStyle = {
      fontFamily: "'Inter', sans-serif",
      color: "#475569",
    };

    const tooltipBase = {
      trigger: "axis",
      backgroundColor: "rgba(255, 255, 255, 0.96)",
      borderColor: "#e2e8f0",
      borderWidth: 1,
      padding: [10, 14],
      textStyle: {
        color: "#1e293b",
        fontFamily: "'Inter', sans-serif",
        fontSize: 12,
      },
      extraCssText:
        "box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.08); border-radius: 8px;",
    };

    const gridBase = {
      left: "4%",
      right: "5%",
      bottom: "10%",
      top: "14%",
      containLabel: true,
    };

    // -------------------------------------------------------------
    // 1. BAR CHART (Vertical)
    // -------------------------------------------------------------
    if (chartType === "bar") {
      const { catKey, valKey } = resolveKeys(visualization, data[0]);
      const categories = data.map((d) => String(d[catKey] ?? "-"));
      const values = data.map((d) => Number(d[valKey]) || 0);
      const hasManyItems = categories.length > 10;

      return {
        color: BRAND_PALETTE,
        tooltip: {
          ...tooltipBase,
          trigger: "axis",
          formatter: (params) => {
            const p = params[0];
            return `
              <div style="font-weight:600; margin-bottom:4px; color:#1e293b;">${p.name}</div>
              <div style="display:flex; align-items:center; gap:6px;">
                <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:${p.color};"></span>
                <span style="color:#64748b;">${visualization.yAxisLabel || "Value"}:</span>
                <strong style="color:#0f172a;">${formatNumber(p.value, unit)}</strong>
              </div>
            `;
          },
        },
        grid: {
          ...gridBase,
          bottom: hasManyItems ? "18%" : "10%",
        },
        dataZoom: hasManyItems
          ? [
              {
                type: "slider",
                xAxisIndex: 0,
                height: 16,
                bottom: 2,
                start: 0,
                end: Math.min(100, Math.round((10 / categories.length) * 100)),
                borderColor: "transparent",
                fillerColor: "rgba(30, 95, 158, 0.2)",
                handleStyle: { color: "#1e5f9e" },
              },
              {
                type: "inside",
                xAxisIndex: 0,
              },
            ]
          : undefined,
        xAxis: {
          type: "category",
          data: categories,
          axisLine: { lineStyle: { color: "#cbd5e1" } },
          axisLabel: {
            ...baseTextStyle,
            interval: 0,
            rotate: categories.length > 6 ? 28 : 0,
          },
          axisTick: { show: false },
        },
        yAxis: {
          type: "value",
          name: unit ? `(${unit})` : "",
          nameTextStyle: { ...baseTextStyle, fontSize: 11, align: "right" },
          splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
          axisLabel: {
            ...baseTextStyle,
            formatter: (v) => formatNumber(v),
          },
        },
        series: [
          {
            name: visualization.yAxisLabel || "Value",
            type: "bar",
            data: values,
            barMaxWidth: 38,
            label: {
              show: categories.length <= 12,
              position: "top",
              formatter: (param) => formatNumber(param.value, unit),
              fontSize: 11,
              fontWeight: 600,
              color: "#334155",
            },
            markPoint: visualization.highlightMaxMin ? {
              data: [
                { type: "max", name: "Highest", itemStyle: { color: "#10b981" } },
                { type: "min", name: "Lowest", itemStyle: { color: "#ea580c" } }
              ],
              label: {
                formatter: (param) => `${param.name}: ${formatNumber(param.value, unit)}`,
                fontSize: 10,
                fontWeight: 600,
                color: "#ffffff"
              }
            } : undefined,
            itemStyle: {
              borderRadius: [6, 6, 0, 0],
              color: (params) => {
                if (visualization.isComparison || categories.length <= 4) {
                  return BRAND_PALETTE[params.dataIndex % BRAND_PALETTE.length];
                }
                return {
                  type: "linear",
                  x: 0,
                  y: 0,
                  x2: 0,
                  y2: 1,
                  colorStops: [
                    { offset: 0, color: "#1e5f9e" },
                    { offset: 1, color: "#3b82f6" },
                  ],
                };
              },
            },
            emphasis: {
              itemStyle: {
                color: "#ea580c",
              },
            },
          },
        ],
      };
    }

    // -------------------------------------------------------------
    // 2. HORIZONTAL BAR CHART (Ranking)
    // Category is on Y-Axis, Value is on X-Axis
    // -------------------------------------------------------------
    if (chartType === "horizontal_bar") {
      const { catKey, valKey } = resolveKeys(visualization, data[0]);

      // In ECharts, yAxis category is bottom-to-top.
      // Sort ascending [min -> max] so max is displayed at the top of the chart!
      const sorted = [...data].sort((a, b) => (Number(a[valKey]) || 0) - (Number(b[valKey]) || 0));
      const categories = sorted.map((d) => String(d[catKey] ?? "-"));
      const values = sorted.map((d) => Number(d[valKey]) || 0);
      const hasManyItems = categories.length > 10;

      return {
        color: BRAND_PALETTE,
        tooltip: {
          ...tooltipBase,
          trigger: "axis",
          formatter: (params) => {
            const p = params[0];
            return `
              <div style="font-weight:600; margin-bottom:4px; color:#1e293b;">${p.name}</div>
              <div style="display:flex; align-items:center; gap:6px;">
                <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:#ea580c;"></span>
                <span style="color:#64748b;">${visualization.xAxisLabel || "Value"}:</span>
                <strong style="color:#0f172a;">${formatNumber(p.value, unit)}</strong>
              </div>
            `;
          },
        },
        grid: {
          ...gridBase,
          left: "6%",
          right: hasManyItems ? "8%" : "6%",
          bottom: "8%",
        },
        dataZoom: hasManyItems
          ? [
              {
                type: "slider",
                yAxisIndex: 0,
                width: 14,
                right: 4,
                startValue: Math.max(0, categories.length - 10),
                endValue: categories.length - 1,
                borderColor: "transparent",
                fillerColor: "rgba(234, 88, 12, 0.2)",
                handleStyle: { color: "#ea580c" },
              },
              {
                type: "inside",
                yAxisIndex: 0,
                startValue: Math.max(0, categories.length - 10),
                endValue: categories.length - 1,
              },
            ]
          : undefined,
        xAxis: {
          type: "value",
          name: unit ? `(${unit})` : "",
          nameTextStyle: { ...baseTextStyle, fontSize: 11 },
          splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
          axisLabel: { ...baseTextStyle, formatter: (v) => formatNumber(v) },
        },
        yAxis: {
          type: "category",
          data: categories,
          axisLine: { lineStyle: { color: "#cbd5e1" } },
          axisLabel: { ...baseTextStyle, fontSize: 11 },
        },
        series: [
          {
            type: "bar",
            data: values,
            barMaxWidth: 22,
            itemStyle: {
              borderRadius: [0, 6, 6, 0],
              color: {
                type: "linear",
                x: 0,
                y: 0,
                x2: 1,
                y2: 0,
                colorStops: [
                  { offset: 0, color: "#ea580c" },
                  { offset: 1, color: "#fb923c" },
                ],
              },
            },
            emphasis: {
              itemStyle: { color: "#1e5f9e" },
            },
          },
        ],
      };
    }

    // -------------------------------------------------------------
    // 3. GROUPED BAR & MULTI-SERIES BAR
    // -------------------------------------------------------------
    if (chartType === "grouped_bar" || chartType === "stacked_bar") {
      const isStacked = chartType === "stacked_bar";

      // Case A: Multiple numeric Y keys (e.g. Plant vs Ratoon extent)
      if (visualization.yKeys && visualization.yKeys.length > 1) {
        const { catKey } = resolveKeys(visualization, data[0]);
        const categories = [...new Set(data.map((d) => String(d[catKey] ?? "-")))];
        const hasManyItems = categories.length > 10;

        const series = visualization.yKeys.map((yKey) => ({
          name: yKey.replace(/_/g, " "),
          type: "bar",
          stack: isStacked ? "total" : undefined,
          barMaxWidth: 34,
          label: {
            show: categories.length <= 6,
            position: isStacked ? "inside" : "top",
            formatter: (p) => formatNumber(p.value, unit),
            fontSize: 10,
            fontWeight: 600,
            color: isStacked ? "#ffffff" : "#475569",
          },
          data: categories.map((cat) => {
            const row = data.find((d) => String(d[catKey]) === cat);
            return row ? Number(row[yKey]) || 0 : 0;
          }),
          itemStyle: {
            borderRadius: isStacked ? 0 : [4, 4, 0, 0],
          },
        }));

        return {
          color: BRAND_PALETTE,
          tooltip: {
            ...tooltipBase,
            trigger: "axis",
            axisPointer: { type: "shadow" },
            valueFormatter: (v) => formatNumber(v, unit),
          },
          legend: {
            top: "2%",
            textStyle: baseTextStyle,
          },
          grid: {
            ...gridBase,
            bottom: hasManyItems ? "18%" : "10%",
          },
          dataZoom: hasManyItems
            ? [
                {
                  type: "slider",
                  xAxisIndex: 0,
                  height: 16,
                  bottom: 2,
                  start: 0,
                  end: Math.min(100, Math.round((10 / categories.length) * 100)),
                  borderColor: "transparent",
                  fillerColor: "rgba(30, 95, 158, 0.2)",
                  handleStyle: { color: "#1e5f9e" },
                },
                { type: "inside", xAxisIndex: 0 },
              ]
            : undefined,
          xAxis: {
            type: "category",
            data: categories,
            axisLabel: {
              ...baseTextStyle,
              rotate: categories.length > 6 ? 25 : 0,
            },
            axisLine: { lineStyle: { color: "#cbd5e1" } },
          },
          yAxis: {
            type: "value",
            splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
            axisLabel: { ...baseTextStyle, formatter: (v) => formatNumber(v) },
          },
          series,
        };
      }

      // Case B: Category + SeriesKey (e.g. Unit x Season)
      const { catKey, valKey } = resolveKeys(visualization, data[0]);
      const seriesKey =
        visualization.seriesKey ||
        Object.keys(data[0]).find((k) => k !== catKey && k !== valKey) ||
        catKey;

      const categories = [...new Set(data.map((d) => String(d[catKey] ?? "-")))];
      const seriesNames = [...new Set(data.map((d) => String(d[seriesKey] ?? "-")))];
      const hasManyItems = categories.length > 10;

      const series = seriesNames.map((sName) => ({
        name: sName,
        type: "bar",
        stack: isStacked ? "total" : undefined,
        barMaxWidth: 34,
        label: {
          show: categories.length <= 6,
          position: isStacked ? "inside" : "top",
          formatter: (p) => formatNumber(p.value, unit),
          fontSize: 10,
          fontWeight: 600,
          color: isStacked ? "#ffffff" : "#475569",
        },
        data: categories.map((cat) => {
          const row = data.find(
            (d) => String(d[catKey]) === cat && String(d[seriesKey]) === sName
          );
          return row ? Number(row[valKey]) || 0 : 0;
        }),
        itemStyle: {
          borderRadius: isStacked ? 0 : [4, 4, 0, 0],
        },
      }));

      return {
        color: BRAND_PALETTE,
        tooltip: {
          ...tooltipBase,
          trigger: "axis",
          axisPointer: { type: "shadow" },
          valueFormatter: (v) => formatNumber(v, unit),
        },
        legend: {
          top: "2%",
          textStyle: baseTextStyle,
        },
        grid: {
          ...gridBase,
          bottom: hasManyItems ? "18%" : "10%",
        },
        dataZoom: hasManyItems
          ? [
              {
                type: "slider",
                xAxisIndex: 0,
                height: 16,
                bottom: 2,
                start: 0,
                end: Math.min(100, Math.round((10 / categories.length) * 100)),
                borderColor: "transparent",
                fillerColor: "rgba(30, 95, 158, 0.2)",
                handleStyle: { color: "#1e5f9e" },
              },
              { type: "inside", xAxisIndex: 0 },
            ]
          : undefined,
        xAxis: {
          type: "category",
          data: categories,
          axisLabel: {
            ...baseTextStyle,
            rotate: categories.length > 6 ? 25 : 0,
          },
          axisLine: { lineStyle: { color: "#cbd5e1" } },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
          axisLabel: { ...baseTextStyle, formatter: (v) => formatNumber(v) },
        },
        series,
      };
    }

    // -------------------------------------------------------------
    // 4. LINE CHART (Single Line)
    // -------------------------------------------------------------
    if (chartType === "line") {
      const { catKey, valKey } = resolveKeys(visualization, data[0]);
      const categories = data.map((d) => String(d[catKey] ?? "-"));
      const values = data.map((d) => Number(d[valKey]) || 0);
      const hasManyItems = categories.length > 12;

      return {
        color: ["#1e5f9e"],
        tooltip: {
          ...tooltipBase,
          trigger: "axis",
          formatter: (params) => {
            const p = params[0];
            return `
              <div style="font-weight:600; margin-bottom:4px; color:#1e293b;">${p.name}</div>
              <div style="display:flex; align-items:center; gap:6px;">
                <span style="display:inline-block; width:8px; height:8px; border-radius:50%; background:#1e5f9e;"></span>
                <span style="color:#64748b;">${visualization.yAxisLabel || "Value"}:</span>
                <strong style="color:#0f172a;">${formatNumber(p.value, unit)}</strong>
              </div>
            `;
          },
        },
        grid: {
          ...gridBase,
          bottom: hasManyItems ? "18%" : "10%",
        },
        dataZoom: hasManyItems
          ? [
              {
                type: "slider",
                xAxisIndex: 0,
                height: 16,
                bottom: 2,
                start: 0,
                end: Math.min(100, Math.round((12 / categories.length) * 100)),
                borderColor: "transparent",
                fillerColor: "rgba(30, 95, 158, 0.2)",
                handleStyle: { color: "#1e5f9e" },
              },
              { type: "inside", xAxisIndex: 0 },
            ]
          : undefined,
        xAxis: {
          type: "category",
          data: categories,
          axisLine: { lineStyle: { color: "#cbd5e1" } },
          axisLabel: {
            ...baseTextStyle,
            rotate: categories.length > 8 ? 30 : 0,
          },
        },
        yAxis: {
          type: "value",
          name: unit ? `(${unit})` : "",
          nameTextStyle: { ...baseTextStyle, fontSize: 11, align: "right" },
          splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
          axisLabel: { ...baseTextStyle, formatter: (v) => formatNumber(v) },
        },
        series: [
          {
            type: "line",
            data: values,
            smooth: true,
            symbol: "circle",
            symbolSize: 8,
            markPoint: visualization.highlightMaxMin ? {
              data: [
                { type: "max", name: "Highest", itemStyle: { color: "#10b981" } },
                { type: "min", name: "Lowest", itemStyle: { color: "#ea580c" } }
              ],
              label: {
                formatter: (param) => `${param.name}: ${formatNumber(param.value, unit)}`,
                fontSize: 10,
                fontWeight: 600,
                color: "#ffffff"
              }
            } : undefined,
            lineStyle: { width: 3, color: "#1e5f9e" },
            itemStyle: { color: "#1e5f9e", borderColor: "#fff", borderWidth: 2 },
            areaStyle: {
              color: {
                type: "linear",
                x: 0,
                y: 0,
                x2: 0,
                y2: 1,
                colorStops: [
                  { offset: 0, color: "rgba(30, 95, 158, 0.25)" },
                  { offset: 1, color: "rgba(30, 95, 158, 0.01)" },
                ],
              },
            },
          },
        ],
      };
    }

    // -------------------------------------------------------------
    // 5. MULTI-LINE CHART
    // -------------------------------------------------------------
    if (chartType === "multi_line") {
      const { catKey, valKey } = resolveKeys(visualization, data[0]);
      const seriesKey =
        visualization.seriesKey ||
        Object.keys(data[0]).find((k) => k !== catKey && k !== valKey) ||
        catKey;

      const categories = [...new Set(data.map((d) => String(d[catKey] ?? "-")))];
      const seriesNames = [...new Set(data.map((d) => String(d[seriesKey] ?? "-")))];

      const series = seriesNames.map((sName) => ({
        name: sName,
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 6,
        lineStyle: { width: 2.5 },
        data: categories.map((cat) => {
          const row = data.find(
            (d) => String(d[catKey]) === cat && String(d[seriesKey]) === sName
          );
          return row ? Number(row[valKey]) || 0 : 0;
        }),
      }));

      return {
        color: BRAND_PALETTE,
        tooltip: {
          ...tooltipBase,
          trigger: "axis",
          valueFormatter: (v) => formatNumber(v, unit),
        },
        legend: {
          top: "2%",
          textStyle: baseTextStyle,
        },
        grid: gridBase,
        xAxis: {
          type: "category",
          data: categories,
          axisLabel: { ...baseTextStyle },
          axisLine: { lineStyle: { color: "#cbd5e1" } },
        },
        yAxis: {
          type: "value",
          splitLine: { lineStyle: { color: "#f1f5f9", type: "dashed" } },
          axisLabel: { ...baseTextStyle, formatter: (v) => formatNumber(v) },
        },
        series,
      };
    }

    // -------------------------------------------------------------
    // 6. PIE / DOUGHNUT CHART
    // -------------------------------------------------------------
    if (chartType === "doughnut" || chartType === "pie") {
      const { catKey, valKey } = resolveKeys(visualization, data[0]);

      // If more than 10 items, keep top 8 and aggregate remainder into Others for visual clarity
      let pieRows = [...data];
      if (pieRows.length > 10) {
        const sorted = [...pieRows].sort((a, b) => (Number(b[valKey]) || 0) - (Number(a[valKey]) || 0));
        const top = sorted.slice(0, 8);
        const remainder = sorted.slice(8);
        const othersSum = remainder.reduce((sum, r) => sum + (Number(r[valKey]) || 0), 0);
        pieRows = [...top, { [catKey]: "Others", [valKey]: Math.round(othersSum * 100) / 100 }];
      }

      const pieData = pieRows.map((d) => ({
        name: String(d[catKey] ?? "-"),
        value: Number(d[valKey]) || 0,
      }));

      const isDoughnut = chartType === "doughnut";

      return {
        color: BRAND_PALETTE,
        tooltip: {
          trigger: "item",
          backgroundColor: "rgba(255, 255, 255, 0.96)",
          borderColor: "#e2e8f0",
          borderWidth: 1,
          padding: [10, 14],
          textStyle: { color: "#1e293b", fontSize: 12 },
          formatter: (p) => `
            <div style="font-weight:600; margin-bottom:4px; color:#1e293b;">${p.name}</div>
            <div style="display:flex; justify-content:space-between; gap:12px;">
              <span style="color:#64748b;">Share:</span>
              <strong style="color:#0f172a;">${p.percent}%</strong>
            </div>
            <div style="display:flex; justify-content:space-between; gap:12px; margin-top:2px;">
              <span style="color:#64748b;">Quantity:</span>
              <span style="color:#0f172a; font-weight:600;">${formatNumber(p.value, unit)}</span>
            </div>
          `,
        },
        legend: {
          type: "scroll",
          orient: "vertical",
          right: "4%",
          top: "center",
          textStyle: baseTextStyle,
        },
        series: [
          {
            name: visualization.title || "Share",
            type: "pie",
            radius: isDoughnut ? ["48%", "72%"] : "70%",
            center: ["42%", "50%"],
            avoidLabelOverlap: true,
            itemStyle: {
              borderRadius: isDoughnut ? 6 : 2,
              borderColor: "#fff",
              borderWidth: 2,
            },
            label: {
              show: true,
              formatter: "{b}: {d}%",
              fontSize: 11,
              color: "#475569",
            },
            data: pieData,
          },
        ],
      };
    }

    // -------------------------------------------------------------
    // 7. GAUGE CHART (Target vs Achievement)
    // -------------------------------------------------------------
    if (chartType === "gauge") {
      const pct = visualization.achievementPercent ?? 0;
      const actual = visualization.actualValue;
      const target = visualization.targetValue;

      return {
        series: [
          {
            type: "gauge",
            startAngle: 190,
            endAngle: -10,
            min: 0,
            max: 100,
            splitNumber: 5,
            itemStyle: {
              color: pct >= 100 ? "#10b981" : pct >= 75 ? "#1e5f9e" : "#ea580c",
            },
            progress: {
              show: true,
              roundCap: true,
              width: 16,
            },
            pointer: {
              show: false,
            },
            axisLine: {
              roundCap: true,
              lineStyle: {
                width: 16,
                color: [[1, "#f1f5f9"]],
              },
            },
            axisTick: { show: false },
            splitLine: { show: false },
            axisLabel: { show: false },
            title: {
              show: true,
              offsetCenter: [0, "20%"],
              fontSize: 13,
              color: "#64748b",
            },
            detail: {
              valueAnimation: true,
              offsetCenter: [0, "-10%"],
              fontSize: 32,
              fontWeight: "700",
              formatter: "{value}%",
              color: "#1e293b",
            },
            data: [
              {
                value: pct,
                name: `Achievement\n(Actual: ${formatNumber(actual, unit)} / Target: ${formatNumber(target, unit)})`,
              },
            ],
          },
        ],
      };
    }

    // -------------------------------------------------------------
    // 8. HEATMAP
    // -------------------------------------------------------------
    if (chartType === "heatmap") {
      const xKey = visualization.xKey;
      const yKey = visualization.yKey;
      const valKey = visualization.valueKey;

      const xCats = [...new Set(data.map((d) => String(d[xKey] ?? "-")))];
      const yCats = [...new Set(data.map((d) => String(d[yKey] ?? "-")))];

      const matrixData = [];
      let maxVal = 0;

      data.forEach((d) => {
        const xIdx = xCats.indexOf(String(d[xKey]));
        const yIdx = yCats.indexOf(String(d[yKey]));
        const val = Number(d[valKey]) || 0;
        if (val > maxVal) maxVal = val;
        matrixData.push([xIdx, yIdx, val]);
      });

      return {
        tooltip: {
          position: "top",
          formatter: (p) => {
            const x = xCats[p.data[0]];
            const y = yCats[p.data[1]];
            const val = p.data[2];
            return `<strong>${x} - ${y}</strong>: ${formatNumber(val, unit)}`;
          },
        },
        grid: { ...gridBase, bottom: "16%" },
        xAxis: {
          type: "category",
          data: xCats,
          splitArea: { show: true },
          axisLabel: baseTextStyle,
        },
        yAxis: {
          type: "category",
          data: yCats,
          splitArea: { show: true },
          axisLabel: baseTextStyle,
        },
        visualMap: {
          min: 0,
          max: maxVal || 100,
          calculable: true,
          orient: "horizontal",
          left: "center",
          bottom: "0%",
          inRange: {
            color: ["#f8fafc", "#93c5fd", "#1e5f9e", "#ea580c"],
          },
          textStyle: baseTextStyle,
        },
        series: [
          {
            name: "Measurement",
            type: "heatmap",
            data: matrixData,
            label: {
              show: true,
              formatter: (p) => (p.data[2] > 0 ? String(p.data[2]) : ""),
              color: "#334155",
              fontSize: 11,
            },
            emphasis: {
              itemStyle: {
                shadowBlur: 10,
                shadowColor: "rgba(0, 0, 0, 0.5)",
              },
            },
          },
        ],
      };
    }

    return null;
  }, [data, visualization, chartType, unit]);

  if (!option) {
    return (
      <div className="chart-empty-state">
        <p>No suitable chart could be generated for this data structure.</p>
      </div>
    );
  }

  return (
    <div className="dynamic-chart-wrapper" ref={containerRef}>
      <ReactECharts
        ref={chartRef}
        option={option}
        style={{ height: `${height}px`, width: "100%" }}
        opts={{ renderer: "canvas" }}
        notMerge={true}
        lazyUpdate={true}
      />
    </div>
  );
}
