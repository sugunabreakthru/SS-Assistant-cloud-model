import React, { useState, useMemo, useRef, useEffect } from "react";
import {
  Home,
  BarChart2,
  Plus,
  Search,
  MessageSquareMore,
  MoreVertical,
  ChevronDown,
  ChevronRight,
  Edit2,
  Trash2,
  Download,
  PanelLeftClose,
  Check,
  X,
} from "lucide-react";
import SakthiLogo from "./SakthiLogo";

function getSessionTimestamp(session) {
  const candidates = [
    session?.updatedAt,
    session?.updated_at,
    session?.createdAt,
    session?.created_at,
  ];
  for (const val of candidates) {
    if (typeof val === "number" && !Number.isNaN(val)) return val;
    if (typeof val === "string" && val.trim()) {
      const parsed = Date.parse(val);
      if (!Number.isNaN(parsed)) return parsed;
    }
  }
  const msgs = session?.messages;
  if (Array.isArray(msgs) && msgs.length > 0) {
    const lastTs = msgs[msgs.length - 1]?.timestamp;
    if (lastTs) {
      const parsed = Date.parse(lastTs);
      if (!Number.isNaN(parsed)) return parsed;
    }
  }
  return null;
}

function groupSessionsByDate(sessions) {
  const now = new Date();
  const startOfToday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate()
  ).getTime();
  const startOfYesterday = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() - 1
  ).getTime();
  const startOf7DaysAgo = new Date(
    now.getFullYear(),
    now.getMonth(),
    now.getDate() - 7
  ).getTime();

  const buckets = {
    today: [],
    yesterday: [],
    previous7Days: [],
    older: [],
  };

  const withTs = sessions.map((s) => ({
    session: s,
    ts: getSessionTimestamp(s),
  }));

  withTs.sort((a, b) => (b.ts || 0) - (a.ts || 0));

  for (const { session, ts } of withTs) {
    if (!ts) {
      buckets.older.push(session);
    } else if (ts >= startOfToday) {
      buckets.today.push(session);
    } else if (ts >= startOfYesterday) {
      buckets.yesterday.push(session);
    } else if (ts >= startOf7DaysAgo) {
      buckets.previous7Days.push(session);
    } else {
      buckets.older.push(session);
    }
  }

  return [
    { key: "today", label: "Today", items: buckets.today },
    { key: "yesterday", label: "Yesterday", items: buckets.yesterday },
    { key: "previous7Days", label: "Previous 7 Days", items: buckets.previous7Days },
    { key: "older", label: "Older", items: buckets.older },
  ].filter((g) => g.items.length > 0);
}

export default function Sidebar({
  isOpen,
  onToggleSidebar,
  sessions = [],
  currentSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
  onRenameSession,
  activeView = "dashboard",
  onSelectView,
  user,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [editingSessionId, setEditingSessionId] = useState(null);
  const [editingTitle, setEditingTitle] = useState("");
  const [collapsedGroups, setCollapsedGroups] = useState({});
  const [openMenu, setOpenMenu] = useState(null); // { sessionId, top, bottom, left, openUp }
  const [focusSearchOnExpand, setFocusSearchOnExpand] = useState(false);

  const searchInputRef = useRef(null);
  const menuRef = useRef(null);

  // Focus search input when expanded via rail search button
  useEffect(() => {
    if (isOpen && focusSearchOnExpand) {
      setTimeout(() => {
        searchInputRef.current?.focus();
      }, 40);
      setFocusSearchOnExpand(false);
    }
  }, [isOpen, focusSearchOnExpand]);

  // Close context menu on outside click or Escape key
  useEffect(() => {
    if (!openMenu) return;

    const handleMouseDown = (e) => {
      if (menuRef.current && menuRef.current.contains(e.target)) return;
      if (e.target.closest?.(".chat-more-btn")) return;
      setOpenMenu(null);
    };

    const handleKeyDown = (e) => {
      if (e.key === "Escape") {
        setOpenMenu(null);
      }
    };

    document.addEventListener("mousedown", handleMouseDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleMouseDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [openMenu]);

  // Compute initials for avatar
  const userInitials = user?.name
    ? user.name
        .split(/\s+/)
        .filter(Boolean)
        .map((w) => w[0])
        .slice(0, 2)
        .join("")
        .toUpperCase()
    : "SG";

  // Filter sessions by search query
  const filteredSessions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter((s) =>
      (s.title || "New Chat").toLowerCase().includes(q)
    );
  }, [sessions, searchQuery]);

  // Group filtered sessions by date buckets
  const groupedSessions = useMemo(
    () => groupSessionsByDate(filteredSessions),
    [filteredSessions]
  );

  const toggleGroup = (key) => {
    setCollapsedGroups((prev) => ({
      ...prev,
      [key]: !prev[key],
    }));
  };

  const toggleItemMenu = (sessionId, e) => {
    e.stopPropagation();
    if (openMenu?.sessionId === sessionId) {
      setOpenMenu(null);
      return;
    }

    const rect = e.currentTarget.getBoundingClientRect();
    const menuWidth = 148;
    const menuHeight = 124;
    const openUp = rect.bottom + menuHeight + 12 > window.innerHeight;
    const left = Math.min(
      Math.max(8, rect.right - menuWidth),
      window.innerWidth - menuWidth - 8
    );

    setOpenMenu({
      sessionId,
      left,
      top: openUp ? undefined : rect.bottom + 4,
      bottom: openUp ? window.innerHeight - rect.top + 4 : undefined,
    });
  };

  const startRenaming = (session, e) => {
    e?.stopPropagation();
    setOpenMenu(null);
    setEditingSessionId(session.id);
    setEditingTitle(session.title || "New Chat");
  };

  const saveRenaming = (sessionId, e) => {
    e?.stopPropagation();
    if (editingTitle.trim() && onRenameSession) {
      onRenameSession(sessionId, editingTitle.trim());
    }
    setEditingSessionId(null);
  };

  const cancelRenaming = (e) => {
    e?.stopPropagation();
    setEditingSessionId(null);
  };

  const exportSession = (session, e) => {
    e?.stopPropagation();
    setOpenMenu(null);
    const chatText = (session.messages || [])
      .map(
        (m) =>
          `[${m.role === "user" ? "USER" : "ASSISTANT"} - ${new Date(
            m.timestamp || Date.now()
          ).toLocaleString()}]\n${m.content}\n${
            m.sql ? `SQL: ${m.sql}\n` : ""
          }`
      )
      .join("\n---\n\n");

    const blob = new Blob([chatText], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${(session.title || "chat")
      .replace(/[^a-zA-Z0-9_-]/g, "_")
      .slice(0, 30)}.txt`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const handleNavClick = (view) => {
    setOpenMenu(null);
    if (onSelectView) {
      onSelectView(view);
    }
  };

  const handleNewChatClick = () => {
    setOpenMenu(null);
    if (onNewChat) onNewChat();
    if (onSelectView) onSelectView("chat");
  };

  const handleSelectSessionClick = (sessionId) => {
    setOpenMenu(null);
    if (onSelectSession) onSelectSession(sessionId);
    if (onSelectView) onSelectView("chat");
  };

  const menuSession = openMenu
    ? sessions.find((s) => s.id === openMenu.sessionId)
    : null;

  // Collapsed Sidebar (Icon Rail)
  if (!isOpen) {
    return (
      <aside className="sidebar-rail animate-fade-in">
        <div className="rail-top">
          <button
            type="button"
            className="rail-logo-btn"
            onClick={onToggleSidebar}
            title="Expand Sidebar"
          >
            <div className="rail-logo-box">
              <SakthiLogo size={22} />
            </div>
          </button>

          <button
            type="button"
            className={`rail-action-btn ${activeView === "dashboard" ? "active" : ""}`}
            onClick={() => handleNavClick("dashboard")}
            title="Dashboard"
          >
            <Home size={18} />
          </button>

          <button
            type="button"
            className={`rail-action-btn ${activeView === "analytics" ? "active" : ""}`}
            onClick={() => handleNavClick("analytics")}
            title="Performance Analytics"
          >
            <BarChart2 size={18} />
          </button>

          <div className="rail-divider" />

          <button
            type="button"
            className="rail-action-btn primary"
            onClick={handleNewChatClick}
            title="New Chat"
          >
            <Plus size={18} />
          </button>

          <button
            type="button"
            className="rail-action-btn"
            onClick={() => {
              setFocusSearchOnExpand(true);
              if (onToggleSidebar) onToggleSidebar();
            }}
            title="Search Conversations"
          >
            <Search size={18} />
          </button>
        </div>

        <div className="rail-bottom">
          <div className="rail-user-avatar" title={user?.name || "Admin User"}>
            <span>{userInitials}</span>
          </div>
        </div>
      </aside>
    );
  }

  // Full Expanded Sidebar
  return (
    <aside className="sidebar full animate-fade-in">
      {/* 1. Top Brand Header */}
      <div className="sidebar-header-row">
        <div className="sidebar-brand-group">
          <div className="sidebar-logo-container">
            <SakthiLogo size={24} />
          </div>
          <div className="sidebar-brand-text">
            <span className="brand-name">Sakthi Sugars</span>
            <span className="brand-badge-text">AI ASSISTANT</span>
          </div>
        </div>

        <button
          type="button"
          className="sidebar-toggle-btn"
          onClick={onToggleSidebar}
          title="Collapse Sidebar"
        >
          <PanelLeftClose size={16} />
        </button>
      </div>

      {/* 2. Top Navigation: Dashboard & Analytics */}
      <nav className="sidebar-nav-section" aria-label="Primary Navigation">
        <button
          type="button"
          className={`sidebar-nav-item ${activeView === "dashboard" ? "active" : ""}`}
          onClick={() => handleNavClick("dashboard")}
        >
          <Home size={16} className="sidebar-nav-icon" />
          <span>Dashboard</span>
        </button>

        <button
          type="button"
          className={`sidebar-nav-item ${activeView === "analytics" ? "active" : ""}`}
          onClick={() => handleNavClick("analytics")}
        >
          <BarChart2 size={16} className="sidebar-nav-icon" />
          <span>Performance Analytics</span>
        </button>
      </nav>

      {/* Subtle Divider */}
      <div className="sidebar-section-divider" />

      {/* 3. Primary + New Chat Button */}
      <div className="sidebar-action-wrap">
        <button
          type="button"
          className="new-chat-pill-btn"
          onClick={handleNewChatClick}
          title="Start a new chat"
        >
          <Plus size={16} />
          <span>New Chat</span>
        </button>
      </div>

      {/* 4. Chat History Section (Always Visible, Searchable & Date-Grouped) */}
      <div className="sidebar-history-container">
        <div className="sidebar-history-heading">Chat History</div>

        <div className="sidebar-search-box">
          <Search size={14} className="search-icon" />
          <input
            ref={searchInputRef}
            type="text"
            placeholder="Search conversations..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          {searchQuery && (
            <button
              type="button"
              className="search-clear-btn"
              onClick={() => setSearchQuery("")}
              title="Clear search"
            >
              <X size={12} />
            </button>
          )}
        </div>

        <div
          className="history-scroll-area"
          onScroll={() => {
            if (openMenu) setOpenMenu(null);
          }}
        >
          {groupedSessions.length === 0 ? (
            <div className="history-empty-state">
              {searchQuery.trim()
                ? "No matching conversations"
                : "No conversations yet"}
            </div>
          ) : (
            groupedSessions.map((group) => {
              const isSearching = searchQuery.trim().length > 0;
              const isCollapsed = !isSearching && Boolean(collapsedGroups[group.key]);

              return (
                <div key={group.key} className="history-date-group">
                  <button
                    type="button"
                    className="history-group-header-btn"
                    onClick={() => toggleGroup(group.key)}
                    aria-expanded={!isCollapsed}
                  >
                    <span className="history-group-header-left">
                      {isCollapsed ? (
                        <ChevronRight size={13} className="history-group-chevron" />
                      ) : (
                        <ChevronDown size={13} className="history-group-chevron" />
                      )}
                      <span className="history-group-label">
                        {group.label} ({group.items.length})
                      </span>
                    </span>
                  </button>

                  {!isCollapsed && (
                    <div className="history-group-items">
                      {group.items.map((session) => {
                        const isSelected =
                          session.id === currentSessionId && activeView === "chat";
                        const isEditing = editingSessionId === session.id;
                        const isMenuOpen = openMenu?.sessionId === session.id;

                        return (
                          <div
                            key={session.id}
                            className={`history-chat-item ${isSelected ? "selected" : ""} ${
                              isMenuOpen ? "menu-open" : ""
                            }`}
                            onClick={() => handleSelectSessionClick(session.id)}
                          >
                            <MessageSquareMore size={15} className="chat-item-icon" />

                            {isEditing ? (
                              <div
                                className="rename-input-wrapper"
                                onClick={(e) => e.stopPropagation()}
                              >
                                <input
                                  type="text"
                                  value={editingTitle}
                                  onChange={(e) => setEditingTitle(e.target.value)}
                                  onKeyDown={(e) => {
                                    if (e.key === "Enter") saveRenaming(session.id, e);
                                    if (e.key === "Escape") cancelRenaming(e);
                                  }}
                                  autoFocus
                                />
                                <button
                                  type="button"
                                  className="rename-action-btn check"
                                  onClick={(e) => saveRenaming(session.id, e)}
                                  title="Save"
                                >
                                  <Check size={12} />
                                </button>
                                <button
                                  type="button"
                                  className="rename-action-btn close"
                                  onClick={cancelRenaming}
                                  title="Cancel"
                                >
                                  <X size={12} />
                                </button>
                              </div>
                            ) : (
                              <>
                                <span
                                  className="chat-item-title"
                                  title={session.title || "New Chat"}
                                >
                                  {session.title || "New Chat"}
                                </span>

                                <button
                                  type="button"
                                  className={`chat-more-btn ${isMenuOpen ? "open" : ""}`}
                                  onClick={(e) => toggleItemMenu(session.id, e)}
                                  title="Conversation options"
                                  aria-label="Conversation options"
                                >
                                  <MoreVertical size={14} />
                                </button>
                              </>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Floating Fixed Context Menu for Chat Row (Rename, Export, Delete) */}
      {openMenu && menuSession && (
        <div
          ref={menuRef}
          className="chat-context-menu animate-fade-in"
          style={{
            left: `${openMenu.left}px`,
            ...(openMenu.top !== undefined ? { top: `${openMenu.top}px` } : {}),
            ...(openMenu.bottom !== undefined ? { bottom: `${openMenu.bottom}px` } : {}),
          }}
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            className="chat-context-menu-item"
            onClick={(e) => startRenaming(menuSession, e)}
          >
            <Edit2 size={13} />
            <span>Rename</span>
          </button>

          <button
            type="button"
            className="chat-context-menu-item"
            onClick={(e) => exportSession(menuSession, e)}
          >
            <Download size={13} />
            <span>Download</span>
          </button>

          <div className="chat-context-menu-divider" />

          <button
            type="button"
            className="chat-context-menu-item danger"
            onClick={(e) => {
              e.stopPropagation();
              setOpenMenu(null);
              if (onDeleteSession) onDeleteSession(menuSession.id);
            }}
          >
            <Trash2 size={13} />
            <span>Delete</span>
          </button>
        </div>
      )}

      {/* 5. Footer Profile */}
      <div className="sidebar-footer-profile">
        <div className="footer-avatar">
          <span>{userInitials}</span>
        </div>
        <div className="footer-user-info">
          <div className="user-title">{user?.name || "Admin User"}</div>
          <div className="user-powered-by">Powered by breakthru.ai</div>
        </div>
      </div>
    </aside>
  );
}
