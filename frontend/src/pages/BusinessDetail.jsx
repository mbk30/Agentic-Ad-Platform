import React, { useEffect, useState } from "react";
import { FiArrowLeft, FiDownload } from "react-icons/fi";
import { api } from "../api";
import { BADGE, CHANNEL_LABEL } from "../constants";
import MixBar from "../components/charts/MixBar";
import { downloadCsv } from "../csv";

const POLL_MS = 5000;

export default function BusinessDetail({ businessId, onNavigate, backTo, setBackendOk }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  async function load() {
    try {
      const result = await api.businessDetail(businessId);
      setData(result);
      setError("");
      setBackendOk(true);
    } catch (e) {
      setError(e.message);
      setBackendOk(false);
    }
  }

  useEffect(() => {
    setData(null);
    load();
    const id = setInterval(load, POLL_MS);
    return () => clearInterval(id);
  }, [businessId]);

  if (error) return <div className="api-banner err">Couldn't reach the backend: {error}.</div>;
  if (!data) return null;

  const { business, campaigns } = data;
  const physicalSpend = campaigns.filter((c) => c.channel_type === "physical").reduce((s, c) => s + c.current_daily_budget, 0);
  const digitalSpend = campaigns.filter((c) => c.channel_type === "digital").reduce((s, c) => s + c.current_daily_budget, 0);

  return (
    <div>
      <button className="breadcrumb" onClick={() => onNavigate(backTo)}>
        <FiArrowLeft size={13} /> {backTo === "businesses" ? "All businesses" : "Overview"}
      </button>

      <div className="detail-header">
        <div>
          <div className="detail-title">{business.name}</div>
          <div className="detail-sub">
            {business.cities.join(", ")} &middot; targeting {business.target_tags.join(", ")} &middot; Rs {business.daily_budget.toLocaleString()}/day baseline budget
          </div>
        </div>
      </div>

      <div className="detail-grid">
        <div className="card" style={{ padding: "18px 20px" }}>
          <div className="section-title" style={{ marginBottom: 2 }}>Spend by channel type</div>
          <div className="section-sub">Physical vs. digital, of what's currently authorized.</div>
          <div style={{ marginTop: 14 }}>
            <MixBar
              segments={[
                { label: "Digital", value: digitalSpend, colorClass: "digital" },
                { label: "Physical", value: physicalSpend, colorClass: "physical" },
              ]}
              formatValue={(v) => `Rs ${v.toLocaleString()}`}
            />
          </div>
        </div>

        {business.target_demographic && (
          <div className="card" style={{ padding: "18px 20px" }}>
            <div className="section-title" style={{ marginBottom: 2 }}>Target audience</div>
            <div className="section-sub">
              Who campaigns for this business are planned and targeted against — digital channels target this
              directly; physical locations are scored against it as a fit estimate.
            </div>
            <div style={{ marginTop: 4, fontSize: 13, color: "var(--text-secondary)", lineHeight: 1.7 }}>
              <div><strong style={{ color: "var(--text-primary)" }}>Ages {business.target_demographic.age_min}-{business.target_demographic.age_max}</strong> &middot; {business.target_demographic.primary_segment}</div>
              <div>Interest tags: {business.target_tags.length ? business.target_tags.join(", ") : "none set"}</div>
            </div>
          </div>
        )}
      </div>

      <div className="card" style={{ padding: "20px 24px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
          <div className="section-title">Campaigns ({campaigns.length})</div>
          <button
            className="btn ghost"
            disabled={!campaigns.length}
            onClick={() => downloadCsv(`${business.business_id}-campaigns.csv`, campaigns, [
              { label: "Campaign ID", value: (c) => c.campaign_id },
              { label: "Channel", value: (c) => c.channel_name },
              { label: "Channel type", value: (c) => c.channel_type },
              { label: "Live value", value: (c) => c.live_value },
              { label: "Baseline", value: (c) => c.baseline_value },
              { label: "Daily budget", value: (c) => c.current_daily_budget },
              { label: "Status", value: (c) => c.decision.budget_action },
            ])}
          >
            <FiDownload size={14} /> Export CSV
          </button>
        </div>
        {campaigns.length ? campaigns.map((c) => {
          const chan = CHANNEL_LABEL[c.channel_type];
          const badge = BADGE[c.decision.budget_action] || BADGE.no_change;
          return (
            <div className="campaign-list-row" key={c.campaign_id} onClick={() => onNavigate(`campaigns/${c.campaign_id}`)}>
              <div>
                <div className="campaign-list-name">
                  {c.channel_name}
                  <span className={`channel-pill ${c.channel_type}`}>{c.channel_type}</span>
                </div>
                <div className="campaign-list-meta">
                  {chan.format(c.live_value)} {chan.compare === "normal" ? "vs" : "vs"} {chan.format(c.baseline_value)} {chan.compare} &middot; Rs {c.current_daily_budget.toLocaleString()}/day
                </div>
              </div>
              <span className={`badge ${badge.cls}`}>{badge.icon} {badge.label}</span>
            </div>
          );
        }) : (
          <div className="empty-state">No campaigns running for this business yet.</div>
        )}
      </div>
    </div>
  );
}
