import React, { useState, useEffect, useMemo, useRef, useCallback } from "react";
import {
  ClipboardCheck,
  Tractor,
  Building2,
  MapPin,
  Calendar,
  Loader2,
  AlertCircle,
  RefreshCw,
  Inbox,
  Download,
  ChevronDown,
  FileText,
  FileSpreadsheet,
} from "lucide-react";
import ChartContainer from "./charts/ChartContainer";
import DataTable from "./charts/DataTable";

import DashboardReportCharts, { DashboardExecutiveKpis } from "./DashboardReportCharts";
import DashboardCaneReviewTables from "./DashboardCaneReviewTables";
import DashboardCaneHarvestTables from "./DashboardCaneHarvestTables";
import { API_BASE_URL } from "../utils/apiConfig";
import { downloadDashboardPdf, downloadDashboardCsv } from "../utils/dashboardPdf";

const REPORT_TYPES = [
  {
    id: "cane_review",
    title: "Cane Review Report",
    subtitle: "Registrations, targets & balance area",
    icon: ClipboardCheck,
  },
  {
    id: "cane_harvest",
    title: "Cane Harvest Report",
    subtitle: "Harvested extent, crushing & yield",
    icon: Tractor,
  },
];

const formatKpiValue = (val, isInteger = false) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  const num = Number(val);
  if (isInteger) {
    return Math.round(num).toLocaleString("en-IN");
  }
  return num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
};

/**
 * Default trailing 1-year reporting window ending at the last closed reporting
 * month (1 month prior to the current calendar month: e.g., when today is
 * Nov 2026, October data is recorded in November -> Nov 2025 to Oct 2026).
 */
function computeDefaultReportingPeriod(years = []) {
  const now = new Date();
  const endDate = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  const startDate = new Date(endDate.getFullYear(), endDate.getMonth() - 11, 1);

  let startYear = startDate.getFullYear();
  let startMonth = startDate.getMonth() + 1;
  let endYear = endDate.getFullYear();
  let endMonth = endDate.getMonth() + 1;

  if (Array.isArray(years) && years.length > 0) {
    const minYear = years[0];
    const maxYear = years[years.length - 1];
    if (endYear > maxYear) {
      endYear = maxYear;
    }
    if (startYear < minYear) {
      startYear = minYear;
      startMonth = 1;
    }
    if (!years.includes(endYear)) {
      endYear = maxYear;
    }
    if (!years.includes(startYear)) {
      startYear = years.includes(endYear - 1) ? endYear - 1 : minYear;
    }
  }

  return { startYear, startMonth, endYear, endMonth };
}

export default function DashboardView({ apiBaseUrl = API_BASE_URL }) {
  const defaultPeriodInit = useMemo(() => computeDefaultReportingPeriod(), []);
  const [selectedReport, setSelectedReport] = useState("cane_review");

  // Dynamic filters from SQL Server backend
  const [filtersMeta, setFiltersMeta] = useState({
    units: [],
    divisions: [],
    years: [],
    months: [],
  });
  const [filtersLoading, setFiltersLoading] = useState(true);
  const [filtersInitialized, setFiltersInitialized] = useState(false);
  const [filtersError, setFiltersError] = useState("");

  // Selected filter values (default 1-year back: e.g. Nov 2025 to Oct 2026)
  const [selectedUnit, setSelectedUnit] = useState("ALL");
  const [selectedDivision, setSelectedDivision] = useState("ALL");
  const [allDivisionsCumulative, setAllDivisionsCumulative] = useState(true);
  const [startYear, setStartYear] = useState(defaultPeriodInit.startYear);
  const [startMonth, setStartMonth] = useState(defaultPeriodInit.startMonth);
  const [endYear, setEndYear] = useState(defaultPeriodInit.endYear);
  const [endMonth, setEndMonth] = useState(defaultPeriodInit.endMonth);

  // Report generation state & race-safe request tracking
  const [isGenerating, setIsGenerating] = useState(false);
  const [reportError, setReportError] = useState("");
  const [reportData, setReportData] = useState(null);
  const [harvestTabPage, setHarvestTabPage] = useState(1);
  const [chartModes, setChartModes] = useState({
    crushing: "primary",
    closing_balance: "primary",
  });
  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const exportMenuRef = useRef(null);
  const manualPeriodRef = useRef(false);
  const reportAbortRef = useRef(null);
  const requestSeqRef = useRef(0);

  const loadFilters = async () => {
    setFiltersLoading(true);
    setFiltersError("");
    try {
      const res = await fetch(`${apiBaseUrl}/api/dashboard/filters`, {
        headers: { "ngrok-skip-browser-warning": "1" },
      });
      if (!res.ok) {
        let msg = `Server returned status ${res.status}`;
        try {
          const errJson = await res.json();
          if (errJson?.detail) msg = errJson.detail;
        } catch {}
        throw new Error(msg);
      }
      const data = await res.json();
      const years = Array.isArray(data.years) ? data.years : [];
      const months = Array.isArray(data.months) ? data.months : [];

      setFiltersMeta({
        units: Array.isArray(data.units) ? data.units : [],
        divisions: Array.isArray(data.divisions) ? data.divisions : [],
        years,
        months,
      });

      const def = computeDefaultReportingPeriod(years);
      setStartYear((prev) =>
        filtersInitialized && prev && years.includes(prev) ? prev : def.startYear
      );
      setEndYear((prev) =>
        filtersInitialized && prev && years.includes(prev) ? prev : def.endYear
      );
      if (!filtersInitialized) {
        setStartMonth(def.startMonth);
        setEndMonth(def.endMonth);
      }
      setFiltersInitialized(true);
    } catch (err) {
      setFiltersError(
        err.message || "Failed to load filter options from the backend."
      );
    } finally {
      setFiltersLoading(false);
    }
  };

  useEffect(() => {
    loadFilters();
    return () => {
      if (reportAbortRef.current) {
        reportAbortRef.current.abort();
      }
    };
  }, [apiBaseUrl]);

  // Close export dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (exportMenuRef.current && !exportMenuRef.current.contains(e.target)) {
        setExportMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // Divisions filtered dynamically by selected Unit
  const availableDivisions = useMemo(() => {
    const allDivs = filtersMeta.divisions || [];
    const allOption = allDivs.find((d) => d.is_all || d.value === "ALL") || {
      label: "All Divisions",
      value: "ALL",
      unit_code: "ALL",
      is_all: true,
    };
    const individualDivs = allDivs.filter((d) => !d.is_all && d.value !== "ALL");
    const filtered =
      selectedUnit === "ALL"
        ? individualDivs
        : individualDivs.filter(
            (d) => (d.unit_code || "").toUpperCase() === selectedUnit.toUpperCase()
          );

    return { allOption, items: filtered };
  }, [filtersMeta.divisions, selectedUnit]);

  // Group divisions by unit when All Units is selected
  const groupedDivisions = useMemo(() => {
    if (selectedUnit !== "ALL") return null;
    const groups = new Map();
    for (const d of availableDivisions.items) {
      const key = d.unit_name || d.unit_code || "Other";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(d);
    }
    return Array.from(groups.entries());
  }, [availableDivisions.items, selectedUnit]);

  const handleSelectReport = (reportId) => {
    if (reportId !== selectedReport) {
      setSelectedReport(reportId);
      setReportData(null);
      setReportError("");
      if (!manualPeriodRef.current) {
        if (reportId === "cane_harvest") {
          const ey = Number(endYear) || defaultPeriodInit.endYear;
          const em = Number(endMonth) || defaultPeriodInit.endMonth;
          const fyStartYear = em >= 4 ? ey : ey - 1;
          setStartYear(fyStartYear);
          setStartMonth(4);
        } else {
          const def = computeDefaultReportingPeriod(filtersMeta.years);
          setStartYear(def.startYear);
          setStartMonth(def.startMonth);
          setEndYear(def.endYear);
          setEndMonth(def.endMonth);
        }
      }
    }
  };

  const handleUnitChange = (newUnit) => {
    setSelectedUnit(newUnit);
    if (newUnit === "ALL") {
      setSelectedDivision("ALL");
      setAllDivisionsCumulative(true);
    } else if (selectedDivision !== "ALL") {
      const belongs = (filtersMeta.divisions || []).some(
        (d) =>
          d.value === selectedDivision &&
          (d.unit_code || "").toUpperCase() === newUnit.toUpperCase()
      );
      if (!belongs) {
        setSelectedDivision("ALL");
        setAllDivisionsCumulative(true);
      }
    }
  };

  const handleDivisionChange = (newDiv) => {
    setSelectedDivision(newDiv);
    setAllDivisionsCumulative(newDiv === "ALL");
  };

  const handleCumulativeToggle = (checked) => {
    setAllDivisionsCumulative(checked);
    if (checked) {
      setSelectedDivision("ALL");
    }
  };

  const handleStartYearChange = (val) => {
    manualPeriodRef.current = true;
    const yr = Number(val);
    setStartYear(yr);
    if (endYear && yr > Number(endYear)) {
      setEndYear(yr);
      if (Number(startMonth) > Number(endMonth)) {
        setEndMonth(Number(startMonth));
      }
    } else if (endYear && yr === Number(endYear) && Number(startMonth) > Number(endMonth)) {
      setEndMonth(Number(startMonth));
    }
  };

  const handleStartMonthChange = (val) => {
    manualPeriodRef.current = true;
    const mo = Number(val);
    setStartMonth(mo);
    if (Number(startYear) === Number(endYear) && mo > Number(endMonth)) {
      setEndMonth(mo);
    }
  };

  const handleEndYearChange = (val) => {
    manualPeriodRef.current = true;
    const yr = Number(val);
    setEndYear(yr);
    if (Number(startYear) === yr && Number(endMonth) < Number(startMonth)) {
      setEndMonth(Number(startMonth));
    }
  };

  const handleEndMonthChange = (val) => {
    manualPeriodRef.current = true;
    setEndMonth(Number(val));
  };

  const executeReportFetch = useCallback(async () => {
    setReportError("");

    const validReports = new Set(REPORT_TYPES.map((r) => r.id));
    if (!selectedReport || !validReports.has(selectedReport)) {
      setReportError("Please select a valid report type.");
      return;
    }

    if (!selectedUnit || !selectedDivision) {
      setReportError("Please select a valid Unit and Division.");
      return;
    }

    const sy = Number(startYear);
    const sm = Number(startMonth);
    const ey = Number(endYear);
    const em = Number(endMonth);

    if (!sy || !sm || !ey || !em) {
      setReportError("Please select complete Start and End Year/Month periods.");
      return;
    }

    if (ey < sy || (ey === sy && em < sm)) {
      setReportError("End period cannot be earlier than start period.");
      return;
    }

    const seq = ++requestSeqRef.current;
    if (reportAbortRef.current) {
      reportAbortRef.current.abort();
    }
    const controller = new AbortController();
    reportAbortRef.current = controller;

    setIsGenerating(true);
    try {
      const res = await fetch(`${apiBaseUrl}/api/dashboard/report`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "ngrok-skip-browser-warning": "1",
        },
        signal: controller.signal,
        body: JSON.stringify({
          report_type: selectedReport,
          unit: selectedUnit,
          division: allDivisionsCumulative ? "ALL" : selectedDivision,
          start_year: sy,
          start_month: sm,
          end_year: ey,
          end_month: em,
        }),
      });

      if (!res.ok) {
        let detail = `Failed to generate report (HTTP ${res.status}).`;
        try {
          const errBody = await res.json();
          if (errBody?.detail) {
            detail = Array.isArray(errBody.detail)
              ? errBody.detail.map((d) => d.msg).join(", ")
              : errBody.detail;
          }
        } catch {}
        throw new Error(detail);
      }

      const data = await res.json();
      if (seq === requestSeqRef.current) {
        setReportData(data);
      }
    } catch (err) {
      if (err?.name === "AbortError") return;
      if (seq === requestSeqRef.current) {
        setReportError(
          err.message || "Unable to connect to the backend report service."
        );
        setReportData(null);
      }
    } finally {
      if (seq === requestSeqRef.current) {
        setIsGenerating(false);
      }
    }
  }, [
    apiBaseUrl,
    selectedReport,
    selectedUnit,
    selectedDivision,
    allDivisionsCumulative,
    startYear,
    startMonth,
    endYear,
    endMonth,
  ]);

  const getMonthLabel = (mVal) => {
    const found = (filtersMeta.months || []).find((m) => m.value === Number(mVal));
    return found ? found.short || found.label : String(mVal);
  };

  const getUnitLabel = (uVal) => {
    const found = (filtersMeta.units || []).find((u) => u.value === uVal);
    return found ? found.label : uVal;
  };

  const handleChartModeChange = useCallback((variant, nextMode) => {
    setChartModes((prev) => ({ ...prev, [variant]: nextMode }));
  }, []);

  const handleExportPdf = () => {
    if (!reportData) return;
    downloadDashboardPdf(reportData, {
      unitLabel: getUnitLabel(reportData.filters?.unit),
      startMonthLabel: getMonthLabel(reportData.filters?.start_month),
      endMonthLabel: getMonthLabel(reportData.filters?.end_month),
      chartModes,
    });
  };

  const handleExportCsv = () => {
    if (!reportData) return;
    downloadDashboardCsv(reportData, {
      unitLabel: getUnitLabel(reportData.filters?.unit),
      startMonthLabel: getMonthLabel(reportData.filters?.start_month),
      endMonthLabel: getMonthLabel(reportData.filters?.end_month),
    });
  };

  const isPeriodValid =
    startYear &&
    endYear &&
    (Number(endYear) > Number(startYear) ||
      (Number(endYear) === Number(startYear) && Number(endMonth) >= Number(startMonth)));

  // Auto-load default 1-year report on initial mount & dynamically refresh on filter change
  useEffect(() => {
    if (!filtersInitialized || filtersLoading || filtersError) return;
    if (!isPeriodValid) {
      if (reportAbortRef.current) {
        reportAbortRef.current.abort();
      }
      return;
    }
    const timer = setTimeout(() => {
      executeReportFetch();
    }, 80);
    return () => clearTimeout(timer);
  }, [
    filtersInitialized,
    filtersLoading,
    filtersError,
    isPeriodValid,
    executeReportFetch,
  ]);

  return (
    <div className="dashboard-view-container animate-fade-in">
      <div className="dashboard-content-wrap">
        {/* Compact Report Selection Cards (Left-aligned) */}
        <section aria-label="Report Type Selection" className="dashboard-cards-grid">
          {REPORT_TYPES.map((card) => {
            const Icon = card.icon;
            const isSelected = selectedReport === card.id;
            return (
              <button
                key={card.id}
                type="button"
                className={`dashboard-report-card ${isSelected ? "selected" : ""}`}
                onClick={() => handleSelectReport(card.id)}
                aria-pressed={isSelected}
              >
                <div className={`report-card-icon ${isSelected ? "selected" : ""}`}>
                  <Icon size={18} />
                </div>
                <div className="report-card-body">
                  <div className="report-card-title-row">
                    <h2 className="report-card-title">{card.title}</h2>
                    {isSelected && <span className="report-selected-pill">Selected</span>}
                  </div>
                  <p className="report-card-subtitle">{card.subtitle}</p>
                </div>
              </button>
            );
          })}
        </section>

        {/* Single-Line Report Filters Toolbar */}
        <section className="dashboard-filters-card" aria-label="Report Filters">
          {filtersError ? (
            <div className="dashboard-error-banner">
              <AlertCircle size={16} />
              <span>{filtersError}</span>
              <button
                type="button"
                className="dashboard-retry-btn"
                onClick={loadFilters}
              >
                <RefreshCw size={13} />
                Retry
              </button>
            </div>
          ) : (
            <>
              <div className="dashboard-filters-single-line">
                {/* Unit */}
                <div className="filter-inline-field filter-grow">
                  <label htmlFor="dash-unit-select" className="filter-field-label">
                    <Building2 size={12} />
                    <span>Unit</span>
                  </label>
                  <select
                    id="dash-unit-select"
                    className="dashboard-select"
                    value={selectedUnit}
                    onChange={(e) => handleUnitChange(e.target.value)}
                    disabled={filtersLoading}
                  >
                    {filtersMeta.units.map((u) => (
                      <option key={u.value} value={u.value}>
                        {u.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Division */}
                <div className="filter-inline-field filter-grow">
                  <label htmlFor="dash-division-select" className="filter-field-label">
                    <MapPin size={12} />
                    <span>Division</span>
                  </label>
                  <select
                    id="dash-division-select"
                    className="dashboard-select"
                    value={allDivisionsCumulative ? "ALL" : selectedDivision}
                    onChange={(e) => handleDivisionChange(e.target.value)}
                    disabled={filtersLoading}
                  >
                    <option value={availableDivisions.allOption.value}>
                      {availableDivisions.allOption.label}
                    </option>
                    {groupedDivisions
                      ? groupedDivisions.map(([groupName, divs]) => (
                          <optgroup key={groupName} label={groupName}>
                            {divs.map((d) => (
                              <option key={`${d.unit_code}-${d.value}`} value={d.value}>
                                {d.label}
                              </option>
                            ))}
                          </optgroup>
                        ))
                      : availableDivisions.items.map((d) => (
                          <option key={`${d.unit_code}-${d.value}`} value={d.value}>
                            {d.label}
                          </option>
                        ))}
                  </select>
                </div>

                {/* All Division Cumulative */}
                <div className="filter-inline-field filter-fixed-check">
                  <span className="filter-field-label">Scope</span>
                  <label className="dashboard-checkbox-label" title="All Division Cumulative">
                    <input
                      type="checkbox"
                      checked={allDivisionsCumulative}
                      onChange={(e) => handleCumulativeToggle(e.target.checked)}
                      disabled={filtersLoading}
                    />
                    <span>All Div. Cumulative</span>
                  </label>
                </div>

                {/* Start Year */}
                <div className="filter-inline-field filter-fixed-year">
                  <label htmlFor="dash-start-year" className="filter-field-label">
                    <Calendar size={12} />
                    <span>Start Yr</span>
                  </label>
                  <select
                    id="dash-start-year"
                    className="dashboard-select"
                    value={startYear}
                    onChange={(e) => handleStartYearChange(e.target.value)}
                    disabled={filtersLoading || filtersMeta.years.length === 0}
                  >
                    {filtersMeta.years.map((y) => (
                      <option key={`sy-${y}`} value={y}>
                        {y}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Start Month */}
                <div className="filter-inline-field filter-fixed-month">
                  <label htmlFor="dash-start-month" className="filter-field-label">
                    <span>Start Month</span>
                  </label>
                  <select
                    id="dash-start-month"
                    className="dashboard-select"
                    value={startMonth}
                    onChange={(e) => handleStartMonthChange(e.target.value)}
                    disabled={filtersLoading}
                  >
                    {filtersMeta.months.map((m) => (
                      <option key={`sm-${m.value}`} value={m.value}>
                        {m.short || m.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* End Year */}
                <div className="filter-inline-field filter-fixed-year">
                  <label htmlFor="dash-end-year" className="filter-field-label">
                    <Calendar size={12} />
                    <span>End Yr</span>
                  </label>
                  <select
                    id="dash-end-year"
                    className="dashboard-select"
                    value={endYear}
                    onChange={(e) => handleEndYearChange(e.target.value)}
                    disabled={filtersLoading || filtersMeta.years.length === 0}
                  >
                    {filtersMeta.years.map((y) => (
                      <option
                        key={`ey-${y}`}
                        value={y}
                        disabled={Boolean(startYear) && y < Number(startYear)}
                      >
                        {y}
                      </option>
                    ))}
                  </select>
                </div>

                {/* End Month */}
                <div className="filter-inline-field filter-fixed-month">
                  <label htmlFor="dash-end-month" className="filter-field-label">
                    <span>End Month</span>
                  </label>
                  <select
                    id="dash-end-month"
                    className="dashboard-select"
                    value={endMonth}
                    onChange={(e) => handleEndMonthChange(e.target.value)}
                    disabled={filtersLoading}
                  >
                    {filtersMeta.months.map((m) => (
                      <option
                        key={`em-${m.value}`}
                        value={m.value}
                        disabled={
                          Number(startYear) === Number(endYear) &&
                          m.value < Number(startMonth)
                        }
                      >
                        {m.short || m.label}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Download Dashboard Action */}
                <div className="filter-inline-action">
                  <div className="dashboard-export-wrap" ref={exportMenuRef}>
                    <button
                      type="button"
                      className="dashboard-download-btn"
                      onClick={() => setExportMenuOpen((prev) => !prev)}
                      disabled={!reportData || isGenerating}
                      title={reportData ? "Download Dashboard Report" : "Report is loading..."}
                      aria-haspopup="true"
                      aria-expanded={exportMenuOpen}
                    >
                      <Download size={14} />
                      <span>Download</span>
                      <ChevronDown
                        size={13}
                        className={`dashboard-export-chevron ${exportMenuOpen ? "open" : ""}`}
                      />
                    </button>

                    {exportMenuOpen && (
                      <div className="dashboard-export-menu" role="menu">
                        <button
                          type="button"
                          className="dashboard-export-item"
                          onClick={() => {
                            handleExportPdf();
                            setExportMenuOpen(false);
                          }}
                        >
                          <FileText size={16} className="export-icon-pdf" />
                          <div className="dashboard-export-item-copy">
                            <strong>PDF Report</strong>
                            <span>KPIs, graphs, charts & tables</span>
                          </div>
                        </button>
                        <button
                          type="button"
                          className="dashboard-export-item"
                          onClick={() => {
                            handleExportCsv();
                            setExportMenuOpen(false);
                          }}
                        >
                          <FileSpreadsheet size={16} className="export-icon-csv" />
                          <div className="dashboard-export-item-copy">
                            <strong>CSV Spreadsheet</strong>
                            <span>Operational data rows & metrics</span>
                          </div>
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {!isPeriodValid && startYear && endYear && (
                <div className="dashboard-error-banner" role="alert">
                  <AlertCircle size={15} />
                  <span>End period cannot be earlier than start period.</span>
                </div>
              )}
            </>
          )}
        </section>

        {/* Report Error State */}
        {reportError && (
          <div className="dashboard-error-banner" role="alert">
            <AlertCircle size={16} />
            <span>{reportError}</span>
          </div>
        )}

        {/* Loading State */}
        {isGenerating && (
          <div className="dashboard-results-loading">
            <Loader2 size={24} className="animate-spin" color="var(--accent-orange)" />
            <p>Querying SQL Server MIS_AI and compiling your report...</p>
          </div>
        )}

        {/* Generated Report Results */}
        {!isGenerating && reportData && (
          <section
            className="dashboard-results-section animate-fade-in"
            aria-label="Generated Report Results"
          >
            {reportData.report_type !== "cane_harvest" && (
              <div className="results-header-bar">
                <div className="results-title-inline">
                  <h2 className="results-title">{reportData.report_title}</h2>
                  <span className="results-meta">
                    {getUnitLabel(reportData.filters?.unit)} •{" "}
                    {reportData.filters?.division === "ALL"
                      ? "All Divisions"
                      : reportData.filters?.division}{" "}
                    • {getMonthLabel(reportData.filters?.start_month)}{" "}
                    {reportData.filters?.start_year} –{" "}
                    {getMonthLabel(reportData.filters?.end_month)}{" "}
                    {reportData.filters?.end_year}
                  </span>
                </div>
              </div>
            )}

            {reportData.row_count === 0 &&
            !(reportData.executive_charts?.crushing?.points?.length > 0) &&
            !(reportData.executive_charts?.closing_balance?.points?.length > 0) &&
            !(reportData.area_abstract?.months?.length > 0) &&
            !(reportData.registration_progress?.tables?.length > 0) &&
            !(reportData.harvest_overview?.categorisation_rows?.length > 0) &&
            !(reportData.registration_overview?.matrix_sections?.length > 0) ? (
              <div className="dashboard-empty-results">
                <Inbox size={26} className="empty-results-icon" />
                <h3>No Records Available</h3>
                <p>
                  No operational data matched the selected unit, division, and period range. Try expanding the date range or choosing All Divisions.
                </p>
              </div>
            ) : (
              <>
                {/* 4 Colored-Accent KPI Cards (Harvest-specific for cane_harvest; Executive trends otherwise) */}
                <DashboardExecutiveKpis
                  kpis={
                    reportData.report_type === "cane_harvest"
                      ? reportData.harvest_kpis || reportData.executive_kpis
                      : reportData.executive_kpis
                  }
                />

                {/* 2 Side-by-Side Trend Chart Cards (Overview & Cane Review only; hidden for Cane Harvest) */}
                {reportData.report_type !== "cane_harvest" && (
                  <DashboardReportCharts
                    executiveCharts={reportData.executive_charts}
                    chartModes={chartModes}
                    onModeChange={handleChartModeChange}
                  />
                )}

                {/* Below-the-graph tables: Area Abstract + Progress for Cane Review; Harvest & Registration OverView for Cane Harvest; Division Breakdown otherwise */}
                {reportData.report_type === "cane_review" &&
                (reportData.area_abstract || reportData.registration_progress) ? (
                  <DashboardCaneReviewTables
                    areaAbstract={reportData.area_abstract}
                    calculatedTable={
                      reportData.calculated_table ||
                      reportData.area_abstract?.calculated_table
                    }
                    registrationProgress={reportData.registration_progress}
                  />
                ) : reportData.report_type === "cane_harvest" &&
                  (reportData.harvest_overview || reportData.registration_overview) ? (
                  <DashboardCaneHarvestTables
                    harvestOverview={reportData.harvest_overview}
                    registrationOverview={reportData.registration_overview}
                    activePage={harvestTabPage}
                    onPageChange={setHarvestTabPage}
                  />
                ) : (
                  reportData.row_count > 0 && (
                    <div className="dashboard-table-card">
                      <div className="dashboard-table-card-header">
                        <span>{reportData.report_title} — Unit & Division Breakdown</span>
                        <span className="dashboard-table-count">
                          {reportData.row_count} {reportData.row_count === 1 ? "row" : "rows"}
                        </span>
                      </div>
                      <DataTable
                        data={reportData.rows || []}
                        columns={reportData.columns || []}
                      />
                    </div>
                  )
                )}
              </>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
