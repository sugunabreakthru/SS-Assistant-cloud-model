import React, { useState, useRef, useEffect } from "react";
import { PanelLeft, Sun, Moon, User, Settings, LogOut } from "lucide-react";
import ShowChartsButton from "./charts/ShowChartsButton";

export default function Header({
  sidebarOpen,
  onToggleSidebar,
  theme = "light",
  onToggleTheme,
  centerTitle = "",
  leftSubtitle = "",
  hasChartableData = false,
  chartsVisible = false,
  onToggleCharts,
  isGeneratingCharts = false,
  chartCount = 0,
  user,
  onLogout,
  onOpenSettings,
}) {
  const [profileOpen, setProfileOpen] = useState(false);
  const profileRef = useRef(null);

  // Close profile dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const userInitials = user?.name
    ? user.name
        .split(/\s+/)
        .filter(Boolean)
        .map((w) => w[0])
        .slice(0, 2)
        .join("")
        .toUpperCase()
    : "AD";

  return (
    <header className="top-navbar-v2">
      <div className="top-nav-left-v2">
        {!sidebarOpen && (
          <button
            className="navbar-toggle-btn"
            onClick={onToggleSidebar}
            title="Open sidebar"
          >
            <PanelLeft size={18} />
          </button>
        )}
        {centerTitle && (
          <div className="navbar-titles">
            <h1 className="top-nav-center-title">{centerTitle}</h1>
            {leftSubtitle && (
              <p className="navbar-sub-title top-nav-left-subtitle">{leftSubtitle}</p>
            )}
          </div>
        )}
      </div>

      <div className="top-nav-right-v2">
        {onToggleCharts && hasChartableData && (
          <ShowChartsButton
            chartsVisible={chartsVisible}
            onToggleCharts={onToggleCharts}
            hasChartableData={hasChartableData}
            isGenerating={isGeneratingCharts}
            chartCount={chartCount}
          />
        )}

        {/* 1. Theme Toggle Pill (Matches Screenshot) */}
        <button
          className="header-nav-pill-btn"
          onClick={onToggleTheme}
          title={`Switch to ${theme === "dark" ? "Light" : "Dark"} Mode`}
          aria-label="Toggle Theme"
        >
          {theme === "dark" ? (
            <>
              <Sun size={14} className="nav-pill-icon" />
              <span>Light</span>
            </>
          ) : (
            <>
              <Moon size={14} className="nav-pill-icon" />
              <span>Dark</span>
            </>
          )}
        </button>

        {/* 3. Profile Pill Button & Dropdown (Matches Screenshot) */}
        <div className="header-profile-wrap" ref={profileRef}>
          <button
            className={`header-nav-pill-btn profile-pill ${profileOpen ? "open" : ""}`}
            onClick={() => setProfileOpen(!profileOpen)}
            title="User Profile"
          >
            <User size={14} className="nav-pill-icon" />
            <span>Profile</span>
          </button>

          {profileOpen && (
            <div className="header-profile-dropdown animate-fade-in">
              <div className="dropdown-user-header">
                <div className="dropdown-avatar">
                  <span>{userInitials}</span>
                </div>
                <div className="dropdown-user-details">
                  <div className="dropdown-user-name">{user?.name || "Admin User"}</div>
                  <div className="dropdown-user-email">{user?.email || "admin@sakthisugars.com"}</div>
                  <div className="dropdown-user-badge">{user?.role || "Enterprise Administrator"}</div>
                </div>
              </div>

              <div className="dropdown-divider" />

              {onOpenSettings && (
                <button
                  type="button"
                  className="dropdown-item"
                  onClick={() => {
                    setProfileOpen(false);
                    onOpenSettings();
                  }}
                >
                  <Settings size={14} />
                  <span>Settings</span>
                </button>
              )}

              {onLogout && (
                <button
                  type="button"
                  className="dropdown-item logout"
                  onClick={() => {
                    setProfileOpen(false);
                    onLogout();
                  }}
                >
                  <LogOut size={14} />
                  <span>Sign Out</span>
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
