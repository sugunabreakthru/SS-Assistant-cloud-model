import React from "react";
import { BarChart3, EyeOff, Loader2 } from "lucide-react";

/**
 * Reusable Show/Hide Charts Button for Sakthi Sugars AI Assistant.
 *
 * States:
 * 1. "Generating Charts..." — loading/preparing state.
 * 2. "Hide Charts" — charts are currently visible.
 * 3. "Show Charts" — charts are hidden and chartable data exists.
 * 4. No Chartable Data — returns null (hidden until chartable data exists).
 */
export default function ShowChartsButton({
  chartsVisible,
  onToggleCharts,
  isGenerating = false,
  hasChartableData = false,
  chartCount = 0,
}) {
  // If there is no chartable data in conversation, do not show button
  if (!hasChartableData) {
    return null;
  }

  // 1. Loading / Generating State
  if (isGenerating) {
    return (
      <button
        className="show-charts-btn generating"
        disabled
        title="Generating ECharts visualizations from query data..."
      >
        <Loader2 size={15} className="animate-spin" />
        <span>Generating Charts...</span>
      </button>
    );
  }

  // 2. Hide Charts (Active State)
  if (chartsVisible) {
    return (
      <button
        className="show-charts-btn active"
        onClick={onToggleCharts}
        title="Hide charts and return to clean message view"
      >
        <EyeOff size={15} />
        <span>Hide Charts</span>
        {chartCount > 0 && <span className="charts-pill-badge">{chartCount}</span>}
      </button>
    );
  }

  // 3. Show Charts (Default Ready State when chartable data exists)
  return (
    <button
      className="show-charts-btn ready"
      onClick={onToggleCharts}
      title="Visualize query results from this conversation on demand"
    >
      <BarChart3 size={15} color="var(--accent-orange)" />
      <span>Show Charts</span>
      {chartCount > 0 && <span className="charts-pill-badge orange">{chartCount}</span>}
    </button>
  );
}
