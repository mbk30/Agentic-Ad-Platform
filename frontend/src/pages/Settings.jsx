import React, { useEffect, useState } from "react";
import { FiSave, FiRotateCcw, FiUsers, FiSliders } from "react-icons/fi";
import { api } from "../api";

const FIELDS = [
  { key: "spike_threshold_pct", label: "Spike threshold (%)", help: "Deviation above baseline that counts as a spike and triggers a boost." },
  { key: "drop_threshold_pct", label: "Drop threshold (%)", help: "Deviation below baseline that counts as a drop and triggers a cut." },
  { key: "severe_drop_threshold_pct", label: "Severe drop threshold (%)", help: "Deviation below baseline severe enough to pause spend entirely." },
  { key: "max_auto_boost_pct", label: "Auto-boost amount (%)", help: "How much budget increases on a spike, before hitting the ceiling." },
  { key: "max_auto_cut_pct", label: "Auto-cut amount (%)", help: "How much budget decreases on a drop." },
];

const GENDER_LABEL = { all: "All genders", female: "Women only", male: "Men only" };

export default function Settings({ setBackendOk }) {
  const [businesses, setBusinesses] = useState([]);
  const [businessId, setBusinessId] = useState("");
  const [settings, setSettings] = useState(null);
  const [form, setForm] = useState({});
  const [demoForm, setDemoForm] = useState({});
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api.businesses().then((list) => {
      setBusinesses(list);
      setBackendOk(true);
      if (list.length) setBusinessId(list[0].business_id);
    }).catch((e) => { setError(e.message); setBackendOk(false); });
  }, []);

  useEffect(() => {
    if (!businessId) return;
    setSettings(null);
    setSaved("");
    api.getSettings(businessId).then(applyResult).catch((e) => setError(e.message));
  }, [businessId]);

  function applyResult(s) {
    setSettings(s);
    setForm(s.overrides);
    setDemoForm(s.demographic?.overrides || {});
  }

  function updateField(key, value) {
    setSaved("");
    setForm((prev) => ({ ...prev, [key]: value === "" ? null : Number(value) }));
  }

  function updateDemo(key, value) {
    setSaved("");
    setDemoForm((prev) => ({ ...prev, [key]: value === "" ? null : value }));
  }

  async function persist(payload, label) {
    setSaving(true);
    setError("");
    try {
      applyResult(await api.putSettings(businessId, payload));
      setSaved(label);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  const saveThresholds = () => persist(form, "thresholds");
  const saveDemographic = () => persist(demoForm, "demographic");
  const resetThresholds = () => persist(Object.fromEntries(FIELDS.map((f) => [f.key, null])), "thresholds");
  const resetDemographic = () =>
    persist({ target_age_min: null, target_age_max: null, target_genders: null }, "demographic");

  const business = businesses.find((b) => b.business_id === businessId);
  const hasOverrides = settings && Object.values(settings.overrides).some((v) => v != null);
  const demo = settings?.demographic;
  const hasDemoOverrides = demo && Object.values(demo.overrides).some((v) => v != null);
  const eff = demo?.effective;

  return (
    <>
      <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
        <div className="field" style={{ maxWidth: 340 }}>
          <label htmlFor="settingsBusiness">Business</label>
          <select id="settingsBusiness" value={businessId} onChange={(e) => setBusinessId(e.target.value)}>
            {businesses.map((b) => <option key={b.business_id} value={b.business_id}>{b.name}</option>)}
          </select>
        </div>
        {error && <div className="plan-note" style={{ marginTop: 12 }}>{error}</div>}
      </div>

      {settings && demo && (
        <div className="card" style={{ padding: "20px 24px", marginBottom: 20 }}>
          <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <FiUsers color="var(--accent)" /> Audience targeting
          </div>
          <div className="section-sub">
            Who this business's ads are aimed at. Digital campaigns send this straight to Meta/TikTok as real
            targeting parameters; physical placements can't be targeted, so each location is scored on how much
            of its foot traffic falls inside this range instead. Changing it re-scores planning immediately.
          </div>

          {eff && (
            <div className="targeting-summary">
              <div className="targeting-summary-main">
                Currently targeting <strong>ages {eff.age_min}–{eff.age_max}</strong>
                {" · "}<strong>{GENDER_LABEL[eff.genders] || eff.genders}</strong>
              </div>
              <div className="targeting-summary-sub">{eff.primary_segment}</div>
            </div>
          )}

          <div className="settings-grid">
            <div className="field">
              <label htmlFor="target_age_min">Minimum age</label>
              <input
                id="target_age_min"
                type="number"
                min="13"
                max="90"
                placeholder={`Default: ${demo.default?.age_min ?? "—"}`}
                value={demoForm.target_age_min ?? ""}
                onChange={(e) => updateDemo("target_age_min", e.target.value)}
              />
              <div className="field-help">Blank uses the default. Currently: <strong>{eff?.age_min}</strong></div>
            </div>
            <div className="field">
              <label htmlFor="target_age_max">Maximum age</label>
              <input
                id="target_age_max"
                type="number"
                min="13"
                max="90"
                placeholder={`Default: ${demo.default?.age_max ?? "—"}`}
                value={demoForm.target_age_max ?? ""}
                onChange={(e) => updateDemo("target_age_max", e.target.value)}
              />
              <div className="field-help">Blank uses the default. Currently: <strong>{eff?.age_max}</strong></div>
            </div>
            <div className="field">
              <label htmlFor="target_genders">Gender</label>
              <select
                id="target_genders"
                value={demoForm.target_genders ?? ""}
                onChange={(e) => updateDemo("target_genders", e.target.value)}
              >
                <option value="">Default: {GENDER_LABEL[demo.default?.genders] || "All genders"}</option>
                {(demo.gender_options || []).map((g) => (
                  <option key={g} value={g}>{GENDER_LABEL[g] || g}</option>
                ))}
              </select>
              <div className="field-help">
                Sent as a real targeting parameter on digital. Currently: <strong>{GENDER_LABEL[eff?.genders] || eff?.genders}</strong>
              </div>
            </div>
          </div>

          <div className="settings-actions">
            <button className="btn" onClick={saveDemographic} disabled={saving}>
              <FiSave size={14} /> {saving ? "Saving…" : "Save targeting"}
            </button>
            <button className="btn ghost" onClick={resetDemographic} disabled={saving || !hasDemoOverrides}>
              <FiRotateCcw size={14} /> Reset to default
            </button>
            {saved === "demographic" && <span className="saved-note">Saved — planning and Meta/TikTok payloads updated.</span>}
          </div>
        </div>
      )}

      {settings && (
        <div className="card" style={{ padding: "20px 24px" }}>
          <div className="section-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <FiSliders color="var(--accent)" /> Decision thresholds
          </div>
          <div className="section-sub">
            Tune how sensitive the governor is for this business, instead of one fixed rule for everyone. Leave a
            field blank to use the platform default.
          </div>

          <div className="settings-grid">
            {FIELDS.map((f) => (
              <div className="field" key={f.key}>
                <label htmlFor={f.key}>{f.label}</label>
                <input
                  id={f.key}
                  type="number"
                  step="1"
                  placeholder={`Default: ${settings.defaults[f.key]}`}
                  value={form[f.key] ?? ""}
                  onChange={(e) => updateField(f.key, e.target.value)}
                />
                <div className="field-help">{f.help} Currently in effect: <strong>{settings.effective[f.key]}%</strong></div>
              </div>
            ))}
          </div>

          <div className="settings-actions">
            <button className="btn" onClick={saveThresholds} disabled={saving}>
              <FiSave size={14} /> {saving ? "Saving…" : `Save for ${business?.name || businessId}`}
            </button>
            <button className="btn ghost" onClick={resetThresholds} disabled={saving || !hasOverrides}>
              <FiRotateCcw size={14} /> Reset all to defaults
            </button>
            {saved === "thresholds" && <span className="saved-note">Saved.</span>}
          </div>
        </div>
      )}
    </>
  );
}
