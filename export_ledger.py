#!/usr/bin/env python3
# mpesa_tracker/export_ledger.py
# regenerates csv and xlsx from sqlite every run. never reads the old
# xlsx file, this script is stateless by design.

import csv
import shutil
import sqlite3
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.styles import Font

import db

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


def write_csv(rows):
    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(COLUMNS)
        for r in rows:
            writer.writerow([r[c] for c in COLUMNS])


def build_summary(rows):
    total_in = sum(r["amount"] or 0 for r in rows if r["direction"] == "in")
    total_out = sum(r["amount"] or 0 for r in rows if r["direction"] == "out")
    total_fees = sum(r["transaction_cost"] or 0 for r in rows)

    by_type = defaultdict(float)
    by_counterparty = defaultdict(float)
    for r in rows:
        if r["direction"] == "out":
            by_type[r["type"]] += r["amount"] or 0
            if r["counterparty"]:
                by_counterparty[r["counterparty"]] += r["amount"] or 0

    return total_in, total_out, total_fees, by_type, by_counterparty


def write_xlsx(rows):
    wb = Workbook()

    # --- Transactions sheet ---
    ws_tx = wb.active
    ws_tx.title = "Transactions"
    ws_tx.append(COLUMNS)
    for cell in ws_tx[1]:
        cell.font = Font(bold=True)
    for r in rows:
        ws_tx.append([r[c] for c in COLUMNS])
    tx_last_row = ws_tx.max_row

    # --- Summary sheet ---
    total_in, total_out, total_fees, by_type, by_counterparty = build_summary(rows)
    ws_sum = wb.create_sheet("Summary")
    ws_sum.append(["Metric", "Value (Ksh)"])
    ws_sum["A1"].font = ws_sum["B1"].font = Font(bold=True)
    ws_sum.append(["Total in", total_in])
    ws_sum.append(["Total out", total_out])
    ws_sum.append(["Net", total_in - total_out])
    ws_sum.append(["Total fees paid", total_fees])
    ws_sum.append([])

    ws_sum.append(["Spend by type", "Amount (Ksh)"])
    ws_sum["A7"].font = Font(bold=True)
    type_start_row = ws_sum.max_row + 1
    for type_name, amt in sorted(by_type.items(), key=lambda x: -x[1]):
        ws_sum.append([type_name, amt])
    type_end_row = ws_sum.max_row

    ws_sum.append([])
    ws_sum.append(["Spend by counterparty", "Amount (Ksh)"])
    ws_sum[f"A{ws_sum.max_row}"].font = Font(bold=True)
    cp_start_row = ws_sum.max_row + 1
    for name, amt in sorted(by_counterparty.items(), key=lambda x: -x[1]):
        ws_sum.append([name, amt])
    cp_end_row = ws_sum.max_row

    # --- Charts ---
    if type_end_row >= type_start_row:
        pie = PieChart()
        pie.title = "Spend by type"
        data = Reference(ws_sum, min_col=2, min_row=type_start_row, max_row=type_end_row)
        cats = Reference(ws_sum, min_col=1, min_row=type_start_row, max_row=type_end_row)
        pie.add_data(data)
        pie.set_categories(cats)
        ws_sum.add_chart(pie, "E2")

    if cp_end_row >= cp_start_row:
        bar = BarChart()
        bar.title = "Spend by counterparty"
        bar.y_axis.title = "Ksh"
        data = Reference(ws_sum, min_col=2, min_row=cp_start_row, max_row=cp_end_row)
        cats = Reference(ws_sum, min_col=1, min_row=cp_start_row, max_row=cp_end_row)
        bar.add_data(data)
        bar.set_categories(cats)
        ws_sum.add_chart(bar, "E20")

    if tx_last_row > 1:
        line = LineChart()
        line.title = "M-PESA balance over time"
        line.y_axis.title = "Ksh"
        balance_col = COLUMNS.index("balance_after") + 1
        data = Reference(ws_tx, min_col=balance_col, min_row=1, max_row=tx_last_row)
        line.add_data(data, titles_from_data=True)
        ws_sum.add_chart(line, "E38")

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
    rows = fetch_rows(conn)
    conn.close()

    if not rows:
        print("no transactions in the database yet, run fetch_and_parse.py first")
        return

    write_csv(rows)
    write_xlsx(rows)
    print(f"wrote {len(rows)} transactions to:\n  {CSV_PATH}\n  {XLSX_PATH}")

    if copy_to_shared([CSV_PATH, XLSX_PATH]):
        print(f"also copied to {SHARED_DIR}")


if __name__ == "__main__":
    main()
