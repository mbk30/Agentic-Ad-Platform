"""
Translates an abstract governor decision into the shape a real activation
target would actually receive. This is deliberately the one place that
knows the difference between "a Meta campaign" and "a TikTok campaign"
and "a DOOH partner's programmatic brief" -- everything upstream
(planner.py, governor.py) stays completely unaware of any of this, and
would not need to change if a new digital platform or physical partner
were added here.

Nothing in this module makes a real network call yet -- these are the
exact payload shapes a live write-integration would send, using each
platform's real field names, so swapping in a real HTTP call later is a
transport change, not a redesign.
"""

from .catalog import get_channel_profile, default_execution_mode, get_business, digital_targeting_spec, demographic_fit

STATUS_FROM_ACTION = {
    "boost": "ACTIVE", "no_change": "ACTIVE", "cut": "ACTIVE",
    "boost_blocked": "ACTIVE", "pause": "PAUSED",
}

FLIGHT_STATUS_FROM_ACTION = {
    "boost": "LIVE", "no_change": "LIVE", "cut": "LIVE",
    "boost_blocked": "HELD_FOR_APPROVAL", "pause": "PAUSED",
}


def build_instruction(campaign, decision, business=None):
    """campaign: a campaign row (dict) including channel_id/channel_type.
    decision: the dict returned by governor.decide(). business: the owning
    business with its *resolved* targeting already merged in (see
    catalog.business_with_demographic) -- pass it so the payload reflects
    what the Settings page currently says; omitting it falls back to the
    catalog default, which is right for callers with no request context.
    Returns the payload that would actually be sent to wherever this channel
    executes, plus the execution_mode/activation_partner it goes through."""
    channel_type = campaign["channel_type"]
    profile = get_channel_profile(campaign["channel_id"]) or {}
    execution_mode = campaign.get("execution_mode") or default_execution_mode(channel_type)
    activation_partner = campaign.get("activation_partner") or profile.get("activation_partner", "")
    business = business or get_business(campaign["business_id"])

    if channel_type == "digital":
        payload = _digital_payload(campaign, decision, business)
    else:
        payload = _physical_payload(campaign, decision, profile, business)

    return {
        "execution_mode": execution_mode,
        "activation_partner": activation_partner,
        "payload": payload,
    }


# Each platform encodes gender its own way -- Meta as a numeric list
# (1 = male, 2 = female, both = everyone), TikTok as a string enum. Mapping
# them here keeps the platform-specific spelling in the one module that is
# supposed to know about platform-specific spelling.
META_GENDERS = {"all": [1, 2], "male": [1], "female": [2]}
TIKTOK_GENDERS = {"all": "GENDER_UNLIMITED", "male": "GENDER_MALE", "female": "GENDER_FEMALE"}


def _tiktok_age_groups(age_min, age_max):
    """TikTok's Marketing API targets age as a set of fixed buckets rather
    than a min/max range -- this maps a business's target range onto the
    buckets it overlaps, the same age-band-overlap idea catalog.py's
    demographic_fit() uses for physical locations."""
    buckets = [
        ("AGE_18_24", 18, 24), ("AGE_25_34", 25, 34), ("AGE_35_44", 35, 44),
        ("AGE_45_54", 45, 54), ("AGE_55_100", 55, 100),
    ]
    return [name for name, lo, hi in buckets if lo <= age_max and hi >= age_min]


def _digital_payload(campaign, decision, business):
    """Shaped like each platform's own Marketing API -- Meta's adset
    budget/status update, or TikTok's campaign update call -- so this
    reads as one integration step away from real, not a made-up format.
    The targeting block comes from the owning business's target_demographic
    (catalog.py) -- the same audience definition a physical location's fit
    score is measured against in the planner, applied directly here since a
    digital platform can be told who to show the ad to rather than measured
    against a fixed population."""
    targeting = digital_targeting_spec(business) if business else None

    if campaign["channel_id"] == "TIKTOK":
        payload = {
            "platform": "tiktok_marketing_api",
            "endpoint": "POST /open_api/v1.3/campaign/update/",
            "advertiser_id": "<client_advertiser_id>",
            "campaign_id": campaign["campaign_id"],
            "budget": decision["new_budget"],
            "operation_status": "DISABLE" if decision["budget_action"] == "pause" else "ENABLE",
            "creative_material_id": decision["new_creative"],
        }
        if targeting:
            payload["age_groups"] = _tiktok_age_groups(targeting["age_min"], targeting["age_max"])
            payload["gender"] = TIKTOK_GENDERS.get(targeting["genders"], "GENDER_UNLIMITED")
        return payload

    # Default to Meta's shape (also covers any future Meta-like platform).
    payload = {
        "platform": "meta_marketing_api",
        "endpoint": f"POST /v20.0/{campaign['campaign_id']}",
        "ad_account_id": "act_<client_ad_account_id>",
        "adset_id": campaign["campaign_id"],
        "daily_budget": decision["new_budget"],
        "status": STATUS_FROM_ACTION.get(decision["budget_action"], "ACTIVE"),
        "creative_id": decision["new_creative"],
    }
    if targeting:
        payload["targeting"] = {
            "age_min": targeting["age_min"],
            "age_max": targeting["age_max"],
            "genders": META_GENDERS.get(targeting["genders"], [1, 2]),
        }
    return payload


def _physical_payload(campaign, decision, profile, business):
    """Shaped like a programmatic DOOH brief -- what would actually go to
    a partner like GroupM/Kinetic's system, since Jazz doesn't own or
    directly control the physical screens itself."""
    fit = demographic_fit(business, profile) if business else None
    payload = {
        "channel": "physical_dooh",
        "inventory_id": campaign["channel_id"],
        "flight_status": FLIGHT_STATUS_FROM_ACTION.get(decision["budget_action"], "LIVE"),
        "daily_spend_allocation": decision["new_budget"],
        "daypart_weighting": profile.get("hourly_pattern", {}),
        "creative_asset": decision["new_creative"],
        "trigger_reason": decision["budget_note"],
    }
    if fit is not None:
        payload["target_demographic_fit"] = fit
    return payload
