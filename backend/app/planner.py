"""
The planning half of the product -- picks where a business with no
campaign yet should advertise and how to split its budget, across BOTH
physical hyperlocal locations and digital platforms (Meta, TikTok),
scored the same way in the same pool. Direct port of the prototype's
planner.py, now reading from catalog.py instead of two separate mock
files, with no change to the scoring logic itself.
"""

from .catalog import all_channels, demographic_fit

MAX_CHANNELS = 5

# A physical location with a poor demographic fit isn't disqualified outright
# (the interest-tag overlap above already does real filtering) -- age fit is
# one more signal layered on top, so it nudges the ranking rather than
# swamping it. 0.55 means "worst possible fit still keeps just over half its
# score"; a perfect 100% fit keeps all of it.
DEMOGRAPHIC_FIT_FLOOR = 0.55


def _tag_overlap_ratio(business_tags, channel_tags):
    business_tags = set(business_tags)
    channel_tags = set(channel_tags)
    if not business_tags:
        return 0.0
    return len(business_tags & channel_tags) / len(business_tags)


def _candidate_channels(business):
    candidates = []
    for channel_id, profile in all_channels().items():
        if profile["channel_type"] == "physical" and profile["city"] not in business["cities"]:
            continue
        overlap = _tag_overlap_ratio(business["target_tags"], profile["audience_tags"])
        if overlap <= 0:
            continue
        cost_efficiency = profile["avg_daily_reach"] / profile["daily_rate"]
        fit = demographic_fit(business, profile)
        candidates.append({
            "channel_id": channel_id,
            "profile": profile,
            "overlap": overlap,
            "cost_efficiency": cost_efficiency,
            "demographic_fit": fit,
        })
    return candidates


def _score(candidate, max_cost_efficiency):
    normalized_efficiency = candidate["cost_efficiency"] / max_cost_efficiency
    score = candidate["overlap"] * normalized_efficiency
    fit = candidate["demographic_fit"]
    if fit is not None:
        fit_multiplier = DEMOGRAPHIC_FIT_FLOOR + (1 - DEMOGRAPHIC_FIT_FLOOR) * (fit["fit_pct"] / 100)
        score *= fit_multiplier
    return round(score, 4)


def _best_daypart(hourly_pattern):
    best = max(hourly_pattern, key=hourly_pattern.get)
    return best


def build_plan(business):
    candidates = _candidate_channels(business)
    if not candidates:
        return {
            "business_id": business["business_id"],
            "business_name": business["name"],
            "recommended": [],
            "unallocated_budget": business["daily_budget"],
            "note": "No location or platform matched this business's target audience and "
                    "cities -- the candidate pool needs to grow, or the targeting needs to widen.",
        }

    max_cost_efficiency = max(c["cost_efficiency"] for c in candidates)
    for c in candidates:
        c["score"] = _score(c, max_cost_efficiency)

    candidates.sort(key=lambda c: c["score"], reverse=True)
    selected = candidates[:MAX_CHANNELS]

    while selected:
        total_score = sum(c["score"] for c in selected)
        under_funded = None
        for c in selected:
            share = business["daily_budget"] * (c["score"] / total_score)
            c["proposed_budget"] = round(share)
            if c["proposed_budget"] < c["profile"]["daily_rate"]:
                under_funded = c
        if under_funded is None:
            break
        selected.remove(under_funded)

    if not selected:
        cheapest = min(candidates, key=lambda c: c["profile"]["daily_rate"])
        return {
            "business_id": business["business_id"],
            "business_name": business["name"],
            "recommended": [],
            "unallocated_budget": business["daily_budget"],
            "note": f"Daily budget of Rs {business['daily_budget']:,} doesn't cover even the "
                    f"lowest-rate matching option ({cheapest['profile']['name']}, "
                    f"Rs {cheapest['profile']['daily_rate']:,}/day).",
        }

    allocated = sum(c["proposed_budget"] for c in selected)
    recommended = []
    for c in selected:
        daypart = _best_daypart(c["profile"]["hourly_pattern"])
        is_digital = c["profile"]["channel_type"] == "digital"
        scope_phrase = c["profile"].get("region_label", "nationwide") if is_digital else f"in {c['profile']['city']}"
        traffic_phrase = (
            f"Engagement on {c['profile']['name']} peaks in the {daypart} window, so that's "
            f"where ad delivery and creative energy should concentrate first."
            if is_digital else
            f"Foot traffic here peaks in the {daypart} window, so that's where budget and "
            f"creative energy should concentrate first."
        )
        matched = len(set(business["target_tags"]) & set(c["profile"]["audience_tags"]))
        fit = c["demographic_fit"]
        demo_phrase = (
            f" An estimated {fit['fit_pct']:.0f}% of this location's visitors fall inside the "
            f"target {business['target_demographic']['age_min']}-{business['target_demographic']['age_max']} "
            f"age range ({fit['label']} fit)."
            if fit is not None else ""
        )
        recommended.append({
            "channel_id": c["channel_id"],
            "name": c["profile"]["name"],
            "city": c["profile"]["city"],
            "category": c["profile"]["category"],
            "channel_type": c["profile"]["channel_type"],
            "proposed_daily_budget": c["proposed_budget"],
            "daily_rate": c["profile"]["daily_rate"],
            "recommended_daypart": daypart,
            "demographic_fit": fit,
            "reason": (
                f"Matches {matched} of {len(business['target_tags'])} target audience tags, and "
                f"returns {c['profile']['avg_daily_reach'] / c['profile']['daily_rate']:.1f} people "
                f"reached per rupee -- among the strongest cost-efficiency {scope_phrase} for this "
                f"audience.{demo_phrase} {traffic_phrase}"
            ),
        })

    return {
        "business_id": business["business_id"],
        "business_name": business["name"],
        "recommended": recommended,
        "unallocated_budget": business["daily_budget"] - allocated,
        "note": None,
    }
