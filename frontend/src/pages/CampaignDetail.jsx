import React, { useEffect, useState } from "react";
import { FiArrowLeft, FiDownload, FiTrendingDown, FiTarget, FiUsers } from "react-icons/fi";
import { api } from "../api";
import { BADGE, CHANNEL_LABEL, DIAGNOSIS_LABEL, EFFICIENCY_LABEL } from "../constants";
import TrendChart from "../components/charts/TrendChart";
import { downloadCsv } from "../csv";

const POLL_MS = 4000;

export default function CampaignDetail({ campaignId, onNavigate, setBackendOk }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [showInstruction, setShowInstruction] = useState(false);

  async function load() {
    try {
      const result = await api.campaignDetail(campaignId);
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
  }, [campaignId]);

  if (error) return <div className="api-banner err">Couldn't reach the backend: {error}.</div>;
  if (!data) return null;

  const chan = CHANNEL_LABEL[data.channel_type];
  const badge = BADGE[data.decision.budget_action] || BADGE.no_change;
  const isAutomated = data.instruction.execution_mode === "automated";

  const points = [...data.history].reverse().map((h) => ({
    ts: h.ts, value: h.live_value, baseline: h.baseline_value,
  }));

  return (
    <div>
      <button className="breadcrumb" onClick={() => onNavigate(`businesses/${data.business_id}`)}>
        <FiArrowLeft size={13} /> {data.business_name}
      </button>

      <div className="detail-header">
        <div>
          <div className="detail-title">
            {data.channel_name}
            <span className={`channel-pill ${data.channel_type}`}>{data.channel_type}</span>
          </div>
          <div className="detail-sub">{data.campaign_id} &middot; {data.business_name}</div>
        </div>
        <span className={`badge ${badge.cls}`} style={{ fontSize: 13 }}>{badge.icon} {badge.label}</span>
      </div>

      <div className="stats" style={{ marginBottom: 20 }}>
        <div className="stat-tile accent">
          <div className="stat-value">Rs {data.current_daily_budget.toLocaleString()}</div>
          <div className="stat-label">Authorized daily budget</div>
        </div>
        <div className="stat-tile">
          <div className="stat-value">{chan.format(data.live_value)}</div>
          <div className="stat-label">{chan.metric}</div>
        </div>
        <div className="stat-tile">
          <div className="stat-value">{chan.format(data.baseline_value)}</div>
          <div className="stat-label">{chan.compare[0].toUpperCase()}{chan.compare.slice(1)} baseline</div>
        </div>
        <div className="stat-tile">
          <div className="stat-value">{data.decision.deviation_pct > 0 ? "+" : ""}{data.decision.deviation_pct}%</div>
          <div className="stat-label">Deviation right now</div>
        </div>
      </div>

      <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
        <div className="section-title" style={{ marginBottom: 2 }}>{chan.metric} over time, vs. baseline</div>
        <div className="section-sub">Every point is a real automated check the scheduler ran, logged to the decisions table.</div>
        <div style={{ marginTop: 14 }}>
          <TrendChart points={points} formatValue={chan.format} />
        </div>
      </div>

      <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
        <div className="section-title">Latest automated decision</div>
        <div className="reason"><strong>Budget:</strong> {data.decision.budget_note}</div>
        <div className="reason">
          <strong>Creative:</strong>{" "}
          {data.decision.creative_action === "switched" ? `switched to '${data.decision.new_creative}' to match the higher-energy moment` : "no change"}
        </div>

        <div className="exec-mode-row">
          <span className={`exec-mode-pill ${isAutomated ? "automated" : "recommend"}`}>
            {isAutomated ? "Automated" : "Recommend only"}
          </span>
          <span className="exec-mode-detail">
            {isAutomated ? `sent directly to ${data.instruction.activation_partner}` : `brief prepared for ${data.instruction.activation_partner} to place`}
          </span>
        </div>
        <button className="instruction-toggle" onClick={() => setShowInstruction((v) => !v)}>
          {showInstruction ? "Hide" : "Show"} {isAutomated ? "API instruction" : "activation brief"}
        </button>
        {showInstruction && <div className="instruction">{JSON.stringify(data.instruction.payload, null, 2)}</div>}
        {showInstruction && data.data_source_note && <div className="privacy-note">{data.data_source_note}</div>}
      </div>

      {data.targeting?.demographic && (() => {
        const t = data.targeting;
        const d = t.demographic;
        const isDirect = t.mode === "direct";
        return (
          <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
            <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <FiUsers color="var(--accent)" /> Who this is aimed at
            </div>
            <div className="targeting-summary">
              <div className="targeting-summary-main">
                <strong>Ages {d.age_min}–{d.age_max}</strong>
                {d.genders && d.genders !== "all" && <> · <strong>{d.genders} only</strong></>}
                {t.fit && (
                  <span className={`fit-score ${t.fit.label}`}>{t.fit.fit_pct.toFixed(0)}% age fit</span>
                )}
              </div>
              <div className="targeting-summary-sub">{d.primary_segment}</div>
            </div>
            <div className="section-sub" style={{ margin: "12px 0 0" }}>
              {isDirect ? (
                <>Sent to {data.instruction.activation_partner} as real targeting parameters — open the API
                  instruction above to see the exact block. Change it under Settings → Audience targeting.</>
              ) : (
                <>A physical screen can't be targeted, so this placement is <em>scored</em> against the audience
                  instead: roughly {t.fit ? `${t.fit.fit_pct.toFixed(0)}%` : "an unknown share"} of who passes
                  through here falls inside the target range. Change the range under Settings → Audience targeting.</>
              )}
            </div>
          </div>
        );
      })()}

      {(() => {
        const e = data.efficiency;
        const label = EFFICIENCY_LABEL[e?.status] || EFFICIENCY_LABEL.warming_up;
        return (
          <div className={`card eff-card ${label.cls}`} style={{ padding: "20px 24px", marginBottom: 20 }}>
            <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <FiTarget /> Is this budget working?
            </div>
            {e ? (
              <>
                <div className="section-sub" style={{ marginBottom: 0 }}>
                  {e.headline} — Rs {e.cost_per_unit.toLocaleString()} per {e.unit}, against Rs{" "}
                  {e.previous_cost_per_unit.toLocaleString()} earlier in the window.
                </div>
                <div className="diagnosis-stat-row">
                  <div className="diagnosis-stat">
                    Cost per {e.unit}{" "}
                    <strong className={label.cls}>
                      {label.icon} {e.change_pct > 0 ? "+" : ""}{e.change_pct}%
                    </strong>
                  </div>
                  <div className="diagnosis-stat">Now <strong>Rs {e.cost_per_unit.toLocaleString()}</strong></div>
                  <div className="diagnosis-stat">Was <strong>Rs {e.previous_cost_per_unit.toLocaleString()}</strong></div>
                  <div className="diagnosis-stat">Over <strong>{e.window_ticks}</strong> checks</div>
                </div>
              </>
            ) : (
              <div className="section-sub" style={{ marginBottom: 0 }}>
                Not enough automated checks logged yet to read a cost trend — this fills in within a
                minute or two of the campaign running.
              </div>
            )}
          </div>
        );
      })()}

      {data.diagnosis && (
        <div className="card diagnosis-card" style={{ padding: "20px 24px", marginBottom: 20 }}>
          <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <FiTrendingDown color="var(--status-warning)" /> Why it's slipping: {DIAGNOSIS_LABEL[data.diagnosis.cause]}
          </div>
          <div className="section-sub">{data.diagnosis.explanation}</div>
          <div className="diagnosis-stat-row">
            <div className="diagnosis-stat">
              Budget <strong>{data.diagnosis.budget_change_pct > 0 ? "+" : ""}{data.diagnosis.budget_change_pct}%</strong>
            </div>
            <div className="diagnosis-stat">
              {chan.metric} <strong>{data.diagnosis.signal_change_pct > 0 ? "+" : ""}{data.diagnosis.signal_change_pct}%</strong>
            </div>
            {data.diagnosis.cost_per_unit_change_pct != null && (
              <div className="diagnosis-stat">
                Cost per {data.diagnosis.metric === "impressions" ? "impression" : "interaction"}{" "}
                <strong>{data.diagnosis.cost_per_unit_change_pct > 0 ? "+" : ""}{data.diagnosis.cost_per_unit_change_pct}%</strong>
              </div>
            )}
            <div className="diagnosis-stat">Over last <strong>{data.diagnosis.window_ticks}</strong> checks</div>
          </div>
        </div>
      )}

      <div className="card" style={{ padding: "20px 24px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
          <div className="section-title">Full history for this campaign</div>
          <button
            className="btn ghost"
            disabled={!data.history.length}
            onClick={() => downloadCsv(`${data.campaign_id}-history.csv`, data.history, [
              { label: "Time (UTC)", value: (h) => h.ts },
              { label: "Action", value: (h) => h.budget_action },
              { label: "Deviation %", value: (h) => h.deviation_pct },
              { label: "New budget", value: (h) => h.new_budget },
              { label: "Note", value: (h) => h.budget_note },
            ])}
          >
            <FiDownload size={14} /> Export CSV
          </button>
        </div>
        {data.history.length ? (
          <div style={{ overflowX: "auto" }}>
            <table className="history-table">
              <thead>
                <tr><th>Time (UTC)</th><th>Action</th><th>Signal</th><th>Note</th></tr>
              </thead>
              <tbody>
                {data.history.map((h) => {
                  const b = BADGE[h.budget_action] || BADGE.no_change;
                  return (
                    <tr key={h.id}>
                      <td className="ts">{h.ts}</td>
                      <td><span className={`badge ${b.cls}`}>{b.icon} {b.label}</span></td>
                      <td className="ts">{h.deviation_pct > 0 ? "+" : ""}{h.deviation_pct}%</td>
                      <td className="note">{h.budget_note}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="empty-state">Awaiting the first automated check…</div>
        )}
      </div>
    </div>
  );
}
