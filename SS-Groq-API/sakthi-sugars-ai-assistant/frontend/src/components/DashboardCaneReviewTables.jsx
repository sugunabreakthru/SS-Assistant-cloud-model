import React, { useMemo } from "react";

function formatAcres(val) {
  const num = Number(val ?? 0);
  if (Number.isNaN(num)) return "0.00";
  return num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export default function DashboardCaneReviewTables({
  areaAbstract,
  calculatedTable,
  registrationProgress,
}) {
  if (!areaAbstract && !calculatedTable && !registrationProgress) return null;

  const months = areaAbstract?.months || [];
  const abstractRows = areaAbstract?.rows || [];
  const progressTables = registrationProgress?.tables || [];

  // Filter out any standalone calculated comparison row from Table 1, so Table 1 is purely direct database values
  const dbRows = useMemo(() => {
    return abstractRows.filter((r) => r.key !== "calculated");
  }, [abstractRows]);

  // Table 2: Calculated Table (where the formula calculates the entire table)
  const calcData = useMemo(() => {
    if (calculatedTable && calculatedTable.months?.length > 0 && calculatedTable.rows?.length > 0) {
      return calculatedTable;
    }
    if (!areaAbstract || !Array.isArray(areaAbstract.months) || areaAbstract.months.length === 0) {
      return null;
    }
    const ms = areaAbstract.months;
    const rows = areaAbstract.rows || [];
    const getRowVals = (key) => rows.find((r) => r.key === key)?.values || [];

    const plantVals = getRowVals("registered_plant");
    const ratoonVals = getRowVals("registered_ratoon");
    const plotOverVals = getRowVals("plot_over_harvested");
    const initialOpening = Number(ms[0]?.opening ?? rows.find((r) => r.key === "opening")?.values?.[0] ?? 0);

    const calcMonths = [];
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

      calcMonths.push({
        ...ms[i],
        opening: runningOpening,
        registered_plant: pVal,
        registered_ratoon: rVal,
        plot_over_harvested: poVal,
        closing: closingVal,
      });

      runningOpening = closingVal;
    }

    return {
      title: "Calculated Table",
      subtitle: "Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested",
      footnote: areaAbstract.footnote,
      months: calcMonths,
      rows: [
        { key: "opening", label: "Opening", values: calcOpeningVals },
        { key: "registered_plant", label: "Registered Plant Crop *", values: calcPlantVals },
        { key: "registered_ratoon", label: "Registered Ratoon Crop *", values: calcRatoonVals },
        { key: "plot_over_harvested", label: "Plot Over / Harvested", values: calcPlotOverVals },
        { key: "closing", label: "Closing", values: calcClosingVals },
      ],
    };
  }, [calculatedTable, areaAbstract]);

  return (
    <div className="cane-review-tables-wrap">
      {/* 1. Area Abstract in Acres (Direct Database) */}
      {areaAbstract && months.length > 0 && (
        <div className="dashboard-table-card cane-abstract-card">
          <div className="dashboard-table-card-header">
            <div className="cane-card-title-group">
              <span className="cane-section-title">
                {areaAbstract.title || "Area Abstract in Acres"}
              </span>
              <span className="cane-table-badge db-badge">Direct Database</span>
            </div>
            <span className="dashboard-table-count">
              {months[0].label} – {months[months.length - 1].label}
            </span>
          </div>

          <div className="cane-abstract-scroll">
            <table className="cane-review-table cane-abstract-table">
              <thead>
                <tr>
                  <th className="sticky-metric-col">Particulars</th>
                  {months.map((m) => (
                    <th key={m.period} className="num-col">
                      {m.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {dbRows.map((row) => {
                  const isClosing = row.key === "closing";
                  const isPlotOver = row.key === "plot_over_harvested";
                  return (
                    <tr
                      key={row.key}
                      className={
                        isClosing
                          ? "abstract-row-closing"
                          : isPlotOver
                            ? "abstract-row-deduction"
                            : ""
                      }
                    >
                      <td className="sticky-metric-col metric-label-cell">
                        {row.label}
                      </td>
                      {(row.values || []).map((val, idx) => (
                        <td
                          key={`${row.key}-${months[idx]?.period || idx}`}
                          className="num-col"
                        >
                          {formatAcres(val)}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 2. Calculated Table (Formula based forward calculation) */}
      {calcData && calcData.months?.length > 0 && (
        <div className="dashboard-table-card cane-abstract-card cane-calculated-card">
          <div className="dashboard-table-card-header">
            <div className="cane-card-title-group">
              <span className="cane-section-title">
                {calcData.title || "Calculated Table"}
              </span>
              <span
                className="cane-table-badge calc-badge"
                title="Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested"
              >
                Formula: Closing = Opening + Plant + Ratoon - Plot Over
              </span>
            </div>
            <span className="dashboard-table-count">
              {calcData.months[0].label} – {calcData.months[calcData.months.length - 1].label}
            </span>
          </div>

          <div className="cane-abstract-scroll">
            <table className="cane-review-table cane-abstract-table">
              <thead>
                <tr>
                  <th className="sticky-metric-col">Particulars</th>
                  {calcData.months.map((m) => (
                    <th key={m.period} className="num-col">
                      {m.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(calcData.rows || []).map((row) => {
                  const isClosing = row.key === "closing";
                  const isPlotOver = row.key === "plot_over_harvested";
                  return (
                    <tr
                      key={row.key}
                      className={
                        isClosing
                          ? "abstract-row-calculated"
                          : isPlotOver
                            ? "abstract-row-deduction"
                            : ""
                      }
                    >
                      <td className="sticky-metric-col metric-label-cell">
                        {row.label}
                      </td>
                      {(row.values || []).map((val, idx) => (
                        <td
                          key={`${row.key}-${calcData.months[idx]?.period || idx}`}
                          className="num-col"
                        >
                          {formatAcres(val)}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Registration Progress Grid */}
      {registrationProgress && progressTables.length > 0 && (
        <div className="cane-progress-grid">
          {progressTables.map((tbl) => (
            <div
              key={tbl.key}
              className="dashboard-table-card cane-progress-card"
            >
              <div className="dashboard-table-card-header">
                <span className="cane-section-title">{tbl.title}</span>
                {registrationProgress.fy_label && (
                  <span className="dashboard-table-count">
                    {registrationProgress.fy_label}
                  </span>
                )}
              </div>

              <div className="cane-progress-scroll">
                <table className="cane-review-table cane-progress-table">
                  <thead>
                    <tr>
                      <th className="month-col">Month</th>
                      <th className="num-col">Target</th>
                      <th className="num-col">Registration</th>
                      <th className="num-col">Achieved %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(tbl.rows || []).map((r) => (
                      <tr key={`${tbl.key}-${r.period}`}>
                        <td className="month-col">{r.label}</td>
                        <td className="num-col">{formatAcres(r.target)}</td>
                        <td className="num-col">{formatAcres(r.registration)}</td>
                        <td className="num-col">{formatAcres(r.achieved_pct)}</td>
                      </tr>
                    ))}
                  </tbody>
                  {tbl.total && (
                    <tfoot>
                      <tr className="progress-total-row">
                        <td className="month-col">{tbl.total.label}</td>
                        <td className="num-col">{formatAcres(tbl.total.target)}</td>
                        <td className="num-col">
                          {formatAcres(tbl.total.registration)}
                        </td>
                        <td className="num-col">
                          {formatAcres(tbl.total.achieved_pct)}
                        </td>
                      </tr>
                    </tfoot>
                  )}
                </table>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="cane-review-footnotes-block">
        {areaAbstract?.footnote && (
          <div className="cane-review-footnote">{areaAbstract.footnote}</div>
        )}
        <div className="cane-review-footnote cane-review-formula-footnote">
          Note : In Calculated Table, Closing = Opening + Registered Plant Crop * + Registered Ratoon Crop * - Plot Over / Harvested. Each subsequent month&apos;s Opening equals the previous month&apos;s calculated Closing.
        </div>
      </div>
    </div>
  );
}
