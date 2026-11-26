import React, { useState, useMemo } from "react";
import {
  Filter,
  Check,
  CheckSquare,
  Square,
  Search,
  Calendar,
  ChevronDown,
  ChevronUp,
  Sparkles,
  Layers,
  ArrowRight,
  SlidersHorizontal,
} from "lucide-react";

export default function ClarificationFilter({
  clarification,
  onSelectFilter,
  disabled = false,
}) {
  if (!clarification) return null;

  const {
    filter_type = "division",
    dimension = "division",
    title = "Select Option",
    question = "",
    is_multi_select = false,
    allow_all = true,
    allow_custom = false,
    options = [],
  } = clarification;

  const [selectedValues, setSelectedValues] = useState(() => {
    // Default to 'ALL' if allow_all and no other selection
    if (allow_all && options.some((o) => o.value === "ALL" || o.is_all)) {
      return ["ALL"];
    }
    return options.length > 0 ? [options[0].value] : [];
  });

  const [searchTerm, setSearchTerm] = useState("");
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [isCustomMode, setIsCustomMode] = useState(false);
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [isSubmitted, setIsSubmitted] = useState(false);
  const [submittedSummary, setSubmittedSummary] = useState("");

  // Filter options based on search term
  const filteredOptions = useMemo(() => {
    if (!searchTerm.trim()) return options;
    const term = searchTerm.toLowerCase();
    return options.filter(
      (opt) =>
        opt.label.toLowerCase().includes(term) ||
        (opt.code && String(opt.code).toLowerCase().includes(term)) ||
        (opt.description && opt.description.toLowerCase().includes(term))
    );
  }, [options, searchTerm]);

  // Extract quick pill options (top 5-6 options or All + current)
  const quickPills = useMemo(() => {
    return options.slice(0, 6);
  }, [options]);

  const handleToggleOption = (val) => {
    if (disabled || isSubmitted) return;

    if (val === "ALL" || val === "ALL_FY" || val === "ALL_SEASONS" || val === "ALL_MONTHS") {
      // Toggle all
      setSelectedValues([val]);
      return;
    }

    if (val === "CUSTOM_RANGE") {
      setIsCustomMode(true);
      return;
    }

    if (!is_multi_select) {
      setSelectedValues([val]);
      return;
    }

    // Multi-select toggle
    setSelectedValues((prev) => {
      // Remove ALL if specific items are chosen
      const withoutAll = prev.filter(
        (v) => v !== "ALL" && v !== "ALL_FY" && v !== "ALL_SEASONS" && v !== "ALL_MONTHS"
      );
      if (withoutAll.includes(val)) {
        const next = withoutAll.filter((v) => v !== val);
        return next.length === 0 ? ["ALL"] : next;
      } else {
        return [...withoutAll, val];
      }
    });
  };

  const handleQuickSubmit = (opt) => {
    if (disabled || isSubmitted) return;

    if (opt.value === "CUSTOM_RANGE") {
      setIsCustomMode(true);
      return;
    }

    setSelectedValues([opt.value]);
    const summary = opt.label;
    setSubmittedSummary(summary);
    setIsSubmitted(true);

    if (onSelectFilter) {
      onSelectFilter({
        dimension,
        filter_type,
        value: opt.value,
        label: opt.label,
        text: opt.value === "ALL" ? "All Divisions" : opt.label,
      });
    }
  };

  const handleSubmit = () => {
    if (disabled || isSubmitted) return;

    if (isCustomMode) {
      const summary = `From ${customStart || "Start"} to ${customEnd || "End"}`;
      setSubmittedSummary(summary);
      setIsSubmitted(true);
      if (onSelectFilter) {
        onSelectFilter({
          dimension,
          filter_type,
          value: { start: customStart, end: customEnd },
          label: summary,
          text: `From ${customStart} to ${customEnd}`,
        });
      }
      return;
    }

    // Build human-friendly label and text
    const selectedLabels = options
      .filter((opt) => selectedValues.includes(opt.value))
      .map((opt) => opt.label);

    let submitText = "";
    if (selectedValues.includes("ALL") || selectedValues.includes("ALL_FY") || selectedValues.includes("ALL_SEASONS")) {
      submitText = dimension === "division" ? "All Divisions" : "All available periods";
    } else if (selectedLabels.length === 1) {
      submitText = selectedLabels[0];
    } else {
      submitText = selectedLabels.join(", ");
    }

    const summary = submitText;
    setSubmittedSummary(summary);
    setIsSubmitted(true);

    if (onSelectFilter) {
      onSelectFilter({
        dimension,
        filter_type,
        value: is_multi_select ? selectedValues : selectedValues[0],
        label: summary,
        text: submitText,
      });
    }
  };

  // If already submitted in past conversation turns, render a clean confirmed state
  if (isSubmitted) {
    return (
      <div className="filter-card confirmed animate-fade-in">
        <div className="filter-confirmed-badge">
          <Check size={14} className="confirmed-icon" />
          <span>Selected {title}:</span>
          <strong>{submittedSummary}</strong>
        </div>
      </div>
    );
  }

  return (
    <div className="filter-card animate-fade-in">
      {/* Card Header */}
      <div className="filter-card-header">
        <div className="filter-header-left">
          <div className="filter-icon-bubble">
            <SlidersHorizontal size={14} />
          </div>
          <div>
            <h4 className="filter-title">{title}</h4>
            <p className="filter-subtitle">
              {question || "Please select an option to continue analysis"}
            </p>
          </div>
        </div>

        {is_multi_select && (
          <span className="filter-type-badge">Multi-Select Enabled</span>
        )}
      </div>

      {/* Quick Option Pills */}
      {quickPills.length > 0 && !isCustomMode && (
        <div className="quick-pills-container">
          <span className="quick-pills-label">Quick Suggestions:</span>
          <div className="quick-pills-grid">
            {quickPills.map((opt) => {
              const isSelected = selectedValues.includes(opt.value);
              const isAllPill = opt.is_all;

              return (
                <button
                  key={opt.value}
                  type="button"
                  className={`quick-pill-btn ${isSelected ? "selected" : ""} ${
                    isAllPill ? "all-pill" : ""
                  }`}
                  onClick={() => handleQuickSubmit(opt)}
                  disabled={disabled}
                >
                  {isAllPill && <Sparkles size={12} className="pill-sparkle" />}
                  <span>{opt.label}</span>
                  {isSelected && <Check size={12} className="pill-check" />}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Dropdown Selector for Complete List */}
      {!isCustomMode && options.length > 6 && (
        <div className="filter-dropdown-wrapper">
          <button
            type="button"
            className="filter-dropdown-trigger"
            onClick={() => setDropdownOpen(!dropdownOpen)}
            disabled={disabled}
          >
            <div className="dropdown-trigger-left">
              <Layers size={14} className="dropdown-icon" />
              <span>
                {selectedValues.includes("ALL")
                  ? "All Divisions Selected"
                  : selectedValues.length === 1
                  ? options.find((o) => o.value === selectedValues[0])?.label || "1 item selected"
                  : `${selectedValues.length} items selected`}
              </span>
            </div>
            {dropdownOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>

          {dropdownOpen && (
            <div className="filter-dropdown-menu animate-fade-in">
              {/* Search Box */}
              <div className="filter-search-box">
                <Search size={14} className="search-icon" />
                <input
                  type="text"
                  placeholder={`Search ${title.toLowerCase()}...`}
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  className="filter-search-input"
                  autoFocus
                />
              </div>

              {/* Options List */}
              <div className="filter-options-scroll">
                {filteredOptions.length === 0 ? (
                  <div className="filter-empty-state">No matching options found</div>
                ) : (
                  filteredOptions.map((opt) => {
                    const isSelected = selectedValues.includes(opt.value);

                    return (
                      <div
                        key={opt.value}
                        className={`filter-option-item ${isSelected ? "selected" : ""}`}
                        onClick={() => handleToggleOption(opt.value)}
                      >
                        <div className="option-item-left">
                          {is_multi_select ? (
                            isSelected ? (
                              <CheckSquare size={15} className="checkbox-icon checked" />
                            ) : (
                              <Square size={15} className="checkbox-icon" />
                            )
                          ) : isSelected ? (
                            <div className="radio-dot active" />
                          ) : (
                            <div className="radio-dot" />
                          )}
                          <div className="option-text-group">
                            <span className="option-name">{opt.label}</span>
                            {opt.description && (
                              <span className="option-desc">{opt.description}</span>
                            )}
                          </div>
                        </div>

                        {opt.is_all && <span className="all-badge">ALL</span>}
                        {opt.is_current && <span className="current-badge">Active</span>}
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Custom Range Mode */}
      {isCustomMode && (
        <div className="filter-custom-range animate-fade-in">
          <div className="custom-range-inputs">
            <div className="custom-field">
              <label>Start Period / Year</label>
              <input
                type="text"
                placeholder="e.g. 2023 or 2023-04-01"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="custom-range-input"
              />
            </div>
            <div className="custom-field">
              <label>End Period / Year</label>
              <input
                type="text"
                placeholder="e.g. 2026 or 2026-03-31"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="custom-range-input"
              />
            </div>
          </div>
          <button
            type="button"
            className="custom-cancel-btn"
            onClick={() => setIsCustomMode(false)}
          >
            Back to standard options
          </button>
        </div>
      )}

      {/* Submit Action Toolbar */}
      <div className="filter-actions-toolbar">
        <div className="selection-count-badge">
          {selectedValues.length} option{selectedValues.length === 1 ? "" : "s"} selected
        </div>

        <button
          type="button"
          className="filter-submit-btn"
          onClick={handleSubmit}
          disabled={disabled || selectedValues.length === 0}
        >
          <span>Apply Selection</span>
          <ArrowRight size={14} />
        </button>
      </div>
    </div>
  );
}
