import React, { useState, useRef } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

const FARMER_GROUPS = [
  { key: "small", title: "Small Farmer (< 2.5 acres)" },
  { key: "medium", title: "Medium Farmer (2.5 - 5.0 acres)" },
  { key: "large", title: "Large Farmer (> 5.0 acres)" },
  { key: "total", title: "Total" },
];

const fmtInt = (v) => {
  const n = Number(v ?? 0);
  if (Number.isNaN(n)) return "0";
  return Math.round(n).toLocaleString("en-IN");
};

const fmtDec2 = (v) => {
  const n = Number(v ?? 0);
  if (Number.isNaN(n)) return "0.00";
  return n.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

function FarmerSummaryCard({ title, metaLabel, lastColTitle, rows }) {
  if (!rows || rows.length === 0) return null;
  return (
    <div className="dashboard-table-card">
      <div className="dashboard-table-card-header">
        <span className="cane-section-title">{title}</span>
        {metaLabel && <span className="dashboard-table-count">{metaLabel}</span>}
      </div>
      <div className="cane-progress-scroll">
        <table className="cane-review-table cane-progress-table">
          <thead>
            <tr>
              <th className="month-col">Particulars</th>
              <th className="num-col">Small Farmer (&lt; 2.5 acres)</th>
              <th className="num-col">Medium Farmer (2.5 - 5.0 acres)</th>
              <th className="num-col">Large Farmer (&gt; 5.0 acres)</th>
              <th className="num-col">{lastColTitle}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.label}>
                <td className="month-col">{r.label}</td>
                <td className="num-col">{r.small}</td>
                <td className="num-col">{r.medium}</td>
                <td className="num-col">{r.large}</td>
                <td className="num-col">{r.total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function GroupedMatrixCard({
  title,
  metaLabel,
  firstColLabel,
  rows,
  totalRow,
  contributionRow,
  includeYield,
}) {
  if (!rows || rows.length === 0) return null;

  const renderGroupCells = (rowObj, groupKey, grpIdx, isZeroRow = false) => {
    const g = rowObj?.[groupKey] || {};
    const sepCls = grpIdx > 0 ? "num-col harvest-grp-sep" : "num-col";
    return (
      <React.Fragment key={`${rowObj.key}-${groupKey}`}>
        <td className={sepCls}>{isZeroRow ? "0" : fmtInt(g.count)}</td>
        <td className="num-col">{fmtInt(g.count_pct)}%</td>
        <td className="num-col">{isZeroRow ? "0" : fmtInt(g.extent)}</td>
        <td className="num-col">{fmtInt(g.extent_pct)}%</td>
        <td className="num-col">{isZeroRow ? "0" : fmtInt(g.quantity)}</td>
        <td className="num-col">{fmtInt(g.quantity_pct)}%</td>
        {includeYield && <td className="num-col">{fmtDec2(g.yield)}</td>}
      </React.Fragment>
    );
  };

  return (
    <div className="dashboard-table-card cane-abstract-card">
      <div className="dashboard-table-card-header">
        <span className="cane-section-title">{title}</span>
        {metaLabel && <span className="dashboard-table-count">{metaLabel}</span>}
      </div>
      <div className="cane-abstract-scroll">
        <table className="cane-review-table cane-abstract-table cane-harvest-grouped-table">
          <thead>
            <tr>
              <th rowSpan={2} className="sticky-metric-col">
                {firstColLabel}
              </th>
              {FARMER_GROUPS.map((grp, grpIdx) => (
                <th
                  key={grp.key}
                  colSpan={includeYield ? 7 : 6}
                  className={`harvest-grp-head${grpIdx > 0 ? " harvest-grp-sep" : ""}`}
                >
                  {grp.title}
                </th>
              ))}
            </tr>
            <tr>
              {FARMER_GROUPS.map((grp, grpIdx) => (
                <React.Fragment key={`sub-${grp.key}`}>
                  <th className={`num-col${grpIdx > 0 ? " harvest-grp-sep" : ""}`}>
                    Count
                  </th>
                  <th className="num-col">%</th>
                  <th className="num-col">Extent</th>
                  <th className="num-col">%</th>
                  <th className="num-col">Quantity</th>
                  <th className="num-col">%</th>
                  {includeYield && <th className="num-col">Yield</th>}
                </React.Fragment>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key}>
                <td className="sticky-metric-col metric-label-cell">{r.label}</td>
                {FARMER_GROUPS.map((grp, grpIdx) =>
                  renderGroupCells(r, grp.key, grpIdx)
                )}
              </tr>
            ))}
          </tbody>
          {(totalRow || contributionRow) && (
            <tfoot>
              {totalRow && (
                <tr className="harvest-footer-row">
                  <td className="sticky-metric-col metric-label-cell">
                    {totalRow.label}
                  </td>
                  {FARMER_GROUPS.map((grp, grpIdx) =>
                    renderGroupCells(totalRow, grp.key, grpIdx)
                  )}
                </tr>
              )}
              {contributionRow && (
                <tr className="harvest-footer-row">
                  <td className="sticky-metric-col metric-label-cell">
                    {contributionRow.label}
                  </td>
                  {FARMER_GROUPS.map((grp, grpIdx) =>
                    renderGroupCells(contributionRow, grp.key, grpIdx, true)
                  )}
                </tr>
              )}
            </tfoot>
          )}
        </table>
      </div>
    </div>
  );
}

function ProgressStyleShareCard({ title, metaLabel, labelColTitle, rows = [] }) {
  if (!rows || rows.length === 0) return null;
  const bodyRows = rows.filter((r) => !r.is_total);
  const totalRow = rows.find((r) => r.is_total);

  return (
    <div className="dashboard-table-card">
      <div className="dashboard-table-card-header">
        <span className="cane-section-title">{title}</span>
        {metaLabel && <span className="dashboard-table-count">{metaLabel}</span>}
      </div>
      <div className="cane-progress-scroll">
        <table className="cane-review-table cane-progress-table">
          <thead>
            <tr>
              <th className="month-col">{labelColTitle}</th>
              <th className="num-col">Acre</th>
              <th className="num-col">Percentage</th>
            </tr>
          </thead>
          <tbody>
            {bodyRows.map((r) => (
              <tr key={r.label}>
                <td className="month-col">{r.label}</td>
                <td className="num-col">{fmtInt(r.acre)}</td>
                <td className="num-col">{fmtInt(r.percentage)}%</td>
              </tr>
            ))}
          </tbody>
          {totalRow && (
            <tfoot>
              <tr className="progress-total-row">
                <td className="month-col">{totalRow.label}</td>
                <td className="num-col">{fmtInt(totalRow.acre)}</td>
                <td className="num-col">{fmtInt(totalRow.percentage)}%</td>
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </div>
  );
}

export default function DashboardCaneHarvestTables({
  harvestOverview,
  registrationOverview,
  activePage: controlledPage,
  onPageChange,
}) {
  const [internalPage, setInternalPage] = useState(1);
  const wrapRef = useRef(null);
  const activePage = controlledPage ?? internalPage;

  if (!harvestOverview && !registrationOverview) return null;

  const hasHarvest = Boolean(harvestOverview);
  const hasReg = Boolean(registrationOverview);
  const currentPage =
    activePage === 2 && hasReg ? 2 : hasHarvest ? 1 : hasReg ? 2 : 1;

  const switchPage = (pageNum) => {
    if (onPageChange) {
      onPageChange(pageNum);
    } else {
      setInternalPage(pageNum);
    }
    if (wrapRef.current) {
      wrapRef.current.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  };

  const yft = harvestOverview?.yield_by_farmer_type;
  const clc = harvestOverview?.crop_life_cycle;
  const farmerCats = registrationOverview?.farmer_categories || [];
  const fyMeta =
    harvestOverview?.period_label ||
    registrationOverview?.period_label ||
    (harvestOverview?.fy_label
      ? `FY ${harvestOverview.fy_label}`
      : registrationOverview?.fy_label
      ? `FY ${registrationOverview.fy_label}`
      : "");
  const asOnMeta = harvestOverview?.as_on_label
    ? `${fyMeta} • As on ${harvestOverview.as_on_label}`
    : fyMeta;

  const yieldSummaryRows = yft
    ? [
        {
          label: "Median Yield (In Tonnes)",
          small: fmtDec2(yft.median_yield?.small),
          medium: fmtDec2(yft.median_yield?.medium),
          large: fmtDec2(yft.median_yield?.large),
          total: fmtDec2(yft.median_yield?.total),
        },
        {
          label: "Average Yield (In Tonnes)",
          small: fmtDec2(yft.average_yield?.small),
          medium: fmtDec2(yft.average_yield?.medium),
          large: fmtDec2(yft.average_yield?.large),
          total: fmtDec2(yft.average_yield?.total),
        },
      ]
    : [];

  const lifeCycleRows = clc
    ? [
        {
          label: "Median Crop Life Cycle (In Days)",
          small: fmtInt(clc.median_days?.small),
          medium: fmtInt(clc.median_days?.medium),
          large: fmtInt(clc.median_days?.large),
          total: fmtInt(clc.median_days?.total),
        },
        {
          label: "Average Crop Life Cycle (In Days)",
          small: fmtInt(clc.average_days?.small),
          medium: fmtInt(clc.average_days?.medium),
          large: fmtInt(clc.average_days?.large),
          total: fmtInt(clc.average_days?.total),
        },
      ]
    : [];

  return (
    <div ref={wrapRef} className="cane-review-tables-wrap">
      {/* Section Switcher Bar (Left-Aligned above first table) */}
      <div className="cane-harvest-nav-bar">
        <div className="cane-harvest-page-tabs" role="tablist" aria-label="Report Sections">
          {hasHarvest && (
            <button
              type="button"
              role="tab"
              aria-selected={currentPage === 1}
              className={`cane-harvest-page-tab${currentPage === 1 ? " active" : ""}`}
              onClick={() => switchPage(1)}
            >
              Harvest OverView
            </button>
          )}
          {hasReg && (
            <button
              type="button"
              role="tab"
              aria-selected={currentPage === 2}
              className={`cane-harvest-page-tab${currentPage === 2 ? " active" : ""}`}
              onClick={() => switchPage(2)}
            >
              Registration OverView
            </button>
          )}
        </div>
      </div>

      {/* HARVEST OVERVIEW (Yield By Farmer Type -> Categorisation -> Crop Life Cycle -> Harvesting Cycle) */}
      {currentPage === 1 && harvestOverview && (
        <>
          {yieldSummaryRows.length > 0 && (
            <FarmerSummaryCard
              title="Yield By Farmer Type"
              metaLabel={fyMeta}
              lastColTitle="Tonnage"
              rows={yieldSummaryRows}
            />
          )}

          {harvestOverview.categorisation_rows?.length > 0 && (
            <GroupedMatrixCard
              title="Categorisation (Avg.Yield)"
              metaLabel={asOnMeta}
              firstColLabel="Particulars"
              rows={harvestOverview.categorisation_rows}
              totalRow={harvestOverview.categorisation_total}
              contributionRow={harvestOverview.categorisation_contribution}
              includeYield={false}
            />
          )}

          {lifeCycleRows.length > 0 && (
            <FarmerSummaryCard
              title="Crop Life Cycle by Farmer Type"
              metaLabel={fyMeta}
              lastColTitle="Total Count"
              rows={lifeCycleRows}
            />
          )}

          {harvestOverview.harvest_cycle_rows?.length > 0 && (
            <GroupedMatrixCard
              title="Harvesting Cycle In Days"
              metaLabel={asOnMeta}
              firstColLabel="Particulars"
              rows={harvestOverview.harvest_cycle_rows}
              totalRow={harvestOverview.harvest_cycle_total}
              includeYield={true}
            />
          )}

          {hasReg && (
            <div className="cane-harvest-page-footer">
              <span className="dashboard-table-count">Harvest OverView</span>
              <button
                type="button"
                className="cane-harvest-page-nav-btn"
                onClick={() => switchPage(2)}
              >
                <span>Registration OverView</span>
                <ChevronRight size={15} />
              </button>
            </div>
          )}
        </>
      )}

      {/* PAGE 2: REGISTRATION OVERVIEW (Crop | Variety, Category of Farmers) */}
      {currentPage === 2 && registrationOverview && (
        <>
          {(registrationOverview.crop_rows?.length > 0 ||
            registrationOverview.variety_rows?.length > 0) && (
            <div className="cane-harvest-grid-2">
              <ProgressStyleShareCard
                title="Crop Registration"
                metaLabel={fyMeta}
                labelColTitle="Crop"
                rows={registrationOverview.crop_rows}
              />
              <ProgressStyleShareCard
                title="Variety Registration"
                metaLabel={fyMeta}
                labelColTitle="Variety"
                rows={registrationOverview.variety_rows}
              />
            </div>
          )}

          {registrationOverview.matrix_sections?.length > 0 && (
            <div className="dashboard-table-card cane-abstract-card">
              <div className="dashboard-table-card-header">
                <span className="cane-section-title">Category of Farmers</span>
                <span className="dashboard-table-count">{asOnMeta}</span>
              </div>
              <div className="cane-abstract-scroll">
                <table className="cane-review-table cane-abstract-table cane-harvest-matrix-table">
                  <thead>
                    <tr>
                      <th className="sticky-metric-col">Particulars</th>
                      <th className="month-col">Section</th>
                      {farmerCats.map((fc) => (
                        <th key={fc.key} className="num-col">
                          {fc.label}
                          {fc.sublabel ? ` ${fc.sublabel}` : ""}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {registrationOverview.matrix_sections.map((sec, secIdx) => {
                      const secRows = sec.rows || [];
                      return secRows.map((row, rIdx) => {
                        const isSectionStart = secIdx > 0 && rIdx === 0;
                        return (
                          <tr
                            key={`${sec.section_title}-${row.label}`}
                            className={isSectionStart ? "harvest-section-divider" : ""}
                          >
                            <td className="sticky-metric-col metric-label-cell">
                              {row.label}
                            </td>
                            <td className="month-col harvest-section-meta">
                              {rIdx === 0 ? sec.section_title : ""}
                            </td>
                            {farmerCats.map((fc) => (
                              <td key={fc.key} className="num-col">
                                {row.values?.[fc.key] ?? "-"}
                              </td>
                            ))}
                          </tr>
                        );
                      });
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {registrationOverview.notes?.length > 0 && (
            <div className="cane-review-footnote cane-harvest-footnote-list">
              {registrationOverview.notes.map((n, idx) => (
                <div key={idx}>{n}</div>
              ))}
            </div>
          )}

          {hasHarvest && (
            <div className="cane-harvest-page-footer">
              <button
                type="button"
                className="cane-harvest-page-nav-btn"
                onClick={() => switchPage(1)}
              >
                <ChevronLeft size={15} />
                <span>Harvest OverView</span>
              </button>
              <span className="dashboard-table-count">
                Registration OverView
              </span>
            </div>
          )}
        </>
      )}
    </div>
  );
}
