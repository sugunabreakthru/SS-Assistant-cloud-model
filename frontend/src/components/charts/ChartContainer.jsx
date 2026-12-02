import React, { useState } from "react";
import {
  BarChart3,
  LineChart,
  PieChart,
  Table as TableIcon,
  Layers,
  Sparkles,
  Maximize2,
  Minimize2,
  Gauge,
  Grid,
} from "lucide-react";
import DynamicChart from "./DynamicChart";
import DataTable from "./DataTable";
import KpiCard from "./KpiCard";

// Map chart types to icons
const getChartTypeIcon = (type) => {
  switch (type) {
    case "bar":
    case "grouped_bar":
    case "stacked_bar":
      return <BarChart3 size={13} />;
    case "horizontal_bar":
      return <Layers size={13} />;
    case "line":
    case "multi_line":
      return <LineChart size={13} />;
    case "pie":
    case "doughnut":
      return <PieChart size={13} />;
    case "gauge":
      return <Gauge size={13} />;
    case "heatmap":
      return <Grid size={13} />;
    default:
      return <BarChart3 size={13} />;
  }
};

const formatTypeName = (type) => {
  switch (type) {
    case "bar":
      return "Bar";
    case "grouped_bar":
      return "Grouped";
    case "stacked_bar":
      return "Stacked";
    case "horizontal_bar":
      return "Ranking";
    case "line":
      return "Line";
    case "multi_line":
      return "Multi-Line";
    case "doughnut":
    case "pie":
      return "Doughnut";
    case "gauge":
      return "Gauge";
    case "heatmap":
      return "Heatmap";
    default:
      return type;
  }
};

export default function ChartContainer({
  visualization,
  data = [],
  columns = [],
  hideViewModeToggle = false,
  defaultViewMode,
}) {
  // Determine if a meaningful chart can actually be rendered
  const hasValidChart = Boolean(
    visualization &&
    visualization.type &&
    visualization.type !== "table" &&
    visualization.type !== "none" &&
    (
      visualization.yKey ||
      visualization.valueKey ||
      (Array.isArray(visualization.yKeys) && visualization.yKeys.length > 0) ||
      (Array.isArray(data) && data.length > 0 && Object.values(data[0]).some((v) => typeof v === "number" && !isNaN(v)))
    )
  );

  const initialType = visualization?.type || "bar";
  const [activeType, setActiveType] = useState(initialType);
  const [viewMode, setViewMode] = useState(() => {
    if (!hasValidChart) return "table";
    return defaultViewMode || "chart";
  });
  const [isExpanded, setIsExpanded] = useState(false);

  if (!data || data.length === 0) return null;

  // Handle KPI card scenario
  if (visualization?.type === "kpi") {
    return (
      <div className="chart-outer-container kpi-container animate-fade-in">
        <KpiCard visualization={visualization} data={data} />
      </div>
    );
  }

  // Force table view mode if no valid numeric chart can be generated
  const effectiveViewMode = hasValidChart ? viewMode : "table";

  const suggestedTypes = visualization?.suggestedTypes || [initialType, "table"];
  const chartTypeOptions = suggestedTypes.filter((t) => t !== "table" && t !== "kpi");

  return (
    <div
      className={`chart-outer-container animate-fade-in ${
        isExpanded ? "chart-expanded-mode" : ""
      }`}
    >
      {/* Header Bar */}
      <div className="chart-header-bar">
        <div className="chart-header-title-group">
          <div className="chart-title-icon-badge">
            {hasValidChart && effectiveViewMode === "chart" ? (
              <Sparkles size={14} color="var(--accent-orange)" />
            ) : (
              <TableIcon size={14} color="var(--accent-orange)" />
            )}
          </div>
          <h4 className="chart-header-title">
            {visualization?.title || `Query Results (${data.length} records)`}
          </h4>
          {visualization?.unit && (
            <span className="chart-unit-tag">{visualization.unit}</span>
          )}
        </div>

        {/* Controls */}
        <div className="chart-controls-group">
          {/* Alternative Chart Type Selector (when in chart view and multiple types suggested) */}
          {hasValidChart && effectiveViewMode === "chart" && chartTypeOptions.length > 1 && (
            <div className="chart-type-pill-group">
              {chartTypeOptions.map((t) => (
                <button
                  key={t}
                  className={`type-pill-btn ${activeType === t ? "active" : ""}`}
                  onClick={() => setActiveType(t)}
                  title={`Switch to ${formatTypeName(t)} chart`}
                >
                  {getChartTypeIcon(t)}
                  <span>{formatTypeName(t)}</span>
                </button>
              ))}
            </div>
          )}

          {/* View Mode Toggle: Chart vs Table (only when chart is available and toggle not hidden) */}
          {hasValidChart && !hideViewModeToggle && (
            <div className="view-mode-pill-group">
              <button
                className={`view-pill-btn ${effectiveViewMode === "chart" ? "active" : ""}`}
                onClick={() => setViewMode("chart")}
                title="Chart View"
              >
                <BarChart3 size={13} />
                <span>Chart</span>
              </button>
              <button
                className={`view-pill-btn ${effectiveViewMode === "table" ? "active" : ""}`}
                onClick={() => setViewMode("table")}
                title="Table View"
              >
                <TableIcon size={13} />
                <span>Table</span>
              </button>
            </div>
          )}

          {/* Expand Toggle */}
          <button
            className="expand-toggle-btn"
            onClick={() => setIsExpanded(!isExpanded)}
            title={isExpanded ? "Collapse" : "Expand Full View"}
          >
            {isExpanded ? <Minimize2 size={13} /> : <Maximize2 size={13} />}
          </button>
        </div>
      </div>

      {/* Content Area */}
      <div className="chart-main-body">
        {hasValidChart && effectiveViewMode === "chart" ? (
          <DynamicChart
            visualization={visualization}
            data={data}
            activeType={activeType}
            height={isExpanded ? 480 : 340}
          />
        ) : (
          <DataTable data={data} columns={columns} />
        )}
      </div>
    </div>
  );
}
