"""
All reads/writes to the campaigns and decisions tables go through here --
keeps SQL out of the route handlers and the scheduler, same
separation-of-concerns habit as the rest of this codebase.
"""

import json
from .db import get_conn, dict_row, with_lock


@with_lock
def create_campaign(campaign_id, business_id, business_name, channel_id, channel_name,
                     channel_type, current_daily_budget, max_daily_budget,
                     creative_options, current_creative, baseline_value, live_value,
                     execution_mode="recommend_only", activation_partner=""):
    conn = get_conn()
    conn.execute(
        """INSERT INTO campaigns
           (campaign_id, business_id, business_name, channel_id, channel_name, channel_type,
            current_daily_budget, max_daily_budget, creative_options, current_creative,
            baseline_value, live_value, execution_mode, activation_partner)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (campaign_id, business_id, business_name, channel_id, channel_name, channel_type,
         current_daily_budget, max_daily_budget, json.dumps(creative_options), current_creative,
         baseline_value, live_value, execution_mode, activation_partner),
    )
    conn.commit()
    conn.close()


@with_lock
def list_campaigns(active_only=True):
    conn = get_conn()
    q = "SELECT * FROM campaigns"
    if active_only:
        q += " WHERE active = 1"
    q += " ORDER BY id ASC"
    rows = conn.execute(q).fetchall()
    conn.close()
    return [dict_row(r) for r in rows]


@with_lock
def get_campaign(campaign_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM campaigns WHERE campaign_id = ?", (campaign_id,)).fetchone()
    conn.close()
    return dict_row(row) if row else None


@with_lock
def update_campaign_after_decision(campaign_id, new_budget, new_creative, still_active):
    conn = get_conn()
    conn.execute(
        "UPDATE campaigns SET current_daily_budget = ?, current_creative = ?, active = ? WHERE campaign_id = ?",
        (new_budget, new_creative, 1 if still_active else 0, campaign_id),
    )
    conn.commit()
    conn.close()


@with_lock
def set_live_value(campaign_id, live_value):
    conn = get_conn()
    conn.execute("UPDATE campaigns SET live_value = ? WHERE campaign_id = ?", (live_value, campaign_id))
    conn.commit()
    conn.close()


@with_lock
def set_max_daily_budget(campaign_id, max_daily_budget):
    """Raises (or otherwise changes) a campaign's authorized ceiling --
    the one field a human approving a blocked boost actually needs to
    touch. Never called by the scheduler or governor themselves; only by
    the explicit review/approve action, so the ceiling only ever moves
    when a person decided it should."""
    conn = get_conn()
    conn.execute("UPDATE campaigns SET max_daily_budget = ? WHERE campaign_id = ?", (max_daily_budget, campaign_id))
    conn.commit()
    conn.close()


@with_lock
def set_active(campaign_id, active):
    """A deliberate, manual stop/resume -- distinct from the scheduler's
    automatic 'pause' decision (which zeroes the budget but leaves the
    campaign live and re-evaluated every tick). This actually removes it
    from (or returns it to) every active-only query, including the
    scheduler's own loop."""
    conn = get_conn()
    conn.execute("UPDATE campaigns SET active = ? WHERE campaign_id = ?", (1 if active else 0, campaign_id))
    conn.commit()
    conn.close()


@with_lock
def record_decision(campaign_id, decision, live_value, baseline_value):
    conn = get_conn()
    conn.execute(
        """INSERT INTO decisions
           (campaign_id, situation, deviation_pct, budget_action, new_budget, review_required,
            budget_note, creative_action, new_creative, live_value, baseline_value)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (campaign_id, decision["situation"], decision["deviation_pct"], decision["budget_action"],
         decision["new_budget"], 1 if decision["review_required"] else 0, decision["budget_note"],
         decision["creative_action"], decision["new_creative"], live_value, baseline_value),
    )
    conn.commit()
    conn.close()


@with_lock
def latest_decision(campaign_id):
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM decisions WHERE campaign_id = ? ORDER BY id DESC LIMIT 1", (campaign_id,)
    ).fetchone()
    conn.close()
    return dict_row(row) if row else None


@with_lock
def decision_history(campaign_id, limit=20):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM decisions WHERE campaign_id = ? ORDER BY id DESC LIMIT ?", (campaign_id, limit)
    ).fetchall()
    conn.close()
    return [dict_row(r) for r in rows]


@with_lock
def recent_decisions_by_campaign(campaign_ids, per_campaign_limit=10):
    """The last N decisions for EACH of several campaigns, in one query
    instead of one query per campaign. The efficiency reading on the
    Overview and Live Campaigns pages needs per-campaign history for every
    campaign at once, on a few-second poll -- doing that as a loop of
    decision_history() calls would mean N round trips per poll, which is
    the thing that kept the diagnosis off those pages in the first place.

    Returns {campaign_id: [rows newest-first]}, same row shape as
    decision_history(), so callers can hand either one to diagnostics."""
    if not campaign_ids:
        return {}
    conn = get_conn()
    placeholders = ",".join("?" for _ in campaign_ids)
    rows = conn.execute(
        f"""
        SELECT * FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY campaign_id ORDER BY id DESC) AS rn
            FROM decisions WHERE campaign_id IN ({placeholders})
        ) WHERE rn <= ?
        ORDER BY campaign_id, id DESC
        """,
        (*campaign_ids, per_campaign_limit),
    ).fetchall()
    conn.close()

    grouped = {cid: [] for cid in campaign_ids}
    for r in rows:
        row = dict_row(r)
        row.pop("rn", None)
        grouped[row["campaign_id"]].append(row)
    return grouped


@with_lock
def global_decision_history(limit=50, business_id=None):
    """Most recent decisions across every campaign, joined with the
    campaign/business/channel names they belong to -- what the History
    page reads. Separate from decision_history(), which is scoped to one
    campaign. business_id, when given, scopes this to one business's
    campaigns only -- what a client login sees."""
    conn = get_conn()
    q = """SELECT d.*, c.business_name, c.channel_name, c.channel_type
           FROM decisions d
           JOIN campaigns c ON c.campaign_id = d.campaign_id"""
    params = []
    if business_id:
        q += " WHERE c.business_id = ?"
        params.append(business_id)
    q += " ORDER BY d.id DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict_row(r) for r in rows]


@with_lock
def summary_counts(business_id=None):
    """Aggregate counts for the Overview page: campaigns by channel type,
    total authorized daily budget, and how many decisions of each kind
    have ever been logged. business_id, when given, scopes this to one
    business only -- what a client login sees."""
    conn = get_conn()
    q = "SELECT * FROM campaigns WHERE active = 1"
    params = []
    if business_id:
        q += " AND business_id = ?"
        params.append(business_id)
    campaigns = conn.execute(q, params).fetchall()

    dq = "SELECT COUNT(*) as n FROM decisions d JOIN campaigns c ON c.campaign_id = d.campaign_id"
    dparams = []
    if business_id:
        dq += " WHERE c.business_id = ?"
        dparams.append(business_id)
    total_decisions = conn.execute(dq, dparams).fetchone()["n"]
    conn.close()
    campaigns = [dict_row(r) for r in campaigns]
    return {
        "campaign_count": len(campaigns),
        "physical_count": sum(1 for c in campaigns if c["channel_type"] == "physical"),
        "digital_count": sum(1 for c in campaigns if c["channel_type"] == "digital"),
        "total_daily_budget": sum(c["current_daily_budget"] for c in campaigns),
        "physical_daily_budget": sum(c["current_daily_budget"] for c in campaigns if c["channel_type"] == "physical"),
        "digital_daily_budget": sum(c["current_daily_budget"] for c in campaigns if c["channel_type"] == "digital"),
        "total_decisions_logged": total_decisions,
    }


@with_lock
def next_campaign_seq():
    conn = get_conn()
    row = conn.execute("SELECT COUNT(*) as n FROM campaigns").fetchone()
    conn.close()
    return row["n"] + 1


@with_lock
def create_user(username, password_hash, role, business_id, display_name):
    conn = get_conn()
    conn.execute(
        "INSERT INTO users (username, password_hash, role, business_id, display_name) VALUES (?, ?, ?, ?, ?)",
        (username, password_hash, role, business_id, display_name),
    )
    conn.commit()
    conn.close()


@with_lock
def get_user_by_username(username):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    return dict_row(row) if row else None


@with_lock
def get_user_by_id(user_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict_row(row) if row else None


@with_lock
def list_campaigns_for_business(business_id, active_only=True):
    conn = get_conn()
    q = "SELECT * FROM campaigns WHERE business_id = ?"
    if active_only:
        q += " AND active = 1"
    q += " ORDER BY id ASC"
    rows = conn.execute(q, (business_id,)).fetchall()
    conn.close()
    return [dict_row(r) for r in rows]


@with_lock
def get_business_settings(business_id):
    conn = get_conn()
    row = conn.execute("SELECT * FROM business_settings WHERE business_id = ?", (business_id,)).fetchone()
    conn.close()
    return dict_row(row) if row else None


SETTINGS_COLUMNS = [
    "spike_threshold_pct", "drop_threshold_pct", "severe_drop_threshold_pct",
    "max_auto_boost_pct", "max_auto_cut_pct",
    "target_age_min", "target_age_max", "target_genders",
]


@with_lock
def upsert_business_settings(business_id, **fields):
    """Writes only the columns actually passed in. This matters now that one
    row holds two independent groups of settings -- the governor thresholds
    and the demographic targeting, saved from two different forms. Writing
    the full column list every time (the old behavior) meant saving one form
    silently nulled the other's values."""
    conn = get_conn()
    row = conn.execute("SELECT * FROM business_settings WHERE business_id = ?", (business_id,)).fetchone()
    incoming = {c: fields[c] for c in SETTINGS_COLUMNS if c in fields}
    if not incoming:
        conn.close()
        return

    if row:
        conn.execute(
            f"UPDATE business_settings SET {', '.join(f'{c} = ?' for c in incoming)} WHERE business_id = ?",
            (*incoming.values(), business_id),
        )
    else:
        cols = list(incoming)
        conn.execute(
            f"INSERT INTO business_settings (business_id, {', '.join(cols)}) "
            f"VALUES (?, {', '.join(['?'] * len(cols))})",
            (business_id, *incoming.values()),
        )
    conn.commit()
    conn.close()


@with_lock
def business_stats():
    """Per-business_id rollup used by the Businesses list page: campaign
    count and total authorized daily budget, computed from live campaign
    rows rather than the static catalog, so it reflects what's actually
    running right now."""
    conn = get_conn()
    rows = conn.execute(
        """SELECT business_id, business_name, COUNT(*) as campaign_count,
                  SUM(current_daily_budget) as total_daily_budget,
                  SUM(CASE WHEN channel_type = 'digital'  THEN 1 ELSE 0 END) as digital_count,
                  SUM(CASE WHEN channel_type = 'physical' THEN 1 ELSE 0 END) as physical_count
           FROM campaigns WHERE active = 1 GROUP BY business_id"""
    ).fetchall()
    conn.close()
    return {r["business_id"]: dict_row(r) for r in rows}
