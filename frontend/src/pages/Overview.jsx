import React, { useEffect, useState } from "react";
import { FiLayers, FiDollarSign, FiArrowRight, FiTarget } from "react-icons/fi";
import { api } from "../api";
import { BADGE, EFFICIENCY_LABEL } from "../constants";
import MixBar from "../components/charts/MixBar";
import AgentPanel from "../components/AgentPanel";

const POLL_MS = 6000;

export default function Overview({ user, onNavigate, refreshSignal, setBackendOk }) {
  const [summary, setSummary] = useState(null);
  const [recent, setRecent] = useState([]);
  const [error, setError] = useState("");

  async function load() {
    try {
      const [s, d] = await Promise.all([api.summary(), api.allDecisions(6)]);
      setSummary(s);
      setRecent(d);
      setError("");
      setBackendOk(true);
    } catch (e) {
      setError(e.message);
      setBackendOk(false);
    }
  }

  useEffect(() => {
    load();
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, []);

  useEffect(() => { load(); }, [refreshSignal]);

  if (error) {
    return <div className="api-banner err">Couldn't reach the backend: {error}. Is <code>python3 run.py</code> running?</div>;
  }
  if (!summary) return null;

  return (
    <>
      <div className="kpi-row">
        <div className="kpi-tile">
          <div className="kpi-label"><FiLayers size={13} /> Active campaigns</div>
          <div className="kpi-value">{summary.campaign_count}</div>
          <div className="kpi-sub">{summary.physical_count} physical &middot; {summary.digital_count} digital</div>
        </div>
        <div className="kpi-tile">
          <div className="kpi-label"><FiDollarSign size={13} /> Authorized daily spend</div>
          <div className="kpi-value">Rs {summary.total_daily_budget.toLocaleString()}</div>
          <div className="kpi-sub">across all active campaigns</div>
        </div>
        {(() => {
          const roll = summary.efficiency_rollup;
          const eff = EFFICIENCY_LABEL[roll?.status] || EFFICIENCY_LABEL.warming_up;
          return (
            <div className="kpi-tile kpi-wide">
              <div className="kpi-label"><FiTarget size={13} /> Is the budget working?</div>
              <div className={`kpi-value eff-value ${eff.cls}`}>
                <span className="eff-arrow">{eff.icon}</span>{roll?.headline || "Warming up"}
              </div>
              <div className="kpi-sub">
                {roll?.measured ? (
                  <>Cost per impression / interaction, across {roll.measured} campaign{roll.measured === 1 ? "" : "s"}
                    {" — "}<strong>{roll.improving}</strong> cheaper,{" "}
                    <strong>{roll.steady}</strong> steady,{" "}
                    <strong>{roll.worsening}</strong> pricier.{" "}
                    {roll.worsening > 0 && (
                      <button className="instruction-toggle" style={{ padding: 0 }} onClick={() => onNavigate("alerts")}>
                        See which →
                      </button>
                    )}
                  </>
                ) : "Needs a few more automated checks before there's a trend to read."}
              </div>
            </div>
          );
        })()}
      </div>

      <AgentPanel user={user} setBackendOk={setBackendOk} onNavigate={onNavigate} compact />

      {summary.campaign_count > 0 && (
        <div className="card" style={{ padding: "18px 24px", marginBottom: 24 }}>
          <div className="section-title" style={{ marginBottom: 2 }}>Spend by channel type</div>
          <div className="section-sub">Physical vs. digital, of what's currently authorized across every business.</div>
          <div style={{ marginTop: 14, maxWidth: 420 }}>
            <MixBar
              segments={[
                { label: "Digital", value: summary.digital_daily_budget, colorClass: "digital" },
                { label: "Physical", value: summary.physical_daily_budget, colorClass: "physical" },
              ]}
              formatValue={(v) => `Rs ${v.toLocaleString()}`}
            />
          </div>
        </div>
      )}

      <div className="card" style={{ padding: "20px 24px", marginBottom: 24 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
          <div className="section-title" style={{ marginBottom: 2 }}>Recent activity</div>
          <button className="instruction-toggle" onClick={() => onNavigate("history")}>
            View full history <FiArrowRight size={11} style={{ verticalAlign: -1 }} />
          </button>
        </div>
        <div className="section-sub">The agent's most recent automated decisions, across every campaign.</div>

        {recent.length ? recent.map((r) => {
          const badge = BADGE[r.budget_action] || BADGE.no_change;
          return (
            <div
              key={r.id}
              className="plan-row link-title"
              style={{ alignItems: "center" }}
              onClick={() => onNavigate(`campaigns/${r.campaign_id}`)}
            >
              <div className="plan-row-main">
                <div className="plan-loc-name" style={{ fontSize: 13.5 }}>{r.channel_name}</div>
                <div className="plan-loc-meta">{r.business_name} &middot; {r.ts} UTC</div>
              </div>
              <span className={`badge ${badge.cls}`}>{badge.icon} {badge.label}</span>
            </div>
          );
        }) : (
          <div className="empty-state">No decisions logged yet.</div>
        )}
      </div>

      {summary.campaign_count === 0 && (
        <div className="card" style={{ padding: "22px 24px", textAlign: "center" }}>
          <div className="section-title">Nothing live yet</div>
          <div className="section-sub">Plan a campaign to see the agent start managing it.</div>
          <button className="btn" onClick={() => onNavigate("plan")}>Plan a campaign</button>
        </div>
      )}
    </>
  );
}
