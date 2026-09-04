# mpesa_tracker/goals.py
# one savings goal at a time, stored as plain json, not a db table.
# a single value like this does not need schema machinery, and a json
# file is something you can open and hand edit if this script is ever
# unavailable, that matters more than normalizing it into sqlite.
#
# savings_types defaults to mshwari_transfer_out because that is the
# only pattern that currently exists for money leaving M-PESA into
# M-Shwari. it is NOT specific to Lock Savings, m-shwari's general
# account uses the same wording as far as we know today. once you have
# a real Lock Savings sms, send it over, we add a dedicated
# "mshwari_lock_savings" pattern to patterns.py and point this at that
# type instead, so goal progress only counts money that actually went
# into the lock, not the general account.

import json
from datetime import datetime
from pathlib import Path

GOAL_PATH = Path(__file__).parent / "goal.json"

DEFAULT_SAVINGS_TYPES = ["mshwari_transfer_out"]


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
    contributed = sum(
        r["amount"] or 0
        for r in rows
        if r["type"] in goal["savings_types"]
        and r["direction"] == "out"
        and (r["received_at"] or "") >= created
    )

    target = goal["target_amount"]
    pct = min(100.0, contributed / target * 100) if target else 0.0

    created_dt = datetime.strptime(created, "%Y-%m-%d")
    months_elapsed = max(1, (datetime.now() - created_dt).days / 30.44)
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
