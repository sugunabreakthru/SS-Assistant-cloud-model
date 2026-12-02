import React from "react";
import { Sparkles, X, BarChart3, HelpCircle } from "lucide-react";
import ChartContainer from "./ChartContainer";

/**
 * Dedicated Conversation Visualizations Deck.
 * Renders on-demand charts generated from the active conversation's queries.
 */
export default function ConversationCharts({
  charts = [],
  onClose,
  conversationTitle = "Current Conversation",
}) {
  if (!charts || charts.length === 0) {
    return (
      <div className="conversation-charts-wrapper animate-fade-in">
        <div className="conversation-charts-header">
          <div className="charts-header-left">
            <div className="charts-sparkle-badge">
              <Sparkles size={16} color="var(--accent-orange)" />
            </div>
            <div>
              <h3 className="charts-deck-title">Conversation Visualizations</h3>
              <p className="charts-deck-subtitle">
                No structured numerical records found in this conversation yet.
              </p>
            </div>
          </div>
          <button
            className="charts-close-btn"
            onClick={onClose}
            title="Close Visualizations"
          >
            <X size={16} />
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="conversation-charts-wrapper animate-fade-in">
      {/* Deck Header */}
      <div className="conversation-charts-header">
        <div className="charts-header-left">
          <div className="charts-sparkle-badge">
            <Sparkles size={16} color="var(--accent-orange)" />
          </div>
          <div>
            <div className="charts-deck-title-row">
              <h3 className="charts-deck-title">Conversation Visualizations</h3>
              <span className="charts-count-tag">
                {charts.length} {charts.length === 1 ? "Chart" : "Charts"} Generated
              </span>
            </div>
            <p className="charts-deck-subtitle">
              Visualizing authoritative database results from your business questions
            </p>
          </div>
        </div>

        <button
          className="charts-close-btn"
          onClick={onClose}
          title="Hide Charts and return to normal chat view"
        >
          <X size={16} />
          <span>Hide Charts</span>
        </button>
      </div>

      {/* Grid of Chart Cards */}
      <div className="conversation-charts-grid">
        {charts.map((chartItem, idx) => (
          <div
            key={chartItem.message_id || `chart-${idx}`}
            className="conversation-chart-card animate-fade-in"
          >
            {/* Associated Query Banner */}
            <div className="chart-query-banner">
              <span className="query-tag">Query {idx + 1}</span>
              <span className="query-question-text" title={chartItem.question}>
                "{chartItem.question}"
              </span>
            </div>

            {/* Embedded Chart Container with Table Switcher & Expander */}
            <div className="chart-card-content">
              <ChartContainer
                visualization={chartItem.visualization}
                data={chartItem.data}
                columns={chartItem.columns}
              />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
