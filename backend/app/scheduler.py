"""
Runs the reactive loop on its own, continuously, instead of only when
someone drags a slider -- this is the actual difference between a demo
and a system that behaves like an always-on agent. Every TICK_SECONDS it:

  1. nudges each active campaign's live signal value a little (standing in
     for a real feed changing on its own between reads)
  2. recomputes the governor's decision against that new value
  3. writes the decision to the audit log

Nothing here mutates a campaign's authorized budget or creative -- same
principle as the original prototype's render(): the decision is always
recomputed fresh from a fixed baseline and a fixed authorized budget, so
it never compounds or gets stuck. What changes over time is the live
signal and the decision log, which is exactly what a real dashboard would
want to show as "current status" and "history."
"""

import random
import threading
import time

from . import repository as repo
from .catalog import get_channel_profile, baseline_value
from .governor import decide, resolve_thresholds

TICK_SECONDS = 8
_stop_event = threading.Event()


def _nudge(live_value, baseline):
    """Small random drift most ticks, an occasional larger swing to keep
    the demo lively -- standing in for real-world signal noise and the
    occasional genuine spike or drop a live feed would show."""
    if random.random() < 0.15:
        factor = random.uniform(-0.55, 0.85)   # a real event
    else:
        factor = random.uniform(-0.08, 0.08)   # ordinary noise
    new_value = live_value + baseline * factor
    return max(0, round(new_value, 2))


def tick_once():
    settings_cache = {}
    for campaign in repo.list_campaigns(active_only=True):
        profile = get_channel_profile(campaign["channel_id"])
        if not profile:
            continue
        new_live = _nudge(campaign["live_value"], campaign["baseline_value"])
        repo.set_live_value(campaign["campaign_id"], new_live)

        business_id = campaign["business_id"]
        if business_id not in settings_cache:
            settings_cache[business_id] = resolve_thresholds(repo.get_business_settings(business_id))
        thresholds = settings_cache[business_id]

        campaign["live_value"] = new_live
        decision = decide(campaign, campaign["channel_type"], thresholds)
        repo.record_decision(campaign["campaign_id"], decision, new_live, campaign["baseline_value"])


def _loop():
    while not _stop_event.is_set():
        try:
            tick_once()
        except Exception as e:
            print(f"[scheduler] tick failed: {e}")
        _stop_event.wait(TICK_SECONDS)


def start():
    thread = threading.Thread(target=_loop, daemon=True)
    thread.start()
    return thread


def stop():
    _stop_event.set()
