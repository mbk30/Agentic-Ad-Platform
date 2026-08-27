// Shared display constants, used by both the Live Campaigns and History pages.

export const BADGE = {
  boost: { cls: "badge-good", icon: "↑", label: "Boosted" },
  cut: { cls: "badge-warning", icon: "↓", label: "Cut" },
  pause: { cls: "badge-serious", icon: "⏸", label: "Paused" },
  no_change: { cls: "badge-neutral", icon: "–", label: "No change" },
  boost_blocked: { cls: "badge-warning", icon: "⚠", label: "Held for approval" },
  stopped: { cls: "badge-serious", icon: "■", label: "Stopped" },
  resumed: { cls: "badge-good", icon: "▶", label: "Resumed" },
};

export const STAT_ORDER = ["boost", "cut", "pause", "no_change", "boost_blocked"];
export const STAT_LABEL = {
  boost: "Boosted", cut: "Cut", pause: "Paused", no_change: "Unchanged", boost_blocked: "Held for approval",
};

export const CHANNEL_LABEL = {
  physical: { metric: "Live interactions", compare: "normal", format: (v) => Math.round(v).toLocaleString() },
  digital: { metric: "Live impressions", compare: "benchmark", format: (v) => Math.round(v).toLocaleString() },
};

export const DIAGNOSIS_LABEL = {
  creative_fatigue: "Creative fatigue",
  audience_saturation: "Audience saturation",
  inventory_ceiling: "Inventory ceiling",
  unclear: "Diminishing returns",
};

// The always-on "is the budget working" reading. Falling cost per
// impression/interaction is good, so "improving" is the positive state even
// though the underlying number went down -- hence the explicit arrows rather
// than leaving direction implied by the sign.
export const EFFICIENCY_LABEL = {
  improving:  { cls: "eff-good",    icon: "↓", label: "Improving", short: "Getting cheaper" },
  steady:     { cls: "eff-neutral", icon: "→", label: "Steady",    short: "Holding steady" },
  worsening:  { cls: "eff-bad",     icon: "↑", label: "Worsening", short: "Getting pricier" },
  warming_up: { cls: "eff-neutral", icon: "·", label: "Warming up", short: "Not enough data yet" },
};
