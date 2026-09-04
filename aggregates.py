# mpesa_tracker/aggregates.py
# one place for every derived number (totals, by type, by counterparty,
# monthly, weekly, yearly, daily balance, savings rate, fuliza
# dependency, recurring payments). export_ledger.py and
# generate_dashboard.py both import this instead of each computing
# their own version, so the two exports cannot silently disagree.

import json
import statistics
from collections import defaultdict
from datetime import datetime

# a counterparty counts as recurring if it appears in at least this
# many distinct months with a stable amount. below this, one-off or
# quarterly-ish payments get lost in noise, above it risks missing
# real fixed costs, 3 is a reasonable floor for a year of data.
RECURRING_MIN_MONTHS = 3
# per-month total must sit within this fraction of the median to
# still count as "the same payment", covers small fee drift.
RECURRING_TOLERANCE = 0.25


def parse_dt(s):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except (ValueError, TypeError):
            continue
    return None


def parse_extra(raw):
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return {}


def build_aggregates(rows):
    """
    rows: sqlite3.Row objects with received_at, direction, amount,
    type, counterparty, balance_after, transaction_cost, extra.
    assumes rows are already in chronological order (ORDER BY
    received_at ASC), daily_balance and recurring detection depend
    on that.
    """
    total_in = total_out = total_fees = 0.0
    by_type = defaultdict(float)
    by_counterparty = defaultdict(float)
    by_month_out = defaultdict(float)
    by_month_in = defaultdict(float)
    by_week = defaultdict(float)
    by_year_in = defaultdict(float)
    by_year_out = defaultdict(float)
    daily_balance = {}
    by_counterparty_month = defaultdict(lambda: defaultdict(float))
    counterparty_last_seen = {}
    fuliza_fees_total = 0.0
    fuliza_months = set()
    all_months = set()

    for r in rows:
        dt = parse_dt(r["received_at"])
        amt = r["amount"] or 0
        month = dt.strftime("%Y-%m") if dt else None
        if month:
            all_months.add(month)

        if r["direction"] == "in":
            total_in += amt
            if dt:
                by_year_in[dt.year] += amt
                by_month_in[month] += amt
        elif r["direction"] == "out":
            total_out += amt
            by_type[r["type"]] += amt
            if r["counterparty"]:
                by_counterparty[r["counterparty"]] += amt
                if month:
                    by_counterparty_month[r["counterparty"]][month] += amt
                    counterparty_last_seen[r["counterparty"]] = r["received_at"]
            if dt:
                by_month_out[month] += amt
                iso_year, iso_week, _ = dt.isocalendar()
                by_week[f"{iso_year}-W{iso_week:02d}"] += amt
                by_year_out[dt.year] += amt

        total_fees += r["transaction_cost"] or 0

        if r["type"] == "fuliza_loan":
            extra = parse_extra(r["extra"])
            fuliza_fees_total += extra.get("fee", 0) or 0
            if month:
                fuliza_months.add(month)

        if dt and r["balance_after"] is not None:
            day = dt.strftime("%Y-%m-%d")
            daily_balance[day] = r["balance_after"]  # last one wins, rows are chronological

    years = sorted(set(by_year_in) | set(by_year_out))
    months_all_sorted = sorted(all_months)

    savings_rate_by_month = []
    for m in months_all_sorted:
        m_in = by_month_in.get(m, 0)
        m_out = by_month_out.get(m, 0)
        rate = ((m_in - m_out) / m_in * 100) if m_in > 0 else None
        savings_rate_by_month.append((m, rate))

    fuliza_months_pct = (
        len(fuliza_months) / len(months_all_sorted) * 100 if months_all_sorted else 0
    )

    recurring = []
    fixed_total = 0.0
    for cp, month_totals in by_counterparty_month.items():
        if len(month_totals) < RECURRING_MIN_MONTHS:
            continue
        amounts = list(month_totals.values())
        median = statistics.median(amounts)
        if median <= 0:
            continue
        within = sum(1 for a in amounts if abs(a - median) <= RECURRING_TOLERANCE * median)
        if within / len(amounts) >= 0.7:
            cp_total = sum(amounts)
            recurring.append({
                "counterparty": cp,
                "typical_amount": median,
                "months_seen": len(month_totals),
                "total": cp_total,
                "last_seen": counterparty_last_seen.get(cp),
            })
            fixed_total += cp_total
    recurring.sort(key=lambda x: -x["typical_amount"])

    return {
        "total_in": total_in,
        "total_out": total_out,
        "total_fees": total_fees,
        "net": total_in - total_out,
        "type_totals": sorted(by_type.items(), key=lambda x: -x[1]),
        "top_counterparty": sorted(by_counterparty.items(), key=lambda x: -x[1])[:10],
        "months": sorted(by_month_out.items())[-12:],
        "weeks": sorted(by_week.items())[-12:],
        "years": [(y, by_year_in.get(y, 0), by_year_out.get(y, 0)) for y in years],
        "daily_balance": sorted(daily_balance.items()),
        "savings_rate_by_month": savings_rate_by_month[-12:],
        "fuliza_fees_total": fuliza_fees_total,
        "fuliza_months_pct": fuliza_months_pct,
        "recurring": recurring,
        "fixed_total": fixed_total,
        "discretionary_out": total_out - fixed_total,
    }
