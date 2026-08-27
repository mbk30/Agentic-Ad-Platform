"""
The reactive decision engine -- compares a campaign's current live signal
value to its baseline and decides a budget action and a creative action,
within the ceiling the campaign was activated with. Same separation of
concerns as the prototype: classify() and decide() never touch storage,
they take plain values in and return a plain decision out, so this can be
called by the live scheduler, by an API request, or by a test, without
any of them needing to know about each other.

One governor now covers BOTH physical and digital campaigns, since the
underlying shape (a live value vs. a baseline, a deviation percentage, an
action within a ceiling) is identical -- only the wording differs, kept in
one place here (PHYSICAL_TEXT vs DIGITAL_TEXT) instead of two duplicated
files, now that both live in the same service.
"""

SPIKE_THRESHOLD_PCT = 20
DROP_THRESHOLD_PCT = -30
SEVERE_DROP_THRESHOLD_PCT = -50

MAX_AUTO_BOOST_PCT = 30
MAX_AUTO_CUT_PCT = 40

# The five numbers above are the platform-wide defaults. A business can
# override any subset of them (business_settings table) -- e.g. a client
# who wants a more conservative auto-cut, or a lower bar to count as a
# "spike" for their category. DEFAULTS lets decide()/classify() merge a
# partial override dict without every caller needing to know all five
# names, and lets the settings API round-trip "what's actually in effect
# right now" even when a business has no row yet.
DEFAULTS = {
    "spike_threshold_pct": SPIKE_THRESHOLD_PCT,
    "drop_threshold_pct": DROP_THRESHOLD_PCT,
    "severe_drop_threshold_pct": SEVERE_DROP_THRESHOLD_PCT,
    "max_auto_boost_pct": MAX_AUTO_BOOST_PCT,
    "max_auto_cut_pct": MAX_AUTO_CUT_PCT,
}


def resolve_thresholds(overrides=None):
    """Merge a (possibly partial, possibly None-valued-per-key) override
    dict over the defaults -- a business_settings row where only
    max_auto_cut_pct was ever set should still fall back to every other
    default untouched."""
    merged = dict(DEFAULTS)
    if overrides:
        for key, value in overrides.items():
            if key in merged and value is not None:
                merged[key] = value
    return merged

PHYSICAL_CREATIVE_PREFERENCE = "evening_rush_promo"
DIGITAL_CREATIVE_PREFERENCE = "high_engagement_variant"

PHYSICAL_TEXT = {
    "normal": "Interactions within normal range -- no change.",
    "spike": lambda pct: f"Boosted budget {pct}% to match higher interaction volume.",
    "boost_blocked": lambda proposed, ceiling: (
        f"Would need to raise budget to Rs {proposed:,}, which exceeds this campaign's "
        f"Rs {ceiling:,} ceiling -- held for approval."
    ),
    "severe_drop": "Interactions far below normal -- paused rather than spending into an empty venue.",
    "drop": lambda pct: f"Cut budget {pct}% -- interactions notably below normal but not empty.",
}

DIGITAL_TEXT = {
    "normal": "Impressions within normal range -- no change.",
    "spike": lambda pct: f"Boosted budget {pct}% -- impressions are running well above benchmark, worth capitalizing on.",
    "boost_blocked": lambda proposed, ceiling: (
        f"Would need to raise budget to Rs {proposed:,}, which exceeds this campaign's "
        f"Rs {ceiling:,} ceiling -- held for approval."
    ),
    "severe_drop": "Impressions have collapsed well below benchmark -- paused rather than paying for reach that isn't landing.",
    "drop": lambda pct: f"Cut budget {pct}% -- impressions notably below benchmark but not collapsed.",
}


def classify(deviation_pct, thresholds=None):
    t = thresholds or DEFAULTS
    if deviation_pct >= t["spike_threshold_pct"]:
        return "spike"
    if deviation_pct <= t["severe_drop_threshold_pct"]:
        return "severe_drop"
    if deviation_pct <= t["drop_threshold_pct"]:
        return "drop"
    return "normal"


def assess(live_value, baseline_value):
    deviation_pct = round((live_value - baseline_value) / baseline_value * 100, 1)
    return deviation_pct


def decide(campaign, channel_type, thresholds=None):
    """
    campaign: dict with current_daily_budget, max_daily_budget, live_value,
    baseline_value, creative_options (list), current_creative.
    channel_type: "physical" or "digital" -- selects wording and creative
    preference only, the numeric logic is identical either way.
    thresholds: a resolved dict from resolve_thresholds() -- the business's
    own settings if it has any, otherwise DEFAULTS. Callers that don't pass
    one get the platform-wide defaults, same behavior as before this was
    configurable.
    """
    t = thresholds or DEFAULTS
    text = DIGITAL_TEXT if channel_type == "digital" else PHYSICAL_TEXT
    creative_pref = DIGITAL_CREATIVE_PREFERENCE if channel_type == "digital" else PHYSICAL_CREATIVE_PREFERENCE

    deviation_pct = assess(campaign["live_value"], campaign["baseline_value"])
    situation = classify(deviation_pct, t)

    current_budget = campaign["current_daily_budget"]
    max_budget = campaign["max_daily_budget"]

    budget_action = "no_change"
    new_budget = current_budget
    proposed_budget = current_budget  # what the governor actually wanted, even when blocked
    review_required = False
    budget_note = text["normal"]

    if situation == "spike":
        proposed = round(current_budget * (1 + t["max_auto_boost_pct"] / 100))
        proposed_budget = proposed
        if proposed <= max_budget:
            budget_action, new_budget = "boost", proposed
            budget_note = text["spike"](t["max_auto_boost_pct"])
        else:
            budget_action, new_budget, review_required = "boost_blocked", current_budget, True
            budget_note = text["boost_blocked"](proposed, max_budget)
    elif situation == "severe_drop":
        budget_action, new_budget = "pause", 0
        budget_note = text["severe_drop"]
    elif situation == "drop":
        proposed = round(current_budget * (1 - t["max_auto_cut_pct"] / 100))
        budget_action, new_budget = "cut", proposed
        budget_note = text["drop"](t["max_auto_cut_pct"])

    creative_action = "no_change"
    new_creative = campaign["current_creative"]
    if (situation == "spike" and creative_pref in campaign["creative_options"]
            and campaign["current_creative"] != creative_pref):
        creative_action, new_creative = "switched", creative_pref

    return {
        "situation": situation,
        "deviation_pct": deviation_pct,
        "budget_action": budget_action,
        "new_budget": new_budget,
        "proposed_budget": proposed_budget,
        "review_required": review_required,
        "budget_note": budget_note,
        "creative_action": creative_action,
        "new_creative": new_creative,
    }
