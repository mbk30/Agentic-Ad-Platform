"""
The REST API. Thin on purpose -- every route just calls into planner.py,
governor.py, catalog.py, repository.py, or auth.py and shapes the
response; no decision logic lives here. This is what the frontend now
talks to instead of embedding all of this itself.

Every data route requires a login. Role decides scope: "admin" (an
internal Jazz/agency seat) sees every business; "client" (a single
business's own login) is scoped server-side to just that business_id --
never trusted from anything the client's request itself claims.
"""

import random

from flask import Flask, jsonify, request, session

from . import repository as repo
from .catalog import (
    BUSINESSES, get_business, get_channel_profile, baseline_value,
    default_execution_mode, PHYSICAL_SIGNAL_SOURCE_NOTE,
    business_with_demographic, demographic_fit, GENDER_OPTIONS,
)
from .planner import build_plan
from .governor import decide, resolve_thresholds, DEFAULTS as THRESHOLD_DEFAULTS
from .activation import build_instruction
from .auth import verify_login, current_user, login_required, admin_required, public_user
from . import agent
from . import diagnostics

app = Flask(__name__)
# Fine for a local prototype -- a real deployment would pull this from an
# environment variable / secret manager rather than hardcoding it.
app.secret_key = "dev-only-secret-do-not-use-in-production"
app.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_SECURE=False)


@app.after_request
def add_cors_headers(response):
    # Reflect the request's own origin rather than "*" -- cookies (used
    # for the session) only travel cross-origin when the response names
    # the exact origin and explicitly allows credentials.
    origin = request.headers.get("Origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/api/<path:_any>", methods=["OPTIONS"])
def cors_preflight(_any):
    return "", 204


@app.route("/api/health")
def health():
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------- auth --

@app.route("/api/auth/login", methods=["POST"])
def login():
    body = request.get_json(force=True)
    user = verify_login(body.get("username", ""), body.get("password", ""))
    if not user:
        return jsonify({"error": "incorrect username or password"}), 401
    session["user_id"] = user["id"]
    return jsonify(public_user(user))


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"status": "ok"})


@app.route("/api/auth/me")
def me():
    user = current_user()
    if not user:
        return jsonify({"error": "not authenticated"}), 401
    return jsonify(public_user(user))


# ---------------------------------------------------------- businesses --

def _business_with_stats(business, stats_by_id):
    stats = stats_by_id.get(business["business_id"], {})
    return {
        **business,
        "campaign_count": stats.get("campaign_count", 0),
        "total_daily_budget": stats.get("total_daily_budget", 0),
        "digital_count": stats.get("digital_count", 0),
        "physical_count": stats.get("physical_count", 0),
    }


@app.route("/api/businesses")
@login_required
def list_businesses(user):
    stats_by_id = repo.business_stats()
    if user["role"] == "admin":
        return jsonify([
            _business_with_stats(_resolved_business(b["business_id"]), stats_by_id) for b in BUSINESSES
        ])
    business = _resolved_business(user["business_id"])
    return jsonify([_business_with_stats(business, stats_by_id)] if business else [])


@app.route("/api/businesses/<business_id>")
@login_required
def business_detail(user, business_id):
    if user["role"] != "admin" and user["business_id"] != business_id:
        return jsonify({"error": "not authorized for this business"}), 403
    business = _resolved_business(business_id)
    if not business:
        return jsonify({"error": "unknown business_id"}), 404
    campaigns = repo.list_campaigns_for_business(business_id, active_only=True)
    return jsonify({
        "business": business,
        "campaigns": [_campaign_view(c) for c in campaigns],
    })


# ----------------------------------------------------------------- plan --

@app.route("/api/plan", methods=["POST"])
@admin_required
def plan(user):
    body = request.get_json(force=True)
    business = _resolved_business(body.get("business_id"))
    if not business:
        return jsonify({"error": "unknown business_id"}), 404

    daily_budget = body.get("daily_budget")
    working_business = dict(business)
    if daily_budget is not None:
        working_business["daily_budget"] = int(daily_budget)

    result = build_plan(working_business)
    return jsonify(result)


def _thresholds_for(business_id):
    """A business's own tuned thresholds if it has any (Settings page),
    merged over the platform defaults for anything it hasn't overridden."""
    return resolve_thresholds(repo.get_business_settings(business_id))


def _resolved_business(business_id):
    """The business as everything downstream should see it: catalog data
    with its live, Settings-page-editable demographic targeting merged in."""
    return business_with_demographic(get_business(business_id), repo.get_business_settings(business_id))


def _campaign_view(campaign, thresholds=None, include_diagnosis=False):
    """A campaign row plus the freshest decision computed against its
    current live value -- recomputed on read, same principle the original
    render() used, so the decision is always live-accurate. The
    "instruction" is what would actually be sent to Meta/TikTok's API or
    handed to the DOOH partner -- built server-side by activation.py so
    the frontend just displays it rather than constructing it itself.

    include_diagnosis is off by default: the diagnosis needs its own
    decision-history query per campaign, which isn't worth paying on
    every few-second poll of Live Campaigns. Only the routes that
    actually show it (Campaign Detail, Alerts) turn it on."""
    if thresholds is None:
        thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    latest = repo.latest_decision(campaign["campaign_id"])
    business = _resolved_business(campaign["business_id"])
    profile = get_channel_profile(campaign["channel_id"]) or {}

    # What this campaign is actually aimed at, and how well the placement
    # matches it. Digital targets the segment directly; physical can only be
    # scored against who already passes the location -- so "fit" is present
    # for physical and absent for digital, and the UI says so either way.
    targeting = {
        "demographic": (business or {}).get("target_demographic"),
        "mode": "direct" if campaign["channel_type"] == "digital" else "fit_scored",
        "fit": demographic_fit(business, profile) if business else None,
    }

    view = {
        **campaign,
        "decision": decision,
        "instruction": build_instruction(campaign, decision, business=business),
        "data_source_note": PHYSICAL_SIGNAL_SOURCE_NOTE if campaign["channel_type"] == "physical" else None,
        "last_decision_at": latest["ts"] if latest else None,
        "targeting": targeting,
    }
    if include_diagnosis:
        # One history read feeds both: efficiency() is the always-on reading,
        # diagnose() is the "and here's why" that only speaks up on a problem.
        history = repo.decision_history(campaign["campaign_id"], limit=diagnostics.LOOKBACK)
        view["diagnosis"] = diagnostics.diagnose(campaign, history, business=business)
        view["efficiency"] = diagnostics.efficiency(campaign, history)
    return view


def _efficiency_by_campaign(campaigns):
    """Efficiency readings for a whole list of campaigns using ONE history
    query for the set, rather than one per campaign -- this is what makes it
    affordable to show on the frequently-polled Live Campaigns list."""
    ids = [c["campaign_id"] for c in campaigns]
    histories = repo.recent_decisions_by_campaign(ids, per_campaign_limit=diagnostics.LOOKBACK)
    return {
        c["campaign_id"]: diagnostics.efficiency(c, histories.get(c["campaign_id"], []))
        for c in campaigns
    }


@app.route("/api/campaigns")
@login_required
def list_campaigns(user):
    if user["role"] == "admin":
        campaigns = repo.list_campaigns(active_only=True)
    else:
        campaigns = repo.list_campaigns_for_business(user["business_id"], active_only=True)
    eff = _efficiency_by_campaign(campaigns)
    return jsonify([
        {**_campaign_view(c), "efficiency": eff.get(c["campaign_id"])}
        for c in campaigns
    ])


def _owned_campaign_or_none(user, campaign_id):
    campaign = repo.get_campaign(campaign_id)
    if not campaign:
        return None
    if user["role"] != "admin" and campaign["business_id"] != user["business_id"]:
        return None
    return campaign


@app.route("/api/campaigns/<campaign_id>")
@login_required
def campaign_detail(user, campaign_id):
    campaign = _owned_campaign_or_none(user, campaign_id)
    if not campaign:
        return jsonify({"error": "unknown campaign_id"}), 404
    return jsonify({
        **_campaign_view(campaign, include_diagnosis=True),
        "history": repo.decision_history(campaign_id, limit=200),
    })


@app.route("/api/campaigns/<campaign_id>/history")
@login_required
def campaign_history(user, campaign_id):
    campaign = _owned_campaign_or_none(user, campaign_id)
    if not campaign:
        return jsonify({"error": "unknown campaign_id"}), 404
    return jsonify(repo.decision_history(campaign_id))


@app.route("/api/decisions")
@login_required
def all_decisions(user):
    limit = request.args.get("limit", default=50, type=int)
    business_id = None if user["role"] == "admin" else user["business_id"]
    return jsonify(repo.global_decision_history(limit, business_id=business_id))


@app.route("/api/summary")
@login_required
def summary(user):
    """Overview's numbers, plus a portfolio-level answer to "is the budget
    working" -- how many campaigns are getting cheaper per impression /
    interaction, how many are getting more expensive, and how many are
    holding steady. Rolls up the same per-campaign efficiency reading the
    campaign pages show, so the headline can never disagree with the detail."""
    business_id = None if user["role"] == "admin" else user["business_id"]
    counts = repo.summary_counts(business_id=business_id)

    if business_id:
        campaigns = repo.list_campaigns_for_business(business_id, active_only=True)
    else:
        campaigns = repo.list_campaigns(active_only=True)

    readings = [r for r in _efficiency_by_campaign(campaigns).values() if r]
    tally = {"improving": 0, "steady": 0, "worsening": 0}
    for r in readings:
        tally[r["status"]] += 1

    if not readings:
        headline, status = "Not enough history yet", "warming_up"
    elif tally["worsening"] > tally["improving"]:
        headline, status = f"{tally['worsening']} getting more expensive", "worsening"
    elif tally["improving"] > 0:
        headline, status = f"{tally['improving']} getting cheaper", "improving"
    else:
        headline, status = "Holding steady", "steady"

    counts["efficiency_rollup"] = {
        **tally,
        "measured": len(readings),
        "status": status,
        "headline": headline,
    }
    return jsonify(counts)


@app.route("/api/campaigns/activate", methods=["POST"])
@admin_required
def activate(user):
    body = request.get_json(force=True)
    business = _resolved_business(body.get("business_id"))
    if not business:
        return jsonify({"error": "unknown business_id"}), 404

    daily_budget = body.get("daily_budget")
    working_business = dict(business)
    if daily_budget is not None:
        working_business["daily_budget"] = int(daily_budget)

    plan_result = build_plan(working_business)
    if plan_result["note"]:
        return jsonify({"error": plan_result["note"]}), 400

    created = []
    seq_start = repo.next_campaign_seq()
    for i, r in enumerate(plan_result["recommended"], start=seq_start):
        profile = get_channel_profile(r["channel_id"])
        baseline = baseline_value(profile)
        campaign_id = f"{business['business_id']}-{i:02d}"
        initial_live = round(baseline * random.uniform(0.85, 1.15), 2)

        repo.create_campaign(
            campaign_id=campaign_id,
            business_id=business["business_id"],
            business_name=business["name"],
            channel_id=r["channel_id"],
            channel_name=r["name"],
            channel_type=r["channel_type"],
            current_daily_budget=r["proposed_daily_budget"],
            max_daily_budget=round(r["proposed_daily_budget"] * 1.3),
            creative_options=(
                ["standard_promo", "high_engagement_variant"] if r["channel_type"] == "digital"
                else ["standard_promo", "evening_rush_promo"]
            ),
            current_creative="standard_promo",
            baseline_value=baseline,
            live_value=initial_live,
            execution_mode=default_execution_mode(r["channel_type"]),
            activation_partner=profile.get("activation_partner", ""),
        )
        created.append(repo.get_campaign(campaign_id))

    return jsonify([_campaign_view(c) for c in created])


@app.route("/api/campaigns/<campaign_id>/simulate", methods=["POST"])
@login_required
def simulate(user, campaign_id):
    body = request.get_json(force=True)
    value = body.get("value")
    if value is None:
        return jsonify({"error": "value is required"}), 400

    campaign = _owned_campaign_or_none(user, campaign_id)
    if not campaign:
        return jsonify({"error": "unknown campaign_id"}), 404

    repo.set_live_value(campaign_id, float(value))
    campaign["live_value"] = float(value)
    thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    repo.record_decision(campaign_id, decision, float(value), campaign["baseline_value"])

    return jsonify(_campaign_view(repo.get_campaign(campaign_id), thresholds))


# ------------------------------------------------------- review / alerts --

@app.route("/api/campaigns/<campaign_id>/review", methods=["POST"])
@login_required
def review_campaign(user, campaign_id):
    """The action behind the 'held for approval' badge. A blocked boost
    just sits there recomputing the same blocked decision forever unless
    someone actually decides -- this is that decision, made real:
    "approve" raises the campaign's ceiling so the boost the governor
    already wanted to make can go through on the very next read; "reject"
    logs that a human looked at it and chose not to, as its own audit
    entry, without touching the budget."""
    body = request.get_json(force=True)
    action = body.get("action")
    if action not in ("approve", "reject"):
        return jsonify({"error": "action must be 'approve' or 'reject'"}), 400

    campaign = _owned_campaign_or_none(user, campaign_id)
    if not campaign:
        return jsonify({"error": "unknown campaign_id"}), 404

    thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    if decision["budget_action"] != "boost_blocked":
        return jsonify({"error": "this campaign isn't currently held for approval"}), 400

    if action == "approve":
        new_ceiling = decision["proposed_budget"]  # what the governor actually wanted to boost to
        repo.set_max_daily_budget(campaign_id, new_ceiling)
        campaign["max_daily_budget"] = new_ceiling
        final_decision = decide(campaign, campaign["channel_type"], thresholds)
        repo.record_decision(campaign_id, final_decision, campaign["live_value"], campaign["baseline_value"])
    else:
        rejected_note = f"Reviewed by {user['display_name']}: held at current budget, ceiling not raised."
        manual_decision = {**decision, "budget_action": "no_change", "new_budget": campaign["current_daily_budget"],
                            "review_required": False, "budget_note": rejected_note}
        repo.record_decision(campaign_id, manual_decision, campaign["live_value"], campaign["baseline_value"])

    return jsonify(_campaign_view(repo.get_campaign(campaign_id), thresholds))


@app.route("/api/alerts")
@login_required
def alerts(user):
    """Every campaign currently needing a human's attention -- held for
    approval, paused, or quietly showing diminishing returns on rising
    budget -- across whatever this login can see. Reuses the same
    role-scoped campaign list and decision logic as everywhere else
    rather than a separate query, so an alert can never drift out of
    sync with what Live Campaigns itself would show."""
    if user["role"] == "admin":
        campaigns = repo.list_campaigns(active_only=True)
    else:
        campaigns = repo.list_campaigns_for_business(user["business_id"], active_only=True)
    views = [_campaign_view(c, include_diagnosis=True) for c in campaigns]
    return jsonify([
        v for v in views
        if v["decision"]["budget_action"] in ("boost_blocked", "pause") or v.get("diagnosis")
    ])


# ------------------------------------------------------------- settings --

@app.route("/api/businesses/<business_id>/settings")
@login_required
def get_settings(user, business_id):
    if user["role"] != "admin" and user["business_id"] != business_id:
        return jsonify({"error": "not authorized for this business"}), 403
    return jsonify(_settings_payload(business_id))


def _settings_payload(business_id):
    """Both halves of a business's settings in one shape: the governor
    thresholds and the demographic targeting, each as default / override /
    effective, so the form can show what's inherited vs. what's been set."""
    stored = repo.get_business_settings(business_id) or {}
    catalog_business = get_business(business_id)
    return {
        "business_id": business_id,
        "defaults": THRESHOLD_DEFAULTS,
        "overrides": {k: stored.get(k) for k in THRESHOLD_DEFAULTS},
        "effective": resolve_thresholds(stored),
        "demographic": {
            "default": (catalog_business or {}).get("target_demographic"),
            "overrides": {
                "target_age_min": stored.get("target_age_min"),
                "target_age_max": stored.get("target_age_max"),
                "target_genders": stored.get("target_genders"),
            },
            "effective": (_resolved_business(business_id) or {}).get("target_demographic"),
            "gender_options": GENDER_OPTIONS,
        },
    }


DEMOGRAPHIC_FIELDS = ("target_age_min", "target_age_max", "target_genders")


@app.route("/api/businesses/<business_id>/settings", methods=["PUT"])
@admin_required
def put_settings(user, business_id):
    if not get_business(business_id):
        return jsonify({"error": "unknown business_id"}), 404
    body = request.get_json(force=True)

    fields = {k: body.get(k) for k in THRESHOLD_DEFAULTS if k in body}

    # Validated rather than trusted: an inverted or out-of-range age band
    # would quietly produce nonsense fit scores everywhere downstream, and
    # an unknown gender value would end up in a Meta/TikTok payload.
    for key in DEMOGRAPHIC_FIELDS:
        if key not in body:
            continue
        value = body[key]
        if value is None or value == "":
            fields[key] = None
            continue
        if key == "target_genders":
            if value not in GENDER_OPTIONS:
                return jsonify({"error": f"target_genders must be one of {GENDER_OPTIONS}"}), 400
            fields[key] = value
        else:
            try:
                age = int(value)
            except (TypeError, ValueError):
                return jsonify({"error": f"{key} must be a whole number"}), 400
            if not 13 <= age <= 90:
                return jsonify({"error": f"{key} must be between 13 and 90"}), 400
            fields[key] = age

    lo = fields.get("target_age_min")
    hi = fields.get("target_age_max")
    if lo is not None and hi is not None and lo > hi:
        return jsonify({"error": "target_age_min cannot be greater than target_age_max"}), 400

    repo.upsert_business_settings(business_id, **fields)
    return jsonify(_settings_payload(business_id))


# ----------------------------------------------------------------- agent --

@app.route("/api/agent/interpret", methods=["POST"])
@login_required
def agent_interpret(user):
    """Turns a free-text request into a proposed (not yet executed) list
    of actions. Never mutates anything -- see agent.py's module docstring
    for why that split matters."""
    body = request.get_json(force=True)
    prompt_text = (body.get("prompt") or "").strip()
    if not prompt_text:
        return jsonify({"error": "prompt is required"}), 400
    history = body.get("history")
    try:
        result = agent.interpret(prompt_text, user, history)
    except agent.ActionError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"the agent couldn't process that request: {e}"}), 502
    return jsonify(result)


@app.route("/api/agent/execute", methods=["POST"])
@login_required
def agent_execute(user):
    """Carries out a list of actions the person already confirmed. Every
    action is independently re-validated for ownership and current state
    inside agent.execute_actions -- this route trusts nothing about how
    the actions were proposed, only who's currently logged in."""
    body = request.get_json(force=True)
    actions = body.get("actions") or []
    if not isinstance(actions, list):
        return jsonify({"error": "actions must be a list"}), 400
    results = agent.execute_actions(user, actions)
    return jsonify({"results": results})
