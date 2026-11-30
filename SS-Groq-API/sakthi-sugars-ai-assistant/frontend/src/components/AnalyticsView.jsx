import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import ReactECharts from "echarts-for-react";
import {
  ArrowRight,
  ArrowUpDown,
  BarChart3,
  Download,
  Info,
  Maximize2,
  RefreshCw,
  Search,
  Sparkles,
  Sprout,
  TrendingDown,
  TrendingUp,
  Wallet,
  X,
} from "lucide-react";
import { downloadAnalyticsPdf } from "../utils/analyticsPdf";
import { API_BASE_URL } from "../utils/apiConfig";
import {
  DISPOSAL_COLORS,
  FUNNEL_PALETTE_DARK,
  FUNNEL_PALETTE_LIGHT,
  SUPPORT_COLORS,
  achievementTone,
  buildAnalyticsTrendOption,
  buildDisposalDonutOption,
  buildSupportDonutOption,
  fmtCompactTableCell,
  fmtNum,
} from "../utils/analyticsCharts";

const TREND_GRANULARITIES = [
  { key: "monthly", label: "Monthly" },
  { key: "weekly", label: "Weekly" },
  { key: "yearly", label: "Yearly" },
];

const TREND_METRICS = [
  { key: "crushed", label: "Crushed" },
  { key: "supply", label: "Supply" },
  { key: "recovery", label: "Recovery" },
  { key: "yield", label: "Yield" },
];

function useThemeDark() {
  const [isDark, setIsDark] = useState(
    () => typeof document !== "undefined" && document.documentElement.getAttribute("data-theme") === "dark"
  );

  useEffect(() => {
    const target = document.documentElement;
    const sync = () => setIsDark(target.getAttribute("data-theme") === "dark");
    sync();
    const observer = new MutationObserver(sync);
    observer.observe(target, { attributes: true, attributeFilter: ["data-theme"] });
    return () => observer.disconnect();
  }, []);

  return isDark;
}

function TargetArrowIcon({ size = 28 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M21 12a9 9 0 1 1-9-9" />
      <path d="M17.5 12a5.5 5.5 0 1 1-5.5-5.5" />
      <circle cx="12" cy="12" r="2" fill="currentColor" stroke="none" />
      <line x1="21" y1="3" x2="12" y2="12" />
      <polyline points="17 3 21 3 21 7" />
      <polyline points="16.5 12 12 12 12 7.5" />
    </svg>
  );
}

/**
 * Razor-sharp geometric SVG trapezoid funnel so all 5 conversion stages taper
 * cleanly with crisp sharp vertices and step-to-step conversion connectors.
 */
function FunnelSvgChart({ stages, isDark, expanded = false }) {
  if (!stages?.length) {
    return <div className="an-empty-box compact">No conversion stages available</div>;
  }

  const palette = isDark ? FUNNEL_PALETTE_DARK : FUNNEL_PALETTE_LIGHT;
  const cx = 150;
  const rowH = 44;
  const gapY = 5;
  const startY = 4;
  // Geometric linear taper from 248px top down to 124px bottom with symmetric 26px left/right margins
  const topWidths = [248, 222, 196, 170, 144];
  const botWidths = [226, 200, 174, 148, 124];

  const badgeBg = isDark ? "#0f172a" : "#ffffff";
  const badgeStroke = isDark ? "#475569" : "#334155";
  const badgeText = isDark ? "#e2e8f0" : "#0f172a";
  const arrowStroke = isDark ? "#64748b" : "#334155";

  return (
    <div className={`an-funnel-svg-wrap${expanded ? " is-expanded" : ""}`}>
      <svg
        viewBox="0 0 370 248"
        preserveAspectRatio="xMidYMid meet"
        className="an-funnel-svg"
        role="img"
        aria-label="Cane Conversion Funnel"
      >
        {stages.slice(0, 5).map((stage, idx) => {
          const y1 = startY + idx * (rowH + gapY);
          const y2 = y1 + rowH;
          const tw = topWidths[idx] ?? 144;
          const bw = botWidths[idx] ?? 124;
          const x1L = cx - tw / 2;
          const x1R = cx + tw / 2;
          const x2L = cx - bw / 2;
          const x2R = cx + bw / 2;
          const clr = palette[idx % palette.length];
          const midY = (y1 + y2) / 2;

          // Connector to previous stage's right edge
          const prevYMid = idx > 0 ? startY + (idx - 1) * (rowH + gapY) + rowH / 2 : null;
          const prevRight = idx > 0 ? cx + ((topWidths[idx - 1] + botWidths[idx - 1]) / 4) : null;
          const curRight = (x1R + x2R) / 2;
          const curveCtrlX = Math.max(prevRight ?? 0, curRight) + 20;

          return (
            <g key={stage.key}>
              <title>{`${stage.label}: ${fmtNum(stage.value, 0)} Acres (${stage.sub_detail})`}</title>
              <polygon
                points={`${x1L},${y1} ${x1R},${y1} ${x2R},${y2} ${x2L},${y2}`}
                fill={clr.fill}
                stroke={clr.stroke}
                strokeWidth="1.6"
                strokeLinejoin="miter"
              />
              <text
                x={cx}
                y={y1 + 17}
                textAnchor="middle"
                fill={clr.text}
                fontSize="10.2"
                fontWeight="600"
                opacity="0.9"
              >
                {stage.label}
              </text>
              <text
                x={cx}
                y={y1 + 33}
                textAnchor="middle"
                fill={clr.text}
                fontSize="11.2"
                fontWeight="700"
              >
                {fmtNum(stage.value, 0)} Acres
              </text>

              {idx > 0 && prevYMid !== null && prevRight !== null && (
                <g>
                  <path
                    d={`M ${prevRight + 4} ${prevYMid} C ${curveCtrlX} ${prevYMid}, ${curveCtrlX} ${midY}, ${curRight + 5} ${midY}`}
                    fill="none"
                    stroke={arrowStroke}
                    strokeWidth="1.25"
                  />
                  <polygon
                    points={`${curRight + 9},${midY - 3} ${curRight + 3},${midY} ${curRight + 9},${midY + 3}`}
                    fill={arrowStroke}
                  />
                  <rect
                    x="292"
                    y={(prevYMid + midY) / 2 - 10}
                    width="52"
                    height="20"
                    rx="4"
                    fill={badgeBg}
                    stroke={badgeStroke}
                    strokeWidth="1.1"
                  />
                  <text
                    x="318"
                    y={(prevYMid + midY) / 2 + 3.5}
                    textAnchor="middle"
                    fill={badgeText}
                    fontSize="10"
                    fontWeight="700"
                  >
                    {stage.conversion_pct != null ? `${stage.conversion_pct}%` : "Base"}
                  </text>
                </g>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function AnalyticsView({ apiBaseUrl = API_BASE_URL, onRunPrompt }) {
  const isDark = useThemeDark();
  const baseUrl = useMemo(() => {
    const raw = apiBaseUrl !== undefined && apiBaseUrl !== null ? apiBaseUrl : API_BASE_URL;
    return (raw || "").replace(/\/+$/, "");
  }, [apiBaseUrl]);

  const [filterMeta, setFilterMeta] = useState(null);
  const [filters, setFilters] = useState({
    calendar_mode: "season",
    year: 2025,
    unit: "ALL",
    division: "ALL",
    period: "FULL",
    start_year: 2025,
    start_month: 10,
    end_year: 2026,
    end_month: 9,
  });

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filtersLoading, setFiltersLoading] = useState(true);
  const [error, setError] = useState("");

  const [trendGranularity, setTrendGranularity] = useState("monthly");
  const [trendMetric, setTrendMetric] = useState("crushed");
  const [supportMode, setSupportMode] = useState("financing");
  const [divRankTab, setDivRankTab] = useState("top");
  const [divModalOpen, setDivModalOpen] = useState(false);
  const [expandedCard, setExpandedCard] = useState(null);
  const [divSearch, setDivSearch] = useState("");
  const [divSort, setDivSort] = useState({ key: "cane_crushed_mt", dir: "desc" });

  const divTabIdPrefix = useId();
  const cycleGroupLabelId = `${divTabIdPrefix}-cycle-label`;
  const topTabId = `${divTabIdPrefix}-top-tab`;
  const bottomTabId = `${divTabIdPrefix}-bottom-tab`;
  const topTabRef = useRef(null);
  const bottomTabRef = useRef(null);
  const topPanelRef = useRef(null);
  const bottomPanelRef = useRef(null);

  useEffect(() => {
    const topEl = topPanelRef.current;
    const bottomEl = bottomPanelRef.current;
    const onTopBeforeMatch = () => setDivRankTab("top");
    const onBottomBeforeMatch = () => setDivRankTab("bottom");
    topEl?.addEventListener("beforematch", onTopBeforeMatch);
    bottomEl?.addEventListener("beforematch", onBottomBeforeMatch);
    return () => {
      topEl?.removeEventListener("beforematch", onTopBeforeMatch);
      bottomEl?.removeEventListener("beforematch", onBottomBeforeMatch);
    };
  }, [data]);

  useEffect(() => {
    if (!expandedCard && !divModalOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        setExpandedCard(null);
        setDivModalOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [expandedCard, divModalOpen]);

  const requestSeqRef = useRef(0);

  const loadOverview = useCallback(
    async (reqFilters) => {
      if (!reqFilters) return;
      const seq = ++requestSeqRef.current;
      setLoading(true);
      setError("");
      try {
        const mode = reqFilters.calendar_mode === "fy" ? "fy" : "season";
        const yr = Number(reqFilters.year ?? reqFilters.season ?? 2025);
        const body = {
          calendar_mode: mode,
          season: yr,
          financial_year: mode === "fy" ? String(yr) : "ALL",
          unit: reqFilters.unit || "ALL",
          division: reqFilters.division || "ALL",
          period: reqFilters.period || "FULL",
        };
        if (body.period === "CUSTOM") {
          body.start_year = Number(reqFilters.start_year);
          body.start_month = Number(reqFilters.start_month);
          body.end_year = Number(reqFilters.end_year);
          body.end_month = Number(reqFilters.end_month);
        }

        const resp = await fetch(`${baseUrl}/api/analytics/overview`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "ngrok-skip-browser-warning": "1",
          },
          body: JSON.stringify(body),
        });
        const payload = await resp.json();
        if (seq !== requestSeqRef.current) return;
        if (!resp.ok) {
          throw new Error(payload?.detail || `Performance Analytics request failed (${resp.status})`);
        }
        setData(payload);
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        setError(err?.message || "Failed to load performance analytics data.");
      } finally {
        if (seq === requestSeqRef.current) {
          setLoading(false);
        }
      }
    },
    [baseUrl]
  );

  const bootstrapFilters = useCallback(async () => {
    setFiltersLoading(true);
    setError("");
    try {
      const resp = await fetch(`${baseUrl}/api/analytics/filters`, {
        headers: { "ngrok-skip-browser-warning": "1" },
      });
      const meta = await resp.json();
      if (!resp.ok) {
        throw new Error(meta?.detail || "Unable to fetch performance analytics filters");
      }
      setFilterMeta(meta);
      const defSeason = meta.default_season || 2025;
      const years = meta.years || [defSeason, defSeason + 1];
      const initialFilters = {
        calendar_mode: "season",
        year: defSeason,
        unit: "ALL",
        division: "ALL",
        period: "FULL",
        start_year: Math.max(years[0] || defSeason, defSeason),
        start_month: 10,
        end_year: Math.min(years[years.length - 1] || defSeason + 1, defSeason + 1),
        end_month: 9,
      };
      setFilters(initialFilters);
      loadOverview(initialFilters);
    } catch (err) {
      setError(err?.message || "Failed to connect to Performance Analytics API.");
      setLoading(false);
    } finally {
      setFiltersLoading(false);
    }
  }, [baseUrl, loadOverview]);

  useEffect(() => {
    bootstrapFilters();
  }, [bootstrapFilters]);

  const handleRetry = useCallback(() => {
    if (!filterMeta) {
      bootstrapFilters();
    } else {
      loadOverview(filters);
    }
  }, [filterMeta, bootstrapFilters, loadOverview, filters]);

  const yearOptions = useMemo(() => {
    if (filters.calendar_mode === "fy") {
      const fyList = (filterMeta?.financial_years || []).filter((fy) => fy.value !== "ALL");
      if (fyList.length > 0) {
        return fyList.map((fy) => ({ value: Number(fy.value), label: fy.label }));
      }
      return [{ value: 2025, label: "2025–26" }];
    }
    const sList = filterMeta?.seasons || [];
    if (sList.length > 0) {
      return sList.map((s) => ({ value: Number(s.value), label: s.label }));
    }
    return [{ value: 2025, label: "2025–26" }];
  }, [filterMeta, filters.calendar_mode]);

  const handleCalendarModeChange = (nextMode) => {
    if (nextMode === filters.calendar_mode) return;
    setFilters((prev) => {
      const targetOpts =
        nextMode === "fy"
          ? (filterMeta?.financial_years || []).filter((fy) => fy.value !== "ALL").map((fy) => Number(fy.value))
          : (filterMeta?.seasons || []).map((s) => Number(s.value));
      const fallbackYr = nextMode === "fy" ? (filterMeta?.default_fy || 2025) : (filterMeta?.default_season || 2025);
      const nextYear = targetOpts.includes(Number(prev.year)) ? Number(prev.year) : fallbackYr;
      const next = {
        ...prev,
        calendar_mode: nextMode,
        year: nextYear,
        period: "FULL",
      };
      loadOverview(next);
      return next;
    });
  };

  const handleCycleKeyDown = (e) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      handleCalendarModeChange(filters.calendar_mode === "season" ? "fy" : "season");
    }
  };

  const handleFilterChange = (field, value) => {
    setFilters((prev) => {
      const next = { ...prev, [field]: value };
      if (field === "unit" && value !== "ALL") {
        const allowed = (filterMeta?.divisions || []).some(
          (d) => !d.is_all && d.unit_code === value && d.value === prev.division
        );
        if (!allowed) next.division = "ALL";
      }
      if (field === "period" && value !== "CUSTOM") {
        loadOverview(next);
      } else if (
        field !== "period" &&
        !(next.period === "CUSTOM" && ["start_year", "start_month", "end_year", "end_month"].includes(field))
      ) {
        loadOverview(next);
      } else if (field === "period" && value === "CUSTOM") {
        const yrList = filterMeta?.years || [];
        const baseYr = Number(next.year || 2025);
        const sYr = Math.min(Math.max(baseYr, yrList[0] || 2022), yrList[yrList.length - 1] || 2026);
        const eYr = Math.min(sYr + 1, yrList[yrList.length - 1] || sYr);
        next.start_year = sYr;
        next.start_month = sYr === eYr ? 1 : (next.calendar_mode === "fy" ? 4 : 10);
        next.end_year = eYr;
        next.end_month = next.calendar_mode === "fy" ? 3 : 9;
      }
      return next;
    });
  };

  const groupedDivisions = useMemo(() => {
    const raw = (filterMeta?.divisions || []).filter((d) => !d.is_all);
    const filtered = filters.unit === "ALL" ? raw : raw.filter((d) => d.unit_code === filters.unit);
    const groups = new Map();
    for (const d of filtered) {
      const grp = d.unit_name || d.unit_code || "Other";
      if (!groups.has(grp)) groups.set(grp, []);
      groups.get(grp).push(d);
    }
    return Array.from(groups.entries());
  }, [filterMeta, filters.unit]);

  const effectiveTrendGranularity = trendMetric === "recovery" ? "yearly" : trendGranularity;

  const visibleTrendGranularities = useMemo(
    () =>
      trendMetric === "recovery"
        ? TREND_GRANULARITIES.filter((g) => g.key === "yearly")
        : TREND_GRANULARITIES,
    [trendMetric]
  );

  const handleTrendMetricChange = useCallback((metricKey) => {
    setTrendMetric(metricKey);
    if (metricKey === "recovery") {
      setTrendGranularity("yearly");
    }
  }, []);

  const trendChartOption = useMemo(
    () =>
      buildAnalyticsTrendOption({
        data,
        trendGranularity: effectiveTrendGranularity,
        trendMetric,
        isDark,
        isExpanded: false,
      }),
    [data, effectiveTrendGranularity, trendMetric, isDark]
  );

  const trendExpandedChartOption = useMemo(
    () =>
      buildAnalyticsTrendOption({
        data,
        trendGranularity: effectiveTrendGranularity,
        trendMetric,
        isDark,
        isExpanded: true,
      }),
    [data, effectiveTrendGranularity, trendMetric, isDark]
  );

  const disposalDonutOption = useMemo(
    () => buildDisposalDonutOption({ data, isDark }),
    [data, isDark]
  );

  const supportDonutOption = useMemo(
    () => buildSupportDonutOption({ data, supportMode, isDark }),
    [data, isDark, supportMode]
  );

  const sortedModalDivisions = useMemo(() => {
    const all = data?.division_performance?.all_divisions || [];
    const q = divSearch.trim().toLowerCase();
    const filtered = q
      ? all.filter(
          (d) =>
            d.division.toLowerCase().includes(q) ||
            d.unit_code.toLowerCase().includes(q) ||
            d.unit_short.toLowerCase().includes(q)
        )
      : [...all];

    filtered.sort((a, b) => {
      const av = a[divSort.key];
      const bv = b[divSort.key];
      if (typeof av === "string") {
        return divSort.dir === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
      }
      return divSort.dir === "asc" ? (av || 0) - (bv || 0) : (bv || 0) - (av || 0);
    });
    return filtered;
  }, [data, divSearch, divSort]);

  const toggleDivSort = (key) => {
    setDivSort((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "desc" ? "asc" : "desc" }
        : { key, dir: key === "division" ? "asc" : "desc" }
    );
  };

  const handleExportPdf = () => {
    if (!data) return;
    downloadAnalyticsPdf(data, {
      trendGranularity,
      trendMetric,
      supportMode,
      divRankTab: activeDivRankTab,
      filters,
    });
  };

  const sp = data?.season_progress;
  const ta = data?.target_achievement;
  const isFyMode = (data?.filters?.calendar_mode || filters.calendar_mode) === "fy";
  const progressTitle = isFyMode ? "Financial Year Progress" : "Season Progress";
  const spQuarters = sp?.quarters || [];
  const taQuarters = ta?.quarters || [];
  const funnelStages = data?.conversion_funnel?.stages || [];
  const insights = data?.key_insights || [];
  const tvaRows = data?.target_vs_actual?.rows || [];
  const isUnitMode = data?.division_performance?.mode === "unit";
  const activeDivRankTab = isUnitMode ? "top" : divRankTab;
  const topDivs = isUnitMode
    ? data?.division_performance?.top_3 || []
    : data?.division_performance?.top_5 || [];
  const bottomDivs = isUnitMode ? [] : data?.division_performance?.bottom_5 || [];
  const dispItems = data?.balance_disposal?.items || [];
  const compSeasons = data?.season_comparison?.seasons || [];
  const compMetrics = data?.season_comparison?.metrics || [];
  const varietyRows = data?.variety_performance?.rows || [];
  const supportBlock =
    supportMode === "financing" ? data?.support_overview?.financing : data?.support_overview?.ops_spend;
  const supportItems = supportBlock?.items || [];

  const handleRankTabKeyDown = (e) => {
    let nextTab = null;
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      nextTab = activeDivRankTab === "top" ? "bottom" : "top";
    } else if (e.key === "Home") {
      nextTab = "top";
    } else if (e.key === "End") {
      nextTab = "bottom";
    }
    if (!nextTab) return;
    e.preventDefault();
    setDivRankTab(nextTab);
    const targetRef = nextTab === "top" ? topTabRef : bottomTabRef;
    targetRef.current?.focus();
  };

  const renderDivisionPerformanceTable = (rows, emptyLabel) => (
    <div className="an-table-frame">
      <table className="an-table">
        <thead>
          <tr>
            <th>{isUnitMode ? "Unit" : "Division (Unit)"}</th>
            <th className="num">Reg. (Acres)</th>
            <th className="num">Crushed</th>
            <th className="num">Yield</th>
          </tr>
        </thead>
        <tbody>
          {rows.length > 0 ? (
            rows.map((div) => (
              <tr key={`${div.unit_code}-${div.division}`}>
                <td>
                  <div className="an-div-inline-cell">
                    {!isUnitMode && <span className="an-rank-num">#{div.rank}</span>}
                    <strong className="an-div-name">{div.division}</strong>
                    <span className="an-unit-tag">{div.unit_code}</span>
                  </div>
                </td>
                <td className="num">{fmtNum(div.registered_area, 0)}</td>
                <td className="num strong-cell" title={`${fmtNum(div.cane_crushed_mt, 0)} MT`}>
                  {fmtCompactTableCell(div.cane_crushed_mt, 0)}
                </td>
                <td className="num">{Number(div.yield_ta || 0).toFixed(1)}</td>
              </tr>
            ))
          ) : (
            <tr>
              <td colSpan={4} className="an-td-empty">
                {emptyLabel}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );

  const activeTrendPoints =
    trendMetric === "recovery"
      ? effectiveTrendGranularity === "yearly"
        ? (() => {
            const yearlyRec = (data?.crushing_trend?.yearly || []).filter((p) => p.recovery_pct != null);
            return yearlyRec.length > 0 ? yearlyRec : data?.crushing_trend?.recovery_annual || [];
          })()
        : []
      : data?.crushing_trend?.[effectiveTrendGranularity] || [];

  return (
    <div className="an-page">
      <div className="an-content-wrap">
      {/* Unified Filter Bar Card */}
      <section className="an-filter-card" aria-label="Performance Analytics Filters">
        <div className="an-filter-bar">
          <div className="an-filter-field an-cycle-field">
            <span id={cycleGroupLabelId} className="an-filter-label">
              Reporting Cycle
            </span>
            <div
              className="an-cycle-toggle"
              role="radiogroup"
              aria-labelledby={cycleGroupLabelId}
              onKeyDown={handleCycleKeyDown}
            >
              <button
                type="button"
                role="radio"
                className={`an-cycle-btn${filters.calendar_mode === "season" ? " active" : ""}`}
                aria-checked={filters.calendar_mode === "season"}
                tabIndex={filters.calendar_mode === "season" ? 0 : -1}
                disabled={filtersLoading}
                onClick={() => handleCalendarModeChange("season")}
                title="Crushing / Planting Season (October to September)"
              >
                <span>Season</span>
                <small>Oct–Sep</small>
              </button>
              <button
                type="button"
                role="radio"
                className={`an-cycle-btn${filters.calendar_mode === "fy" ? " active" : ""}`}
                aria-checked={filters.calendar_mode === "fy"}
                tabIndex={filters.calendar_mode === "fy" ? 0 : -1}
                disabled={filtersLoading}
                onClick={() => handleCalendarModeChange("fy")}
                title="Financial Year (April to March)"
              >
                <span>Financial Year</span>
                <small>Apr–Mar</small>
              </button>
            </div>
          </div>

          <div className="an-filter-field an-year-field">
            <label htmlFor="an-year">
              {filters.calendar_mode === "fy" ? "Year (Apr–Mar)" : "Year (Oct–Sep)"}
            </label>
            <select
              id="an-year"
              value={filters.year}
              disabled={filtersLoading}
              onChange={(e) => handleFilterChange("year", Number(e.target.value))}
            >
              {yearOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div className="an-filter-field">
            <label htmlFor="an-unit">Unit</label>
            <select
              id="an-unit"
              value={filters.unit}
              disabled={filtersLoading}
              onChange={(e) => handleFilterChange("unit", e.target.value)}
            >
              {(filterMeta?.units || [{ value: "ALL", label: "All Units" }]).map((u) => (
                <option key={u.value} value={u.value}>
                  {u.label}
                </option>
              ))}
            </select>
          </div>

          <div className="an-filter-field">
            <label htmlFor="an-division">Division</label>
            <select
              id="an-division"
              value={filters.division}
              disabled={filtersLoading}
              onChange={(e) => handleFilterChange("division", e.target.value)}
            >
              <option value="ALL">All Divisions</option>
              {groupedDivisions.map(([groupName, items]) => (
                <optgroup key={groupName} label={groupName}>
                  {items.map((d) => (
                    <option key={`${d.unit_code}-${d.value}`} value={d.value}>
                      {d.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          </div>

          <div className="an-filter-actions">
            <button
              type="button"
              className="an-export-btn"
              onClick={handleExportPdf}
              disabled={!data || loading}
              title="Download Performance Analytics Report as PDF"
            >
              <Download size={15} />
              <span>Download</span>
            </button>
          </div>
        </div>
      </section>

      {error && (
        <div className="an-error-banner" role="alert">
          <span>{error}</span>
          <button type="button" onClick={handleRetry}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      )}

      {loading && !data ? (
        <div className="an-loading-skeleton">
          <div className="an-skel an-skel-banner" />
          <div className="an-skel-row3">
            <div className="an-skel an-skel-card" />
            <div className="an-skel an-skel-card" />
            <div className="an-skel an-skel-card" />
          </div>
          <div className="an-skel-row3">
            <div className="an-skel an-skel-card" />
            <div className="an-skel an-skel-card" />
            <div className="an-skel an-skel-card" />
          </div>
        </div>
      ) : (
        <div className={`an-content ${loading ? "is-refreshing" : ""}`}>
          {/* ROW 1: Wide Banner — Season / FY Progress (with Quarters) + Target Achievement (with Quarters) */}
          <section className="an-card an-tone-blue an-banner-card">
            <button
              type="button"
              className="an-expand-btn an-banner-expand-btn"
              onClick={() => setExpandedCard("banner")}
              title={`Expand ${progressTitle} & Target Achievement`}
              aria-label={`Expand ${progressTitle} & Target Achievement`}
            >
              <Maximize2 size={14} />
            </button>
            <div className="an-progress-col">
              <div className="an-progress-head">
                <div className="an-card-title">
                  <span>{progressTitle}</span>
                  <span className="an-span-pill">{sp?.period_span_label || (isFyMode ? "Apr–Mar" : "Oct–Sep")}</span>
                  {sp?.subtitle && <span className="an-sub-inline">{sp.subtitle}</span>}
                </div>
                <span className="an-progress-badge">
                  {sp?.elapsed_days || 0} / {sp?.total_days || 365} Days ({sp?.progress_pct ?? 0}%)
                </span>
              </div>

              <div className="an-progress-track-wrap">
                <div className="an-progress-track">
                  <span className="an-track-qmark" style={{ left: "25%" }} aria-hidden="true" />
                  <span className="an-track-qmark" style={{ left: "50%" }} aria-hidden="true" />
                  <span className="an-track-qmark" style={{ left: "75%" }} aria-hidden="true" />
                  <div
                    className="an-progress-fill"
                    style={{ width: `${Math.max(2, Math.min(100, sp?.progress_pct || 0))}%` }}
                  >
                    <span className="an-progress-knob" />
                  </div>
                </div>
                <div className="an-progress-ticks">
                  <span>0%</span>
                  <span>25%</span>
                  <span>50%</span>
                  <span>75%</span>
                  <span>100%</span>
                </div>
              </div>

              {spQuarters.length > 0 && (
                <div className="an-quarter-strip" aria-label="Quarterly Progress Breakdown">
                  {spQuarters.map((q) => (
                    <div
                      key={q.key}
                      className={`an-quarter-card status-${q.status || "upcoming"}`}
                      title={`${q.label} (${q.months}): ${q.elapsed_days}/${q.total_days} days (${q.progress_pct}%), ${q.active_days} active days, ${fmtNum(q.crushed_mt, 0)} MT crushed`}
                    >
                      <div className="an-quarter-head">
                        <span className="an-quarter-name">
                          <strong>{q.label}</strong>
                          <small>{q.months}</small>
                        </span>
                        <span className="an-quarter-pct">{q.progress_pct}%</span>
                      </div>
                      <div className="an-quarter-mini-track">
                        <div
                          className="an-quarter-mini-fill"
                          style={{ width: `${Math.max(q.progress_pct > 0 ? 4 : 0, Math.min(100, q.progress_pct || 0))}%` }}
                        />
                      </div>
                      <div className="an-quarter-sub">
                        {q.crushed_mt > 0
                          ? `${q.active_days}d • ${fmtCompactTableCell(q.crushed_mt, 0)} MT`
                          : q.elapsed_days > 0
                            ? `${q.elapsed_days}/${q.total_days} days`
                            : "Upcoming"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="an-banner-divider" aria-hidden="true" />

            <div className="an-target-col">
              <div className="an-target-top">
                <div className="an-target-icon">
                  <TargetArrowIcon size={26} />
                </div>
                <div className="an-target-metrics">
                  <div className="an-target-label">
                    <span>Target Achievement</span>
                    {ta?.target_acres > 0 && (
                      <small>
                        {fmtNum(ta.actual_acres, 0)} / {fmtNum(ta.target_acres, 0)} Acres
                      </small>
                    )}
                  </div>
                  <div className="an-target-value-row">
                    <strong>{Number(ta?.achievement_pct || 0).toFixed(1)}%</strong>
                    {ta?.delta_pct != null && (
                      <span className={`an-delta ${ta.delta_pct >= 0 ? "up" : "down"}`}>
                        {ta.delta_pct >= 0 ? "▲" : "▼"} {ta.delta_pct >= 0 ? "+" : ""}
                        {Number(ta.delta_pct).toFixed(1)}%
                        <small>vs {ta.prev_season_label}</small>
                      </span>
                    )}
                  </div>
                </div>
              </div>

              {taQuarters.length > 0 && (
                <div className="an-quarter-strip an-target-quarter-strip" aria-label="Quarterly Target Achievement">
                  {taQuarters.map((q) => (
                    <div
                      key={q.key}
                      className="an-quarter-card an-target-quarter-card"
                      title={`${q.label} (${q.months}): ${fmtNum(q.actual_acres, 0)} / ${fmtNum(q.target_acres, 0)} Acres (${Number(q.achievement_pct || 0).toFixed(1)}%)`}
                    >
                      <div className="an-quarter-head">
                        <span className="an-quarter-name">
                          <strong>{q.label}</strong>
                          <small>{q.months}</small>
                        </span>
                        <span className={`an-q-ach ${achievementTone(q.achievement_pct)}`}>
                          {Number(q.achievement_pct || 0).toFixed(0)}%
                        </span>
                      </div>
                      <div className="an-quarter-sub">
                        {fmtCompactTableCell(q.actual_acres, 0)} / {fmtCompactTableCell(q.target_acres, 0)} Ac
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* ROW 2: Uniform 3-Column Grid */}
          <div className="an-grid-3 an-row-2">
            {/* Cane Crushing Trend */}
            <section className="an-card an-tone-pink an-card-row2">
              <div className="an-card-head">
                <div className="an-card-title">
                  <span>Cane Crushing Trend</span>
                </div>
                <div className="an-card-controls">
                  <div className="an-seg-group compact an-granularity-pill" role="tablist" aria-label="Granularity">
                    {visibleTrendGranularities.map((g) => (
                      <button
                        key={g.key}
                        type="button"
                        className={effectiveTrendGranularity === g.key ? "active" : ""}
                        onClick={() => setTrendGranularity(g.key)}
                      >
                        {g.label}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setExpandedCard("trend")}
                    title="Expand Cane Crushing Trend"
                    aria-label="Expand Cane Crushing Trend"
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              <div className="an-trend-toolbar">
                <div className="an-seg-group" role="tablist" aria-label="Metric">
                  {TREND_METRICS.map((m) => (
                    <button
                      key={m.key}
                      type="button"
                      className={trendMetric === m.key ? "active" : ""}
                      onClick={() => handleTrendMetricChange(m.key)}
                    >
                      {m.label}
                    </button>
                  ))}
                </div>
              </div>

              {trendMetric === "recovery" && (
                <div className="an-recovery-banner">
                  Company-wide Annual Report benchmark (Sugar_Data.xlsx)
                </div>
              )}

              {activeTrendPoints.length > 0 && trendChartOption ? (
                <div className="an-chart-box an-trend-chart">
                  <ReactECharts
                    option={trendChartOption}
                    notMerge
                    style={{ height: 252, width: "100%" }}
                  />
                </div>
              ) : (
                <div className="an-empty-box">
                  <p>No weighments for {isFyMode ? "FY" : "Season"} {data?.filters?.season_label} in this window.</p>
                  {trendGranularity !== "yearly" && (
                    <button
                      type="button"
                      className="an-inline-action"
                      onClick={() => setTrendGranularity("yearly")}
                    >
                      View Yearly Comparison
                    </button>
                  )}
                </div>
              )}
            </section>

            {/* Cane Conversion Funnel — Sharp-Edged SVG Funnel */}
            <section className="an-card an-tone-green an-card-row2">
              <div className="an-card-head">
                <div className="an-card-title">
                  <span>Cane Conversion Funnel</span>
                </div>
                <div className="an-card-controls">
                  <span className="an-pill-highlight green">
                    {data?.conversion_funnel?.overall_crushed_vs_registered_pct ?? 0}% Crushed
                  </span>
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setExpandedCard("funnel")}
                    title="Expand Cane Conversion Funnel"
                    aria-label="Expand Cane Conversion Funnel"
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              <FunnelSvgChart stages={funnelStages} isDark={isDark} />
            </section>

            {/* Key Insights */}
            <section className="an-card an-tone-purple an-card-row2 an-insights-card">
              <div className="an-card-head">
                <div className="an-card-title">
                  <Sparkles size={15} className="an-icon-purple" />
                  <span>Key Insights</span>
                  <span className="an-ai-badge">AI</span>
                </div>
                <button
                  type="button"
                  className="an-expand-btn"
                  onClick={() => setExpandedCard("insights")}
                  title="Expand Key Insights"
                  aria-label="Expand Key Insights"
                >
                  <Maximize2 size={14} />
                </button>
              </div>

              <div className="an-insights-list">
                {insights.map((ins, idx) => (
                  <div key={idx} className={`an-insight-item tone-${ins.type || "info"}`}>
                    <div className={`an-insight-icon tone-${ins.type || "info"}`}>
                      {ins.type === "up" ? (
                        <TrendingUp size={14} />
                      ) : ins.type === "down" ? (
                        <TrendingDown size={14} />
                      ) : (
                        <Info size={14} />
                      )}
                    </div>
                    <div className="an-insight-copy">
                      <strong>{ins.headline}</strong>
                      <span>{ins.detail}</span>
                    </div>
                  </div>
                ))}
              </div>

              {onRunPrompt && (
                <button
                  type="button"
                  className="an-ask-ai-link"
                  onClick={() =>
                    onRunPrompt(
                      `Give a detailed breakdown for ${isFyMode ? "financial year" : "season"} ${data?.filters?.season_label || filters.year}` +
                        (filters.unit !== "ALL" ? ` in unit ${filters.unit}` : "") +
                        (filters.division !== "ALL" ? ` for division ${filters.division}` : "") +
                        " covering target gap, yield drivers, and standing balance area."
                    )
                  }
                >
                  <span>Explore deeper in AI Chat</span>
                  <ArrowRight size={13} />
                </button>
              )}
            </section>
          </div>

          {/* ROW 3: Uniform 3-Column Grid (Identical Structure & Shape) */}
          <div className="an-grid-3 an-row-3">
            {/* Target vs Actual */}
            <section className="an-card an-tone-green an-card-row3">
              <div className="an-card-head">
                <div className="an-card-title">
                  <span>Target vs Actual</span>
                </div>
                <div className="an-card-controls">
                  <span className="an-pill-highlight green">{data?.target_vs_actual?.season_label} (Acres)</span>
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setExpandedCard("target_vs_actual")}
                    title="Expand Target vs Actual"
                    aria-label="Expand Target vs Actual"
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              <div className="an-table-frame">
                <table className="an-table">
                  <thead>
                    <tr>
                      <th>Metric</th>
                      <th className="num">Actual</th>
                      <th className="num">Target</th>
                      <th className="num">Achieved</th>
                    </tr>
                  </thead>
                  <tbody>
                    {tvaRows.map((row) => (
                      <tr key={row.metric}>
                        <td className="strong-cell">{row.metric}</td>
                        <td className="num">{fmtNum(row.actual, 0)}</td>
                        <td className="num">{fmtNum(row.target, 0)}</td>
                        <td className="num">
                          <span className={`an-ach-pill ${achievementTone(row.achievement_pct)}`}>
                            {Number(row.achievement_pct || 0).toFixed(1)}%
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Unit Performance (Top 3) / Division Performance (Top 5 & Bottom 5 Tabs) */}
            <section className="an-card an-tone-blue an-card-row3">
              <div className="an-card-head">
                <div className="an-card-title">
                  <span>
                    {isUnitMode
                      ? "Unit Performance – Top 3"
                      : activeDivRankTab === "bottom"
                        ? "Division Performance – Bottom 5"
                        : "Division Performance – Top 5"}
                  </span>
                </div>
                <div className="an-card-controls">
                  <button
                    type="button"
                    className="an-link-btn"
                    onClick={() => setDivModalOpen(true)}
                    disabled={!data?.division_performance?.all_divisions?.length}
                  >
                    <span>View All ({data?.division_performance?.total_count || 0})</span>
                    <ArrowRight size={13} />
                  </button>
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setDivModalOpen(true)}
                    disabled={!data?.division_performance?.all_divisions?.length}
                    title={isUnitMode ? "Expand Unit Performance" : "Expand Division Performance"}
                    aria-label={isUnitMode ? "Expand Unit Performance" : "Expand Division Performance"}
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              {isUnitMode ? (
                renderDivisionPerformanceTable(topDivs, "No unit data matching filters")
              ) : (
                <div className="an-rank-tabs-wrap">
                  <div
                    className="an-rank-tabs"
                    role="tablist"
                    aria-label="Division performance ranking"
                  >
                    <button
                      ref={topTabRef}
                      type="button"
                      id={topTabId}
                      role="tab"
                      className="an-rank-tab"
                      aria-selected={activeDivRankTab === "top"}
                      tabIndex={activeDivRankTab === "top" ? 0 : -1}
                      onClick={() => setDivRankTab("top")}
                      onKeyDown={handleRankTabKeyDown}
                    >
                      Top 5 Performing
                    </button>
                    <button
                      ref={bottomTabRef}
                      type="button"
                      id={bottomTabId}
                      role="tab"
                      className="an-rank-tab"
                      aria-selected={activeDivRankTab === "bottom"}
                      tabIndex={activeDivRankTab === "bottom" ? 0 : -1}
                      onClick={() => setDivRankTab("bottom")}
                      onKeyDown={handleRankTabKeyDown}
                    >
                      Bottom 5 Least Performing
                    </button>
                  </div>

                  <div className="an-rank-tabpanel-stack">
                    <div
                      ref={topPanelRef}
                      role="tabpanel"
                      aria-labelledby={topTabId}
                      className="an-rank-tabpanel"
                      tabIndex={activeDivRankTab === "top" ? 0 : undefined}
                      hidden={activeDivRankTab !== "top" ? "until-found" : undefined}
                    >
                      {renderDivisionPerformanceTable(topDivs, "No division data matching filters")}
                    </div>

                    <div
                      ref={bottomPanelRef}
                      role="tabpanel"
                      aria-labelledby={bottomTabId}
                      className="an-rank-tabpanel"
                      tabIndex={activeDivRankTab === "bottom" ? 0 : undefined}
                      hidden={activeDivRankTab !== "bottom" ? "until-found" : undefined}
                    >
                      {renderDivisionPerformanceTable(bottomDivs, "No division data matching filters")}
                    </div>
                  </div>
                </div>
              )}
            </section>

            {/* Balance Area / Disposal Type Donut */}
            <section className="an-card an-tone-pink an-card-row3">
              <div className="an-card-head">
                <div className="an-card-title">
                  <span>Balance Area / Disposal Type</span>
                </div>
                <button
                  type="button"
                  className="an-expand-btn"
                  onClick={() => setExpandedCard("balance_disposal")}
                  title="Expand Balance Area / Disposal Type"
                  aria-label="Expand Balance Area / Disposal Type"
                >
                  <Maximize2 size={14} />
                </button>
              </div>

              {disposalDonutOption ? (
                <div className="an-donut-split">
                  <div className="an-donut-canvas">
                    <ReactECharts
                      option={disposalDonutOption}
                      notMerge
                      style={{ height: 170, width: "100%" }}
                    />
                  </div>
                  <div className="an-donut-legend">
                    {dispItems.map((it) => (
                      <div className="an-legend-row" key={it.name}>
                        <span
                          className="an-legend-dot"
                          style={{ backgroundColor: DISPOSAL_COLORS[it.key] || "#94a3b8" }}
                        />
                        <span className="an-legend-name" title={it.name}>{it.name}</span>
                        <span className="an-legend-pct">{it.pct}%</span>
                        <span className="an-legend-val">{fmtNum(it.acres, 0)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="an-empty-box compact">No disposal records found</div>
              )}
            </section>
          </div>

          {/* ROW 4: Uniform 3-Column Grid (Identical Structure & Shape) */}
          <div className="an-grid-3 an-row-4">
            {/* Season Performance Comparison */}
            <section className="an-card an-tone-blue an-card-row4">
              <div className="an-card-head">
                <div className="an-card-title">
                  <BarChart3 size={15} className="an-icon-blue" />
                  <span>{isFyMode ? "FY Performance Comparison" : "Season Performance Comparison"}</span>
                </div>
                <button
                  type="button"
                  className="an-expand-btn"
                  onClick={() => setExpandedCard("season_comparison")}
                  title="Expand Season Performance Comparison"
                  aria-label="Expand Season Performance Comparison"
                >
                  <Maximize2 size={14} />
                </button>
              </div>

              <div className="an-table-frame">
                <table className="an-table an-comp-table">
                  <thead>
                    <tr>
                      <th>Metric</th>
                      {compSeasons.map((s) => (
                        <th key={s.season} className="num">
                          {s.label}
                        </th>
                      ))}
                      <th className="num">2Y Chg</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compMetrics.map((m) => {
                      const chg = m.change_pct;
                      const dec = m.decimals || 0;
                      return (
                        <tr key={m.metric}>
                          <td className="strong-cell">{m.metric.replace(" (MT)", "").replace(" (Acres)", "")}</td>
                          {(m.values || []).map((val, idx) => (
                            <td
                              key={idx}
                              title={fmtNum(val, dec)}
                              className={`num ${idx === (m.values?.length || 1) - 1 ? "strong-cell" : ""}`}
                            >
                              {fmtCompactTableCell(val, dec)}
                            </td>
                          ))}
                          <td className="num">
                            {chg == null ? (
                              <span className="an-muted-dash">—</span>
                            ) : (
                              <span className={`an-chg-tag ${chg >= 0 ? "up" : "down"}`}>
                                {chg >= 0 ? "▲" : "▼"} {Math.abs(chg).toFixed(1)}%
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Variety-wise Performance */}
            <section className="an-card an-tone-green an-card-row4">
              <div className="an-card-head">
                <div className="an-card-title">
                  <Sprout size={15} className="an-icon-green" />
                  <span>Variety Performance</span>
                </div>
                <div className="an-card-controls">
                  {data?.variety_performance?.total_varieties > 0 && (
                    <span className="an-pill-highlight green">
                      {data.variety_performance.total_varieties} Varieties
                    </span>
                  )}
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setExpandedCard("variety_performance")}
                    title="Expand Variety Performance"
                    aria-label="Expand Variety Performance"
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              <div className="an-table-frame">
                <table className="an-table">
                  <thead>
                    <tr>
                      <th>Variety</th>
                      <th className="num">Area (Acres)</th>
                      <th className="num">Crushed</th>
                      <th className="num">Yield</th>
                      <th className="num">Share</th>
                    </tr>
                  </thead>
                  <tbody>
                    {varietyRows.map((v) => (
                      <tr key={v.variety} className={v.variety === "Others" ? "others-row" : ""}>
                        <td className="strong-cell">{v.variety}</td>
                        <td className="num">{fmtNum(v.area_acres, 0)}</td>
                        <td className="num" title={v.crushed_mt > 0 ? `${fmtNum(v.crushed_mt, 0)} MT` : ""}>
                          {v.crushed_mt > 0 ? fmtCompactTableCell(v.crushed_mt, 0) : "—"}
                        </td>
                        <td className="num">{v.yield_ta > 0 ? v.yield_ta.toFixed(1) : "—"}</td>
                        <td className="num strong-cell">{v.share_pct.toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Crop Loan & Support / Ops Spend Overview */}
            <section className="an-card an-tone-purple an-card-row4">
              <div className="an-card-head">
                <div className="an-card-title">
                  <Wallet size={15} className="an-icon-purple" />
                  <span>{supportMode === "financing" ? "Crop Loan & Support" : "Ops Spend"}</span>
                </div>
                <div className="an-card-controls">
                  <div className="an-seg-group compact">
                    <button
                      type="button"
                      className={supportMode === "financing" ? "active" : ""}
                      onClick={() => setSupportMode("financing")}
                    >
                      Financing
                    </button>
                    <button
                      type="button"
                      className={supportMode === "ops_spend" ? "active" : ""}
                      onClick={() => setSupportMode("ops_spend")}
                    >
                      Ops Spend
                    </button>
                  </div>
                  <button
                    type="button"
                    className="an-expand-btn"
                    onClick={() => setExpandedCard("support_overview")}
                    title={supportMode === "financing" ? "Expand Crop Loan & Support" : "Expand Ops Spend"}
                    aria-label={supportMode === "financing" ? "Expand Crop Loan & Support" : "Expand Ops Spend"}
                  >
                    <Maximize2 size={14} />
                  </button>
                </div>
              </div>

              {supportDonutOption ? (
                <div className="an-donut-split">
                  <div className="an-donut-canvas">
                    <ReactECharts
                      option={supportDonutOption}
                      notMerge
                      style={{ height: 170, width: "100%" }}
                    />
                  </div>
                  <div className="an-donut-legend">
                    {supportItems.map((it, idx) => (
                      <div className="an-legend-row" key={it.name}>
                        <span
                          className="an-legend-dot"
                          style={{ backgroundColor: SUPPORT_COLORS[idx % SUPPORT_COLORS.length] }}
                        />
                        <span className="an-legend-name" title={it.name}>{it.name}</span>
                        <span className="an-legend-pct">{it.pct}%</span>
                        <span className="an-legend-val">
                          {supportMode === "financing"
                            ? `${fmtNum(it.acres, 0)} Acres`
                            : `₹ ${Number(it.amount_cr).toFixed(1)} Cr`}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="an-empty-box compact">No operational spend recorded yet</div>
              )}
            </section>
          </div>
        </div>
      )}

      {/* Full Unit / Division Details Modal */}
      {divModalOpen && typeof document !== "undefined" && createPortal(
        <div
          className="an-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={isUnitMode ? "All Units Performance" : "All Divisions Performance"}
          onClick={() => setDivModalOpen(false)}
        >
          <div className="an-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="an-modal-head">
              <div>
                <h3>
                  All {isUnitMode ? "Units" : "Divisions"} Performance — Season {data?.filters?.season_label}
                </h3>
                <p>
                  {sortedModalDivisions.length} {isUnitMode ? "units" : "divisions"} matching current filters
                </p>
              </div>
              <div className="an-modal-actions">
                <div className="an-modal-search">
                  <Search size={14} />
                  <input
                    type="text"
                    placeholder={isUnitMode ? "Search unit..." : "Search division or unit..."}
                    value={divSearch}
                    onChange={(e) => setDivSearch(e.target.value)}
                  />
                </div>
                <button
                  type="button"
                  className="an-modal-close"
                  onClick={() => setDivModalOpen(false)}
                  aria-label="Close modal"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <div className="an-modal-table-wrap">
              <table className="an-table an-modal-table">
                <thead>
                  <tr>
                    <th>#</th>
                    <th>{isUnitMode ? "Code" : "Unit"}</th>
                    <th>
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("division")}>
                        {isUnitMode ? "Unit" : "Division"} <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("registered_area")}>
                        Registered (Acres) <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("farmers")}>
                        Farmers <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("harvested_area")}>
                        Surveyed (Acres) <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("cane_crushed_mt")}>
                        Crushed (MT) <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="num">
                      <button type="button" className="an-sort-th" onClick={() => toggleDivSort("yield_ta")}>
                        Yield (T/Acre) <ArrowUpDown size={12} />
                      </button>
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {sortedModalDivisions.map((div) => (
                    <tr key={`${div.unit_code}-${div.division}`}>
                      <td>{div.rank}</td>
                      <td>
                        <span className="an-unit-pill">{div.unit_code}</span>
                      </td>
                      <td className="strong-cell">{div.division}</td>
                      <td className="num">{fmtNum(div.registered_area, 0)}</td>
                      <td className="num">{fmtNum(div.farmers, 0)}</td>
                      <td className="num">{fmtNum(div.harvested_area, 0)}</td>
                      <td className="num strong-cell">{fmtNum(div.cane_crushed_mt, 0)}</td>
                      <td className="num">{Number(div.yield_ta || 0).toFixed(1)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* Individual Box Expand Modal */}
      {expandedCard && data && typeof document !== "undefined" && createPortal(
        <div
          className="an-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label="Expanded Performance Analytics Card"
          onClick={() => setExpandedCard(null)}
        >
          <div className="an-modal-card an-expand-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="an-modal-head">
              <div>
                <h3>
                  {expandedCard === "banner" && `${progressTitle} & Target Achievement`}
                  {expandedCard === "trend" && "Cane Crushing Trend"}
                  {expandedCard === "funnel" && "Cane Conversion Funnel"}
                  {expandedCard === "insights" && "Key Insights"}
                  {expandedCard === "target_vs_actual" && `Target vs Actual — ${data?.target_vs_actual?.season_label || ""}`}
                  {expandedCard === "balance_disposal" && "Balance Area / Disposal Type"}
                  {expandedCard === "season_comparison" && (isFyMode ? "FY Performance Comparison" : "Season Performance Comparison")}
                  {expandedCard === "variety_performance" && "Variety Performance"}
                  {expandedCard === "support_overview" &&
                    (supportMode === "financing" ? "Crop Loan & Support" : "Ops Spend Overview")}
                </h3>
                <p>
                  {isFyMode ? "FY" : "Season"} {data?.filters?.season_label || filters.year} ({data?.filters?.month_span || (isFyMode ? "Apr – Mar" : "Oct – Sep")}) • {data?.filters?.unit_label || "All Units"} •{" "}
                  {data?.filters?.active_period_label || "Full Period"}
                </p>
              </div>
              <div className="an-modal-actions">
                {expandedCard === "trend" && (
                  <>
                    <div className="an-seg-group" role="tablist" aria-label="Expanded Metric">
                      {TREND_METRICS.map((m) => (
                        <button
                          key={m.key}
                          type="button"
                          className={trendMetric === m.key ? "active" : ""}
                          onClick={() => handleTrendMetricChange(m.key)}
                        >
                          {m.label}
                        </button>
                      ))}
                    </div>
                    <div className="an-seg-group compact" role="tablist" aria-label="Expanded Granularity">
                      {visibleTrendGranularities.map((g) => (
                        <button
                          key={g.key}
                          type="button"
                          className={effectiveTrendGranularity === g.key ? "active" : ""}
                          onClick={() => setTrendGranularity(g.key)}
                        >
                          {g.label}
                        </button>
                      ))}
                    </div>
                  </>
                )}
                {expandedCard === "support_overview" && (
                  <div className="an-seg-group compact">
                    <button
                      type="button"
                      className={supportMode === "financing" ? "active" : ""}
                      onClick={() => setSupportMode("financing")}
                    >
                      Financing
                    </button>
                    <button
                      type="button"
                      className={supportMode === "ops_spend" ? "active" : ""}
                      onClick={() => setSupportMode("ops_spend")}
                    >
                      Ops Spend
                    </button>
                  </div>
                )}
                <button
                  type="button"
                  className="an-modal-close"
                  onClick={() => setExpandedCard(null)}
                  aria-label="Close expanded view"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <div className="an-expand-modal-body">
              {expandedCard === "banner" && (
                <div className="an-expand-banner-grid">
                  <div className="an-expand-panel">
                    <div className="an-progress-head">
                      <div className="an-card-title">
                        <span>{progressTitle}</span>
                        <span className="an-span-pill">{sp?.period_span_label || (isFyMode ? "Apr–Mar" : "Oct–Sep")}</span>
                        {sp?.subtitle && <span className="an-sub-inline">{sp.subtitle}</span>}
                      </div>
                      <span className="an-progress-badge">
                        {sp?.elapsed_days || 0} / {sp?.total_days || 365} Days ({sp?.progress_pct ?? 0}%)
                      </span>
                    </div>
                    <div className="an-progress-track-wrap">
                      <div className="an-progress-track">
                        <span className="an-track-qmark" style={{ left: "25%" }} aria-hidden="true" />
                        <span className="an-track-qmark" style={{ left: "50%" }} aria-hidden="true" />
                        <span className="an-track-qmark" style={{ left: "75%" }} aria-hidden="true" />
                        <div
                          className="an-progress-fill"
                          style={{ width: `${Math.max(2, Math.min(100, sp?.progress_pct || 0))}%` }}
                        >
                          <span className="an-progress-knob" />
                        </div>
                      </div>
                      <div className="an-progress-ticks">
                        <span>0%</span>
                        <span>25%</span>
                        <span>50%</span>
                        <span>75%</span>
                        <span>100%</span>
                      </div>
                    </div>
                    {spQuarters.length > 0 && (
                      <div className="an-quarter-strip">
                        {spQuarters.map((q) => (
                          <div key={q.key} className={`an-quarter-card status-${q.status || "upcoming"}`}>
                            <div className="an-quarter-head">
                              <span className="an-quarter-name">
                                <strong>{q.label}</strong>
                                <small>{q.months}</small>
                              </span>
                              <span className="an-quarter-pct">{q.progress_pct}%</span>
                            </div>
                            <div className="an-quarter-mini-track">
                              <div
                                className="an-quarter-mini-fill"
                                style={{ width: `${Math.max(q.progress_pct > 0 ? 4 : 0, Math.min(100, q.progress_pct || 0))}%` }}
                              />
                            </div>
                            <div className="an-quarter-sub">
                              {q.crushed_mt > 0
                                ? `${q.active_days}d • ${fmtNum(q.crushed_mt, 0)} MT`
                                : `${q.elapsed_days}/${q.total_days} days`}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="an-expand-panel an-expand-target-panel">
                    <div className="an-target-top">
                      <div className="an-target-icon">
                        <TargetArrowIcon size={32} />
                      </div>
                      <div className="an-target-metrics">
                        <div className="an-target-label">
                          <span>Target Achievement</span>
                          {ta?.target_acres > 0 && (
                            <small>
                              {fmtNum(ta.actual_acres, 0)} / {fmtNum(ta.target_acres, 0)} Acres
                            </small>
                          )}
                        </div>
                        <div className="an-target-value-row">
                          <strong>{Number(ta?.achievement_pct || 0).toFixed(1)}%</strong>
                          {ta?.delta_pct != null && (
                            <span className={`an-delta ${ta.delta_pct >= 0 ? "up" : "down"}`}>
                              {ta.delta_pct >= 0 ? "▲" : "▼"} {ta.delta_pct >= 0 ? "+" : ""}
                              {Number(ta.delta_pct).toFixed(1)}%
                              <small>vs {ta.prev_season_label}</small>
                            </span>
                          )}
                        </div>
                      </div>
                    </div>
                    {taQuarters.length > 0 && (
                      <div className="an-quarter-strip an-target-quarter-strip">
                        {taQuarters.map((q) => (
                          <div key={q.key} className="an-quarter-card an-target-quarter-card">
                            <div className="an-quarter-head">
                              <span className="an-quarter-name">
                                <strong>{q.label}</strong>
                                <small>{q.months}</small>
                              </span>
                              <span className={`an-q-ach ${achievementTone(q.achievement_pct)}`}>
                                {Number(q.achievement_pct || 0).toFixed(1)}%
                              </span>
                            </div>
                            <div className="an-quarter-sub">
                              {fmtNum(q.actual_acres, 0)} / {fmtNum(q.target_acres, 0)} Ac
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {expandedCard === "trend" && (
                <div>
                  {trendMetric === "recovery" && (
                    <div className="an-recovery-banner">
                      Company-wide Annual Report benchmark (Sugar_Data.xlsx)
                    </div>
                  )}
                  {activeTrendPoints.length > 0 && trendExpandedChartOption ? (
                    <div className="an-expand-chart">
                      <ReactECharts
                        option={trendExpandedChartOption}
                        notMerge
                        style={{ height: 380, width: "100%" }}
                      />
                    </div>
                  ) : (
                    <div className="an-empty-box">
                      <p>No weighments for {isFyMode ? "FY" : "Season"} {data?.filters?.season_label} in this window.</p>
                    </div>
                  )}
                </div>
              )}

              {expandedCard === "funnel" && (
                <div className="an-expand-split">
                  <div className="an-expand-funnel-left">
                    <FunnelSvgChart stages={funnelStages} isDark={isDark} expanded />
                  </div>
                  <div className="an-modal-table-wrap">
                    <table className="an-table an-modal-table">
                      <thead>
                        <tr>
                          <th>Stage</th>
                          <th className="num">Area (Acres)</th>
                          <th className="num">Step Conv.</th>
                          <th>Detail</th>
                        </tr>
                      </thead>
                      <tbody>
                        {funnelStages.map((s) => (
                          <tr key={s.key}>
                            <td className="strong-cell">{s.label}</td>
                            <td className="num strong-cell">{fmtNum(s.value, 0)}</td>
                            <td className="num">{s.conversion_pct != null ? `${s.conversion_pct}%` : "Base"}</td>
                            <td>{s.sub_detail}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {expandedCard === "insights" && (
                <div className="an-expand-insights-wrap">
                  <div className="an-insights-list">
                    {insights.map((ins, idx) => (
                      <div key={idx} className={`an-insight-item tone-${ins.type || "info"}`}>
                        <div className={`an-insight-icon tone-${ins.type || "info"}`}>
                          {ins.type === "up" ? (
                            <TrendingUp size={15} />
                          ) : ins.type === "down" ? (
                            <TrendingDown size={15} />
                          ) : (
                            <Info size={15} />
                          )}
                        </div>
                        <div className="an-insight-copy">
                          <strong>{ins.headline}</strong>
                          <span>{ins.detail}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                  {onRunPrompt && (
                    <button
                      type="button"
                      className="an-ask-ai-link"
                      onClick={() => {
                        setExpandedCard(null);
                        onRunPrompt(
                          `Give a detailed breakdown for ${isFyMode ? "financial year" : "season"} ${data?.filters?.season_label || filters.year}` +
                            (filters.unit !== "ALL" ? ` in unit ${filters.unit}` : "") +
                            (filters.division !== "ALL" ? ` for division ${filters.division}` : "") +
                            " covering target gap, yield drivers, and standing balance area."
                        );
                      }}
                    >
                      <span>Explore deeper in AI Chat</span>
                      <ArrowRight size={14} />
                    </button>
                  )}
                </div>
              )}

              {expandedCard === "target_vs_actual" && (
                <div className="an-modal-table-wrap">
                  <table className="an-table an-modal-table">
                    <thead>
                      <tr>
                        <th>Metric</th>
                        <th className="num">Actual (Acres)</th>
                        <th className="num">Target (Acres)</th>
                        <th className="num">Achieved</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tvaRows.map((row) => (
                        <tr key={row.metric}>
                          <td className="strong-cell">{row.metric}</td>
                          <td className="num">{fmtNum(row.actual, 0)}</td>
                          <td className="num">{fmtNum(row.target, 0)}</td>
                          <td className="num">
                            <span className={`an-ach-pill ${achievementTone(row.achievement_pct)}`}>
                              {Number(row.achievement_pct || 0).toFixed(1)}%
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {expandedCard === "balance_disposal" && (
                disposalDonutOption ? (
                  <div className="an-expand-split">
                    <div className="an-expand-donut-canvas">
                      <ReactECharts
                        option={disposalDonutOption}
                        notMerge
                        style={{ height: 270, width: "100%" }}
                      />
                    </div>
                    <div className="an-donut-legend">
                      {dispItems.map((it) => (
                        <div className="an-legend-row" key={it.name}>
                          <span
                            className="an-legend-dot"
                            style={{ backgroundColor: DISPOSAL_COLORS[it.key] || "#94a3b8" }}
                          />
                          <span className="an-legend-name">{it.name}</span>
                          <span className="an-legend-pct">{it.pct}%</span>
                          <span className="an-legend-val">{fmtNum(it.acres, 0)} Acres</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="an-empty-box compact">No disposal records found</div>
                )
              )}

              {expandedCard === "season_comparison" && (
                <div className="an-modal-table-wrap">
                  <table className="an-table an-modal-table">
                    <thead>
                      <tr>
                        <th>Metric</th>
                        {compSeasons.map((s) => (
                          <th key={s.season} className="num">{s.label}</th>
                        ))}
                        <th className="num">2Y Change</th>
                      </tr>
                    </thead>
                    <tbody>
                      {compMetrics.map((m) => {
                        const chg = m.change_pct;
                        const dec = m.decimals || 0;
                        return (
                          <tr key={m.metric}>
                            <td className="strong-cell">{m.metric}</td>
                            {(m.values || []).map((val, idx) => (
                              <td
                                key={idx}
                                className={`num ${idx === (m.values?.length || 1) - 1 ? "strong-cell" : ""}`}
                              >
                                {fmtNum(val, dec)}
                              </td>
                            ))}
                            <td className="num">
                              {chg == null ? (
                                <span className="an-muted-dash">—</span>
                              ) : (
                                <span className={`an-chg-tag ${chg >= 0 ? "up" : "down"}`}>
                                  {chg >= 0 ? "▲" : "▼"} {Math.abs(chg).toFixed(1)}%
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}

              {expandedCard === "variety_performance" && (
                <div className="an-modal-table-wrap">
                  <table className="an-table an-modal-table">
                    <thead>
                      <tr>
                        <th>Variety</th>
                        <th className="num">Area (Acres)</th>
                        <th className="num">Cane Crushed (MT)</th>
                        <th className="num">Yield (T/Acre)</th>
                        <th className="num">Share (%)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {varietyRows.map((v) => (
                        <tr key={v.variety} className={v.variety === "Others" ? "others-row" : ""}>
                          <td className="strong-cell">{v.variety}</td>
                          <td className="num">{fmtNum(v.area_acres, 0)}</td>
                          <td className="num">{v.crushed_mt > 0 ? fmtNum(v.crushed_mt, 0) : "—"}</td>
                          <td className="num">{v.yield_ta > 0 ? v.yield_ta.toFixed(1) : "—"}</td>
                          <td className="num strong-cell">{v.share_pct.toFixed(1)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {expandedCard === "support_overview" && (
                supportDonutOption ? (
                  <div className="an-expand-split">
                    <div className="an-expand-donut-canvas">
                      <ReactECharts
                        option={supportDonutOption}
                        notMerge
                        style={{ height: 270, width: "100%" }}
                      />
                    </div>
                    <div className="an-donut-legend">
                      {supportItems.map((it, idx) => (
                        <div className="an-legend-row" key={it.name}>
                          <span
                            className="an-legend-dot"
                            style={{ backgroundColor: SUPPORT_COLORS[idx % SUPPORT_COLORS.length] }}
                          />
                          <span className="an-legend-name">{it.name}</span>
                          <span className="an-legend-pct">{it.pct}%</span>
                          <span className="an-legend-val">
                            {supportMode === "financing"
                              ? `${fmtNum(it.acres, 0)} Acres`
                              : `₹ ${Number(it.amount_cr).toFixed(2)} Cr`}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="an-empty-box compact">No operational spend recorded yet</div>
                )
              )}
            </div>
          </div>
        </div>,
        document.body
      )}
      </div>
    </div>
  );
}

export default AnalyticsView;
