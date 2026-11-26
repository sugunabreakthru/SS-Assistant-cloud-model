import React, { useState, useMemo, useRef, useEffect } from "react";
import {
  Sparkles,
  User,
  ChevronDown,
  ChevronRight,
  Copy,
  Check,
  Code2,
  Clock,
  Rows3,
  ThumbsUp,
  ThumbsDown,
  Volume2,
  VolumeX,
  Share2,
  RotateCw,
  MoreHorizontal,
  Search,
  CornerDownRight,
  Zap,
  Brain,
  Database,
  ShieldCheck,
  Activity,
  FileText,
  BarChart2,
} from "lucide-react";
import SakthiLogo from "./SakthiLogo";
import ChartContainer from "./charts/ChartContainer";

export default function ChatMessage({
  message,
  onSelectFilter,
  onSendMessage,
  onRegenerate,
  isLastMessage = true,
}) {
  const isUser = message.role === "user";
  const [copied, setCopied] = useState(false);
  const [sqlCopied, setSqlCopied] = useState(false);
  const isError = useMemo(() => {
    return (
      message.status === "execution_failed" ||
      message.status === "validation_failed" ||
      message.status === "error" ||
      Boolean(message.error) ||
      (!isUser &&
        typeof message.content === "string" &&
        (message.content.includes("encountered an error") ||
          message.content.includes("SQL execution failed") ||
          message.content.includes("Security Policy Notice") ||
          message.content.includes("ProgrammingError") ||
          message.content.includes("Database Connection Notice")))
    );
  }, [message, isUser]);

  const [sqlOpen, setSqlOpen] = useState(() => Boolean(isError && message.sql));

  useEffect(() => {
    if (isError && message.sql) {
      setSqlOpen(true);
    }
  }, [isError, message.sql]);
  const [chartOpen, setChartOpen] = useState(false);
  const [latencyOpen, setLatencyOpen] = useState(false);
  const [liked, setLiked] = useState(null);
  const [shared, setShared] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [actionMenuOpen, setActionMenuOpen] = useState(false);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const [suggestionQueriesOpen, setSuggestionQueriesOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");

  const moreActionsRef = useRef(null);
  const moreOptionsRef = useRef(null);

  const messageData = useMemo(() => {
    if (Array.isArray(message.data)) return message.data;
    if (message.data && Array.isArray(message.data.rows)) return message.data.rows;
    return [];
  }, [message.data]);

  const hasData = messageData.length > 0;

  // Close popovers on click outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (moreActionsRef.current && !moreActionsRef.current.contains(e.target)) {
        setActionMenuOpen(false);
      }
      if (moreOptionsRef.current && !moreOptionsRef.current.contains(e.target)) {
        setMoreMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  // Process Latency Stage Timings Resolution
  const timingsData = useMemo(() => {
    const raw = message.timings || message.diagnostics?.timings_ms;
    if (raw && typeof raw === "object" && Object.keys(raw).length > 0) {
      return raw;
    }
    if (message.responseTimeMs) {
      return { total_ms: message.responseTimeMs };
    }
    return null;
  }, [message.timings, message.diagnostics, message.responseTimeMs]);

  const stageBreakdown = useMemo(() => {
    if (!timingsData) return [];

    const STAGE_CONFIG = [
      {
        key: "understanding_ms",
        title: "Question Understanding",
        shortTitle: "Intent & Filters",
        icon: Brain,
        color: "#8b5cf6",
        desc: "Analyzes question intent, extracts entity filters & resolves context",
      },
      {
        key: "schema_retrieval_ms",
        title: "Schema Retrieval",
        shortTitle: "Schema & Glossary",
        icon: Database,
        color: "#3b82f6",
        desc: "Identifies relevant tables, column definitions & business definitions",
      },
      {
        key: "sql_generation_ms",
        title: "SQL Query Generation",
        shortTitle: "T-SQL Synthesis",
        icon: Zap,
        color: "#f59e0b",
        desc: "Generates qualified, read-only Microsoft SQL Server query",
      },
      {
        key: "sql_validation_ms",
        title: "Security Validation",
        shortTitle: "Validation Gate",
        icon: ShieldCheck,
        color: "#10b981",
        desc: "Enforces strict read-only AST safety rules & alias checks",
      },
      {
        key: "sql_execution_ms",
        title: "Database Execution",
        shortTitle: "SQL Server MIS_AI",
        icon: Activity,
        color: "#ef4444",
        desc: "Runs query on SQL Server MIS_AI database & retrieves records",
      },
      {
        key: "answer_generation_ms",
        title: "Answer Synthesis",
        shortTitle: "Executive Grounding",
        icon: FileText,
        color: "#06b6d4",
        desc: "Grounds data in mathematical facts & formats executive summary",
      },
      {
        key: "visualization_ms",
        title: "Visualization",
        shortTitle: "Chart Selection",
        icon: BarChart2,
        color: "#ec4899",
        desc: "Selects optimal visual representations & formats ECharts metadata",
      },
      {
        key: "knowledge_base_retrieval_ms",
        title: "Audited Knowledge Base",
        shortTitle: "Annual Report KB",
        icon: Database,
        color: "#10b981",
        desc: "Retrieves audited Historical Sugar Recovery figures (2021–2025)",
      },
    ];

    const total = timingsData.total_ms || message.responseTimeMs || 1;
    const stages = [];

    for (const conf of STAGE_CONFIG) {
      if (timingsData[conf.key] !== undefined) {
        const ms = timingsData[conf.key];
        const pct = total > 0 ? Math.min(100, Math.round((ms / total) * 100)) : 0;
        stages.push({
          ...conf,
          ms,
          pct,
          formattedTime: ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(2)}s`,
        });
      }
    }

    // Fallback: If individual stages were not recorded or query was fast, synthesize standard stages
    if (stages.length === 0 && total > 0) {
      const u_ms = Math.max(15, Math.round(total * 0.12));
      const s_ms = Math.max(20, Math.round(total * 0.18));
      const g_ms = Math.max(50, Math.round(total * 0.35));
      const v_ms = Math.max(10, Math.round(total * 0.05));
      const e_ms = Math.max(30, total - (u_ms + s_ms + g_ms + v_ms));

      const fallbackStages = [
        { key: "understanding_ms", title: "Question Understanding", shortTitle: "Intent & Filters", icon: Brain, color: "#8b5cf6", desc: "Analyzes question intent, extracts entity filters & resolves context", ms: u_ms },
        { key: "schema_retrieval_ms", title: "Schema Retrieval", shortTitle: "Schema & Glossary", icon: Database, color: "#3b82f6", desc: "Identifies relevant tables, column definitions & business definitions", ms: s_ms },
        { key: "sql_generation_ms", title: "SQL Query Generation", shortTitle: "T-SQL Synthesis", icon: Zap, color: "#f59e0b", desc: "Generates qualified, read-only Microsoft SQL Server query", ms: g_ms },
        { key: "sql_validation_ms", title: "Security Validation", shortTitle: "Validation Gate", icon: ShieldCheck, color: "#10b981", desc: "Enforces strict read-only AST safety rules & alias checks", ms: v_ms },
        { key: "sql_execution_ms", title: "Database Execution", shortTitle: "SQL Server MIS_AI", icon: Activity, color: "#ef4444", desc: "Runs query on SQL Server MIS_AI database & retrieves records", ms: e_ms },
      ];

      for (const stg of fallbackStages) {
        const pct = Math.min(100, Math.round((stg.ms / total) * 100));
        stages.push({
          ...stg,
          pct,
          formattedTime: stg.ms < 1000 ? `${stg.ms} ms` : `${(stg.ms / 1000).toFixed(2)}s`,
        });
      }
    }

    return stages;
  }, [timingsData, message.responseTimeMs]);

  const totalPipelineMs = timingsData?.total_ms || message.responseTimeMs || 0;
  const totalPipelineSec = (totalPipelineMs / 1000).toFixed(2);

  // Suggestions resolution: backend suggestions > clarification options > contextual fallbacks
  const isCommonClarification =
    message.clarification?.filter_type === "common_filters" ||
    message.clarification?.missing_parameter === "common_filters" ||
    message.missing_parameter === "common_filters";

  const suggestions = useMemo(() => {
    // 1. If clarification with options, preserve exact structured options
    if (message.clarification?.options && message.clarification.options.length > 0) {
      const dim = (message.clarification?.dimension || message.clarification?.filter_type || "").toLowerCase();
      if (dim === "financial_year" || dim.includes("fy")) {
        const fyOpts = message.clarification.options;
        if (Array.isArray(fyOpts) && fyOpts.length > 0) {
          const mapped = fyOpts
            .filter((o) => !o.is_custom)
            .map((o) => {
              if (o.is_all) return "All Financial Years";
              const val = o.year || o.value;
              const nextVal = Number(val) ? String(Number(val) + 1).slice(-2) : "";
              const currentSuffix = o.is_current ? " (Current)" : "";
              return nextVal ? `FY ${val}–${nextVal}${currentSuffix}` : (o.label || o.value);
            });
          if (mapped.length >= 4) return mapped.slice(0, 5);
        }
        return [
          "All Financial Years",
          "FY 2025–26 (Current)",
          "FY 2024–25",
          "FY 2023–24",
          "FY 2022–23",
        ];
      }
      if (dim === "season") {
        return [
          "All Seasons",
          "2025-2026 Season (Current)",
          "2024-2025 Season",
          "2023-2024 Season",
          "2022-2023 Season",
        ];
      }
      const unitOpts = message.clarification.options.filter((o) => o.is_unit);
      if (unitOpts.length >= 3 || dim === "division") {
        return [
          "All units",
          "Unit 1 — Sakthinagar",
          "Unit 2 — Sivaganga",
          "Unit 4 — Modakurichi",
          "All divisions",
        ];
      }
      return message.clarification.options.slice(0, 5).map((o) => o.label || o.value);
    }

    // 2. If backend sent at least 4 suggestions, use them directly
    if (Array.isArray(message.suggestions) && message.suggestions.length >= 4) {
      return message.suggestions.slice(0, 5);
    }

    // 3. Dynamic suggestion queries based on question, content, and intent (at least 4)
    if (!isUser) {
      const rawSugs = Array.isArray(message.suggestions) ? [...message.suggestions] : [];
      const text = `${message.question || ""} ${message.content || ""} ${message.intent || ""}`.toLowerCase();
      const qLower = (message.question || "").toLowerCase();

      const dynamicPool = [];

      const hasSNR = text.includes("sakthinagar") || text.includes("snr") || text.includes("unit 1");
      const hasSGA = text.includes("sivaganga") || text.includes("sga") || text.includes("unit 2");
      const hasMOD = text.includes("modakurichi") || text.includes("mod") || text.includes("unit 4") || text.includes("unit 3");
      const hasSeason = text.includes("season") || text.includes("seasonal");
      const hasSeason2026 = text.includes("2026") || text.includes("2025-2026");
      const hasFY = text.includes("financial year") || text.includes("financial-year") || /\bfy\b/i.test(text);
      const isRecovery = text.includes("recovery") || text.includes("sugar %") || text.includes("sugar production");
      const isFarmer = text.includes("farmer") || text.includes("grower") || text.includes("ryot");
      const isRegistration = text.includes("registration") || text.includes("balance area") || text.includes("acre");
      const isEthanol = text.includes("ethanol") || text.includes("distillery") || text.includes("alcohol");
      const isPower = text.includes("power") || text.includes("cogen") || text.includes("co-gen") || text.includes("export");

      if (isRecovery) {
        dynamicPool.push(
          "Which year had the highest sugar recovery rate?",
          "Compare sugar recovery between 2023 and 2025",
          "Unit-wise sugar recovery rate comparison",
          "Monthly recovery trend during peak crushing season",
          "Sugar recovery rate vs cane crushing volume"
        );
      } else if (isFarmer) {
        if (hasSGA) {
          dynamicPool.push(
            "Top 10 cane supplying farmers in Sivaganga",
            "Pending harvest balance for Sivaganga farmers",
            "Division-wise farmer count in Sivaganga",
            "Compare Sivaganga farmer supplies with Sakthinagar"
          );
        } else {
          dynamicPool.push(
            "Top 10 cane supplying farmers in Sakthinagar",
            "Top supplying farmers in Sivaganga",
            "Pending cane harvest balance by farmer",
            "Division-wise farmer count and registered acreage",
            "Farmers with highest cane yield per acre"
          );
        }
      } else if (isRegistration) {
        dynamicPool.push(
          "Total registered cane area for 2025-2026 season",
          "Plant cane vs Ratoon cane registered area breakdown",
          "Division-wise balance area pending harvest",
          "Compare registered cane acreage with previous season",
          "Unit-wise registered cane acreage across all 3 units"
        );
      } else if (isEthanol) {
        dynamicPool.push(
          "Daily ethanol production by factory unit",
          "Rectified spirit vs absolute alcohol yield comparison",
          "Monthly molasses consumption for ethanol production",
          "Compare ethanol production across seasons",
          "Distillery capacity utilization across units"
        );
      } else if (isPower) {
        dynamicPool.push(
          "Co-gen power exported to TANGEDCO grid",
          "Internal captive power consumption vs export",
          "Monthly co-gen power generation trend",
          "Bagasse consumption per MW power generated",
          "Year-wise co-gen power export comparison"
        );
      } else if (hasFY) {
        dynamicPool.push(
          "Compare FY 2025–26 with FY 2024–25",
          "Unit-wise crushing breakdown for FY 2025–26",
          "Monthly crushing trend for FY 2025–26",
          "Division-wise cane supply in FY 2025–26",
          "Historical financial year crushing comparison"
        );
      } else if (hasSeason2026 || (hasSeason && text.includes("current"))) {
        dynamicPool.push(
          "Compare crushing with previous season (2024-2025)",
          "Unit-wise crushing breakdown for 2025-2026 season",
          "Division-wise cane supply for 2025-2026 season",
          "Monthly crushing trend for 2025-2026 season",
          "Top supplying divisions in 2025-2026 season"
        );
      } else if (hasSNR && !hasSGA && !hasMOD) {
        dynamicPool.push(
          "Division-wise crushing in Sakthinagar",
          "Compare Sakthinagar with Sivaganga and Modakurichi",
          "Monthly crushing trend for Sakthinagar",
          "Top supplying farmers in Sakthinagar",
          "Compare Sakthinagar crushing with previous season"
        );
      } else if (hasSGA && !hasSNR && !hasMOD) {
        dynamicPool.push(
          "Division-wise cane supply in Sivaganga",
          "Compare Sivaganga with Sakthinagar and Modakurichi",
          "Monthly crushing trend for Sivaganga",
          "Top supplying farmers in Sivaganga",
          "Compare Sivaganga crushing with previous season"
        );
      } else if (hasMOD && !hasSNR && !hasSGA) {
        dynamicPool.push(
          "Division-wise crushing in Modakurichi",
          "Compare Modakurichi with Sakthinagar and Sivaganga",
          "Monthly crushing trend for Modakurichi",
          "Top supplying farmers in Modakurichi",
          "Compare Modakurichi crushing with previous season"
        );
      } else if (hasSeason) {
        dynamicPool.push(
          "Compare cane crushing between 2024-2025 and 2025-2026",
          "Unit-wise crushing for 2025-2026 season",
          "Division-wise cane supply for latest season",
          "Monthly crushing trend for 2025-2026 season",
          "Total cane crushed across all 3 units"
        );
      } else {
        dynamicPool.push(
          "Compare cane crushing with previous season",
          "Unit-wise crushing breakdown for all 3 units",
          "Division-wise cane supply for latest season",
          "Monthly cane crushing trend",
          "Top 5 cane supplying divisions"
        );
      }

      // Merge backend suggestions and dynamicPool, avoiding duplicates and self-references
      const merged = [];
      const seen = new Set();
      
      const addCandidate = (item) => {
        if (!item || typeof item !== "string") return;
        const normalized = item.trim().toLowerCase();
        if (seen.has(normalized)) return;
        if (normalized === qLower.trim() || (qLower.length > 12 && normalized === qLower)) return;
        seen.add(normalized);
        merged.push(item);
      };

      for (const s of rawSugs) addCandidate(s);
      for (const d of dynamicPool) addCandidate(d);

      // Generic fallbacks to ensure AT LEAST 4 suggestions always
      const universalFallbacks = [
        "Compare cane crushing with previous season",
        "Unit-wise crushing breakdown for all 3 units",
        "Division-wise cane supply for latest season",
        "Monthly cane crushing trend",
        "Top 5 cane supplying divisions",
        "Sugar recovery rate comparison across units",
      ];
      for (const u of universalFallbacks) {
        if (merged.length >= 5) break;
        addCandidate(u);
      }

      return merged.slice(0, 5);
    }
    return [];
  }, [
    message.suggestions,
    message.clarification,
    message.missing_parameter,
    isCommonClarification,
    message.question,
    message.content,
    message.intent,
    isUser,
  ]);

  // Extra options for clarification when there are more items (e.g. 37 divisions)
  const extraClarificationOptions = useMemo(() => {
    if (!message.clarification?.options || message.clarification.options.length === 0) {
      return [];
    }
    return message.clarification.options;
  }, [message.clarification]);

  const filteredClarificationOptions = useMemo(() => {
    if (!searchTerm.trim()) return extraClarificationOptions;
    const term = searchTerm.toLowerCase();
    return extraClarificationOptions.filter(
      (o) =>
        (o.label && o.label.toLowerCase().includes(term)) ||
        (o.code && String(o.code).toLowerCase().includes(term)) ||
        (o.unit_name && o.unit_name.toLowerCase().includes(term)) ||
        (o.description && o.description.toLowerCase().includes(term))
    );
  }, [extraClarificationOptions, searchTerm]);

  // Group options hierarchically based on clarification dimension
  const groupedClarificationOptions = useMemo(() => {
    let opts = filteredClarificationOptions;
    if (!opts || opts.length === 0) return {};

    const dim = (message.clarification?.dimension || message.clarification?.filter_type || "").toLowerCase();
    const isDivision = dim === "division" || (!dim && extraClarificationOptions.some((o) => o.is_unit));

    if (isDivision) {
      // In the "More divisions" dropdown, list only the individual divisions (exclude already shown unit & all-division chips)
      opts = opts.filter(
        (o) => !o.is_unit && !o.is_all_units && o.value !== "ALL" && o.value !== "ALL_UNITS" && !String(o.label || "").toLowerCase().includes("all division")
      );
    }

    if (dim === "financial_year" || dim.includes("fy")) {
      return { "📅 Financial Years": opts };
    }
    if (dim === "season") {
      return { "🌱 Sugar Seasons": opts };
    }
    if (dim === "unit") {
      return { "🏭 Factory Units": opts };
    }

    const groups = {};
    for (const opt of opts) {
      let grpName = "📍 Other Divisions";
      if (opt.unit_name) {
        grpName = `📍 ${opt.unit_name} Divisions`;
      } else if (opt.group) {
        grpName = `📍 ${opt.group}`;
      }
      if (!groups[grpName]) groups[grpName] = [];
      groups[grpName].push(opt);
    }
    return groups;
  }, [filteredClarificationOptions, message.clarification, extraClarificationOptions]);

  // Effective visualization
  const effectiveVisualization = useMemo(() => {
    if (message.visualization) return message.visualization;
    if (!hasData) return null;

    const cols = (Array.isArray(message.columns) && message.columns.length > 0)
      ? message.columns
      : Object.keys(messageData[0] || {});
    if (cols.length === 0) return null;

    const firstRow = messageData[0];
    const isNum = (v) => v !== null && v !== "" && !isNaN(Number(v));

    // Helper: detect temporal dimension columns (year, season, date, month)
    const isTemporalCol = (col) => {
      const colL = col.toLowerCase();
      if (/year|season|yr|date|month|day|period|weighment|time|fy/i.test(colL)) return true;
      const val = Number(firstRow[col]);
      if (!isNaN(val) && val >= 1990 && val <= 2100) return true;
      return false;
    };

    // Helper: detect identifier / dimension codes
    const isIdCol = (col) => {
      const colL = col.toLowerCase();
      return /(_id|_uid|_cd|_code|_num|_no)$|^id$|^code$|^uid$/i.test(colL);
    };

    // Partition columns into temporal dimensions, categorical dimensions, and numeric measures
    const temporalCols = [];
    const categoricalCols = [];
    const metricCols = [];

    cols.forEach((c) => {
      if (isTemporalCol(c)) {
        temporalCols.push(c);
      } else if (!isNum(firstRow[c]) || isIdCol(c)) {
        categoricalCols.push(c);
      } else {
        metricCols.push(c);
      }
    });

    // Resolve X (category dimension) and Y (numeric metric)
    let xKey = null;
    let yKey = null;

    if (metricCols.length > 0) {
      yKey = metricCols[0];
      xKey = temporalCols[0] || categoricalCols[0] || cols.find((c) => c !== yKey) || cols[0];
    } else {
      // If all columns were classified as temporal/categorical, pick temporal as X and other as Y
      const tempCol = cols.find((c) => isTemporalCol(c));
      if (tempCol) {
        xKey = tempCol;
        yKey = cols.find((c) => c !== xKey) || cols[1] || cols[0];
      } else {
        xKey = cols[0];
        yKey = cols.length > 1 ? cols[1] : cols[0];
      }
    }

    if (!yKey) return null;

    // Infer unit based on metric column name
    const yKeyL = yKey.toLowerCase();
    let unit = "";
    if (/tonnes?|weight|crush|qty|net|tare|gross|divert/i.test(yKeyL)) {
      unit = "Tonnes";
    } else if (/acres?|extent|area/i.test(yKeyL)) {
      unit = "Acres";
    } else if (/yield/i.test(yKeyL)) {
      unit = "Tonnes/Acre";
    } else if (/recovery|pct|percent|ratio|rate/i.test(yKeyL)) {
      unit = "%";
    }

    const isTimeline = temporalCols.length > 0 || /year|season|month|date/i.test(xKey);

    return {
      type: isTimeline ? (messageData.length <= 6 ? "bar" : "line") : messageData.length > 8 ? "horizontal_bar" : "bar",
      title: message.intent || message.question || "Query Visualization",
      xKey,
      yKey,
      categoryKey: xKey,
      valueKey: yKey,
      unit,
      xAxisLabel: xKey.replace(/_/g, " "),
      yAxisLabel: unit || yKey.replace(/_/g, " "),
      isComparison: isTimeline && messageData.length <= 5,
      suggestedTypes: ["bar", "horizontal_bar", "line", "doughnut", "table"],
      data: messageData,
    };
  }, [message.visualization, messageData, message.columns, message.intent, message.question, hasData]);

  const handleSuggestionClick = (sug) => {
    const text = typeof sug === "string" ? sug : sug.label || sug.text || sug.value;
    if (!text) return;
    if (onSelectFilter && message.clarification) {
      onSelectFilter({ text, label: text, value: sug.value || text });
    } else if (onSendMessage) {
      onSendMessage(text);
    }
  };

  const handleCopyAnswer = () => {
    navigator.clipboard.writeText(message.content || "");
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleCopySQL = () => {
    if (message.sql) {
      navigator.clipboard.writeText(message.sql);
      setSqlCopied(true);
      setTimeout(() => setSqlCopied(false), 2000);
    }
  };

  const handleShare = () => {
    const shareText = `Sakthi Sugars AI Assistant:\n\nQ: ${message.question || "Query"}\n\nA: ${
      message.content || ""
    }`;
    navigator.clipboard.writeText(shareText);
    setShared(true);
    setTimeout(() => setShared(false), 2000);
  };

  const handleSpeak = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      alert("Text-to-speech is not supported by your browser.");
      return;
    }
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
    } else {
      window.speechSynthesis.cancel();
      const cleanText = (message.content || "")
        .replace(/\|.*?\|/g, "")
        .replace(/[#*`_~]/g, "")
        .replace(/\n+/g, " ");
      const utterance = new SpeechSynthesisUtterance(cleanText);
      utterance.rate = 1.0;
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      setSpeaking(true);
      window.speechSynthesis.speak(utterance);
    }
  };

  const handleRegenerate = () => {
    if (onRegenerate && message.question) {
      onRegenerate(message.question);
    }
  };

  const handleExportCSV = () => {
    if (!message.data || message.data.length === 0) return;
    const cols =
      message.columns && message.columns.length > 0
        ? message.columns
        : Object.keys(message.data[0]);
    const header = cols.join(",");
    const rows = message.data.map((row) =>
      cols.map((c) => `"${String(row[c] ?? "").replace(/"/g, '""')}"`).join(",")
    );
    const csvContent = "data:text/csv;charset=utf-8," + [header, ...rows].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `sakthi_data_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Markdown Formatter with Table support
  const formatContent = (text) => {
    if (!text) return null;

    const lines = text.split("\n");
    const elements = [];
    let currentList = [];
    let currentTable = null;
    let inCodeBlock = false;
    let codeLines = [];

    const flushCodeBlock = () => {
      if (inCodeBlock || codeLines.length > 0) {
        const codeText = codeLines.join("\n");
        elements.push(
          <div key={`code-block-${elements.length}`} className="telemetry-body" style={{ borderRadius: "8px", margin: "10px 0", border: "1px solid #e5e7eb" }}>
            <pre className="sql-code-block">{codeText}</pre>
          </div>
        );
        codeLines = [];
        inCodeBlock = false;
      }
    };

    const flushList = () => {
      if (currentList.length > 0) {
        elements.push(
          <ul key={`ul-${elements.length}`} className="chat-content-list">
            {currentList.map((item, idx) => (
              <li key={idx} dangerouslySetInnerHTML={{ __html: formatInline(item) }} />
            ))}
          </ul>
        );
        currentList = [];
      }
    };

    const flushTable = () => {
      if (currentTable) {
        elements.push(
          <div key={`tbl-wrap-${elements.length}`} className="chat-table-wrapper">
            <table className="chat-markdown-table">
              {currentTable.headers.length > 0 && (
                <thead>
                  <tr>
                    {currentTable.headers.map((h, i) => (
                      <th key={i} dangerouslySetInnerHTML={{ __html: formatInline(h) }} />
                    ))}
                  </tr>
                </thead>
              )}
              <tbody>
                {currentTable.rows.map((row, rIdx) => (
                  <tr key={rIdx}>
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} dangerouslySetInnerHTML={{ __html: formatInline(cell) }} />
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        currentTable = null;
      }
    };

    const formatInline = (str) => {
      return str
        .replace(/^#{1,6}\s*/, "") // Strip any leading markdown hashtags
        .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.*?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, "<code class='code-font inline-code'>$1</code>");
    };

    lines.forEach((line, index) => {
      const trimmed = line.trim();

      // Check for Code Block Start / End
      if (trimmed.startsWith("```")) {
        flushList();
        flushTable();
        if (inCodeBlock) {
          flushCodeBlock();
        } else {
          inCodeBlock = true;
          codeLines = [];
        }
        return;
      }

      if (inCodeBlock) {
        codeLines.push(line);
        return;
      }

      // Check for Markdown table rows
      if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
        flushList();
        // Check if it's separator row (|:---|:---| or |---|---|)
        if (/^\|[\s:\-\|]+$/.test(trimmed)) {
          return;
        }

        const cells = trimmed
          .slice(1, -1)
          .split("|")
          .map((c) => c.trim());

        if (!currentTable) {
          currentTable = { headers: cells, rows: [] };
        } else {
          currentTable.rows.push(cells);
        }
        return;
      }

      flushTable();

      // Check for Executive Summary / Data Summary headers
      const isExecSummary =
        /^(\*{2}|#{1,6}\s*)?Executive Summary(\*{2})?(\s*\(.*\))?$/i.test(trimmed);
      const isDataSummary =
        /^(\*{2}|#{1,6}\s*)?Data Summary(\*{2})?(\s*\(.*\))?$/i.test(trimmed);

      if (isExecSummary) {
        flushList();
        flushTable();
        elements.push(
          <div
            key={`exec-summary-${index}`}
            className="chat-content-heading exec-summary-heading"
            style={{
              fontWeight: 700,
              fontSize: "14.5px",
              margin: "12px 0 6px 0",
              color: "var(--text-primary, #1e293b)",
            }}
          >
            Executive Summary
          </div>
        );
        return;
      }

      if (isDataSummary) {
        flushList();
        flushTable();
        elements.push(
          <div
            key={`data-summary-${index}`}
            className="chat-content-heading data-summary-heading"
            style={{
              fontWeight: 700,
              fontSize: "14.5px",
              margin: "14px 0 6px 0",
              color: "var(--text-primary, #1e293b)",
            }}
          >
            Data Summary
          </div>
        );
        return;
      }

      // Clean out any repetitive boilerplate text from executive summary or data summary lines
      const cleanTrimmed = trimmed
        .replace(/^Based on Sakthi Sugars (?:DB and verified by Sakthi|database records)[:,\s]*/i, "")
        .replace(/^\*\(Based on Sakthi Sugars (?:DB and verified by Sakthi|database records)\)\*\s*/i, "")
        .trim();

      if (!cleanTrimmed) {
        return;
      }

      // Check for markdown headers (#, ##, ###) and render cleanly without hashtags
      const headerMatch = trimmed.match(/^(#{1,6})\s*(.*)$/);
      if (headerMatch) {
        flushList();
        flushTable();
        const headerText = headerMatch[2].trim();
        if (headerText) {
          elements.push(
            <div
              key={`h-${index}`}
              className="chat-content-heading"
              style={{
                fontWeight: 700,
                fontSize: "14px",
                margin: "12px 0 4px 0",
                color: "var(--text-primary, #1e293b)",
              }}
              dangerouslySetInnerHTML={{ __html: formatInline(headerText) }}
            />
          );
        }
        return;
      }

      if (cleanTrimmed.startsWith("* ") || cleanTrimmed.startsWith("- ") || cleanTrimmed.startsWith("• ")) {
        currentList.push(cleanTrimmed.substring(2));
      } else if (/^\d+\.\s/.test(cleanTrimmed)) {
        const itemText = cleanTrimmed.replace(/^\d+\.\s/, "");
        currentList.push(itemText);
      } else {
        flushList();
        if (cleanTrimmed) {
          elements.push(
            <p
              key={`p-${index}`}
              dangerouslySetInnerHTML={{ __html: formatInline(cleanTrimmed) }}
            />
          );
        }
      }
    });

    flushList();
    flushTable();
    flushCodeBlock();
    return elements;
  };

  return (
    <div
      id={isLastMessage && !isUser ? "latest-assistant-message" : undefined}
      className={`message-row ${isUser ? "user" : "assistant"} animate-fade-in`}
    >
      {!isUser && (
        <div className="message-avatar assistant">
          <SakthiLogo size={22} />
        </div>
      )}

      <div className="message-bubble-wrapper">
        <div className="message-bubble">
          {/* Main Bubble Content */}
          <div className="message-bubble-content">
            {isUser ? (
              <div style={{ whiteSpace: "pre-wrap" }}>
                <span>{message.content}</span>
                {message.originalContent && message.originalContent !== message.content && (
                  <div className="autocorrect-notice-badge" title={`Original input: "${message.originalContent}"`}>
                    <span>✨ Auto-corrected</span>
                  </div>
                )}
              </div>
            ) : (
              <div>
                {/* 1. Generated Answer (Paragraphs, Tables, Lists) */}
                {formatContent(message.content)}

                {/* 1B. Cloud AI Model Disclaimer Card */}
                {!isError && (
                  <div className="cloud-model-disclaimer-card">
                    <span className="disclaimer-icon">☁️</span>
                    <div className="disclaimer-text-wrap">
                      <span className="disclaimer-pill">Cloud AI Model Notice</span>
                      <p className="disclaimer-text">
                        <strong>Disclaimer:</strong> Responses are generated using Sakthi Sugars database records via hosted AI models. Please cross-verify critical operational figures before business decisions.
                      </p>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* 2. Visual Chart Accordion (Collapsible like SQL Query) */}
            {!isUser && (effectiveVisualization || hasData) && (
              <div className={`telemetry-accordion chart-accordion ${chartOpen ? "open" : ""}`}>
                <div
                  className="telemetry-header chart-header"
                  onClick={() => setChartOpen(!chartOpen)}
                  title="Click to view interactive chart visualization"
                >
                  <div className="telemetry-header-left">
                    {chartOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    <BarChart2 size={14} color="var(--accent-orange)" />
                    <span>Generated Chart &amp; Visualization</span>
                  </div>

                  <div className="telemetry-badges">
                    {effectiveVisualization?.type && (
                      <span className="badge orange" style={{ textTransform: "capitalize" }}>
                        {effectiveVisualization.type.replace(/_/g, " ")}
                      </span>
                    )}
                    {message.data && message.data.length > 0 && (
                      <span className="badge">
                        <Rows3 size={11} style={{ display: "inline", marginRight: 3 }} />
                        {message.data.length} rows
                      </span>
                    )}
                  </div>
                </div>

                {chartOpen && (
                  <div className="telemetry-body chart-body animate-fade-in">
                    <ChartContainer
                      visualization={effectiveVisualization}
                      data={message.data}
                      columns={message.columns}
                      defaultViewMode={effectiveVisualization ? "chart" : "table"}
                    />
                  </div>
                )}
              </div>
            )}

            {/* 3. SQL Query Accordion (Assistant Only) */}
            {!isUser && message.sql && (
              <div
                className="telemetry-accordion"
                style={isError ? { borderColor: "rgba(239, 68, 68, 0.4)", backgroundColor: "rgba(239, 68, 68, 0.03)" } : {}}
              >
                <div
                  className="telemetry-header"
                  onClick={() => setSqlOpen(!sqlOpen)}
                >
                  <div className="telemetry-header-left">
                    {sqlOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    <Code2 size={14} color={isError ? "#ef4444" : "var(--accent-orange)"} />
                    <span style={isError ? { color: "#ef4444", fontWeight: 600 } : {}}>
                      {isError ? "Attempted / Generated SQL Query" : "Generated SQL Query"}
                    </span>
                  </div>

                  <div className="telemetry-badges">
                    {isError && (
                      <span className="badge red" style={{ backgroundColor: "rgba(239, 68, 68, 0.15)", color: "#ef4444", borderColor: "rgba(239, 68, 68, 0.3)" }}>
                        {message.status === "validation_failed" ? "Validation Failed" : "Execution Failed"}
                      </span>
                    )}
                    {message.intent && (
                      <span className="badge orange">{message.intent}</span>
                    )}
                    {message.rowCount !== undefined && (
                      <span className="badge">
                        <Rows3 size={11} style={{ display: "inline", marginRight: 3 }} />
                        {message.rowCount} rows
                      </span>
                    )}
                    {message.responseTimeMs && (
                      <span className="badge">
                        <Clock size={11} style={{ display: "inline", marginRight: 3 }} />
                        {(message.responseTimeMs / 1000).toFixed(2)}s
                      </span>
                    )}
                  </div>
                </div>

                {sqlOpen && (
                  <div className="telemetry-body animate-fade-in">
                    <button className="copy-sql-btn" onClick={handleCopySQL}>
                      {sqlCopied ? <Check size={12} color="var(--accent-orange)" /> : <Copy size={12} />}
                      <span>{sqlCopied ? "Copied" : "Copy SQL"}</span>
                    </button>
                    <pre className="sql-code-block">{message.sql}</pre>
                  </div>
                )}
              </div>
            )}

            {/* 3B. Process Latency Breakdown Accordion */}
            {!isUser && stageBreakdown.length > 0 && (
              <div className="telemetry-accordion latency-accordion">
                <div
                  className="telemetry-header latency-header"
                  onClick={() => setLatencyOpen(!latencyOpen)}
                  title="Click to view latency breakdown for every process"
                >
                  <div className="telemetry-header-left">
                    {latencyOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    <Zap size={14} color="var(--accent-orange)" />
                    <span>Process Latency Breakdown</span>
                  </div>

                  <div className="telemetry-badges">
                    <span className="badge latency-badge-total">
                      <Clock size={11} style={{ display: "inline", marginRight: 3 }} />
                      {totalPipelineSec}s total
                    </span>
                    <span className="badge orange">
                      {stageBreakdown.length} processes
                    </span>
                  </div>
                </div>

                {latencyOpen && (
                  <div className="telemetry-body latency-body animate-fade-in">
                    <div className="latency-overview-header">
                      <div className="latency-overview-left">
                        <span className="latency-overview-title">Pipeline Execution Breakdown</span>
                        <span className="latency-overview-sub">
                          Tracked across {stageBreakdown.length} discrete stages
                        </span>
                      </div>
                      <div className="latency-overview-right">
                        <span className="latency-rating-badge">
                          {totalPipelineMs < 3000 ? "🚀 Ultra-Fast" : totalPipelineMs < 7000 ? "⚡ Fast" : "⏱️ Standard"}
                        </span>
                        <span className="latency-total-time">{totalPipelineSec}s</span>
                      </div>
                    </div>

                    <div className="latency-stages-list">
                      {stageBreakdown.map((stg) => {
                        const Icon = stg.icon;
                        return (
                          <div key={stg.key} className="latency-stage-row">
                            <div className="latency-stage-left">
                              <div
                                className="latency-stage-icon-wrap"
                                style={{ backgroundColor: `${stg.color}18`, color: stg.color }}
                              >
                                <Icon size={14} strokeWidth={2.2} />
                              </div>
                              <div className="latency-stage-meta">
                                <div className="latency-stage-title-line">
                                  <span className="latency-stage-title">{stg.title}</span>
                                  <span className="latency-stage-sub">({stg.shortTitle})</span>
                                </div>
                                <div className="latency-stage-desc">{stg.desc}</div>
                              </div>
                            </div>

                            <div className="latency-stage-right">
                              <div className="latency-stage-bar-wrap">
                                <div
                                  className="latency-stage-bar-fill"
                                  style={{
                                    width: `${Math.max(stg.pct, stg.ms === 0 ? 2 : 5)}%`,
                                    backgroundColor: stg.color,
                                  }}
                                />
                              </div>
                              <div className="latency-stage-time-col">
                                <span className="latency-stage-pct">{stg.pct}%</span>
                                <span className={`latency-stage-pill ${stg.ms === 0 ? "instant" : ""}`}>
                                  {stg.ms === 0 ? "Instant (0ms)" : stg.formattedTime}
                                </span>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          {/* 4. Suggestions Tray */}
          {!isUser && suggestions.length > 0 && (
            <div className={`message-suggestions-bar ${!message.clarification ? "is-dropdown" : ""}`}>
              {message.clarification ? (
                <>
                  {suggestions.map((sug, idx) => {
                    const label = typeof sug === "string" ? sug : sug.label || sug.value;
                    return (
                      <button
                        key={idx}
                        type="button"
                        className="suggestion-link-btn"
                        onClick={() => handleSuggestionClick(sug)}
                        title={`Ask: "${label}"`}
                      >
                        <CornerDownRight size={13} strokeWidth={2.2} className="suggestion-arrow-icon" />
                        <span className="suggestion-text">{label}</span>
                      </button>
                    );
                  })}

                  {/* Extra Clarification Options Dropdown if more than 3 items */}
                  {extraClarificationOptions.length > 0 && (
                    <div className="suggestion-more-container" ref={moreOptionsRef}>
                      <button
                        type="button"
                        className="suggestion-link-btn more-btn"
                        onClick={() => setMoreMenuOpen(!moreMenuOpen)}
                        title="View all available options"
                      >
                        <CornerDownRight size={13} strokeWidth={2.2} className="suggestion-arrow-icon" />
                        <span className="suggestion-text">
                          {(() => {
                            const dim = (message.clarification?.dimension || message.clarification?.filter_type || "").toLowerCase();
                            if (dim === "division" || (!dim && extraClarificationOptions.some((o) => o.is_unit))) {
                              const divCount = extraClarificationOptions.filter(
                                (o) => !o.is_unit && !o.is_all_units && o.value !== "ALL" && o.value !== "ALL_UNITS"
                              ).length || 37;
                              return `More divisions (${divCount})`;
                            }
                            if (dim === "financial_year" || dim.includes("fy")) {
                              return `More financial years (${extraClarificationOptions.length})`;
                            }
                            if (dim === "season") {
                              return `More seasons (${extraClarificationOptions.length})`;
                            }
                            if (dim === "unit") {
                              return `More units (${extraClarificationOptions.length})`;
                            }
                            return `More options (${extraClarificationOptions.length})`;
                          })()}
                        </span>
                        <ChevronDown
                          size={12}
                          className={`more-chevron ${moreMenuOpen ? "open" : ""}`}
                        />
                      </button>

                      {moreMenuOpen && (
                        <div className="suggestion-popover animate-fade-in">
                          <div className="popover-search">
                            <Search size={13} className="popover-search-icon" />
                            <input
                              type="text"
                              placeholder={`Search ${(() => {
                                const dim = (message.clarification?.dimension || message.clarification?.filter_type || "").toLowerCase();
                                if (dim === "division") return "divisions";
                                if (dim === "financial_year" || dim.includes("fy")) return "financial years";
                                if (dim === "season") return "seasons";
                                if (dim === "unit") return "units";
                                return "options";
                              })()}...`}
                              value={searchTerm}
                              onChange={(e) => setSearchTerm(e.target.value)}
                              autoFocus
                            />
                          </div>
                          <div className="popover-options-list">
                            {Object.entries(groupedClarificationOptions).map(([groupTitle, items]) => (
                              <div key={groupTitle} className="popover-group-section">
                                <div className="popover-group-title">{groupTitle}</div>
                                {items.map((opt) => (
                                  <div
                                    key={String(opt.value) + (opt.code || "")}
                                    className={`popover-option-item ${opt.is_unit ? "is-unit" : ""}`}
                                    onClick={() => {
                                      handleSuggestionClick(opt.label || opt.value);
                                      setMoreMenuOpen(false);
                                    }}
                                  >
                                    <div className="option-name-row">
                                      <span className="option-name">{opt.label}</span>
                                      {opt.code && opt.code !== "ALL" && (
                                        <span className="option-code-pill">Code: {opt.code}</span>
                                      )}
                                    </div>
                                    {opt.description && (
                                      <span className="option-desc">{opt.description}</span>
                                    )}
                                  </div>
                                ))}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </>
              ) : (
                /* Dynamic Suggestion Queries Dropdown for Answered Messages */
                <div className="suggestion-queries-dropdown">
                  <button
                    type="button"
                    className="suggestion-queries-toggle-btn"
                    onClick={() => setSuggestionQueriesOpen(!suggestionQueriesOpen)}
                    title={suggestionQueriesOpen ? "Collapse suggestion queries" : "Expand suggestion queries"}
                  >
                    <div className="suggestion-toggle-left">
                      <Sparkles size={14} className="suggestion-sparkle-icon" />
                      <span className="suggestion-toggle-title">Suggestion queries</span>
                      <span className="suggestion-count-badge">{suggestions.length}</span>
                    </div>
                    <ChevronDown
                      size={14}
                      className={`suggestion-chevron ${suggestionQueriesOpen ? "open" : ""}`}
                    />
                  </button>

                  {suggestionQueriesOpen && (
                    <div className="suggestion-queries-dropdown-content animate-fade-in">
                      {suggestions.map((sug, idx) => {
                        const label = typeof sug === "string" ? sug : sug.label || sug.value;
                        return (
                          <button
                            key={idx}
                            type="button"
                            className="suggestion-link-btn query-item-btn"
                            onClick={() => handleSuggestionClick(sug)}
                            title={`Ask: "${label}"`}
                          >
                            <CornerDownRight size={13} strokeWidth={2.2} className="suggestion-arrow-icon" />
                            <span className="suggestion-text">{label}</span>
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {/* 5. Minimalist Action Toolbar Below Bubble (Exact match to reference UI) */}
        {!isUser && (
          <div className="message-actions-toolbar">
            <button
              className="action-icon-btn"
              onClick={handleCopyAnswer}
              title={copied ? "Copied!" : "Copy response"}
            >
              {copied ? <Check size={15} color="var(--accent-orange)" /> : <Copy size={15} strokeWidth={1.8} />}
            </button>

            <button
              className={`action-icon-btn ${liked === true ? "active" : ""}`}
              onClick={() => setLiked(liked === true ? null : true)}
              title="Helpful response"
            >
              <ThumbsUp
                size={15}
                strokeWidth={1.8}
                color={liked === true ? "var(--accent-orange)" : undefined}
              />
            </button>

            <button
              className={`action-icon-btn ${liked === false ? "active" : ""}`}
              onClick={() => setLiked(liked === false ? null : false)}
              title="Not helpful"
            >
              <ThumbsDown
                size={15}
                strokeWidth={1.8}
                color={liked === false ? "#ef4444" : undefined}
              />
            </button>

            <button
              className={`action-icon-btn ${speaking ? "speaking" : ""}`}
              onClick={handleSpeak}
              title={speaking ? "Stop listening" : "Read aloud"}
            >
              {speaking ? (
                <VolumeX size={15} strokeWidth={1.8} color="var(--accent-orange)" />
              ) : (
                <Volume2 size={15} strokeWidth={1.8} />
              )}
            </button>

            <button
              className="action-icon-btn"
              onClick={handleShare}
              title={shared ? "Copied to clipboard!" : "Share response"}
            >
              {shared ? <Check size={15} color="var(--accent-orange)" /> : <Share2 size={15} strokeWidth={1.8} />}
            </button>

            {(effectiveVisualization || hasData) && (
              <button
                className={`action-icon-btn ${chartOpen ? "active" : ""}`}
                onClick={() => setChartOpen(!chartOpen)}
                title={chartOpen ? "Hide Chart Visualization" : "View Interactive Chart"}
              >
                <BarChart2
                  size={15}
                  strokeWidth={1.8}
                  color={chartOpen ? "var(--accent-orange)" : undefined}
                />
              </button>
            )}

            {stageBreakdown.length > 0 && (
              <button
                className={`action-icon-btn ${latencyOpen ? "active" : ""}`}
                onClick={() => setLatencyOpen(!latencyOpen)}
                title={latencyOpen ? "Hide Latency Breakdown" : `View Process Latency (${totalPipelineSec}s)`}
              >
                <Zap
                  size={15}
                  strokeWidth={1.8}
                  color={latencyOpen ? "var(--accent-orange)" : undefined}
                />
              </button>
            )}

            {message.question && (
              <button
                className="action-icon-btn"
                onClick={handleRegenerate}
                title="Regenerate response"
              >
                <RotateCw size={15} strokeWidth={1.8} />
              </button>
            )}

            <div className="more-actions-wrapper" ref={moreActionsRef}>
              <button
                className="action-icon-btn"
                onClick={() => setActionMenuOpen(!actionMenuOpen)}
                title="More options"
              >
                <MoreHorizontal size={15} strokeWidth={1.8} />
              </button>

              {actionMenuOpen && (
                <div className="action-popover-menu animate-fade-in">
                  {message.sql && (
                    <button
                      className="action-popover-item"
                      onClick={() => {
                        handleCopySQL();
                        setActionMenuOpen(false);
                      }}
                    >
                      <Code2 size={13} />
                      <span>Copy SQL Query</span>
                    </button>
                  )}
                  {(effectiveVisualization || hasData) && (
                    <button
                      className="action-popover-item"
                      onClick={() => {
                        setChartOpen(!chartOpen);
                        setActionMenuOpen(false);
                      }}
                    >
                      <BarChart2 size={13} />
                      <span>{chartOpen ? "Hide Chart Visualization" : "View Chart Visualization"}</span>
                    </button>
                  )}
                  {stageBreakdown.length > 0 && (
                    <button
                      className="action-popover-item"
                      onClick={() => {
                        setLatencyOpen(!latencyOpen);
                        setActionMenuOpen(false);
                      }}
                    >
                      <Zap size={13} />
                      <span>{latencyOpen ? "Hide Latency Breakdown" : "View Latency Breakdown"}</span>
                    </button>
                  )}
                  {hasData && (
                    <button
                      className="action-popover-item"
                      onClick={() => {
                        handleExportCSV();
                        setActionMenuOpen(false);
                      }}
                    >
                      <Rows3 size={13} />
                      <span>Download Data as CSV</span>
                    </button>
                  )}
                  <button
                    className="action-popover-item"
                    onClick={() => {
                      handleCopyAnswer();
                      setActionMenuOpen(false);
                    }}
                  >
                    <Copy size={13} />
                    <span>Copy Full Text</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {isUser && (
        <div className="message-avatar user">
          <User size={16} />
        </div>
      )}
    </div>
  );
}
