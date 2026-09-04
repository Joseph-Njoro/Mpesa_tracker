# mpesa_tracker/aggregates.py
# one place for every derived number (totals, by type, by counterparty,
# monthly, weekly, yearly, daily balance). export_ledger.py and
# generate_dashboard.py both import this instead of each computing
# their own version, so the two exports cannot silently disagree.

from collections import defaultdict
from datetime import datetime


def parse_dt(s):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except (ValueError, TypeError):
            continue
    return None


def build_aggregates(rows):
    """
    rows: sqlite3.Row objects with at least received_at, direction,
    amount, type, counterparty, balance_after, transaction_cost.
    assumes rows are already in chronological order (ORDER BY
    received_at ASC), daily_balance depends on that.
    """
    total_in = total_out = total_fees = 0.0
    by_type = defaultdict(float)
    by_counterparty = defaultdict(float)
    by_month = defaultdict(float)
    by_week = defaultdict(float)
    by_year_in = defaultdict(float)
    by_year_out = defaultdict(float)
    daily_balance = {}

    for r in rows:
        dt = parse_dt(r["received_at"])
        amt = r["amount"] or 0
        if r["direction"] == "in":
            total_in += amt
            if dt:
                by_year_in[dt.year] += amt
        elif r["direction"] == "out":
            total_out += amt
            by_type[r["type"]] += amt
            if r["counterparty"]:
                by_counterparty[r["counterparty"]] += amt
            if dt:
                by_month[dt.strftime("%Y-%m")] += amt
                iso_year, iso_week, _ = dt.isocalendar()
                by_week[f"{iso_year}-W{iso_week:02d}"] += amt
                by_year_out[dt.year] += amt
        total_fees += r["transaction_cost"] or 0

        if dt and r["balance_after"] is not None:
            day = dt.strftime("%Y-%m-%d")
            daily_balance[day] = r["balance_after"]  # last one wins, rows are chronological

    years = sorted(set(by_year_in) | set(by_year_out))

    return {
        "total_in": total_in,
        "total_out": total_out,
        "total_fees": total_fees,
        "net": total_in - total_out,
        "type_totals": sorted(by_type.items(), key=lambda x: -x[1]),
        "top_counterparty": sorted(by_counterparty.items(), key=lambda x: -x[1])[:10],
        "months": sorted(by_month.items())[-12:],
        "weeks": sorted(by_week.items())[-12:],
        "years": [(y, by_year_in.get(y, 0), by_year_out.get(y, 0)) for y in years],
        "daily_balance": sorted(daily_balance.items()),
    }
