"""
The natural-language front door to the platform. Someone -- a business
owner logged in as their own client account, or an internal admin --
types what they want in plain English; this module turns that into a
small, fixed set of proposed actions against the exact operations the
rest of the app already exposes. It never invents a new way to touch a
campaign; it only decides which existing operation to call and with what
arguments, then hands that decision back for a human to confirm.

Two steps, deliberately kept apart:

  interpret() only PROPOSES actions -- it calls the model, validates
  whatever it comes back with against real data, and returns a plan. It
  never writes to the database.

  execute() is a separate step the frontend only reaches after a person
  has looked at the proposal and clicked confirm -- and even then, every
  action is re-validated here for ownership and current business-rule
  state, exactly like every other route in this app. A model's tool call
  is untrusted input, the same as any other request body; it gets no
  special trust just because an LLM produced it.

If ANTHROPIC_API_KEY is set in the environment the backend runs in,
interpret() calls the real model for genuine natural-language
understanding. If it isn't set, interpret() automatically falls back to
a small local keyword-matching parser (see _interpret_with_rules below)
so the whole propose -> confirm -> execute experience still works with
zero setup and zero cost -- just with a much smaller vocabulary. Both
paths return the exact same shape and go through the same validation and
execution code below them; only how the prompt gets turned into proposed
actions differs.
"""

import os
import random
import re

from . import repository as repo
from .catalog import (
    get_business, get_channel_profile, baseline_value, default_execution_mode,
)
from .governor import decide, resolve_thresholds
from .planner import build_plan

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")
MAX_REASONABLE_DAILY_BUDGET = 500_000  # PKR -- a sanity ceiling against a hallucinated or typo'd number


class ActionError(Exception):
    """Raised for anything that should come back to the frontend as a
    clean error message rather than a 500."""


# ------------------------------------------------------------- context --

def build_context(user):
    """Everything the model is allowed to see and reference by ID --
    scoped exactly like every other read in this app: admin sees every
    business and campaign, a client login sees only its own. The model
    is instructed to only ever use IDs that appear here, and every
    proposed action is re-checked against this same scope afterward
    regardless of what the model claims."""
    if user["role"] == "admin":
        # Catalog is the source of truth for a business's real name --
        # covers every business, including ones with nothing live yet,
        # since "start a campaign for X" is a normal ask for those too.
        from .catalog import BUSINESSES
        business_list = [{"business_id": b["business_id"], "name": b["name"]} for b in BUSINESSES]
        campaigns = repo.list_campaigns(active_only=True)
    else:
        business = get_business(user["business_id"])
        business_list = [{"business_id": user["business_id"], "name": business["name"] if business else user["business_id"]}]
        campaigns = repo.list_campaigns_for_business(user["business_id"], active_only=True)

    campaign_list = []
    for c in campaigns:
        thresholds = resolve_thresholds(repo.get_business_settings(c["business_id"]))
        d = decide(c, c["channel_type"], thresholds)
        campaign_list.append({
            "campaign_id": c["campaign_id"],
            "business_id": c["business_id"],
            "business_name": c["business_name"],
            "channel_name": c["channel_name"],
            "channel_type": c["channel_type"],
            "current_daily_budget": c["current_daily_budget"],
            "max_daily_budget": c["max_daily_budget"],
            "status": d["budget_action"],  # boost / cut / pause / no_change / boost_blocked
        })

    return {"businesses": business_list, "campaigns": campaign_list}


def _find_business(context, business_id):
    return next((b for b in context["businesses"] if b["business_id"] == business_id), None)


def _find_campaign(context, campaign_id):
    return next((c for c in context["campaigns"] if c["campaign_id"] == campaign_id), None)


# ---------------------------------------------------------------- tools --

TOOLS = [
    {
        "name": "create_campaign",
        "description": (
            "Plan and immediately activate a new campaign for a business -- picks the "
            "best-matching physical (hyperlocal) and/or digital placements the same way "
            "the admin Plan page does, and starts them running right away. Use this when "
            "someone wants to start advertising somewhere they aren't already."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "business_id": {"type": "string", "description": "Exact business_id from the context. Never a name."},
                "daily_budget": {
                    "type": "integer",
                    "description": "Optional total daily budget in PKR to plan the campaign against. Omit to use the business's own default budget.",
                },
            },
            "required": ["business_id"],
        },
    },
    {
        "name": "adjust_budget_ceiling",
        "description": (
            "Raise or lower the maximum daily budget a specific campaign is authorized to "
            "spend up to. This changes the ceiling, not what it's spending this instant -- "
            "raising it can unblock a boost the system already wanted to make; lowering it "
            "caps future spend."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "campaign_id": {"type": "string", "description": "Exact campaign_id from the context."},
                "new_max_daily_budget": {"type": "integer", "description": "New ceiling, in PKR."},
            },
            "required": ["campaign_id", "new_max_daily_budget"],
        },
    },
    {
        "name": "approve_held_campaign",
        "description": (
            "Approve a campaign whose status is 'boost_blocked' (held for approval because "
            "the system wanted to boost it past its current ceiling). Raises the ceiling to "
            "what was requested and lets the boost through immediately."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"campaign_id": {"type": "string"}},
            "required": ["campaign_id"],
        },
    },
    {
        "name": "reject_held_campaign",
        "description": (
            "Decline a campaign whose status is 'boost_blocked' -- logs that a human "
            "reviewed the requested boost and chose not to raise the ceiling, without "
            "changing the budget."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"campaign_id": {"type": "string"}},
            "required": ["campaign_id"],
        },
    },
    {
        "name": "stop_campaign",
        "description": (
            "Fully stop a campaign -- a deliberate, manual stop that takes it off the live "
            "list entirely. This is different from the automatic 'pause' status the system "
            "applies on its own when the signal craters; only use this when the person clearly "
            "wants the campaign stopped altogether, not just throttled back."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"campaign_id": {"type": "string"}},
            "required": ["campaign_id"],
        },
    },
    {
        "name": "resume_campaign",
        "description": "Bring a campaign that was previously stopped (via stop_campaign) back onto the live list.",
        "input_schema": {
            "type": "object",
            "properties": {"campaign_id": {"type": "string"}},
            "required": ["campaign_id"],
        },
    },
]

SYSTEM_PROMPT = """You are the control agent behind an ad activation platform for Teknosys/Jazz, \
operating in Pakistan (currency: PKR). Businesses run physical (hyperlocal out-of-home) and \
digital (Meta/TikTok-style) ad campaigns through this platform, and an automated governor \
reactively adjusts budgets and creative based on live interactions (physical) or impressions (digital).

You do not execute anything yourself. Your only job is to read the person's request, decide \
which of your available tools (if any) would carry it out, and call them -- a human reviews \
every proposed action before anything actually happens. Because of that, it's fine to propose \
an action even when you're fairly (not certainly) sure it's what they want; the confirmation \
step is the real safety check, not your judgment alone.

Rules:
- Only ever use business_id and campaign_id values that appear in the context you're given. \
Never invent or guess an ID, and never use a name where an ID is expected.
- If the request is genuinely ambiguous (e.g. which business, when there are several plausible \
matches, or a number that matters is simply missing), respond with a short clarifying question \
in plain text and do not call any tool yet.
- If the request clearly implies one or more actions, call the matching tool(s) -- you can \
propose several in one turn (e.g. "pause X and boost Y's ceiling to 40k" is two tool calls).
- Always include a brief plain-text explanation alongside your tool call(s) -- one or two \
sentences a business owner would understand, not technical jargon.
- Stay within the six tools you're given. If someone asks for something none of them cover \
(e.g. changing creative content, targeting settings, or anything about how the platform itself \
works), say plainly that it isn't something you can do yet, rather than forcing it into the \
closest tool."""


# ------------------------------------------------------------ validate --

def _validate(action_type, params, user, context):
    """Re-checks a proposed action against real, current data before it's
    ever shown to a person as something they could confirm. Returns
    (valid, human_summary, issue)."""
    if action_type == "create_campaign":
        business_id = params.get("business_id")
        business = _find_business(context, business_id)
        if not business:
            return False, None, f"'{business_id}' isn't a business this login can see."
        budget = params.get("daily_budget")
        if budget is not None and (not isinstance(budget, (int, float)) or budget <= 0 or budget > MAX_REASONABLE_DAILY_BUDGET):
            return False, None, f"Rs {budget} isn't a reasonable daily budget."
        budget_phrase = f"~Rs {int(budget):,}/day" if budget else "its own default budget"
        return True, f"Plan and activate a new campaign for {business['name']} ({budget_phrase}).", None

    if action_type in ("adjust_budget_ceiling", "approve_held_campaign", "reject_held_campaign",
                       "stop_campaign", "resume_campaign"):
        campaign_id = params.get("campaign_id")
        campaign = _find_campaign(context, campaign_id)
        if not campaign:
            return False, None, f"'{campaign_id}' isn't a campaign this login can see."
        name = f"{campaign['channel_name']} ({campaign['business_name']})"

        if action_type == "adjust_budget_ceiling":
            new_ceiling = params.get("new_max_daily_budget")
            if not isinstance(new_ceiling, (int, float)) or new_ceiling <= 0 or new_ceiling > MAX_REASONABLE_DAILY_BUDGET:
                return False, None, f"Rs {new_ceiling} isn't a reasonable ceiling."
            return True, f"Raise {name}'s daily ceiling to Rs {int(new_ceiling):,}.", None

        if action_type == "approve_held_campaign":
            if campaign["status"] != "boost_blocked":
                return False, None, f"{name} isn't currently held for approval."
            return True, f"Approve {name}'s held boost request.", None

        if action_type == "reject_held_campaign":
            if campaign["status"] != "boost_blocked":
                return False, None, f"{name} isn't currently held for approval."
            return True, f"Reject {name}'s held boost request (budget stays unchanged).", None

        if action_type == "stop_campaign":
            return True, f"Stop {name} entirely.", None

        if action_type == "resume_campaign":
            return True, f"Resume {name}.", None

    return False, None, f"Unknown action type: {action_type}"


# ----------------------------------------------------------- interpret --

def interpret(prompt_text, user, history=None):
    """Dispatches to a real model call when ANTHROPIC_API_KEY is set, or a
    free, fully local keyword-matching fallback when it isn't -- so the
    propose-then-confirm agent experience works out of the box with zero
    setup, and upgrades to real natural-language understanding the moment
    a key is added, with no other change needed anywhere in the app."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if api_key:
        return _interpret_with_model(prompt_text, user, history, api_key)
    return _interpret_with_rules(prompt_text, user)


def _interpret_with_model(prompt_text, user, history, api_key):
    try:
        import anthropic
    except ImportError:
        raise ActionError("The 'anthropic' package isn't installed -- run pip install -r requirements.txt.")

    context = build_context(user)
    client = anthropic.Anthropic(api_key=api_key)

    user_content = (
        f"Context (only these IDs exist for this login):\n"
        f"Businesses: {context['businesses']}\n"
        f"Campaigns: {context['campaigns']}\n\n"
        f"Logged in as: {user['display_name']} ({user['role']})\n\n"
        f"Request: {prompt_text}"
    )

    # A short window of plain-text back-and-forth (no tool calls replayed)
    # so a clarifying question ("which business?") can be answered in a
    # follow-up prompt without repeating the whole request. Context above
    # is only attached to the newest turn -- it's fetched fresh every call
    # anyway, so there's no benefit to re-sending it for older turns.
    trimmed_history = [
        {"role": m["role"], "content": m["content"]}
        for m in (history or [])
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ][-12:]
    messages = trimmed_history + [{"role": "user", "content": user_content}]

    response = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        messages=messages,
    )

    reply_parts = []
    tool_calls = []
    for block in response.content:
        if block.type == "text":
            reply_parts.append(block.text)
        elif block.type == "tool_use":
            tool_calls.append(block)

    actions = []
    for block in tool_calls:
        valid, summary, issue = _validate(block.name, block.input, user, context)
        actions.append({
            "id": block.id,
            "type": block.name,
            "params": block.input,
            "summary": summary,
            "valid": valid,
            "issue": issue,
        })

    return {"reply": " ".join(reply_parts).strip(), "actions": actions, "mode": "model"}


# ---------------------------------------------- rule-based fallback --

_PAREN_RE = re.compile(r"\(.*?\)")
_AMOUNT_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k\b)?", re.IGNORECASE)

_HELD_TARGET_WORDS = ["all", "every", "anything", "everything"]
_STOP_WORDS = ["stop", "pause", "halt"]
_RESUME_WORDS = ["resume", "restart", "reactivate", "unpause"]
_APPROVE_WORDS = ["approve", "accept", "unblock"]
_REJECT_WORDS = ["reject", "decline", "deny"]
_CREATE_VERBS = ["start", "launch", "create", "begin"]
_CREATE_NOUNS = ["campaign", "advertising", "ads", "ad "]
_BUDGET_WORDS = ["raise", "boost", "increase", "bump", "cap", "set", "lower", "reduce", "cut", "decrease", "budget", "ceiling"]


def _core_name(name):
    return _PAREN_RE.sub("", name).strip().lower()


def _brand_key(name):
    core = _core_name(name)
    return core.split()[0] if core else ""


def _has_any(text, words):
    return any(re.search(rf"\b{re.escape(w.strip())}\b", text) for w in words)


def _extract_amount(text):
    """Picks the largest number mentioned -- these prompts typically only
    carry one dollar figure (the budget), so "largest number found" is a
    simple, usually-correct heuristic without any real parsing."""
    best = None
    for raw, k in _AMOUNT_RE.findall(text):
        if not raw:
            continue
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        if k:
            value *= 1000
        if best is None or value > best:
            best = value
    return int(best) if best is not None else None


def _match_businesses(text, businesses):
    return [b for b in businesses if _brand_key(b["name"]) and re.search(rf"\b{re.escape(_brand_key(b['name']))}\b", text)]


def _match_campaigns(text, campaigns):
    matched = []
    for c in campaigns:
        location = c["channel_name"].split(",")[0].strip().lower()
        if location and location in text:
            matched.append(c)
    return matched


def _campaigns_for_businesses(businesses, campaigns):
    ids = {b["business_id"] for b in businesses}
    return [c for c in campaigns if c["business_id"] in ids]


def _held_targets(matched_campaigns, context, text):
    if matched_campaigns:
        return matched_campaigns
    if _has_any(text, _HELD_TARGET_WORDS):
        return [c for c in context["campaigns"] if c["status"] == "boost_blocked"]
    return []


def _interpret_with_rules(prompt_text, user):
    """A small, explicitly non-AI stand-in: keyword + name matching against
    the real businesses/campaigns this login can see. It's what runs
    automatically whenever ANTHROPIC_API_KEY isn't set, so the propose ->
    confirm -> execute pattern can be demonstrated with zero setup and zero
    cost. It only recognizes a handful of phrasings on purpose -- it's not
    trying to be a real NLU engine, just an honest, free illustration of
    the same pipeline a real model call drives."""
    context = build_context(user)
    text = prompt_text.lower()

    matched_campaigns = _match_campaigns(text, context["campaigns"])
    matched_businesses = _match_businesses(text, context["businesses"])
    if not matched_campaigns and matched_businesses:
        matched_campaigns = _campaigns_for_businesses(matched_businesses, context["campaigns"])

    amount = _extract_amount(prompt_text)
    proposals = []  # (action_type, params)

    if _has_any(text, _APPROVE_WORDS):
        for c in _held_targets(matched_campaigns, context, text):
            proposals.append(("approve_held_campaign", {"campaign_id": c["campaign_id"]}))
    elif _has_any(text, _REJECT_WORDS):
        for c in _held_targets(matched_campaigns, context, text):
            proposals.append(("reject_held_campaign", {"campaign_id": c["campaign_id"]}))
    elif _has_any(text, _STOP_WORDS):
        for c in matched_campaigns:
            proposals.append(("stop_campaign", {"campaign_id": c["campaign_id"]}))
    elif _has_any(text, _RESUME_WORDS):
        for c in matched_campaigns:
            proposals.append(("resume_campaign", {"campaign_id": c["campaign_id"]}))
    elif _has_any(text, _CREATE_VERBS) and _has_any(text, _CREATE_NOUNS):
        for b in matched_businesses:
            params = {"business_id": b["business_id"]}
            if amount:
                params["daily_budget"] = amount
            proposals.append(("create_campaign", params))
    elif amount and matched_campaigns and _has_any(text, _BUDGET_WORDS):
        for c in matched_campaigns:
            proposals.append(("adjust_budget_ceiling", {"campaign_id": c["campaign_id"], "new_max_daily_budget": amount}))

    actions = []
    for action_type, params in proposals:
        valid, summary, issue = _validate(action_type, params, user, context)
        actions.append({
            "id": f"rule-{len(actions)}",
            "type": action_type,
            "params": params,
            "summary": summary,
            "valid": valid,
            "issue": issue,
        })

    if actions:
        reply = "Here's what I'd do based on that -- take a look and confirm if it's right."
    elif matched_businesses and not matched_campaigns and not _has_any(text, _CREATE_VERBS):
        display_name = _PAREN_RE.sub("", matched_businesses[0]["name"]).strip()
        reply = (
            f"{display_name} doesn't have any live campaigns yet, so there's nothing to adjust, pause, "
            f"or approve. Try \"start a campaign for {display_name}\" first."
        )
    elif matched_businesses or matched_campaigns:
        reply = (
            "I recognized a business or campaign in there, but couldn't tell what you want done with it. "
            "Try a word like start, pause, resume, approve, reject, or raise/lower along with a number."
        )
    else:
        reply = (
            "I couldn't match that to a business or campaign this login can see, or couldn't tell what you "
            "want done. Try naming one directly -- e.g. \"pause the Centaurus Mall campaign\" or "
            "\"raise QuickBite's ceiling to Rs 25,000\"."
        )

    return {"reply": reply, "actions": actions, "mode": "rules"}


# ------------------------------------------------------------- execute --

def create_campaigns_for_business(business_id, daily_budget=None):
    """Same orchestration the admin Plan/Activate flow uses -- kept here,
    separate from the HTTP route in app.py, so the natural-language path
    doesn't have to reach back into the route layer to do real work."""
    business = get_business(business_id)
    if not business:
        raise ActionError(f"unknown business_id: {business_id}")

    working_business = dict(business)
    if daily_budget is not None:
        working_business["daily_budget"] = int(daily_budget)

    plan_result = build_plan(working_business)
    if plan_result["note"]:
        raise ActionError(plan_result["note"])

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
    return created


def _owned_campaign(user, campaign_id):
    campaign = repo.get_campaign(campaign_id)
    if not campaign:
        raise ActionError(f"no such campaign: {campaign_id}")
    if user["role"] != "admin" and campaign["business_id"] != user["business_id"]:
        raise ActionError(f"not authorized for campaign {campaign_id}")
    return campaign


def _thresholds_for(business_id):
    return resolve_thresholds(repo.get_business_settings(business_id))


def _op_create_campaign(user, params):
    business_id = params.get("business_id")
    if user["role"] != "admin" and business_id != user["business_id"]:
        raise ActionError("not authorized for this business")
    created = create_campaigns_for_business(business_id, params.get("daily_budget"))
    names = ", ".join(c["channel_name"] for c in created)
    return {"message": f"Activated {len(created)} campaign(s): {names}."}


def _op_adjust_budget_ceiling(user, params):
    campaign = _owned_campaign(user, params.get("campaign_id"))
    new_ceiling = params.get("new_max_daily_budget")
    if not isinstance(new_ceiling, (int, float)) or new_ceiling <= 0 or new_ceiling > MAX_REASONABLE_DAILY_BUDGET:
        raise ActionError(f"Rs {new_ceiling} isn't a reasonable ceiling")
    repo.set_max_daily_budget(campaign["campaign_id"], round(new_ceiling))
    return {"message": f"{campaign['channel_name']}'s ceiling is now Rs {round(new_ceiling):,}/day."}


def _op_review(user, params, action):
    campaign = _owned_campaign(user, params.get("campaign_id"))
    thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    if decision["budget_action"] != "boost_blocked":
        raise ActionError(f"{campaign['channel_name']} isn't currently held for approval")

    if action == "approve":
        new_ceiling = decision["proposed_budget"]
        repo.set_max_daily_budget(campaign["campaign_id"], new_ceiling)
        campaign["max_daily_budget"] = new_ceiling
        final_decision = decide(campaign, campaign["channel_type"], thresholds)
        repo.record_decision(campaign["campaign_id"], final_decision, campaign["live_value"], campaign["baseline_value"])
        return {"message": f"Approved -- {campaign['channel_name']}'s ceiling is now Rs {new_ceiling:,}/day."}
    else:
        rejected_note = f"Reviewed by {user['display_name']} via the agent: held at current budget, ceiling not raised."
        manual_decision = {**decision, "budget_action": "no_change", "new_budget": campaign["current_daily_budget"],
                            "review_required": False, "budget_note": rejected_note}
        repo.record_decision(campaign["campaign_id"], manual_decision, campaign["live_value"], campaign["baseline_value"])
        return {"message": f"Rejected -- {campaign['channel_name']}'s budget is unchanged."}


def _op_stop_campaign(user, params):
    campaign = _owned_campaign(user, params.get("campaign_id"))
    repo.set_active(campaign["campaign_id"], False)
    thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    stop_decision = {**decision, "budget_action": "stopped", "new_budget": 0, "review_required": False,
                      "budget_note": f"Stopped by {user['display_name']} via the agent."}
    repo.record_decision(campaign["campaign_id"], stop_decision, campaign["live_value"], campaign["baseline_value"])
    return {"message": f"{campaign['channel_name']} has been stopped."}


def _op_resume_campaign(user, params):
    campaign = _owned_campaign(user, params.get("campaign_id"))
    repo.set_active(campaign["campaign_id"], True)
    thresholds = _thresholds_for(campaign["business_id"])
    decision = decide(campaign, campaign["channel_type"], thresholds)
    resume_decision = {**decision, "budget_action": "resumed", "review_required": False,
                        "budget_note": f"Resumed by {user['display_name']} via the agent."}
    repo.record_decision(campaign["campaign_id"], resume_decision, campaign["live_value"], campaign["baseline_value"])
    return {"message": f"{campaign['channel_name']} is running again."}


EXECUTORS = {
    "create_campaign": _op_create_campaign,
    "adjust_budget_ceiling": _op_adjust_budget_ceiling,
    "approve_held_campaign": lambda user, params: _op_review(user, params, "approve"),
    "reject_held_campaign": lambda user, params: _op_review(user, params, "reject"),
    "stop_campaign": _op_stop_campaign,
    "resume_campaign": _op_resume_campaign,
}


def execute_actions(user, actions):
    """Re-validates and carries out each proposed action independently --
    one failing doesn't stop the rest, and every single one re-checks
    ownership/state itself rather than trusting anything about how it was
    proposed."""
    results = []
    for a in actions:
        action_type = a.get("type")
        params = a.get("params") or {}
        fn = EXECUTORS.get(action_type)
        if not fn:
            results.append({"type": action_type, "params": params, "status": "error", "message": f"Unknown action type: {action_type}"})
            continue
        try:
            data = fn(user, params)
            results.append({"type": action_type, "params": params, "status": "ok", "message": data["message"]})
        except ActionError as e:
            results.append({"type": action_type, "params": params, "status": "error", "message": str(e)})
        except Exception as e:
            results.append({"type": action_type, "params": params, "status": "error", "message": f"unexpected error: {e}"})
    return results
