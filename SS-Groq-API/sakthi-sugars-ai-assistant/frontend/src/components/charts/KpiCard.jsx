import React from "react";
import { TrendingUp, Scale, Users, CloudRain, IndianRupee, Layers } from "lucide-react";

// Choose icon based on metric unit or name
const getMetricIcon = (unit = "", label = "") => {
  const l = label.toLowerCase();
  const u = unit.toLowerCase();

  if (u.includes("tonne") || l.includes("crush") || l.includes("weight")) {
    return <Scale size={20} color="#1e5f9e" />;
  }
  if (u.includes("farmer") || l.includes("ryot") || l.includes("count")) {
    return <Users size={20} color="#ea580c" />;
  }
  if (u.includes("cm") || l.includes("rain") || l.includes("weather")) {
    return <CloudRain size={20} color="#06b6d4" />;
  }
  if (u.includes("₹") || l.includes("subsidy") || l.includes("amount")) {
    return <IndianRupee size={20} color="#10b981" />;
  }
  if (u.includes("acre") || l.includes("extent") || l.includes("area")) {
    return <Layers size={20} color="#8b5cf6" />;
  }
  return <TrendingUp size={20} color="#1e5f9e" />;
};

export default function KpiCard({ visualization, data = [] }) {
  const metrics = visualization?.metrics || [];

  if (!metrics || metrics.length === 0) {
    if (data.length === 1) {
      const keys = Object.keys(data[0]);
      return (
        <div className="kpi-cards-grid">
          {keys.map((k) => (
            <div key={k} className="kpi-card">
              <div className="kpi-card-header">
                <span className="kpi-label">{k.replace(/_/g, " ")}</span>
                <div className="kpi-icon-wrap">{getMetricIcon("", k)}</div>
              </div>
              <div className="kpi-value-wrap">
                <span className="kpi-value">
                  {typeof data[0][k] === "number"
                    ? data[0][k].toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
                    : String(data[0][k] ?? "—")}
                </span>
              </div>
            </div>
          ))}
        </div>
      );
    }
    return null;
  }

  return (
    <div className="kpi-section-wrapper">
      {visualization?.entity && (
        <div className="kpi-entity-header" style={{ marginBottom: "10px", display: "flex", alignItems: "center", gap: "8px" }}>
          <span
            className="kpi-entity-tag"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              padding: "4px 10px",
              background: "rgba(30, 95, 158, 0.08)",
              color: "#1e5f9e",
              borderRadius: "16px",
              fontSize: "12px",
              fontWeight: 500,
            }}
          >
            {visualization.entityLabel ? `${visualization.entityLabel}: ` : ""}
            <strong style={{ fontWeight: 600 }}>{visualization.entity}</strong>
          </span>
        </div>
      )}
      <div className="kpi-cards-grid">
        {metrics.map((m, idx) => (
          <div key={m.key || idx} className="kpi-card animate-fade-in">
            <div className="kpi-card-header">
              <span className="kpi-label">{m.label}</span>
              <div className="kpi-icon-wrap">{getMetricIcon(m.unit, m.label)}</div>
            </div>
            <div className="kpi-value-wrap">
              <span className="kpi-value">
                {typeof m.value === "number"
                  ? m.value.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
                  : String(m.value ?? "—")}
              </span>
              {m.unit && <span className="kpi-unit-badge">{m.unit}</span>}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
