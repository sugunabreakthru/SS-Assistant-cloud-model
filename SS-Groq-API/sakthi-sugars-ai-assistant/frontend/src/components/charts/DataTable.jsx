import React, { useState, useMemo, useEffect } from "react";
import {
  Search,
  Download,
  Copy,
  Check,
  X,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
} from "lucide-react";

// Format header labels into clean title case
const formatHeader = (key) => {
  if (!key) return "";
  const s = key
    .replace(/_/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .trim();
  return s.charAt(0).toUpperCase() + s.slice(1);
};

// Format cell values with exact two decimal places for metrics & calculated values
const formatCellValue = (val, col = "") => {
  if (val === null || val === undefined) {
    return <span className="cell-null">—</span>;
  }
  if (typeof val === "boolean") {
    return val ? "Yes" : "No";
  }

  // Non-metric patterns: IDs, codes, seasons, dates, plot numbers, ryot numbers, rank
  const isNonMetric = [
    /id$/i, /uid$/i, /code$/i, /_cd$/i, /^season$/i, /^wgt_season$/i,
    /^year$/i, /^yr$/i, /date$/i, /^rank$/i, /^no$/i, /^#$/i,
    /farmerno/i, /ryotno/i, /plotno/i, /vehicleno/i, /status/i
  ].some((p) => p.test(col));

  if (typeof val === "number" || (!isNaN(Number(val)) && typeof val !== "string" && val !== "")) {
    const num = Number(val);
    if (isNonMetric || (Number.isInteger(num) && num >= 1990 && num <= 2050 && /season|year/i.test(col))) {
      return String(val);
    }
    // Consistently display calculated decimal values & metrics with exactly 2 decimal digits
    return num.toLocaleString("en-IN", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    });
  }

  // If passed as a numeric string for a metric column, format with 2 decimals
  if (typeof val === "string" && !isNonMetric && /^-?\d+(\.\d+)?$/.test(val.trim())) {
    const num = parseFloat(val);
    if (!isNaN(num)) {
      return num.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
    }
  }

  return String(val);
};

export default function DataTable({ data = [], columns = [] }) {
  const [searchTerm, setSearchTerm] = useState("");
  const [copied, setCopied] = useState(false);
  const [sortKey, setSortKey] = useState(null);
  const [sortDirection, setSortDirection] = useState("asc"); // "asc" | "desc"
  const [pageSize, setPageSize] = useState(25); // 25, 50, 100, "all"
  const [currentPage, setCurrentPage] = useState(1);

  // Derive column list if not explicitly provided
  const tableColumns = useMemo(() => {
    if (columns && columns.length > 0) return columns;
    if (data && data.length > 0) return Object.keys(data[0]);
    return [];
  }, [columns, data]);

  // Reset page to 1 when search or page size changes
  useEffect(() => {
    setCurrentPage(1);
  }, [searchTerm, pageSize]);

  // Filter rows based on search input
  const filteredData = useMemo(() => {
    if (!searchTerm.trim()) return data;
    const term = searchTerm.toLowerCase();
    return data.filter((row) =>
      Object.values(row).some((val) =>
        String(val ?? "").toLowerCase().includes(term)
      )
    );
  }, [data, searchTerm]);

  // Handle column sort toggle
  const handleSort = (col) => {
    if (sortKey === col) {
      if (sortDirection === "asc") {
        setSortDirection("desc");
      } else if (sortDirection === "desc") {
        setSortKey(null);
        setSortDirection("asc");
      }
    } else {
      setSortKey(col);
      setSortDirection("asc");
    }
    setCurrentPage(1);
  };

  // Sort filtered rows
  const sortedData = useMemo(() => {
    if (!sortKey) return filteredData;
    return [...filteredData].sort((a, b) => {
      const valA = a[sortKey];
      const valB = b[sortKey];

      if (valA === null || valA === undefined || valA === "") return 1;
      if (valB === null || valB === undefined || valB === "") return -1;

      const numA = Number(valA);
      const numB = Number(valB);
      if (!isNaN(numA) && !isNaN(numB) && typeof valA !== "boolean" && typeof valB !== "boolean") {
        return sortDirection === "asc" ? numA - numB : numB - numA;
      }

      const strA = String(valA).toLowerCase();
      const strB = String(valB).toLowerCase();
      if (strA < strB) return sortDirection === "asc" ? -1 : 1;
      if (strA > strB) return sortDirection === "asc" ? 1 : -1;
      return 0;
    });
  }, [filteredData, sortKey, sortDirection]);

  // Compute pagination parameters
  const totalRows = sortedData.length;
  const isAllRows = pageSize === "all";
  const effectivePageSize = isAllRows ? (totalRows || 1) : Number(pageSize);
  const totalPages = isAllRows ? 1 : Math.max(1, Math.ceil(totalRows / effectivePageSize));
  const activePage = Math.min(Math.max(1, currentPage), totalPages);

  const startIndex = isAllRows ? 0 : (activePage - 1) * effectivePageSize;
  const endIndex = isAllRows ? totalRows : Math.min(startIndex + effectivePageSize, totalRows);
  const paginatedRows = useMemo(() => {
    return sortedData.slice(startIndex, endIndex);
  }, [sortedData, startIndex, endIndex]);

  // Compute exact totals for metric columns across filtered data
  const { columnTotals, hasMetricTotals } = useMemo(() => {
    if (!filteredData || filteredData.length <= 1) {
      return { columnTotals: {}, hasMetricTotals: false };
    }

    const nonMetricPatterns = [
      /id$/i, /uid$/i, /code$/i, /_cd$/i, /^season$/i, /^wgt_season$/i,
      /^year$/i, /^yr$/i, /date$/i, /^rank$/i, /^no$/i, /^#$/i,
      /farmerno/i, /ryotno/i, /plotno/i, /vehicleno/i, /status/i
    ];

    const totals = {};
    let foundMetric = false;

    tableColumns.forEach((col) => {
      const isNonMetric = nonMetricPatterns.some((p) => p.test(col));
      if (isNonMetric) return;

      const numericValues = filteredData
        .map((r) => r[col])
        .filter((v) => typeof v === "number" || (!isNaN(Number(v)) && v !== null && v !== ""));

      if (numericValues.length >= filteredData.length * 0.5 && numericValues.length > 0) {
        const isRatio = /yield|rate|pct|percent|recovery|average|ratio/i.test(col);
        const sum = numericValues.reduce((acc, v) => acc + Number(v), 0);

        if (isRatio) {
          totals[col] = sum / numericValues.length;
        } else {
          totals[col] = sum;
        }
        foundMetric = true;
      }
    });

    return { columnTotals: totals, hasMetricTotals: foundMetric };
  }, [filteredData, tableColumns]);

  // Export to CSV string
  const getCsvString = () => {
    if (!filteredData.length || !tableColumns.length) return "";
    const headers = tableColumns.map((col) => `"${col}"`).join(",");
    const rows = filteredData.map((row) =>
      tableColumns
        .map((col) => {
          const v = row[col];
          if (v === null || v === undefined) return '""';
          return `"${String(v).replace(/"/g, '""')}"`;
        })
        .join(",")
    );
    return [headers, ...rows].join("\n");
  };

  const handleCopyCsv = () => {
    const csv = getCsvString();
    navigator.clipboard.writeText(csv);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownloadCsv = () => {
    const csv = getCsvString();
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.setAttribute("href", url);
    link.setAttribute("download", `sakthi_ai_data_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  if (!data || data.length === 0) {
    return (
      <div className="table-empty-state">
        <p>No table data available.</p>
      </div>
    );
  }

  return (
    <div className="data-table-container">
      {/* Table Toolbar */}
      <div className="table-toolbar">
        <div className="table-search-wrap">
          <Search size={14} className="search-icon" />
          <input
            type="text"
            placeholder="Search within results..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="table-search-input"
          />
          {searchTerm && (
            <button
              className="table-search-clear"
              onClick={() => setSearchTerm("")}
              title="Clear search"
            >
              <X size={12} />
            </button>
          )}
        </div>

        <div className="table-actions">
          <span className="table-row-count">
            {filteredData.length === data.length
              ? `${data.length} records`
              : `${filteredData.length} of ${data.length} records`}
          </span>

          <button
            className="table-action-btn"
            onClick={handleCopyCsv}
            title="Copy as CSV"
          >
            {copied ? <Check size={13} color="var(--accent-orange)" /> : <Copy size={13} />}
            <span>{copied ? "Copied" : "Copy CSV"}</span>
          </button>
          <button
            className="table-action-btn"
            onClick={handleDownloadCsv}
            title="Download CSV"
          >
            <Download size={13} />
            <span>Download</span>
          </button>
        </div>
      </div>

      {/* Table Body */}
      <div className="table-scroll-wrapper">
        <table className="sakthi-data-table">
          <thead>
            <tr>
              <th className="th-index">#</th>
              {tableColumns.map((col) => {
                const isSorted = sortKey === col;
                return (
                  <th
                    key={col}
                    className={`th-sortable ${isSorted ? "sorted" : ""}`}
                    onClick={() => handleSort(col)}
                    title={`Click to sort by ${formatHeader(col)}`}
                  >
                    <div className="th-header-inner">
                      <span>{formatHeader(col)}</span>
                      <span className="th-sort-icon">
                        {isSorted ? (
                          sortDirection === "asc" ? (
                            <ArrowUp size={12} color="var(--accent-orange)" />
                          ) : (
                            <ArrowDown size={12} color="var(--accent-orange)" />
                          )
                        ) : (
                          <ArrowUpDown size={11} className="sort-hint-icon" />
                        )}
                      </span>
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {paginatedRows.length > 0 ? (
              paginatedRows.map((row, idx) => {
                const absoluteIndex = startIndex + idx + 1;
                return (
                  <tr key={`row-${absoluteIndex}`}>
                    <td className="td-index">{absoluteIndex}</td>
                    {tableColumns.map((col) => (
                      <td
                        key={`${absoluteIndex}-${col}`}
                        className={typeof row[col] === "number" ? "td-num" : ""}
                      >
                        {formatCellValue(row[col], col)}
                      </td>
                    ))}
                  </tr>
                );
              })
            ) : (
              <tr>
                <td colSpan={tableColumns.length + 1} className="td-no-results">
                  No records match "{searchTerm}". Try clearing search filter.
                </td>
              </tr>
            )}
          </tbody>
          {hasMetricTotals && filteredData.length > 1 && (
            <tfoot>
              <tr className="table-total-row">
                <td className="td-index font-bold">Total</td>
                {tableColumns.map((col, cIdx) => (
                  <td
                    key={`foot-${col}`}
                    className={columnTotals[col] !== undefined ? "td-num font-bold" : "font-bold"}
                  >
                    {columnTotals[col] !== undefined
                      ? formatCellValue(columnTotals[col], col)
                      : (cIdx === 0 ? "Total (All filtered records)" : "—")}
                  </td>
                ))}
              </tr>
            </tfoot>
          )}
        </table>
      </div>

      {/* Pagination Footer */}
      {totalRows > 0 && (
        <div className="table-pagination-bar">
          <div className="pagination-range-info">
            Showing <strong>{startIndex + 1}–{endIndex}</strong> of <strong>{totalRows}</strong> rows
          </div>

          <div className="pagination-controls-group">
            {/* Page Size Selector */}
            <div className="pagination-size-selector">
              <span className="pagination-size-label">Rows:</span>
              {[25, 50, 100, "all"].map((size) => (
                <button
                  key={size}
                  className={`pagination-size-btn ${pageSize === size ? "active" : ""}`}
                  onClick={() => setPageSize(size)}
                >
                  {size === "all" ? "All" : size}
                </button>
              ))}
            </div>

            {/* Page Navigation (only when more than 1 page) */}
            {totalPages > 1 && (
              <div className="pagination-nav-group">
                <button
                  className="pagination-nav-btn"
                  onClick={() => setCurrentPage(1)}
                  disabled={activePage === 1}
                  title="First Page"
                >
                  <ChevronsLeft size={13} />
                </button>
                <button
                  className="pagination-nav-btn"
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  disabled={activePage === 1}
                  title="Previous Page"
                >
                  <ChevronLeft size={13} />
                </button>

                <span className="pagination-page-indicator">
                  Page <strong>{activePage}</strong> of <strong>{totalPages}</strong>
                </span>

                <button
                  className="pagination-nav-btn"
                  onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                  disabled={activePage === totalPages}
                  title="Next Page"
                >
                  <ChevronRight size={13} />
                </button>
                <button
                  className="pagination-nav-btn"
                  onClick={() => setCurrentPage(totalPages)}
                  disabled={activePage === totalPages}
                  title="Last Page"
                >
                  <ChevronsRight size={13} />
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
