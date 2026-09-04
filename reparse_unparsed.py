#!/usr/bin/env python3
# mpesa_tracker/reparse_unparsed.py
# fetch_and_parse.py only looks at new msg_ids, so a patterns.py update
# does not retroactively touch what is already sitting in unparsed. run
# this after every patterns.py change instead.

import re
import sqlite3

import db
from patterns import parse_body

TXN_CODE_RE = re.compile(r"^([A-Z0-9]{10})\s")


def extract_txn_code(body):
    m = TXN_CODE_RE.match(body.strip())
    return m.group(1) if m else None


def main():
    conn = db.connect()
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM unparsed WHERE reviewed=0").fetchall()

    promoted = 0
    for r in rows:
        type_name, fields = parse_body(r["raw_text"])
        if not type_name:
            continue
        txn_code = extract_txn_code(r["raw_text"])
        db.insert_transaction(
            conn, r["msg_id"], txn_code, r["received_at"], type_name, fields, r["raw_text"]
        )
        conn.execute("DELETE FROM unparsed WHERE msg_id=?", (r["msg_id"],))
        promoted += 1

    conn.commit()
    conn.close()
    print(f"reparsed {len(rows)} unparsed rows, promoted {promoted} to transactions, "
          f"{len(rows) - promoted} still unmatched")


if __name__ == "__main__":
    main()
