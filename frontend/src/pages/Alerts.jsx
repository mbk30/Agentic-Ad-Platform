import React, { useEffect, useState } from "react";
import { FiCheckCircle, FiXCircle, FiAlertTriangle, FiPauseCircle, FiTrendingDown } from "react-icons/fi";
import { api } from "../api";
import { CHANNEL_LABEL, DIAGNOSIS_LABEL } from "../constants";

const POLL_MS = 5000;

export default function Alerts({ onNavigate, setBackendOk }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState({});

  async function load() {
    try {
      const data = await api.alerts();
      setItems(data);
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

  async function review(campaignId, action) {
    setBusy((prev) => ({ ...prev, [campaignId]: action }));
    try {
      await api.reviewCampaign(campaignId, action);
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy((prev) => ({ ...prev, [campaignId]: null }));
    }
  }

  if (error) return <div className="api-banner err">Couldn't reach the backend: {error}.</div>;

  const blocked = items.filter((i) => i.decision.budget_action === "boost_blocked");
  const paused = items.filter((i) => i.decision.budget_action === "pause");
  const diminishing = items.filter((i) => i.diagnosis);

  return (
    <div>
      {blocked.length > 0 && (
        <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
          <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <FiAlertTriangle color="var(--status-warning)" /> Held for approval ({blocked.length})
          </div>
          <div className="section-sub">
            The governor wants to boost these beyond their current ceiling. Approve raises the ceiling and lets
            it through immediately; reject logs that a human reviewed it and chose not to, without changing the budget.
          </div>
          {blocked.map((c) => {
            const chan = CHANNEL_LABEL[c.channel_type];
            const isBusy = !!busy[c.campaign_id];
            return (
              <div className="alert-row" key={c.campaign_id}>
                <div>
                  <div className="campaign-list-name link-title" onClick={() => onNavigate(`campaigns/${c.campaign_id}`)}>
                    {c.channel_name}
                    <span className={`channel-pill ${c.channel_type}`}>{c.channel_type}</span>
                  </div>
                  <div className="campaign-list-meta">{c.business_name} &middot; {c.decision.budget_note}</div>
                  <div className="campaign-list-meta">
                    {chan.format(c.live_value)} vs {chan.format(c.baseline_value)} {chan.compare} &middot;{" "}
                    proposed Rs {c.decision.proposed_budget.toLocaleString()}/day (ceiling Rs {c.max_daily_budget.toLocaleString()})
                  </div>
                </div>
                <div className="alert-actions">
                  <button className="btn secondary" disabled={isBusy} onClick={() => review(c.campaign_id, "approve")}>
                    <FiCheckCircle size={14} /> {busy[c.campaign_id] === "approve" ? "Approving…" : "Approve"}
                  </button>
                  <button className="btn ghost" disabled={isBusy} onClick={() => review(c.campaign_id, "reject")}>
                    <FiXCircle size={14} /> {busy[c.campaign_id] === "reject" ? "Rejecting…" : "Reject"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="card" style={{ padding: "20px 24px" }}>
        <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <FiPauseCircle color="var(--status-serious)" /> Paused ({paused.length})
        </div>
        <div className="section-sub">
          Interactions or impressions collapsed far enough below normal that the agent paused spend rather than
          spend into nothing. These resume automatically once the signal recovers.
        </div>
        {paused.length ? paused.map((c) => (
          <div className="campaign-list-row" key={c.campaign_id} onClick={() => onNavigate(`campaigns/${c.campaign_id}`)}>
            <div>
              <div className="campaign-list-name">
                {c.channel_name}
                <span className={`channel-pill ${c.channel_type}`}>{c.channel_type}</span>
              </div>
              <div className="campaign-list-meta">{c.business_name} &middot; {c.decision.budget_note}</div>
            </div>
          </div>
        )) : <div className="empty-state">Nothing paused right now.</div>}
      </div>

      {diminishing.length > 0 && (
        <div className="card" style={{ padding: "20px 24px", marginTop: 20 }}>
          <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <FiTrendingDown color="var(--status-warning)" /> Diminishing returns ({diminishing.length})
          </div>
          <div className="section-sub">
            Budget has been rising on these without a matching lift in interactions or impressions -- still running
            fine tick-by-tick, but quietly buying less for more.
          </div>
          {diminishing.map((c) => (
            <div
              className="campaign-list-row"
              key={c.campaign_id}
              onClick={() => onNavigate(`campaigns/${c.campaign_id}`)}
            >
              <div>
                <div className="campaign-list-name">
                  {c.channel_name}
                  <span className={`channel-pill ${c.channel_type}`}>{c.channel_type}</span>
                </div>
                <div className="campaign-list-meta">{c.business_name} &middot; {DIAGNOSIS_LABEL[c.diagnosis.cause]}</div>
                <div className="campaign-list-meta">
                  Budget +{c.diagnosis.budget_change_pct}% over last {c.diagnosis.window_ticks} checks &middot;{" "}
                  {c.diagnosis.metric || "signal"} {c.diagnosis.signal_change_pct > 0 ? "+" : ""}{c.diagnosis.signal_change_pct}%
                  {c.diagnosis.cost_per_unit_change_pct != null && (
                    <> &middot; cost/{c.diagnosis.metric === "impressions" ? "impression" : "interaction"}{" "}
                      {c.diagnosis.cost_per_unit_change_pct > 0 ? "+" : ""}{c.diagnosis.cost_per_unit_change_pct}%</>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {!blocked.length && !paused.length && !diminishing.length && (
        <div className="card" style={{ padding: "36px 24px", textAlign: "center" }}>
          <FiCheckCircle size={26} color="var(--status-good)" />
          <div style={{ marginTop: 10, color: "var(--text-secondary)" }}>Nothing needs attention right now.</div>
        </div>
      )}
    </div>
  );
}
