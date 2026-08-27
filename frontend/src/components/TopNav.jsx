import React, { useEffect, useRef, useState } from "react";
import {
  FiGrid, FiTarget, FiActivity, FiClock, FiBriefcase, FiLogOut,
  FiAlertTriangle, FiSliders, FiZap, FiSun, FiMoon, FiChevronDown,
} from "react-icons/fi";

// Short labels on purpose -- eight items have to sit on one line without
// wrapping, which a sidebar never had to worry about.
const ADMIN_NAV = [
  { key: "overview", label: "Overview", icon: FiGrid },
  { key: "agent", label: "Agent", icon: FiZap },
  { key: "plan", label: "Plan", icon: FiTarget },
  { key: "campaigns", label: "Campaigns", icon: FiActivity },
  { key: "businesses", label: "Businesses", icon: FiBriefcase },
  { key: "alerts", label: "Alerts", icon: FiAlertTriangle },
  { key: "history", label: "History", icon: FiClock },
  { key: "settings", label: "Settings", icon: FiSliders },
];

const CLIENT_NAV = [
  { key: "overview", label: "Overview", icon: FiGrid },
  { key: "agent", label: "Agent", icon: FiZap },
  { key: "campaigns", label: "Campaigns", icon: FiActivity },
  { key: "alerts", label: "Alerts", icon: FiAlertTriangle },
  { key: "history", label: "History", icon: FiClock },
];

function initials(name) {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || name[0].toUpperCase();
}

export default function TopNav({ route, onNavigate, backendOk, user, onLogout, theme, onToggleTheme }) {
  const items = user.role === "admin" ? ADMIN_NAV : CLIENT_NAV;
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  // Close the user menu on any outside click -- without this the menu stays
  // stuck open when you click straight through to something else.
  useEffect(() => {
    if (!menuOpen) return;
    function onDocClick(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [menuOpen]);

  return (
    <header className="topnav">
      <div className="topnav-inner">
        <button className="topnav-brand" onClick={() => onNavigate("overview")}>
          <span className="brand-mark">AA</span>
          <span className="brand-text">
            <span className="brand-title">Ad Activation</span>
            <span className="brand-sub">Agentic &middot; Teknosys</span>
          </span>
        </button>

        <nav className="topnav-links">
          {items.map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              className={`topnav-link ${route === key ? "active" : ""}`}
              onClick={() => onNavigate(key)}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </nav>

        <div className="topnav-right">
          <span className={`conn-dot ${backendOk ? "ok" : "err"}`} title={backendOk ? "Backend connected" : "Backend unreachable"} />
          <button className="icon-btn" onClick={onToggleTheme} title="Toggle theme">
            {theme === "light" ? <FiMoon size={15} /> : <FiSun size={15} />}
          </button>

          <div className="user-menu-wrap" ref={menuRef}>
            <button className="user-trigger" onClick={() => setMenuOpen((v) => !v)}>
              <span className="user-avatar">{initials(user.display_name)}</span>
              <FiChevronDown size={13} className="user-chevron" />
            </button>
            {menuOpen && (
              <div className="user-menu">
                <div className="user-menu-head">
                  <div className="user-menu-name">{user.display_name}</div>
                  <div className="user-menu-role">
                    {user.role === "admin" ? "Admin — every business" : "Client login"}
                  </div>
                </div>
                <div className="user-menu-status">
                  <span className={`conn-dot ${backendOk ? "ok" : "err"}`} />
                  {backendOk ? "Backend connected" : "Backend unreachable"}
                </div>
                <button className="user-menu-item" onClick={onLogout}>
                  <FiLogOut size={14} /> Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
