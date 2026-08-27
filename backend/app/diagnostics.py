"""
Answers a different question than governor.py's decide() does. decide()
asks "given the signal right now, should budget or creative change on
this tick." This module asks "over the last several ticks, has spend
actually been buying more interactions/impressions -- and if not, why
not." That second question is the one a business owner actually cares
about: a campaign can look perfectly healthy tick-by-tick (no drop, no
pause) while quietly wasting an increasing budget on a flat signal.

Same shape as governor.py on purpose: diagnose() is pure -- given a
campaign and its own recent decision history (already fetched by the
caller), it returns a diagnosis dict or None. It never touches storage
and never changes anything; it's read-only analysis layered on top of
data the platform is already logging on every tick.
"""

from .catalog import get_business

MIN_HISTORY_FOR_DIAGNOSIS = 6  # don't guess from a campaign that's barely started
LOOKBACK = 10                  # most recent decisions considered
MIN_BUDGET_LIFT_PCT = 5        # "budget rose" has to be a real move, not rounding noise
FLAT_BAND_PCT = 8              # signal considered "not moving" within +/- this % of its own mean
SIGNAL_IMPROVED_PCT = 5        # how much the back half has to beat the front half to count as "kept up"

MIN_HISTORY_FOR_EFFICIENCY = 4  # lower bar than a diagnosis -- this one is always on screen
STEADY_BAND_PCT = 6             # cost-per-unit move smaller than this reads as "holding steady"


def efficiency(campaign, history):
    """The always-on answer to "is this budget working". diagnose() below
    only speaks up when something is wrong, which means most of the time it
    returns None and the question goes unanswered -- this one always returns
    a reading so the platform can show a live verdict rather than silence.

    The measure is cost per interaction (physical) or cost per impression
    (digital): budget divided by the signal it bought. Falling cost = the
    same rupee is buying more, which is what "working" actually means.
    Compares the recent half of the window against the earlier half, same
    split diagnose() uses, so the two can never disagree about direction.

    history: newest-first decision rows, as repo.decision_history returns.
    Returns None only when there genuinely isn't enough logged yet."""
    recent = history[:LOOKBACK]
    if len(recent) < MIN_HISTORY_FOR_EFFICIENCY:
        return None

    ordered = list(reversed(recent))
    channel_type = campaign.get("channel_type")
    metric = "impressions" if channel_type == "digital" else "interactions"
    unit = "impression" if channel_type == "digital" else "interaction"

    # A paused campaign logs new_budget = 0; including those would report a
    # cost per impression of zero and read as spectacular efficiency, which
    # is exactly backwards. Only ticks that actually spent money count.
    pairs = [
        (h["new_budget"], h["live_value"]) for h in ordered
        if h.get("new_budget") and h.get("live_value") and h["live_value"] > 0
    ]
    if len(pairs) < MIN_HISTORY_FOR_EFFICIENCY:
        return None

    half = len(pairs) // 2
    early = pairs[:half] or pairs[:1]
    late = pairs[half:]

    def cost_per_unit(rows):
        spend = sum(b for b, _ in rows)
        units = sum(s for _, s in rows)
        return spend / units if units else None

    early_cpu = cost_per_unit(early)
    late_cpu = cost_per_unit(late)
    if not early_cpu or not late_cpu:
        return None

    change_pct = round((late_cpu - early_cpu) / early_cpu * 100, 1)

    if change_pct <= -STEADY_BAND_PCT:
        status, headline = "improving", f"Each {unit} is costing less than it was"
    elif change_pct >= STEADY_BAND_PCT:
        status, headline = "worsening", f"Each {unit} is costing more than it was"
    else:
        status, headline = "steady", f"Cost per {unit} is holding steady"

    return {
        "status": status,
        "headline": headline,
        "metric": metric,
        "unit": unit,
        "cost_per_unit": round(late_cpu, 2),
        "previous_cost_per_unit": round(early_cpu, 2),
        "change_pct": change_pct,
        "window_ticks": len(pairs),
    }


def diagnose(campaign, history, business=None):
    """history: this campaign's own decision rows, NEWEST FIRST (the same
    order repo.decision_history returns), each with at least live_value,
    new_budget, and creative_action. Returns None when there isn't enough
    history yet, or budget hasn't really been pushed up, or the signal DID
    keep up with it -- only returns something when spend rose and the
    payoff didn't follow, which is the one pattern worth a human's
    attention. Deliberately a simple heuristic over real logged history,
    not a statistical model -- it's meant to explain itself as plainly as
    the reasons a person would reach for first."""
    recent = history[:LOOKBACK]
    if len(recent) < MIN_HISTORY_FOR_DIAGNOSIS:
        return None

    ordered = list(reversed(recent))  # oldest to newest, for trend reasoning
    budgets = [h["new_budget"] for h in ordered if h.get("new_budget")]
    signals = [h["live_value"] for h in ordered]

    if len(budgets) < 2 or not signals or not budgets[0]:
        return None

    budget_change_pct = (budgets[-1] - budgets[0]) / budgets[0] * 100
    if budget_change_pct < MIN_BUDGET_LIFT_PCT:
        return None  # nothing to diagnose if budget hasn't actually been pushed up

    mean_signal = sum(signals) / len(signals)
    if mean_signal <= 0:
        return None

    half = len(signals) // 2
    early_mean = sum(signals[:half]) / half if half else signals[0]
    late_mean = sum(signals[half:]) / (len(signals) - half)
    if early_mean <= 0:
        return None
    signal_change_pct = (late_mean - early_mean) / early_mean * 100

    if signal_change_pct >= SIGNAL_IMPROVED_PCT:
        return None  # budget went up AND the signal followed -- working as intended

    signal_moved = (max(signals) - min(signals)) / mean_signal * 100 > FLAT_BAND_PCT
    recent_switch = next((h for h in ordered if h.get("creative_action") == "switched"), None)
    channel_type = campaign.get("channel_type")
    metric_word = "interactions" if channel_type == "physical" else "impressions"

    # The concrete "is the money working" number: if budget rose faster than
    # the signal did, cost-per-interaction/cost-per-impression rose too --
    # this restates budget_change_pct and signal_change_pct as the one figure
    # that answers the accountability question directly, without a second
    # pass over the raw history (both inputs are already validated above).
    signal_growth_factor = 1 + signal_change_pct / 100
    cost_per_unit_change_pct = (
        round((((1 + budget_change_pct / 100) / signal_growth_factor) - 1) * 100, 1)
        if signal_growth_factor > 0 else None
    )

    business = business or get_business(campaign.get("business_id"))
    target = (business or {}).get("target_demographic")
    audience_phrase = (
        f"your target {target['age_min']}-{target['age_max']} audience"
        if channel_type == "digital" and target else
        "the targeted audience"
    )

    if recent_switch:
        cause = "creative_fatigue"
        explanation = (
            f"Budget has gone up but {metric_word} haven't followed since the creative was last "
            "switched -- the current creative may have already run its course with this audience."
        )
    elif not signal_moved:
        if channel_type == "physical":
            cause = "inventory_ceiling"
            explanation = (
                "Budget has gone up but interactions have stayed essentially flat -- this "
                "placement may already be reaching everyone passing through it; more budget "
                "buys frequency, not more reach."
            )
        else:
            cause = "audience_saturation"
            cost_phrase = (
                f" -- cost per impression has risen roughly {cost_per_unit_change_pct:.0f}% over the "
                "same window"
                if cost_per_unit_change_pct is not None else ""
            )
            explanation = (
                f"Budget is up {budget_change_pct:.0f}% but impressions to {audience_phrase} have "
                f"stayed essentially flat{cost_phrase}. That segment may already be seeing this as "
                "often as it's going to; more budget is buying repeat impressions to people already "
                "reached, not new reach. Worth widening the target age range or refreshing creative "
                "before pushing budget further."
            )
    else:
        cause = "unclear"
        explanation = (
            f"Budget has gone up without a matching lift in {metric_word} -- worth a manual "
            "look at targeting and placement."
        )

    return {
        "cause": cause,
        "explanation": explanation,
        "window_ticks": len(recent),
        "budget_change_pct": round(budget_change_pct, 1),
        "signal_change_pct": round(signal_change_pct, 1),
        "cost_per_unit_change_pct": cost_per_unit_change_pct,
        "metric": metric_word,
    }
