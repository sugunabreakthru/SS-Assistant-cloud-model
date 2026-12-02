import React, { useEffect, useMemo, useState } from "react";
import ReactECharts from "echarts-for-react";
import { Clock, MapPinned, Maximize2, Trophy, X } from "lucide-react";
import {
  buildDashboardTrendOption,
  formatIndianMetric,
} from "../utils/dashboardCharts";

export { formatIndianMetric };

/**
 * Custom sugarcane stalk icon matching the Sakthi Sugars KPI & chart header design.
 */
export function SugarcaneStalkIcon({ size = 24, color = "#db2777" }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      {/* Left & center cane stalks */}
      <path
        d="M11.5 24.5V6.5M16.5 24.5V4.5"
        stroke={color}
        strokeWidth="2.3"
        strokeLinecap="round"
      />
      {/* Cane nodes */}
      <path
        d="M9.5 11.5H13.5M9.5 17.5H13.5M14.5 9.5H18.5M14.5 15.5H18.5M14.5 21H18.5"
        stroke={color}
        strokeWidth="1.6"
        strokeLinecap="round"
      />
      {/* Cane leaves */}
      <path
        d="M11.5 10C9 7.5 6.5 7 4.5 8C6.5 9.5 8.8 10.5 11.5 11.5"
        fill={color}
        fillOpacity="0.88"
      />
      <path
        d="M16.5 8C19 5.5 21.5 5 23.5 6C21.5 7.5 19.2 8.5 16.5 9.5"
        fill={color}
        fillOpacity="0.88"
      />
      <path
        d="M11.5 15.5C9.2 13.8 7.2 13.5 5.5 14.5C7.2 15.6 9.3 16.2 11.5 16.8"
        fill={color}
        fillOpacity="0.72"
      />
    </svg>
  );
}

/**
 * Custom registered field / green cane leaf icon matching the Closing Balance card.
 */
export function RegisteredFieldIcon({ size = 24, color = "#16a34a" }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      {/* Rolling crop rows */}
      <path
        d="M4 21.5C8 17.5 13 16 24 18.5"
        stroke={color}
        strokeWidth="2.1"
        strokeLinecap="round"
      />
      <path
        d="M5.5 24C9.5 20.5 15 19.5 23 21.5"
        stroke={color}
        strokeWidth="2.1"
        strokeLinecap="round"
      />
      {/* Sprout / leaf above field */}
      <path
        d="M14 16V10.5"
        stroke={color}
        strokeWidth="2.1"
        strokeLinecap="round"
      />
      <path
        d="M14 13.5C11 12.8 8.5 10.8 8 8C10.8 8.2 13 9.8 14 13.5Z"
        fill={color}
      />
      <path
        d="M14 12C16.8 11.2 19.5 9.2 20 6.5C17.2 6.8 15 8.4 14 12Z"
        fill={color}
        fillOpacity="0.82"
      />
    </svg>
  );
}

function useThemeDark() {
  const [isDark, setIsDark] = useState(() =>
    typeof document !== "undefined"
      ? document.documentElement.getAttribute("data-theme") === "dark"
      : false
  );

  useEffect(() => {
    if (typeof document === "undefined") return undefined;
    const observer = new MutationObserver(() => {
      setIsDark(document.documentElement.getAttribute("data-theme") === "dark");
    });
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    return () => observer.disconnect();
  }, []);

  return isDark;
}

function SingleTrendCard({ seriesCfg, variant, mode: controlledMode, onModeChange }) {
  const isDark = useThemeDark();
  const [internalMode, setInternalMode] = useState("primary"); // "primary" | "yoy"
  const [isExpanded, setIsExpanded] = useState(false);

  const mode = controlledMode ?? internalMode;
  const setMode = (nextMode) => {
    if (onModeChange) {
      onModeChange(variant, nextMode);
    } else {
      setInternalMode(nextMode);
    }
  };

  const isPink = variant === "crushing";
  const points = seriesCfg?.points || [];

  const option = useMemo(
    () =>
      buildDashboardTrendOption({
        seriesCfg,
        mode,
        variant,
        isDark,
        isExpanded: false,
      }),
    [seriesCfg, mode, variant, isDark]
  );

  const expandedOption = useMemo(
    () =>
      isExpanded
        ? buildDashboardTrendOption({
            seriesCfg,
            mode,
            variant,
            isDark,
            isExpanded: true,
          })
        : null,
    [seriesCfg, mode, variant, isDark, isExpanded]
  );

  const renderToggle = () => (
    <div className="exec-chart-controls">
      <div className="exec-segmented-toggle" role="group" aria-label={`${seriesCfg.title} view mode`}>
        <button
          type="button"
          className={`exec-toggle-btn ${mode === "primary" ? "active" : ""}`}
          onClick={() => setMode("primary")}
        >
          MoM
        </button>
        <button
          type="button"
          className={`exec-toggle-btn ${mode === "yoy" ? "active" : ""}`}
          onClick={() => setMode("yoy")}
        >
          YoY
        </button>
      </div>
      <button
        type="button"
        className="exec-expand-btn"
        title="Expand chart"
        aria-label={`Expand ${seriesCfg.title}`}
        onClick={() => setIsExpanded(true)}
      >
        <Maximize2 size={15} />
      </button>
    </div>
  );

  return (
    <>
      <div className="exec-chart-card">
        <div className="exec-chart-header">
          <div className="exec-chart-title-group">
            <span className="exec-chart-icon">
              {isPink ? (
                <SugarcaneStalkIcon size={24} color="#db2777" />
              ) : (
                <RegisteredFieldIcon size={24} color="#16a34a" />
              )}
            </span>
            <div className="exec-chart-headings">
              <div className="exec-chart-title-row">
                <h3 className="exec-chart-title">{seriesCfg.title}</h3>
              </div>
              <p className="exec-chart-subtitle">
                {mode === "yoy" ? seriesCfg.yoy_subtitle : seriesCfg.subtitle}
              </p>
            </div>
          </div>
          {renderToggle()}
        </div>

        <div className="exec-chart-body">
          {points.length === 0 ? (
            <div className="exec-chart-empty">
              No monthly {isPink ? "weighment crushing" : "registered area closing balance"} records available for the selected filters.
            </div>
          ) : (
            <ReactECharts
              option={option}
              style={{ height: "285px", width: "100%" }}
              notMerge={true}
              lazyUpdate={true}
            />
          )}
        </div>
      </div>

      {isExpanded && expandedOption && (
        <div
          className="exec-chart-modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={seriesCfg.title}
          onClick={() => setIsExpanded(false)}
        >
          <div
            className="exec-chart-modal-card"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="exec-chart-header">
              <div className="exec-chart-title-group">
                <span className="exec-chart-icon">
                  {isPink ? (
                    <SugarcaneStalkIcon size={24} color="#db2777" />
                  ) : (
                    <RegisteredFieldIcon size={24} color="#16a34a" />
                  )}
                </span>
                <div className="exec-chart-headings">
                  <div className="exec-chart-title-row">
                    <h3 className="exec-chart-title">{seriesCfg.title}</h3>
                  </div>
                  <p className="exec-chart-subtitle">
                    {mode === "yoy" ? seriesCfg.yoy_subtitle : seriesCfg.subtitle}
                  </p>
                </div>
              </div>
              <div className="exec-chart-controls">
                <div className="exec-segmented-toggle">
                  <button
                    type="button"
                    className={`exec-toggle-btn ${mode === "primary" ? "active" : ""}`}
                    onClick={() => setMode("primary")}
                  >
                    MoM
                  </button>
                  <button
                    type="button"
                    className={`exec-toggle-btn ${mode === "yoy" ? "active" : ""}`}
                    onClick={() => setMode("yoy")}
                  >
                    YoY
                  </button>
                </div>
                <button
                  type="button"
                  className="exec-expand-btn"
                  aria-label="Close expanded chart"
                  onClick={() => setIsExpanded(false)}
                >
                  <X size={16} />
                </button>
              </div>
            </div>

            <div className="exec-chart-modal-body">
              <ReactECharts
                option={expandedOption}
                style={{ height: "460px", width: "100%" }}
                notMerge={true}
                lazyUpdate={true}
              />
            </div>
          </div>
        </div>
      )}
    </>
  );
}

function renderKpiIcon(accent, iconOverride = null) {
  if (iconOverride === "clock") {
    return <Clock size={26} color="#9333ea" strokeWidth={2} />;
  }
  switch (accent) {
    case "pink":
      return <SugarcaneStalkIcon size={28} color="#db2777" />;
    case "green":
      return <RegisteredFieldIcon size={28} color="#16a34a" />;
    case "blue":
      return <Trophy size={26} color="#2563eb" strokeWidth={2} />;
    case "purple":
      return <MapPinned size={26} color="#9333ea" strokeWidth={2} />;
    default:
      return <Trophy size={26} color="#f97316" strokeWidth={2} />;
  }
}

export function DashboardExecutiveKpis({ kpis }) {
  if (!Array.isArray(kpis) || kpis.length === 0) return null;

  return (
    <div className="exec-kpi-grid">
      {kpis.map((kpi) => {
        const hasDelta =
          kpi.delta_pct !== null &&
          kpi.delta_pct !== undefined &&
          !Number.isNaN(Number(kpi.delta_pct));
        const deltaNum = hasDelta ? Number(kpi.delta_pct) : 0;
        const isUp = deltaNum >= 0;

        return (
          <div
            key={kpi.id}
            className={`exec-kpi-card exec-kpi-${kpi.accent || "blue"}`}
          >
            <div className="exec-kpi-icon-wrap">
              {renderKpiIcon(kpi.accent, kpi.icon)}
            </div>

            <div className="exec-kpi-main">
              <div className="exec-kpi-title" title={kpi.title}>
                {kpi.title}
              </div>
              <div className="exec-kpi-bottom-row">
                <div className="exec-kpi-value-col">
                  <div className="exec-kpi-value-line">
                    <span className="exec-kpi-value">
                      {formatIndianMetric(kpi.value, kpi.decimals ?? null)}
                    </span>
                    {kpi.unit && (
                      <span className="exec-kpi-unit">{kpi.unit}</span>
                    )}
                  </div>
                  {kpi.subtitle && (
                    <div className="exec-kpi-subtitle">{kpi.subtitle}</div>
                  )}
                </div>

                {hasDelta && (
                  <div className="exec-kpi-delta-col">
                    <span
                      className={`exec-kpi-delta-pill ${
                        isUp ? "delta-up" : "delta-down"
                      }`}
                    >
                      {isUp ? "▲" : "▼"} {Math.abs(deltaNum).toFixed(1)}%
                    </span>
                    {kpi.delta_label && (
                      <span className="exec-kpi-delta-sub">
                        {kpi.delta_label}
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function DashboardReportCharts({
  executiveCharts,
  chartModes,
  onModeChange,
}) {
  if (!executiveCharts) return null;

  return (
    <div className="exec-charts-grid">
      {executiveCharts.crushing && (
        <SingleTrendCard
          seriesCfg={executiveCharts.crushing}
          variant="crushing"
          mode={chartModes?.crushing}
          onModeChange={onModeChange}
        />
      )}
      {executiveCharts.closing_balance && (
        <SingleTrendCard
          seriesCfg={executiveCharts.closing_balance}
          variant="closing_balance"
          mode={chartModes?.closing_balance}
          onModeChange={onModeChange}
        />
      )}
    </div>
  );
}
