# mpesa_tracker/db.py
# sqlite is the source of truth. csv and xlsx are exports, regenerate
# them any time, do not hand edit them.

import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "mpesa.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS transactions (
    msg_id INTEGER PRIMARY KEY,
    txn_code TEXT,
    received_at TEXT NOT NULL,
    type TEXT NOT NULL,
    amount REAL,
    direction TEXT,
    counterparty TEXT,
    balance_after REAL,
    transaction_cost REAL,
    extra TEXT,
    raw_text TEXT NOT NULL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS unparsed (
    msg_id INTEGER PRIMARY KEY,
    received_at TEXT,
    sender TEXT,
    raw_text TEXT NOT NULL,
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    reviewed INTEGER NOT NULL DEFAULT 0
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def known_ids(conn):
    ids = set()
    for row in conn.execute("SELECT msg_id FROM transactions"):
        ids.add(row[0])
    for row in conn.execute("SELECT msg_id FROM unparsed"):
        ids.add(row[0])
    return ids


def insert_transaction(conn, msg_id, txn_code, received_at, type_name, fields, raw_text):
    conn.execute(
        """INSERT OR IGNORE INTO transactions
           (msg_id, txn_code, received_at, type, amount, direction,
            counterparty, balance_after, transaction_cost, extra, raw_text)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            msg_id,
            txn_code,
            received_at,
            type_name,
            fields.get("amount"),
            fields.get("direction"),
            fields.get("counterparty"),
            fields.get("balance_after"),
            fields.get("transaction_cost"),
            json.dumps(fields.get("extra")) if fields.get("extra") else None,
            raw_text,
        ),
    )


def insert_unparsed(conn, msg_id, received_at, sender, raw_text):
    conn.execute(
        """INSERT OR IGNORE INTO unparsed (msg_id, received_at, sender, raw_text)
           VALUES (?,?,?,?)""",
        (msg_id, received_at, sender, raw_text),
    )
