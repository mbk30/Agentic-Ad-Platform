"""
Populates a fresh database with four physical-placement campaigns so
there's something live to see immediately on first run, without having
to generate and activate a plan first.

Each one belongs to a real business from catalog.BUSINESSES, chosen so
the placement actually suits that business (a Karachi food street for the
food-delivery brand, an Islamabad mall for the phone retailer, and so
on). An earlier version of this file parked all four under a placeholder
"DEMO" business with agency names in the business_name column, which left
them looking unowned on the Live Campaigns table and unreachable from the
Businesses page -- backfill() below repairs any database still in that
state, so an existing platform.db doesn't have to be deleted.
"""

from . import repository as repo
from .catalog import LOCATION_PROFILES, get_business, default_execution_mode
from .db import get_conn, reset_db, with_lock
from .auth import hash_password

# One internal (admin) login, plus one login per business -- the real
# shape of "an agency seat that sees everything" next to "a client seat
# scoped to just their own business." Obviously not production
# credentials; this is a prototype seeded for a local demo.
DEMO_USERS = [
    {"username": "admin", "password": "admin123", "role": "admin",
     "business_id": None, "display_name": "Teknosys Admin"},
    {"username": "urbanthreads", "password": "urban123", "role": "client",
     "business_id": "B01", "display_name": "UrbanThreads"},
    {"username": "quickbite", "password": "quick123", "role": "client",
     "business_id": "B02", "display_name": "QuickBite Express"},
    {"username": "techhub", "password": "tech123", "role": "client",
     "business_id": "B03", "display_name": "TechHub Mobile"},
]

# business_id is the source of truth here; the display name is looked up
# from the catalog at seed time rather than typed in again, so the name
# on a campaign row can never drift from the name on the Businesses page.
DEMO_CAMPAIGNS = [
    # Fashion retail on two Lahore shopping locations -- its two home-city
    # placements, and both index high on the shopper audience.
    {"campaign_id": "C201", "business_id": "B01", "location_id": "LOC01",
     "current_daily_budget": 15000, "max_daily_budget": 25000, "live_now": 5950,
     "creative_options": ["standard_promo", "evening_rush_promo"], "current_creative": "standard_promo"},
    {"campaign_id": "C202", "business_id": "B01", "location_id": "LOC02",
     "current_daily_budget": 8000, "max_daily_budget": 12000, "live_now": 3050,
     "creative_options": ["standard_promo", "weekend_sale"], "current_creative": "standard_promo"},
    # Food delivery on a Karachi food street -- students and diners, its
    # exact target tags, and the one location with a night-weighted pattern.
    {"campaign_id": "C203", "business_id": "B02", "location_id": "LOC03",
     "current_daily_budget": 6000, "max_daily_budget": 10000, "live_now": 1150,
     "creative_options": ["standard_promo", "dinner_deal"], "current_creative": "dinner_deal"},
    # Phone retailer on the Islamabad mall -- young professionals and
    # families, and the highest-reach placement in the catalog.
    {"campaign_id": "C204", "business_id": "B03", "location_id": "LOC04",
     "current_daily_budget": 20000, "max_daily_budget": 22000, "live_now": 6800,
     "creative_options": ["standard_promo", "evening_rush_promo"], "current_creative": "standard_promo"},
]


def run(fresh=True):
    if fresh:
        reset_db()
    for c in DEMO_CAMPAIGNS:
        profile = LOCATION_PROFILES[c["location_id"]]
        business = get_business(c["business_id"])
        repo.create_campaign(
            campaign_id=c["campaign_id"],
            business_id=c["business_id"],
            business_name=business["name"],
            channel_id=c["location_id"],
            channel_name=profile["name"],
            channel_type="physical",
            current_daily_budget=c["current_daily_budget"],
            max_daily_budget=c["max_daily_budget"],
            creative_options=c["creative_options"],
            current_creative=c["current_creative"],
            baseline_value=profile["baseline_interactions"],
            live_value=c["live_now"],
            execution_mode=default_execution_mode("physical"),
            activation_partner=profile.get("activation_partner", ""),
        )
    for u in DEMO_USERS:
        repo.create_user(
            username=u["username"],
            password_hash=hash_password(u["password"]),
            role=u["role"],
            business_id=u["business_id"],
            display_name=u["display_name"],
        )
    print(f"Seeded {len(DEMO_CAMPAIGNS)} demo campaigns and {len(DEMO_USERS)} demo logins.")


@with_lock
def backfill():
    """Repairs a database seeded by the older version of this file, where
    the four demo campaigns shared a placeholder business_id of 'DEMO' and
    carried an agency string as their business_name. Runs on every start
    against an existing database and is a no-op once there's nothing left
    to fix, so it costs one cheap query on a normal boot.

    Only touches rows that are still pointing at 'DEMO' -- a campaign the
    user has since reassigned, or one created through the planner, is left
    exactly as it is."""
    conn = get_conn()
    stale = conn.execute(
        "SELECT campaign_id FROM campaigns WHERE business_id = 'DEMO'"
    ).fetchall()
    if not stale:
        conn.close()
        return 0

    by_id = {c["campaign_id"]: c["business_id"] for c in DEMO_CAMPAIGNS}
    fixed = 0
    for row in stale:
        business = get_business(by_id.get(row["campaign_id"]))
        if not business:
            continue  # unknown campaign under DEMO: leave it rather than guess
        conn.execute(
            "UPDATE campaigns SET business_id = ?, business_name = ? WHERE campaign_id = ?",
            (business["business_id"], business["name"], row["campaign_id"]),
        )
        fixed += 1
    conn.commit()
    conn.close()
    if fixed:
        print(f"Reassigned {fixed} legacy demo campaign(s) to their real businesses.")
    return fixed


if __name__ == "__main__":
    run()
