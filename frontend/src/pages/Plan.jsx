import React, { useEffect, useState } from "react";
import { FiZap } from "react-icons/fi";
import { api } from "../api";

export default function Plan({ onActivated, setBackendOk }) {
  const [businesses, setBusinesses] = useState([]);
  const [businessId, setBusinessId] = useState("");
  const [budget, setBudget] = useState(0);
  const [plan, setPlan] = useState(null);
  const [loading, setLoading] = useState(false);
  const [activating, setActivating] = useState(false);
  const [activatedMsg, setActivatedMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.businesses().then((list) => {
      setBusinesses(list);
      setBackendOk(true);
      if (list.length) {
        setBusinessId(list[0].business_id);
        setBudget(list[0].daily_budget);
      }
    }).catch((e) => { setError(e.message); setBackendOk(false); });
  }, []);

  const business = businesses.find((b) => b.business_id === businessId);

  function onBusinessChange(id) {
    setBusinessId(id);
    const b = businesses.find((x) => x.business_id === id);
    if (b) setBudget(b.daily_budget);
    setPlan(null);
    setActivatedMsg("");
  }

  async function generatePlan() {
    setLoading(true);
    setError("");
    setActivatedMsg("");
    try {
      const result = await api.plan(businessId, Number(budget));
      setPlan(result);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  async function activate() {
    setActivating(true);
    setError("");
    try {
      await api.activate(businessId, Number(budget));
      setActivatedMsg("Activated — head to Live Campaigns to see these react to their signal in real time.");
      setPlan(null);
      onActivated();
    } catch (e) {
      setError(e.message);
    } finally {
      setActivating(false);
    }
  }

  return (
    <div className="planner card">
      <div className="section-title">New campaign</div>
      <div className="section-sub">
        Pick a business with no campaign yet — the agent recommends where to advertise
        (physical locations and digital platforms alike) and how to split the budget,
        before anything goes live.
      </div>

      <div className="planner-form">
        <div className="field">
          <label htmlFor="businessSelect">Business</label>
          <select
            id="businessSelect"
            value={businessId}
            onChange={(e) => onBusinessChange(e.target.value)}
          >
            {businesses.map((b) => (
              <option key={b.business_id} value={b.business_id}>{b.name}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="budgetInput">Daily budget (Rs)</label>
          <input
            id="budgetInput"
            type="number"
            step="1000"
            min="0"
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
          />
        </div>
        <button className="btn" onClick={generatePlan} disabled={loading || !businessId}>
          <FiZap size={14} />
          {loading ? "Generating…" : "Generate plan"}
        </button>
      </div>

      {business && (
        <div className="business-meta">
          Target audience: {business.target_tags.join(", ")} &middot; Cities: {business.cities.join(", ")}
          {business.target_demographic && (
            <> &middot; Demographic: ages {business.target_demographic.age_min}-{business.target_demographic.age_max},{" "}
              {business.target_demographic.primary_segment}</>
          )}
        </div>
      )}

      {error && <div className="plan-note">{error}</div>}
      {activatedMsg && <div className="plan-note" style={{ color: "var(--status-good)" }}>{activatedMsg}</div>}

      {plan && (
        <div className="plan-results">
          {plan.note ? (
            <div className="plan-note">{plan.note}</div>
          ) : (
            <>
              {plan.recommended.map((r) => (
                <div className="plan-row" key={r.channel_id}>
                  <div className="plan-row-main">
                    <div className="plan-loc-name">
                      {r.name}
                      <span className={`channel-pill ${r.channel_type}`}>{r.channel_type}</span>
                      {r.demographic_fit && (
                        <span className={`fit-score ${r.demographic_fit.label}`}>
                          {r.demographic_fit.fit_pct.toFixed(0)}% age fit
                        </span>
                      )}
                    </div>
                    <div className="plan-loc-meta">
                      {r.channel_id} &middot; {r.city} &middot; {r.category.replace(/_/g, " ")} &middot; focus: {r.recommended_daypart}
                    </div>
                    <div className="plan-reason">{r.reason}</div>
                  </div>
                  <div>
                    <div className="plan-budget">Rs {r.proposed_daily_budget.toLocaleString()}/day</div>
                    <div className="plan-budget-sub">rate: Rs {r.daily_rate.toLocaleString()}/day</div>
                  </div>
                </div>
              ))}
              <div className="plan-footer">
                <span className="unallocated">
                  {plan.unallocated_budget > 0
                    ? `Rs ${plan.unallocated_budget.toLocaleString()} left unallocated — no further option cleared the minimum-spend bar.`
                    : "Full budget allocated."}
                </span>
                <button className="btn secondary" onClick={activate} disabled={activating}>
                  {activating ? "Activating…" : "Activate this plan"}
                </button>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
