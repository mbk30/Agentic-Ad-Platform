const BASE = "http://localhost:5001/api";

async function req(path, options) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    credentials: "include", // send/receive the session cookie cross-port
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const err = new Error(body.error || `Request to ${path} failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export const api = {
  login: (username, password) =>
    req("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  logout: () => req("/auth/logout", { method: "POST" }),
  me: () => req("/auth/me"),

  businesses: () => req("/businesses"),
  businessDetail: (businessId) => req(`/businesses/${businessId}`),
  plan: (business_id, daily_budget) =>
    req("/plan", { method: "POST", body: JSON.stringify({ business_id, daily_budget }) }),
  activate: (business_id, daily_budget) =>
    req("/campaigns/activate", { method: "POST", body: JSON.stringify({ business_id, daily_budget }) }),
  campaigns: () => req("/campaigns"),
  campaignDetail: (campaignId) => req(`/campaigns/${campaignId}`),
  history: (campaignId) => req(`/campaigns/${campaignId}/history`),
  allDecisions: (limit = 50) => req(`/decisions?limit=${limit}`),
  summary: () => req("/summary"),
  simulate: (campaignId, value) =>
    req(`/campaigns/${campaignId}/simulate`, { method: "POST", body: JSON.stringify({ value }) }),

  alerts: () => req("/alerts"),
  reviewCampaign: (campaignId, action) =>
    req(`/campaigns/${campaignId}/review`, { method: "POST", body: JSON.stringify({ action }) }),

  getSettings: (businessId) => req(`/businesses/${businessId}/settings`),
  putSettings: (businessId, fields) =>
    req(`/businesses/${businessId}/settings`, { method: "PUT", body: JSON.stringify(fields) }),

  agentInterpret: (prompt, history) =>
    req("/agent/interpret", { method: "POST", body: JSON.stringify({ prompt, history }) }),
  agentExecute: (actions) => req("/agent/execute", { method: "POST", body: JSON.stringify({ actions }) }),
};
