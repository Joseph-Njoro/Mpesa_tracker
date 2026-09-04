#!/usr/bin/env python3
# mpesa_tracker/export_ledger.py
# regenerates csv and xlsx from sqlite every run. never reads the old
# xlsx file, this script is stateless by design.

import csv
import shutil
import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Font

import db
from aggregates import build_aggregates

OUT_DIR = Path(__file__).parent
CSV_PATH = OUT_DIR / "mpesa_ledger.csv"
XLSX_PATH = OUT_DIR / "mpesa_ledger.xlsx"

# copied here after every export, same two filenames, overwritten each
# time, not accumulated. change this path if your device's shared
# storage mount differs.
SHARED_DIR = Path("/sdcard/Download/mpesa_tracker")

COLUMNS = [
    "msg_id", "txn_code", "received_at", "type", "direction",
    "amount", "counterparty", "balance_after", "transaction_cost", "extra",
]


def fetch_rows(conn):
    conn.row_factory = sqlite3.Row
    return conn.execute(
        f"SELECT {', '.join(COLUMNS)} FROM transactions ORDER BY received_at"
    ).fetchall()


def write_csv(rows_desc):
    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for r in rows_desc:
            writer.writerow([r[c] for c in COLUMNS])


def write_xlsx(rows_asc, rows_desc, agg):
    wb = Workbook()

    # --- Transactions sheet, newest first ---
    ws_tx = wb.active
    ws_tx.title = "Transactions"
    ws_tx.append(COLUMNS)
    for cell in ws_tx[1]:
        cell.font = Font(bold=True)
    for r in rows_desc:
        ws_tx.append([r[c] for c in COLUMNS])

    # --- Summary sheet ---
    ws = wb.create_sheet("Summary")
    ws.append(["Metric", "Value (Ksh)"])
    ws["A1"].font = ws["B1"].font = Font(bold=True)
    ws.append(["Total in", agg["total_in"]])
    ws.append(["Total out", agg["total_out"]])
    ws.append(["Net", agg["net"]])
    ws.append(["Total fees paid", agg["total_fees"]])
    ws.append(["Fuliza fees paid, all time", agg["fuliza_fees_total"]])
    ws.append(["Months needing Fuliza", f"{agg['fuliza_months_pct']:.0f}%"])
    ws.append(["Fixed/recurring spend", agg["fixed_total"]])
    ws.append(["Discretionary spend", agg["discretionary_out"]])
    ws.append([])

    def write_table(title, pairs, header=("Label", "Amount (Ksh)")):
        ws.append([title])
        ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
        ws.append(list(header))
        start = ws.max_row + 1
        for label, value in pairs:
            ws.append([label, value])
        end = ws.max_row
        ws.append([])
        return start, end

    type_start, type_end = write_table("Spend by type", agg["type_totals"])
    cp_start, cp_end = write_table("Top 10 counterparties", agg["top_counterparty"])
    month_start, month_end = write_table(
        "Spend by month, last 12", agg["months"], header=("Month", "Amount (Ksh)")
    )
    week_start, week_end = write_table(
        "Spend by week, last 12", agg["weeks"], header=("Week", "Amount (Ksh)")
    )

    ws.append(["By year"])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.append(["Year", "In", "Out", "Net"])
    for y, yin, yout in agg["years"]:
        ws.append([y, yin, yout, yin - yout])
    ws.append([])

    # daily balance, downsampled to at most the last 90 points so the
    # chart stays readable regardless of how many transactions exist
    daily = agg["daily_balance"][-90:]
    ws.append(["Daily balance, last 90 days"])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.append(["Date", "Balance"])
    daily_start = ws.max_row + 1
    for day, balance in daily:
        ws.append([day, balance])
    daily_end = ws.max_row

    # --- charts, sized generously so labels do not collide ---
    chart_col = "G"

    if type_end >= type_start:
        pie = PieChart()
        pie.title = "Spend by type"
        pie.height, pie.width = 9, 16
        data = Reference(ws, min_col=2, min_row=type_start, max_row=type_end)
        cats = Reference(ws, min_col=1, min_row=type_start, max_row=type_end)
        pie.add_data(data)
        pie.set_categories(cats)
        ws.add_chart(pie, f"{chart_col}2")

    if cp_end >= cp_start:
        bar = BarChart()
        bar.type = "bar"  # horizontal, reads better with long names
        bar.title = "Top 10 counterparties"
        bar.y_axis.title = "Ksh"
        bar.height, bar.width = 12, 20
        data = Reference(ws, min_col=2, min_row=cp_start, max_row=cp_end)
        cats = Reference(ws, min_col=1, min_row=cp_start, max_row=cp_end)
        bar.add_data(data)
        bar.set_categories(cats)
        ws.add_chart(bar, f"{chart_col}20")

    if month_end >= month_start:
        month_bar = BarChart()
        month_bar.title = "Spend by month"
        month_bar.y_axis.title = "Ksh"
        month_bar.height, month_bar.width = 9, 20
        data = Reference(ws, min_col=2, min_row=month_start, max_row=month_end)
        cats = Reference(ws, min_col=1, min_row=month_start, max_row=month_end)
        month_bar.add_data(data)
        month_bar.set_categories(cats)
        ws.add_chart(month_bar, f"{chart_col}45")

    if week_end >= week_start:
        week_bar = BarChart()
        week_bar.title = "Spend by week"
        week_bar.y_axis.title = "Ksh"
        week_bar.height, week_bar.width = 9, 20
        data = Reference(ws, min_col=2, min_row=week_start, max_row=week_end)
        cats = Reference(ws, min_col=1, min_row=week_start, max_row=week_end)
        week_bar.add_data(data)
        week_bar.set_categories(cats)
        ws.add_chart(week_bar, f"{chart_col}65")

    if daily_end >= daily_start:
        line = LineChart()
        line.title = "M-PESA balance, last 90 days"
        line.y_axis.title = "Ksh"
        line.height, line.width = 9, 24
        data = Reference(ws, min_col=2, min_row=daily_start, max_row=daily_end)
        cats = Reference(ws, min_col=1, min_row=daily_start, max_row=daily_end)
        line.add_data(data)
        line.set_categories(cats)
        ws.add_chart(line, f"{chart_col}85")

    wb.save(XLSX_PATH)


def copy_to_shared(paths):
    # /sdcard requires termux-setup-storage to have been run once, if it
    # has not, this fails and we say so instead of pretending it worked.
    try:
        SHARED_DIR.mkdir(parents=True, exist_ok=True)
        for p in paths:
            shutil.copy2(p, SHARED_DIR / p.name)
        return True
    except Exception as e:
        print(f"could not copy to {SHARED_DIR}: {e}")
        print("run termux-setup-storage once if you have not, then retry")
        return False


def main():
    conn = db.connect()
    rows_asc = fetch_rows(conn)
    conn.close()

    if not rows_asc:
        print("no transactions in the database yet, run fetch_and_parse.py first")
        return

    agg = build_aggregates(rows_asc)
    rows_desc = sorted(rows_asc, key=lambda r: r["received_at"] or "", reverse=True)

    write_csv(rows_desc)
    write_xlsx(rows_asc, rows_desc, agg)
    print(f"wrote {len(rows_asc)} transactions to:\n  {CSV_PATH}\n  {XLSX_PATH}")

    if copy_to_shared([CSV_PATH, XLSX_PATH]):
        print(f"also copied to {SHARED_DIR}")


if __name__ == "__main__":
    main()
