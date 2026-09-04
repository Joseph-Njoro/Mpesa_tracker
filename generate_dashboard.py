#!/usr/bin/env python3
# mpesa_tracker/generate_dashboard.py
# builds one self contained html file, no external css or js, no cdn
# fetch, so it opens instantly in any browser and works with zero
# internet. this exists because a spreadsheet app choking on 5000+
# rows plus embedded charts is an app limitation, not a data problem,
# a static page with plain svg charts and a paginated table does not
# have that problem at any row count we will realistically hit.

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import db
import goals
from aggregates import build_aggregates
from export_ledger import copy_to_shared
from svg_charts import bar_chart_h, bar_chart_v, donut_chart, line_chart

OUT_DIR = Path(__file__).parent
DASHBOARD_PATH = OUT_DIR / "dashboard.html"

COLUMNS = [
    "msg_id", "txn_code", "received_at", "type", "direction",
    "amount", "counterparty", "balance_after", "transaction_cost", "extra",
]


def fetch_rows(conn):
    conn.row_factory = sqlite3.Row
    return conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM transactions ORDER BY received_at"
    ).fetchall()


CSS = """
:root { color-scheme: dark; }
body { background:#12141a; color:#e6e8ef; font-family: -apple-system, Roboto, "Segoe UI", sans-serif;
       margin:0; padding:16px; }
h1 { font-size:1.3rem; margin:0 0 4px; }
.subtitle { color:#8b91a5; font-size:0.85rem; margin-bottom:20px; }
.cards { display:flex; flex-wrap:wrap; gap:12px; margin-bottom:24px; }
.card { background:#1b1e27; border-radius:10px; padding:14px 18px; min-width:140px; flex:1; }
.card .label { color:#8b91a5; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.04em; }
.card .value { font-size:1.4rem; font-weight:600; margin-top:4px; }
.card.out .value { color:#e5534b; }
.card.in .value { color:#5cc9a7; }
.section { background:#1b1e27; border-radius:10px; padding:16px; margin-bottom:20px; }
.section h2 { font-size:1rem; margin:0 0 12px; color:#c7cbd8; }
.chart-row { display:flex; gap:20px; align-items:center; flex-wrap:wrap; }
.legend { font-size:0.85rem; }
.legend-row { display:flex; align-items:center; gap:8px; margin:4px 0; }
.legend-val { color:#8b91a5; margin-left:auto; padding-left:12px; }
.swatch { width:10px; height:10px; border-radius:2px; display:inline-block; }
.donut-center { fill:#8b91a5; font-size:14px; }
.bar-label { fill:#c7cbd8; font-size:12px; }
.bar-value { fill:#8b91a5; font-size:12px; }
.axis-label { fill:#8b91a5; font-size:11px; }
.gridline { stroke:#2a2e3a; stroke-width:1; }
.muted { color:#8b91a5; }
table { width:100%; border-collapse:collapse; font-size:0.85rem; }
th, td { text-align:left; padding:6px 8px; border-bottom:1px solid #2a2e3a; }
th { color:#8b91a5; cursor:pointer; user-select:none; position:sticky; top:0; background:#1b1e27; }
tr.dir-in td.amount { color:#5cc9a7; }
tr.dir-out td.amount { color:#e5534b; }
.controls { display:flex; gap:10px; margin-bottom:12px; flex-wrap:wrap; }
input, select { background:#12141a; color:#e6e8ef; border:1px solid #2a2e3a; border-radius:6px;
                padding:6px 10px; font-size:0.85rem; }
.pager { display:flex; gap:8px; align-items:center; margin-top:12px; }
button { background:#2a2e3a; color:#e6e8ef; border:none; border-radius:6px; padding:6px 12px;
         cursor:pointer; font-size:0.85rem; }
button:disabled { opacity:0.4; cursor:default; }
.table-wrap { max-height:520px; overflow:auto; }
.goal-name { font-size:1.1rem; font-weight:600; margin-bottom:8px; }
.goal-bar-wrap { background:#12141a; border-radius:8px; height:16px; overflow:hidden; }
.goal-bar { background:#5cc9a7; height:100%; transition:width 0.3s; }
.goal-stats { display:flex; justify-content:space-between; margin-top:6px; font-size:0.9rem; }
code { background:#12141a; padding:2px 6px; border-radius:4px; }
"""

# vanilla js, no dependencies. rows come in already sorted newest first.
JS = """
let allRows = TXN_DATA;
let filtered = allRows;
let page = 0;
const pageSize = 50;
let sortCol = 'received_at';
let sortDir = -1;

function render() {
  const q = document.getElementById('search').value.toLowerCase();
  const typeFilter = document.getElementById('typeFilter').value;
  filtered = allRows.filter(r => {
    const matchesQ = !q || (r.counterparty||'').toLowerCase().includes(q) || r.type.toLowerCase().includes(q);
    const matchesType = !typeFilter || r.type === typeFilter;
    return matchesQ && matchesType;
  });
  filtered.sort((a,b) => {
    let av = a[sortCol], bv = b[sortCol];
    if (av === null) av = '';
    if (bv === null) bv = '';
    if (av < bv) return -1 * sortDir;
    if (av > bv) return 1 * sortDir;
    return 0;
  });
  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  page = Math.min(page, totalPages - 1);
  const start = page * pageSize;
  const rows = filtered.slice(start, start + pageSize);
  const tbody = document.getElementById('tbody');
  tbody.innerHTML = rows.map(r => `
    <tr class="dir-${r.direction}">
      <td>${r.received_at || ''}</td>
      <td>${r.type}</td>
      <td>${r.counterparty || ''}</td>
      <td class="amount">${r.amount != null ? 'Ksh ' + r.amount.toLocaleString(undefined,{minimumFractionDigits:2}) : ''}</td>
      <td>${r.balance_after != null ? 'Ksh ' + r.balance_after.toLocaleString(undefined,{minimumFractionDigits:2}) : ''}</td>
    </tr>`).join('');
  document.getElementById('pageInfo').textContent = `page ${page+1} of ${totalPages} (${filtered.length} rows)`;
  document.getElementById('prevBtn').disabled = page === 0;
  document.getElementById('nextBtn').disabled = page >= totalPages - 1;
}

function sortBy(col) {
  if (sortCol === col) { sortDir *= -1; } else { sortCol = col; sortDir = 1; }
  render();
}

document.getElementById('search').addEventListener('input', () => { page = 0; render(); });
document.getElementById('typeFilter').addEventListener('change', () => { page = 0; render(); });
document.getElementById('prevBtn').addEventListener('click', () => { page--; render(); });
document.getElementById('nextBtn').addEventListener('click', () => { page++; render(); });
document.querySelectorAll('th[data-col]').forEach(th => {
  th.addEventListener('click', () => sortBy(th.dataset.col));
});
render();
"""


def build_html(rows, agg, goal_progress):
    types = sorted(set(r["type"] for r in rows))
    type_options = "".join(f'<option value="{t}">{t}</option>' for t in types)

    txn_data = [
        {
            "received_at": r["received_at"],
            "type": r["type"],
            "direction": r["direction"],
            "counterparty": r["counterparty"],
            "amount": r["amount"],
            "balance_after": r["balance_after"],
        }
        for r in sorted(rows, key=lambda r: r["received_at"] or "", reverse=True)
    ]

    cards = f"""
    <div class="cards">
      <div class="card in"><div class="label">Total in</div><div class="value">Ksh {agg['total_in']:,.0f}</div></div>
      <div class="card out"><div class="label">Total out</div><div class="value">Ksh {agg['total_out']:,.0f}</div></div>
      <div class="card"><div class="label">Net</div><div class="value">Ksh {agg['net']:,.0f}</div></div>
      <div class="card"><div class="label">Fees paid</div><div class="value">Ksh {agg['total_fees']:,.0f}</div></div>
      <div class="card"><div class="label">Transactions</div><div class="value">{len(rows):,}</div></div>
    </div>
    """

    years_table = "".join(
        f"<tr><td>{y}</td><td class='amount'>Ksh {yin:,.0f}</td><td class='amount'>Ksh {yout:,.0f}</td>"
        f"<td class='amount'>Ksh {yin-yout:,.0f}</td></tr>"
        for y, yin, yout in agg["years"]
    )

    savings_months = [m for m, rate in agg["savings_rate_by_month"] if rate is not None]
    savings_rates = [rate for _, rate in agg["savings_rate_by_month"] if rate is not None]
    savings_chart = line_chart(savings_months, savings_rates, value_fmt="{:.0f}%") if savings_months \
        else "<p class='muted'>not enough data yet</p>"

    recurring_rows = "".join(
        f"<tr><td>{r['counterparty']}</td><td class='amount'>Ksh {r['typical_amount']:,.0f}</td>"
        f"<td>{r['months_seen']}</td><td class='amount'>Ksh {r['total']:,.0f}</td>"
        f"<td>{r['last_seen'] or ''}</td></tr>"
        for r in agg["recurring"]
    )
    recurring_section = (
        f"<table><thead><tr><th>Counterparty</th><th>Typical amount</th>"
        f"<th>Months seen</th><th>Total, all time</th><th>Last seen</th></tr></thead>"
        f"<tbody>{recurring_rows}</tbody></table>"
        if agg["recurring"] else
        "<p class='muted'>nothing recurring detected yet, needs at least 3 months of "
        "consistent payments to a counterparty</p>"
    )

    if goal_progress:
        bar_pct = goal_progress["pct"]
        goal_section = f"""
        <div class="goal-name">{goal_progress['name']}</div>
        <div class="goal-bar-wrap"><div class="goal-bar" style="width:{bar_pct:.1f}%"></div></div>
        <div class="goal-stats">
          <span>Ksh {goal_progress['contributed']:,.0f} of Ksh {goal_progress['target']:,.0f}
          ({bar_pct:.1f}%)</span>
          <span>target: {goal_progress['target_date']}</span>
        </div>
        <div class="muted" style="margin-top:6px">
          Ksh {goal_progress['monthly_rate']:,.0f}/month average
          {f", on pace for {goal_progress['projected_date']}" if goal_progress['projected_date'] else ""}
        </div>
        """
    else:
        goal_section = (
            "<p class='muted'>no goal set. run <code>python3 set_goal.py</code> "
            "to create one.</p>"
        )

    html = f"""<!doctype html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>M-Pesa Dashboard</title>
<style>{CSS}</style>
</head><body>
<h1>M-Pesa Dashboard</h1>
<div class="subtitle">generated {datetime.now().strftime('%Y-%m-%d %H:%M')}, {len(rows):,} transactions</div>

{cards}

<div class="section">
  <h2>Savings goal</h2>
  {goal_section}
</div>

<div class="section">
  <h2>Savings rate by month</h2>
  {savings_chart}
</div>

<div class="section">
  <h2>Fuliza dependency</h2>
  <div class="cards">
    <div class="card out"><div class="label">Fuliza fees paid, all time</div>
      <div class="value">Ksh {agg['fuliza_fees_total']:,.0f}</div></div>
    <div class="card"><div class="label">Months you needed Fuliza</div>
      <div class="value">{agg['fuliza_months_pct']:.0f}%</div></div>
  </div>
</div>

<div class="section">
  <h2>Fixed vs discretionary spend</h2>
  <div class="cards">
    <div class="card"><div class="label">Fixed, recurring</div>
      <div class="value">Ksh {agg['fixed_total']:,.0f}</div></div>
    <div class="card out"><div class="label">Discretionary</div>
      <div class="value">Ksh {agg['discretionary_out']:,.0f}</div></div>
  </div>
</div>

<div class="section">
  <h2>Recurring payments</h2>
  {recurring_section}
</div>

<div class="section">
  <h2>Spend by type</h2>
  {donut_chart(agg['type_totals'])}
</div>

<div class="section">
  <h2>Top 10 counterparties</h2>
  {bar_chart_h(agg['top_counterparty'])}
</div>

<div class="section">
  <h2>M-PESA balance over time (daily)</h2>
  {line_chart([d for d, _ in agg['daily_balance']][-60:], [v for _, v in agg['daily_balance']][-60:])}
</div>

<div class="section">
  <h2>Spend by month, last 12</h2>
  {bar_chart_v([m for m, _ in agg['months']], [v for _, v in agg['months']])}
</div>

<div class="section">
  <h2>Spend by week, last 12</h2>
  {bar_chart_v([w for w, _ in agg['weeks']], [v for _, v in agg['weeks']])}
</div>

<div class="section">
  <h2>By year</h2>
  <table><thead><tr><th>Year</th><th>In</th><th>Out</th><th>Net</th></tr></thead>
  <tbody>{years_table}</tbody></table>
</div>

<div class="section">
  <h2>Transactions</h2>
  <div class="controls">
    <input id="search" type="text" placeholder="search counterparty or type">
    <select id="typeFilter"><option value="">all types</option>{type_options}</select>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr>
        <th data-col="received_at">Date</th>
        <th data-col="type">Type</th>
        <th data-col="counterparty">Counterparty</th>
        <th data-col="amount">Amount</th>
        <th data-col="balance_after">Balance after</th>
      </tr></thead>
      <tbody id="tbody"></tbody>
    </table>
  </div>
  <div class="pager">
    <button id="prevBtn">prev</button>
    <span id="pageInfo"></span>
    <button id="nextBtn">next</button>
  </div>
</div>

<script>
{JS.replace("TXN_DATA", json.dumps(txn_data))}
</script>
</body></html>"""
    return html


def main():
    conn = db.connect()
    rows = fetch_rows(conn)
    conn.close()

    if not rows:
        print("no transactions in the database yet, run fetch_and_parse.py first")
        return

    agg = build_aggregates(rows)
    goal = goals.load_goal()
    goal_progress = goals.compute_progress(rows, goal) if goal else None
    html = build_html(rows, agg, goal_progress)
    DASHBOARD_PATH.write_text(html, encoding="utf-8")
    print(f"wrote dashboard: {DASHBOARD_PATH} ({len(html)//1024} KB)")

    if copy_to_shared([DASHBOARD_PATH]):
        print(f"also copied to /sdcard/Download/mpesa_tracker")


if __name__ == "__main__":
    main()
