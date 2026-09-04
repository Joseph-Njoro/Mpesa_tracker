#!/usr/bin/env python3
# mpesa_tracker/review_unparsed.py
# run this once after a backfill to see how many distinct message
# formats are hiding inside the unparsed table. groups by a rough
# signature (first ~6 words after "Confirmed.") since that is where
# safaricom's message type usually shows up. one real example per
# bucket is enough to build a new pattern from, do not paste all rows.

import re
import sqlite3
from collections import defaultdict

import db

SIG_RE = re.compile(r"Confirmed\.?\s*(.{0,40})", re.IGNORECASE)


def signature(text):
    m = SIG_RE.search(text)
    if m:
        return m.group(1).strip()
    return text.strip()[:40]


def main():
    conn = db.connect()
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT msg_id, raw_text FROM unparsed WHERE reviewed=0").fetchall()
    conn.close()

    if not rows:
        print("nothing unreviewed")
        return

    buckets = defaultdict(list)
    for r in rows:
        buckets[signature(r["raw_text"])].append(r)

    ranked = sorted(buckets.items(), key=lambda kv: -len(kv[1]))

    print(f"{len(rows)} unparsed messages, {len(ranked)} distinct signatures\n")
    for sig, items in ranked:
        example = items[0]
        print(f"[{len(items):4d}x] {sig}")
        print(f"  example (msg_id {example['msg_id']}): {example['raw_text']}\n")


if __name__ == "__main__":
    main()
