import React, { useEffect, useState } from "react";
import TopNav from "./components/TopNav";
import LoginPage from "./components/LoginPage";
import Overview from "./pages/Overview";
import Plan from "./pages/Plan";
import LiveCampaigns from "./pages/LiveCampaigns";
import History from "./pages/History";
import Businesses from "./pages/Businesses";
import BusinessDetail from "./pages/BusinessDetail";
import CampaignDetail from "./pages/CampaignDetail";
import Alerts from "./pages/Alerts";
import Settings from "./pages/Settings";
import Agent from "./pages/Agent";
import { useHashRoute, parseRoute } from "./router";
import { api } from "./api";

const PAGE_META = {
  overview: {
    title: "Overview",
    subtitle: "Where every campaign stands right now, and what the agent has done most recently.",
  },
  plan: {
    title: "Plan a campaign",
    subtitle: "Recommend where to spend — physical placements and Meta/TikTok alike — before anything goes live.",
  },
  campaigns: {
    title: "Live campaigns",
    subtitle: "Ticks on its own every few seconds via the backend scheduler — drag a slider to force a scenario.",
  },
  businesses: {
    title: "Businesses",
    subtitle: "Every business on the platform and what's currently running for them.",
  },
  alerts: {
    title: "Alerts",
    subtitle: "Everything that needs a human right now — held-for-approval boosts and paused campaigns.",
  },
  settings: {
    title: "Settings",
    subtitle: "Tune how sensitive the agent's decisions are, per business.",
  },
  agent: {
    title: "Ask the agent",
    subtitle: "Describe what you want in plain language — it proposes the exact actions, you confirm before anything runs.",
  },
  history: {
    title: "Decision history",
    subtitle: "The full audit trail of every automated action the agent has taken.",
  },
};

export default function App() {
  // Dark is the designed default here, not a preference the user has to
  // find -- :root in styles.css IS the dark theme, so the attribute only
  // needs setting when switching to light.
  const [theme, setTheme] = useState("dark");
  const [refreshSignal, setRefreshSignal] = useState(0);
  const [backendOk, setBackendOk] = useState(true);
  const [route, navigate] = useHashRoute("overview");
  const [user, setUser] = useState(undefined); // undefined = still checking, null = logged out
  const [authError, setAuthError] = useState(false);

  useEffect(() => {
    api.me().then(setUser).catch(() => setUser(null));
  }, []);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
  }

  async function handleLogout() {
    await api.logout().catch(() => {});
    setUser(null);
    navigate("overview");
  }

  if (user === undefined) return null; // brief auth check on load
  if (!user) {
    return (
      <LoginPage
        onLoggedIn={(u) => { setUser(u); setAuthError(false); }}
      />
    );
  }

  const [base, param] = parseRoute(route);
  const isDetailRoute = !!param;
  const meta = PAGE_META[base] || PAGE_META.overview;
  const bump = () => setRefreshSignal((n) => n + 1);

  // Guard admin-only pages against a client hitting the URL directly.
  const adminOnlyBase = base === "plan" || base === "settings" || (base === "businesses" && !param);
  if (user.role !== "admin" && adminOnlyBase) {
    if (base === "businesses") {
      // A client has exactly one business — send them straight there.
      navigate(`businesses/${user.business_id}`);
    } else {
      navigate("overview");
    }
    return null;
  }

  return (
    <div className="shell">
      <TopNav
        route={base}
        onNavigate={navigate}
        backendOk={backendOk}
        user={user}
        onLogout={handleLogout}
        theme={theme}
        onToggleTheme={toggleTheme}
      />
      <main className="page-body">
        {!isDetailRoute && (
          <div className="page-head">
            <h1 className="page-title">{meta.title}</h1>
            {meta.subtitle && <p className="page-sub">{meta.subtitle}</p>}
          </div>
        )}

        {base === "overview" && <Overview user={user} onNavigate={navigate} refreshSignal={refreshSignal} setBackendOk={setBackendOk} />}
        {base === "plan" && <Plan onActivated={bump} setBackendOk={setBackendOk} />}
        {base === "campaigns" && !param && <LiveCampaigns onNavigate={navigate} refreshSignal={refreshSignal} setBackendOk={setBackendOk} />}
        {base === "campaigns" && param && <CampaignDetail campaignId={param} onNavigate={navigate} setBackendOk={setBackendOk} />}
        {base === "businesses" && !param && <Businesses onNavigate={navigate} setBackendOk={setBackendOk} />}
        {base === "businesses" && param && (
          <BusinessDetail
            businessId={param}
            onNavigate={navigate}
            backTo={user.role === "admin" ? "businesses" : "overview"}
            setBackendOk={setBackendOk}
          />
        )}
        {base === "history" && <History setBackendOk={setBackendOk} />}
        {base === "alerts" && <Alerts onNavigate={navigate} setBackendOk={setBackendOk} />}
        {base === "settings" && <Settings setBackendOk={setBackendOk} />}
        {base === "agent" && <Agent user={user} setBackendOk={setBackendOk} />}

        <footer className="app-footer">
          Prototype only — all data is simulated. Nothing here is a real ad platform, screen
          network, or live Jazz signal.
        </footer>
      </main>
    </div>
  );
}
