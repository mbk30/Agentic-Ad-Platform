"""
Reference/catalogue data: example businesses, physical location profiles,
and digital channel profiles. This is data that describes the world the
planner chooses from -- it doesn't change while the service runs, so it
stays as plain config rather than living in the database, the same way a
real version would pull this from a locations table and a channels table
that are managed separately from live campaign state.

This is a direct port of mock_businesses.py, location_profiles.py, and
digital_profiles.py from the original prototype -- same data, same shape,
now imported by a real service instead of a demo script.
"""

BUSINESSES = [
    {
        "business_id": "B01",
        "name": "UrbanThreads (fashion retail)",
        "target_tags": ["young_professionals", "shoppers"],
        "cities": ["Lahore", "Islamabad"],
        "daily_budget": 40000,
        "target_demographic": {
            "age_min": 18, "age_max": 34, "genders": "all",
            "primary_segment": "Young adults, fashion-conscious shoppers",
        },
    },
    {
        "business_id": "B02",
        "name": "QuickBite Express (food delivery)",
        "target_tags": ["students", "diners", "commuters"],
        "cities": ["Lahore", "Karachi"],
        "daily_budget": 22000,
        "target_demographic": {
            "age_min": 18, "age_max": 40, "genders": "all",
            "primary_segment": "Students, diners, and daily commuters",
        },
    },
    {
        "business_id": "B03",
        "name": "TechHub Mobile (phone retailer)",
        "target_tags": ["young_professionals", "families"],
        "cities": ["Lahore", "Karachi", "Islamabad"],
        "daily_budget": 55000,
        "target_demographic": {
            "age_min": 22, "age_max": 45, "genders": "all",
            "primary_segment": "Young professionals and families",
        },
    },
]

# Age-band edges used by demographic_fit() below -- (inclusive_min, inclusive_max).
# "55+" is capped at 90 purely so the overlap math has a finite band width; it
# doesn't imply anyone stops existing at 90.
AGE_BANDS = {
    "18-24": (18, 24), "25-34": (25, 34), "35-44": (35, 44),
    "45-54": (45, 54), "55+": (55, 90),
}

DOOH_PARTNER = "GroupM Kinetic — programmatic DOOH"

LOCATION_PROFILES = {
    "LOC01": {
        "name": "Packages Mall, Lahore", "city": "Lahore", "category": "shopping_mall",
        "channel_type": "physical",
        "audience_tags": ["young_professionals", "families", "shoppers"],
        "daily_rate": 15000, "avg_daily_reach": 42000, "baseline_interactions": 4200,
        "hourly_pattern": {"morning": 0.3, "midday": 0.5, "evening": 1.0, "night": 0.6},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 28, "25-34": 32, "35-44": 22, "45-54": 12, "55+": 6},
    },
    "LOC02": {
        "name": "Liberty Market, Lahore", "city": "Lahore", "category": "retail_market",
        "channel_type": "physical",
        "audience_tags": ["shoppers", "families", "young_professionals"],
        "daily_rate": 8000, "avg_daily_reach": 26000, "baseline_interactions": 3100,
        "hourly_pattern": {"morning": 0.4, "midday": 0.7, "evening": 0.9, "night": 0.4},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 22, "25-34": 28, "35-44": 25, "45-54": 16, "55+": 9},
    },
    "LOC03": {
        "name": "Saddar Food Street, Karachi", "city": "Karachi", "category": "food_street",
        "channel_type": "physical",
        "audience_tags": ["students", "diners", "young_professionals"],
        "daily_rate": 6000, "avg_daily_reach": 21000, "baseline_interactions": 2800,
        "hourly_pattern": {"morning": 0.1, "midday": 0.3, "evening": 0.7, "night": 1.0},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 42, "25-34": 33, "35-44": 15, "45-54": 7, "55+": 3},
    },
    "LOC04": {
        "name": "Centaurus Mall, Islamabad", "city": "Islamabad", "category": "shopping_mall",
        "channel_type": "physical",
        "audience_tags": ["young_professionals", "families", "shoppers"],
        "daily_rate": 20000, "avg_daily_reach": 48000, "baseline_interactions": 5000,
        "hourly_pattern": {"morning": 0.3, "midday": 0.5, "evening": 1.0, "night": 0.5},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 26, "25-34": 34, "35-44": 23, "45-54": 12, "55+": 5},
    },
    "LOC05": {
        "name": "Punjab University Road, Lahore", "city": "Lahore", "category": "university_area",
        "channel_type": "physical",
        "audience_tags": ["students", "young_professionals"],
        "daily_rate": 5000, "avg_daily_reach": 19000, "baseline_interactions": 2600,
        "hourly_pattern": {"morning": 0.7, "midday": 1.0, "evening": 0.6, "night": 0.2},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 58, "25-34": 27, "35-44": 10, "45-54": 4, "55+": 1},
    },
    "LOC06": {
        "name": "I.I. Chundrigar Road, Karachi", "city": "Karachi", "category": "business_district",
        "channel_type": "physical",
        "audience_tags": ["young_professionals", "commuters"],
        "daily_rate": 18000, "avg_daily_reach": 39000, "baseline_interactions": 3900,
        "hourly_pattern": {"morning": 0.9, "midday": 0.6, "evening": 1.0, "night": 0.2},
        "activation_partner": DOOH_PARTNER,
        "demographic_profile": {"18-24": 12, "25-34": 38, "35-44": 30, "45-54": 15, "55+": 5},
    },
}

DIGITAL_CHANNELS = {
    "META": {
        "name": "Meta (Facebook & Instagram)", "city": "Nationwide", "category": "digital_ad_platform",
        "channel_type": "digital", "region_label": "nationwide on Meta",
        "audience_tags": ["young_professionals", "families", "shoppers", "commuters"],
        "daily_rate": 3000, "avg_daily_reach": 13500, "baseline_impressions": 13500,
        "hourly_pattern": {"morning": 0.4, "midday": 0.7, "evening": 1.0, "night": 0.6},
        "activation_partner": "Meta Marketing API",
    },
    "TIKTOK": {
        "name": "TikTok", "city": "Nationwide", "category": "digital_ad_platform",
        "channel_type": "digital", "region_label": "nationwide on TikTok",
        "audience_tags": ["students", "young_professionals", "diners"],
        "daily_rate": 2500, "avg_daily_reach": 13000, "baseline_impressions": 13000,
        "hourly_pattern": {"morning": 0.2, "midday": 0.5, "evening": 0.9, "night": 1.0},
        "activation_partner": "TikTok Marketing API",
    },
}

# Every physical "live interactions" reading in this system is an aggregated,
# anonymized count derived from network signal density near a location --
# never an individual subscriber's location or identity. This mirrors how
# Quantica (Jazz's existing geospatial analytics product) already frames
# its own footfall data, and is worth surfacing wherever a live physical
# reading is shown, not just documented once and forgotten.
PHYSICAL_SIGNAL_SOURCE_NOTE = (
    "Aggregated, anonymized interaction signal -- never individual "
    "subscriber-level location data."
)

# What a business channel type can do *today*: digital campaigns can be
# pushed straight to Meta's/TikTok's own Marketing APIs, so decisions can
# execute automatically. Physical placements route through a DOOH partner
# who has to place the actual buy, so until that integration exists, a
# physical decision is a recommendation, not a live write -- this is a
# starting default per channel type, not a hardcoded rule; a specific
# campaign can still be switched the other way once a real integration
# exists for it.
DEFAULT_EXECUTION_MODE = {"physical": "recommend_only", "digital": "automated"}


def default_execution_mode(channel_type):
    return DEFAULT_EXECUTION_MODE.get(channel_type, "recommend_only")


def all_channels():
    """Physical locations and digital channels, merged into one candidate pool."""
    merged = {}
    merged.update(LOCATION_PROFILES)
    merged.update(DIGITAL_CHANNELS)
    return merged


def get_business(business_id):
    for b in BUSINESSES:
        if b["business_id"] == business_id:
            return b
    return None


def get_channel_profile(channel_id):
    return all_channels().get(channel_id)


DEMOGRAPHIC_BOUNDS = {"age_min": (13, 90), "age_max": (13, 90)}
GENDER_OPTIONS = ["all", "female", "male"]


def resolve_demographic(business, stored_settings=None):
    """A business's effective targeting: whatever it was set to on the
    Settings page, falling back to the catalog default for anything not
    overridden. Pure -- the caller hands in the stored settings row, so
    catalog.py stays static config rather than reaching into the database.

    Everything that consumes targeting (the planner's fit scoring, the
    Meta/TikTok payload builder, the saturation diagnosis) goes through this,
    so changing the setting changes all three at once instead of leaving the
    UI saying one thing while the payload says another."""
    base = dict(business.get("target_demographic") or {})
    if not base:
        return None
    s = stored_settings or {}
    if s.get("target_age_min") is not None:
        base["age_min"] = int(s["target_age_min"])
    if s.get("target_age_max") is not None:
        base["age_max"] = int(s["target_age_max"])
    if s.get("target_genders"):
        base["genders"] = s["target_genders"]

    # A saved range can't be inverted; if it somehow is, treat it as a single
    # year rather than letting demographic_fit() compute negative overlap.
    if base["age_min"] > base["age_max"]:
        base["age_max"] = base["age_min"]
    return base


def business_with_demographic(business, stored_settings=None):
    """The business dict as the rest of the system should see it -- catalog
    reference data with the live, possibly-overridden targeting merged in."""
    if not business:
        return None
    resolved = resolve_demographic(business, stored_settings)
    return {**business, "target_demographic": resolved} if resolved else dict(business)


def demographic_fit(business, profile):
    """How well a physical location's typical visitor age mix overlaps a
    business's target age range -- e.g. a fashion retailer targeting
    18-34 gets a high score at a mall skewing young-adult, a low score at
    a business district skewing 35-54. Weights each age band's share of
    the location's foot traffic by how much of that band's own age range
    falls inside the target range, so a band that's only half-covered by
    the target only counts half. Returns None for a business with no
    target_demographic or a profile with no demographic_profile (digital
    channels don't carry one -- they target directly instead of being
    measured against a fixed population)."""
    target = business.get("target_demographic")
    bands = profile.get("demographic_profile")
    if not target or not bands:
        return None

    t_min, t_max = target["age_min"], target["age_max"]
    fit_pct = 0.0
    for band_name, band_share in bands.items():
        b_min, b_max = AGE_BANDS[band_name]
        overlap_width = min(b_max, t_max) - max(b_min, t_min) + 1
        band_width = b_max - b_min + 1
        overlap_ratio = max(0, overlap_width) / band_width
        fit_pct += band_share * overlap_ratio

    fit_pct = round(fit_pct, 1)
    if fit_pct >= 60:
        label = "high"
    elif fit_pct >= 35:
        label = "medium"
    else:
        label = "low"
    return {"fit_pct": fit_pct, "label": label}


def digital_targeting_spec(business):
    """The age/gender targeting block a real digital platform call would
    carry, built straight from the business's own target_demographic --
    the same field a physical location's fit score is compared against,
    just applied directly here instead of measured against a population."""
    target = business.get("target_demographic")
    if not target:
        return None
    return {
        "age_min": target["age_min"],
        "age_max": target["age_max"],
        "genders": target["genders"],
    }


def baseline_value(profile):
    """The 'normal' reading a live value is compared against -- a daily
    interaction count for a physical location, a daily impression count
    for a digital channel. Same field name (and same kind of number: a
    daily count, not a rate) either way, so the governor never needs to
    know which kind of channel it's looking at."""
    if profile["channel_type"] == "digital":
        return profile["baseline_impressions"]
    return profile["baseline_interactions"]
