#!/usr/bin/env python3
# mpesa_tracker/fetch_and_parse.py
# script termux-job-scheduler runs. safe to run by hand any number of
# times, dedup is on the sms provider's message id, not on parsed content.
#
# usage:
#   python3 fetch_and_parse.py --limit 0   # full backfill, first run only
#   python3 fetch_and_parse.py             # normal run, last 200 messages
#
# KEY_CANDIDATES: verified against a real termux-sms-list dump on
# 2026-09-03. _id, number, received, body all present as expected.

import argparse
import json
import re
import subprocess
import sys

import db
from patterns import parse_body

# candidate key names, first one found in the message dict wins.
# this makes the script survive minor termux-api version differences
# without a rewrite.
KEY_CANDIDATES = {
    "id": ["_id", "id"],
    "sender": ["number", "sender", "address"],
    "received_at": ["received", "date"],
    "body": ["body", "text", "message"],
}

TXN_CODE_RE = re.compile(r"^([A-Z0-9]{10})\s")


def get_field(msg, field):
    for key in KEY_CANDIDATES[field]:
        if key in msg:
            return msg[key]
    return None


def fetch_sms(limit):
    # termux-sms-list -l 0 means literally zero messages, not "all".
    # this bit me once already, not guessing on it a second time.
    # 100000 is a stand-in for "everything you have", termux caps
    # internally at whatever the sms provider actually holds.
    effective_limit = 100000 if limit == 0 else limit
    cmd = ["termux-sms-list", "-l", str(effective_limit), "-t", "inbox"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=60)
    except FileNotFoundError:
        sys.exit(
            "termux-sms-list not found. install termux-api package and the "
            "Termux:API app, then grant it SMS permission."
        )
    except subprocess.CalledProcessError as e:
        sys.exit(f"termux-sms-list failed: {e.stderr}")
    return json.loads(result.stdout)


def is_mpesa(msg):
    sender = str(get_field(msg, "sender") or "")
    body = str(get_field(msg, "body") or "")
    return "mpesa" in sender.lower() or "m-pesa" in body.lower()


def extract_txn_code(body):
    m = TXN_CODE_RE.match(body.strip())
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=200, help="0 = fetch all, default 200")
    args = ap.parse_args()

    messages = fetch_sms(args.limit)
    mpesa_msgs = [m for m in messages if is_mpesa(m)]

    conn = db.connect()
    seen = db.known_ids(conn)

    new_count = 0
    parsed_count = 0
    unparsed_count = 0

    for msg in mpesa_msgs:
        msg_id = get_field(msg, "id")
        if msg_id is None or msg_id in seen:
            continue
        new_count += 1

        body = str(get_field(msg, "body") or "")
        received_at = str(get_field(msg, "received_at") or "")
        sender = str(get_field(msg, "sender") or "")
        txn_code = extract_txn_code(body)

        type_name, fields = parse_body(body)
        if type_name:
            db.insert_transaction(conn, msg_id, txn_code, received_at, type_name, fields, body)
            parsed_count += 1
        else:
            db.insert_unparsed(conn, msg_id, received_at, sender, body)
            unparsed_count += 1

    conn.commit()
    conn.close()

    print(f"fetched: {len(messages)}, mpesa: {len(mpesa_msgs)}, new: {new_count}, "
          f"parsed: {parsed_count}, unparsed: {unparsed_count}")
    if unparsed_count:
        print(f"-> {unparsed_count} new message(s) did not match any known pattern. "
              f"review them: sqlite3 mpesa.db \"select msg_id, raw_text from unparsed "
              f"where reviewed=0\"")


if __name__ == "__main__":
    main()
