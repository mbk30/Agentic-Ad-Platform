import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  FiActivity, FiSearch, FiX, FiChevronRight, FiChevronUp, FiChevronDown, FiExternalLink,
} from "react-icons/fi";
import { api } from "../api";
import { BADGE, STAT_ORDER, STAT_LABEL, CHANNEL_LABEL, EFFICIENCY_LABEL } from "../constants";

const POLL_MS = 4000;

// Each column declares how to sort itself, so adding a column doesn't mean
// touching the sort logic. `value` returns something directly comparable;
// strings sort with localeCompare, numbers numerically.
const COLUMNS = [
  { key: "channel_name", label: "Campaign", value: (c) => c.channel_name },
  { key: "business_name", label: "Business", value: (c) => c.business_name },
  { key: "channel_type", label: "Channel", value: (c) => c.channel_type },
  { key: "deviation", label: "Signal vs baseline", num: true, value: (c) => c.decision.deviation_pct },
  { key: "efficiency", label: "Cost/unit", num: true, value: (c) => (c.efficiency ? c.efficiency.cost_per_unit : -1) },
  { key: "budget", label: "Daily budget", num: true, value: (c) => c.current_daily_budget },
  { key: "status", label: "Status", value: (c) => c.decision.budget_action },
];

export default function LiveCampaigns({ onNavigate, refreshSignal, setBackendOk }) {
  const [campaigns, setCampaigns] = useState([]);
  const [error, setError] = useState("");
  const [overrides, setOverrides] = useState({});
  const [openId, setOpenId] = useState(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState(null);
  const [sort, setSort] = useState({ key: "deviation", dir: "desc" });
  const pollRef = useRef(null);

  async function load() {
    try {
      const data = await api.campaigns();
      setCampaigns(data);
      setError("");
      setBackendOk(true);
    } catch (e) {
      setError(e.message);
      setBackendOk(false);
    }
  }

  useEffect(() => {
    load();
    pollRef.current = setInterval(load, POLL_MS);
    return () => clearInterval(pollRef.current);
  }, []);

  useEffect(() => { load(); }, [refreshSignal]);

  const counts = { boost: 0, cut: 0, pause: 0, no_change: 0, boost_blocked: 0 };
  campaigns.forEach((c) => { counts[c.decision.budget_action] = (counts[c.decision.budget_action] || 0) + 1; });

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = campaigns.filter((c) => {
      if (statusFilter && c.decision.budget_action !== statusFilter) return false;
      if (!q) return true;
      return (
        c.channel_name.toLowerCase().includes(q) ||
        c.business_name.toLowerCase().includes(q) ||
        c.campaign_id.toLowerCase().includes(q) ||
        c.channel_type.toLowerCase().includes(q)
      );
    });
    const col = COLUMNS.find((x) => x.key === sort.key);
    if (!col) return filtered;
    const mult = sort.dir === "asc" ? 1 : -1;
    // Copy before sorting: `filtered` can be the same array identity as
    // `campaigns` when no filter is active, and sorting in place would
    // mutate state React thinks is unchanged.
    return [...filtered].sort((a, b) => {
      const av = col.value(a), bv = col.value(b);
      if (typeof av === "string") return av.localeCompare(bv) * mult;
      return (av - bv) * mult;
    });
  }, [campaigns, query, statusFilter, sort]);

  function toggleSort(key) {
    setSort((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "asc" ? "desc" : "asc" }
        : { key, dir: COLUMNS.find((c) => c.key === key)?.num ? "desc" : "asc" }
    );
  }

  async function commitOverride(campaignId, value) {
    try {
      const updated = await api.simulate(campaignId, Number(value));
      setCampaigns((prev) => prev.map((c) => (c.campaign_id === campaignId ? updated : c)));
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <>
      {error && <div className="api-banner err">Couldn't reach the backend: {error}. Is <code>python3 run.py</code> running?</div>}

      <div className="stats">
        {STAT_ORDER.map((key) => (
          <div
            className={`stat-tile clickable ${statusFilter === key ? "active" : ""}`}
            key={key}
            onClick={() => setStatusFilter((prev) => (prev === key ? null : key))}
            title={`Filter to ${STAT_LABEL[key]}`}
          >
            <div className="stat-value">{counts[key] || 0}</div>
            <div className="stat-label">{STAT_LABEL[key]}</div>
          </div>
        ))}
      </div>

      <div className="toolbar">
        <div className="search-input">
          <FiSearch size={14} />
          <input
            placeholder="Search by name, business, or channel…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {query && <button className="clear-btn" onClick={() => setQuery("")}><FiX size={13} /></button>}
        </div>
        {statusFilter && (
          <button className="chip-filter" onClick={() => setStatusFilter(null)}>
            {STAT_LABEL[statusFilter]} <FiX size={12} />
          </button>
        )}
        <span className="toolbar-count">{visible.length} of {campaigns.length}</span>
      </div>

      <div className="dt-wrap">
        <div className="dt-wrap-scroll">
          <table className="dt">
            <thead>
              <tr>
                {COLUMNS.map((col) => {
                  const active = sort.key === col.key;
                  return (
                    <th
                      key={col.key}
                      className={`sortable ${col.num ? "num" : ""} ${active ? "sorted" : ""}`}
                      onClick={() => toggleSort(col.key)}
                    >
                      {col.label}
                      {active && (
                        sort.dir === "asc"
                          ? <FiChevronUp size={11} className="sort-ind" />
                          : <FiChevronDown size={11} className="sort-ind" />
                      )}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody>
              {visible.map((c) => {
                const chan = CHANNEL_LABEL[c.channel_type];
                const badge = BADGE[c.decision.budget_action] || BADGE.no_change;
                const live = overrides[c.campaign_id] !== undefined ? overrides[c.campaign_id] : c.live_value;
                const isOpen = openId === c.campaign_id;
                const dev = c.decision.deviation_pct;
                const maxScale = Math.max(c.baseline_value * 2.2, live * 1.1);
                const fillPct = Math.min(100, (live / maxScale) * 100);
                const baselinePct = Math.min(100, (c.baseline_value / maxScale) * 100);
                const eff = c.efficiency;
                const effLabel = eff ? EFFICIENCY_LABEL[eff.status] : null;

                return (
                  <React.Fragment key={c.campaign_id}>
                    <tr
                      className={`dt-row ${isOpen ? "open" : ""}`}
                      onClick={() => setOpenId(isOpen ? null : c.campaign_id)}
                    >
                      <td>
                        <div className="dt-primary">
                          <FiChevronRight size={13} className="dt-caret" />
                          {c.channel_name}
                        </div>
                        <div className="dt-secondary" style={{ paddingLeft: 21 }}>{c.campaign_id}</div>
                      </td>
                      <td>
                        <span
                          className="dt-link"
                          onClick={(e) => { e.stopPropagation(); onNavigate(`businesses/${c.business_id}`); }}
                        >
                          {c.business_name}
                        </span>
                      </td>
                      <td className="tight">
                        <span className={`channel-pill ${c.channel_type}`} style={{ marginLeft: 0 }}>
                          {c.channel_type}
                        </span>
                      </td>
                      <td className="num">
                        <div className="dt-meter">
                          <span className="dt-meter-figure">{dev > 0 ? "+" : ""}{dev}%</span>
                          <span className="dt-meter-track">
                            <span className="dt-meter-fill" style={{ width: `${fillPct}%` }} />
                            <span className="dt-meter-mark" style={{ left: `${baselinePct}%` }} />
                          </span>
                        </div>
                      </td>
                      <td className="num">
                        {eff ? (
                          <span className={effLabel.cls} title={`${eff.headline} — was Rs ${eff.previous_cost_per_unit.toLocaleString()}`}>
                            {effLabel.icon} Rs {eff.cost_per_unit.toLocaleString()}
                            <span style={{ color: "var(--text-muted)" }}>/{eff.unit.slice(0, 3)}</span>
                          </span>
                        ) : (
                          <span style={{ color: "var(--text-muted)" }}>—</span>
                        )}
                      </td>
                      <td className="num">Rs {c.current_daily_budget.toLocaleString()}</td>
                      <td className="tight">
                        <span className={`badge ${badge.cls}`}>{badge.icon} {badge.label}</span>
                      </td>
                    </tr>

                    {isOpen && (
                      <tr>
                        <td className="dt-detail-cell" colSpan={COLUMNS.length}>
                          <ExpandedRow
                            c={c}
                            chan={chan}
                            live={live}
                            eff={eff}
                            effLabel={effLabel}
                            onSlide={(v) => setOverrides((prev) => ({ ...prev, [c.campaign_id]: Number(v) }))}
                            onCommit={(v) => commitOverride(c.campaign_id, v)}
                            onOpenDetail={() => onNavigate(`campaigns/${c.campaign_id}`)}
                          />
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>

        {!campaigns.length && !error && (
          <div className="dt-empty">
            <div><FiActivity size={24} /></div>
            No live campaigns yet — activate a plan to see them here.
          </div>
        )}
        {!!campaigns.length && !visible.length && (
          <div className="dt-empty">
            No campaigns match "{query}"{statusFilter ? ` and ${STAT_LABEL[statusFilter]}` : ""}.
          </div>
        )}
      </div>
    </>
  );
}

function ExpandedRow({ c, chan, live, eff, effLabel, onSlide, onCommit, onOpenDetail }) {
  const [showInstruction, setShowInstruction] = useState(false);
  const isAutomated = c.instruction.execution_mode === "automated";
  const sliderMax = c.baseline_value * (c.channel_type === "digital" ? 2.8 : 2.2);
  const sliderStep = c.channel_type === "digital" ? 0.1 : 10;

  return (
    <div className="dt-detail">
      <div className="dt-detail-grid">
        <div className="dt-detail-block">
          <div className="dt-detail-label">Latest decision</div>
          <div className="reason"><strong>Budget:</strong> {c.decision.budget_note}</div>
          <div className="reason">
            <strong>Creative:</strong>{" "}
            {c.decision.creative_action === "switched"
              ? `switched to '${c.decision.new_creative}' to match the higher-energy moment`
              : "no change"}
          </div>
          <div className="decision-time">
            {c.last_decision_at ? `Last automated check: ${c.last_decision_at} UTC` : "Awaiting first automated check…"}
          </div>
        </div>

        <div className="dt-detail-block">
          <div className="dt-detail-label">Is the budget working?</div>
          {eff ? (
            <>
              <div className={`eff-value ${effLabel.cls}`} style={{ fontSize: 17 }}>
                <span className="eff-arrow">{effLabel.icon}</span>
                Rs {eff.cost_per_unit.toLocaleString()}<span style={{ color: "var(--text-muted)", fontSize: 13 }}>/{eff.unit}</span>
              </div>
              <div className="kpi-sub">
                {eff.headline} — was <strong>Rs {eff.previous_cost_per_unit.toLocaleString()}</strong> earlier
                in a <strong>{eff.window_ticks}</strong>-check window.
              </div>
            </>
          ) : (
            <div className="kpi-sub">
              Not enough automated checks logged yet to read a cost trend — this fills in within a minute
              or two of the campaign running.
            </div>
          )}
        </div>

        <div className="dt-detail-block">
          <div className="dt-detail-label">Activation route</div>
          <div className="exec-mode-row" style={{ marginTop: 0 }}>
            <span className={`exec-mode-pill ${isAutomated ? "automated" : "recommend"}`}>
              {isAutomated ? "Automated" : "Recommend only"}
            </span>
          </div>
          <div className="kpi-sub">
            {isAutomated
              ? `Sent directly to ${c.instruction.activation_partner}.`
              : `Brief prepared for ${c.instruction.activation_partner} to place.`}
          </div>
          <button className="instruction-toggle" onClick={() => setShowInstruction((v) => !v)}>
            {showInstruction ? "Hide" : "Show"} {isAutomated ? "API instruction" : "activation brief"}
          </button>
        </div>
      </div>

      {/* Full width rather than inside the third column -- the payload is wide,
          and nesting it in a grid cell stretched that column and left the other
          two sitting above a column-height gap. */}
      {showInstruction && (
        <div style={{ marginTop: 16 }}>
          <div className="instruction" style={{ marginTop: 0 }}>
            {JSON.stringify(c.instruction.payload, null, 2)}
          </div>
          {c.channel_type === "physical" && c.data_source_note && (
            <div className="privacy-note">{c.data_source_note}</div>
          )}
        </div>
      )}

      <div className="slider-row" style={{ marginTop: 18, marginBottom: 0 }}>
        <label>Simulate {chan.metric.toLowerCase()}</label>
        <input
          type="range"
          min={0}
          max={sliderMax}
          step={sliderStep}
          value={live}
          onInput={(e) => onSlide(e.target.value)}
          onMouseUp={(e) => onCommit(e.target.value)}
          onTouchEnd={(e) => onCommit(e.target.value)}
        />
        <span className="dt-meter-figure" style={{ minWidth: 92, color: "var(--text-secondary)" }}>
          {chan.format(live)}
        </span>
      </div>

      <div className="dt-detail-actions">
        <button className="btn ghost sm" onClick={onOpenDetail}>
          <FiExternalLink size={12} /> Open full campaign
        </button>
      </div>
    </div>
  );
}
