import React, { useEffect, useMemo, useState } from "react";
import { FiBriefcase, FiSearch, FiX, FiChevronRight, FiChevronUp, FiChevronDown } from "react-icons/fi";
import { api } from "../api";

const GENDER_SHORT = { all: "All genders", female: "Women", male: "Men" };

const COLUMNS = [
  { key: "name", label: "Business", value: (b) => b.name },
  { key: "cities", label: "Cities", value: (b) => b.cities.join(", ") },
  { key: "mix", label: "Campaigns", num: true, value: (b) => b.campaign_count },
  { key: "budget", label: "Daily budget", num: true, value: (b) => b.total_daily_budget },
  { key: "audience", label: "Target audience", value: (b) => (b.target_demographic?.age_min ?? 0) },
];

export default function Businesses({ onNavigate, setBackendOk }) {
  const [businesses, setBusinesses] = useState([]);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState({ key: "budget", dir: "desc" });

  useEffect(() => {
    api.businesses().then((list) => {
      setBusinesses(list);
      setBackendOk(true);
      setError("");
    }).catch((e) => { setError(e.message); setBackendOk(false); });
  }, []);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = businesses.filter(
      (b) => !q || b.name.toLowerCase().includes(q) || b.cities.some((c) => c.toLowerCase().includes(q))
    );
    const col = COLUMNS.find((x) => x.key === sort.key);
    if (!col) return filtered;
    const mult = sort.dir === "asc" ? 1 : -1;
    return [...filtered].sort((a, b) => {
      const av = col.value(a), bv = col.value(b);
      if (typeof av === "string") return av.localeCompare(bv) * mult;
      return (av - bv) * mult;
    });
  }, [businesses, query, sort]);

  function toggleSort(key) {
    setSort((prev) =>
      prev.key === key
        ? { key, dir: prev.dir === "asc" ? "desc" : "asc" }
        : { key, dir: COLUMNS.find((c) => c.key === key)?.num ? "desc" : "asc" }
    );
  }

  if (error) return <div className="api-banner err">Couldn't reach the backend: {error}.</div>;

  const totalBudget = businesses.reduce((s, b) => s + (b.total_daily_budget || 0), 0);
  const totalCampaigns = businesses.reduce((s, b) => s + (b.campaign_count || 0), 0);

  return (
    <>
      <div className="toolbar">
        <div className="search-input">
          <FiSearch size={14} />
          <input placeholder="Search businesses or cities…" value={query} onChange={(e) => setQuery(e.target.value)} />
          {query && <button className="clear-btn" onClick={() => setQuery("")}><FiX size={13} /></button>}
        </div>
        <span className="toolbar-count">
          {businesses.length} businesses · {totalCampaigns} live campaigns · Rs {totalBudget.toLocaleString()}/day
        </span>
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
              {visible.map((b) => {
                const d = b.target_demographic;
                return (
                  <tr className="dt-row" key={b.business_id} onClick={() => onNavigate(`businesses/${b.business_id}`)}>
                    <td>
                      <div className="dt-primary">
                        <FiChevronRight size={13} className="dt-caret" />
                        {b.name}
                      </div>
                      <div className="dt-secondary" style={{ paddingLeft: 21 }}>{b.business_id}</div>
                    </td>
                    <td style={{ color: "var(--text-secondary)" }}>{b.cities.join(", ")}</td>
                    <td className="num">
                      <strong>{b.campaign_count}</strong>
                      {b.campaign_count > 0 && (
                        <span style={{ color: "var(--text-muted)", marginLeft: 8, fontSize: 11.5 }}>
                          {b.digital_count > 0 && `${b.digital_count} digital`}
                          {b.digital_count > 0 && b.physical_count > 0 && " · "}
                          {b.physical_count > 0 && `${b.physical_count} physical`}
                        </span>
                      )}
                    </td>
                    <td className="num">Rs {(b.total_daily_budget || 0).toLocaleString()}</td>
                    <td className="tight" style={{ color: "var(--text-secondary)" }}>
                      {d ? `${d.age_min}–${d.age_max} · ${GENDER_SHORT[d.genders] || d.genders}` : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {!visible.length && (
          <div className="dt-empty">
            <div><FiBriefcase size={24} /></div>
            {businesses.length ? `No businesses match "${query}".` : "No businesses yet."}
          </div>
        )}
      </div>
    </>
  );
}
