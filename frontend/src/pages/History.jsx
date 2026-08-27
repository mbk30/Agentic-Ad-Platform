import React, { useEffect, useMemo, useState } from "react";
import { FiClock, FiSearch, FiX, FiDownload, FiChevronUp, FiChevronDown } from "react-icons/fi";
import { api } from "../api";
import { BADGE } from "../constants";
import { downloadCsv } from "../csv";

const POLL_MS = 6000;

const COLUMNS = [
  { key: "ts", label: "Time (UTC)" },
  { key: "business_name", label: "Campaign" },
  { key: "channel_type", label: "Channel" },
  { key: "budget_action", label: "Action" },
  { key: "deviation_pct", label: "Signal" },
  { key: "budget_note", label: "Note", sortable: false },
];

export default function History({ setBackendOk }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState("ts");
  const [sortDir, setSortDir] = useState("desc");

  async function load() {
    try {
      const data = await api.allDecisions(75);
      setRows(data);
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

  function toggleSort(key) {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("desc");
    }
  }

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    let filtered = rows.filter((r) => !q || (
      r.channel_name.toLowerCase().includes(q) ||
      r.business_name.toLowerCase().includes(q) ||
      r.channel_type.toLowerCase().includes(q) ||
      r.budget_action.toLowerCase().includes(q)
    ));
    filtered = [...filtered].sort((a, b) => {
      const va = a[sortKey], vb = b[sortKey];
      const cmp = typeof va === "number" ? va - vb : String(va).localeCompare(String(vb));
      return sortDir === "asc" ? cmp : -cmp;
    });
    return filtered;
  }, [rows, query, sortKey, sortDir]);

  function exportCsv() {
    downloadCsv("decision-history.csv", visible, [
      { label: "Time (UTC)", value: (r) => r.ts },
      { label: "Business", value: (r) => r.business_name },
      { label: "Channel", value: (r) => r.channel_name },
      { label: "Channel type", value: (r) => r.channel_type },
      { label: "Action", value: (r) => r.budget_action },
      { label: "Deviation %", value: (r) => r.deviation_pct },
      { label: "New budget", value: (r) => r.new_budget },
      { label: "Note", value: (r) => r.budget_note },
    ]);
  }

  return (
    <div className="card" style={{ padding: "20px 24px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: 10 }}>
        <div>
          <div className="section-title">Every automated decision, in order</div>
          <div className="section-sub">
            The full audit trail — this is what makes the agent's actions reviewable after the
            fact, not just explainable in the moment. Logged to a real database, not held in memory.
          </div>
        </div>
        <button className="btn ghost" onClick={exportCsv} disabled={!visible.length}>
          <FiDownload size={14} /> Export CSV
        </button>
      </div>

      <div className="toolbar" style={{ marginTop: 8 }}>
        <div className="search-input">
          <FiSearch size={14} />
          <input
            placeholder="Search by business, channel, or action…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          {query && <button className="clear-btn" onClick={() => setQuery("")}><FiX size={13} /></button>}
        </div>
        <span className="toolbar-count">{visible.length} of {rows.length}</span>
      </div>

      {error && <div className="api-banner err">Couldn't reach the backend: {error}.</div>}

      {visible.length ? (
        <div style={{ overflowX: "auto" }}>
          <table className="history-table">
            <thead>
              <tr>
                {COLUMNS.map((c) => (
                  <th
                    key={c.key}
                    className={c.sortable === false ? "" : "sortable"}
                    onClick={() => c.sortable !== false && toggleSort(c.key)}
                  >
                    {c.label}
                    {sortKey === c.key && (sortDir === "asc" ? <FiChevronUp size={11} /> : <FiChevronDown size={11} />)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visible.map((r) => {
                const badge = BADGE[r.budget_action] || BADGE.no_change;
                return (
                  <tr key={r.id}>
                    <td className="ts">{r.ts}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{r.channel_name}</div>
                      <div style={{ color: "var(--text-muted)", fontSize: 12 }}>{r.business_name}</div>
                    </td>
                    <td>
                      <span className={`channel-pill ${r.channel_type}`}>{r.channel_type}</span>
                    </td>
                    <td><span className={`badge ${badge.cls}`}>{badge.icon} {badge.label}</span></td>
                    <td className="ts">{r.deviation_pct > 0 ? "+" : ""}{r.deviation_pct}%</td>
                    <td className="note">{r.budget_note}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : !error ? (
        <div className="empty-state">
          <FiClock size={26} />
          <div>{rows.length ? `No decisions match "${query}".` : "No decisions logged yet — activate a campaign and give the scheduler a few seconds."}</div>
        </div>
      ) : null}
    </div>
  );
}
