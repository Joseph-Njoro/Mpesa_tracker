# mpesa_tracker/goals.py
# one savings goal at a time, stored as plain json, not a db table.
# a single value like this does not need schema machinery, and a json
# file is something you can open and hand edit if this script is ever
# unavailable, that matters more than normalizing it into sqlite.
#
# savings_types defaults to mshwari_lock_savings, the dedicated pattern
# built from a real Lock Savings sms on 2026-09-04. that message type
# also reports safaricom's own running "Lock Savings Account balance",
# which is more reliable than summing our own parsed transactions, it
# is immune to any message we ever fail to parse. compute_progress
# prefers that authoritative balance when available and only falls
# back to summing amounts for savings_types that do not report it.

import json
from datetime import datetime
from pathlib import Path

from aggregates import parse_dt, parse_extra

GOAL_PATH = Path(__file__).parent / "goal.json"

DEFAULT_SAVINGS_TYPES = ["mshwari_lock_savings"]


def load_goal():
    if not GOAL_PATH.exists():
        return None
    return json.loads(GOAL_PATH.read_text())


def save_goal(name, target_amount, target_date, savings_types=None):
    goal = {
        "name": name,
        "target_amount": target_amount,
        "target_date": target_date,
        "created_at": datetime.now().strftime("%Y-%m-%d"),
        "savings_types": savings_types or DEFAULT_SAVINGS_TYPES,
    }
    GOAL_PATH.write_text(json.dumps(goal, indent=2))
    return goal


def compute_progress(rows, goal):
    if not goal:
        return None

    created = goal["created_at"]
    matching_all = [
        r for r in rows if r["type"] in goal["savings_types"] and r["direction"] == "out"
    ]

    # the authoritative balance is safaricom's own running total, it is
    # not scoped to "since this goal existed", it is just what the
    # account holds right now, so we search all matching rows, not
    # just ones after the goal was created.
    contributed = None
    for r in reversed(matching_all):
        extra = parse_extra(r["extra"])
        if "lock_savings_balance" in extra:
            contributed = extra["lock_savings_balance"]
            break

    # only the fallback (no self-reported balance available) needs the
    # goal-creation cutoff, since summing raw amounts with no cutoff
    # would count contributions from before you ever set this goal.
    if contributed is None:
        matching_since_goal = [r for r in matching_all if (r["received_at"] or "") >= created]
        contributed = sum(r["amount"] or 0 for r in matching_since_goal)

    target = goal["target_amount"]
    pct = min(100.0, contributed / target * 100) if target else 0.0

    created_dt = datetime.strptime(created, "%Y-%m-%d")
    # rate is based on how long you've actually been contributing, not
    # how long the goal has existed in this tool, so pre-existing
    # savings history is not misread as an implausible overnight rate.
    first_contribution_dt = parse_dt(matching_all[0]["received_at"]) if matching_all else None
    baseline_dt = first_contribution_dt or created_dt
    months_elapsed = max(1, (datetime.now() - baseline_dt).days / 30.44)
    monthly_rate = contributed / months_elapsed

    projected_date = None
    if monthly_rate > 0 and contributed < target:
        months_needed = (target - contributed) / monthly_rate
        remaining_days = months_needed * 30.44
        projected_date = (datetime.now().timestamp() + remaining_days * 86400)
        projected_date = datetime.fromtimestamp(projected_date).strftime("%Y-%m-%d")

    return {
        "name": goal["name"],
        "target": target,
        "target_date": goal["target_date"],
        "contributed": contributed,
        "pct": pct,
        "monthly_rate": monthly_rate,
        "projected_date": projected_date,
    }
