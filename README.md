# mpesa_tracker

sqlite is the source of truth (mpesa.db). csv and xlsx are exports,
regenerated every run, never hand edited. patterns.py is the only file
you touch when a message format changes or a new transaction type
shows up.

## Unverified piece

fetch_and_parse.py's field names (_id, number, received, body) match
termux-api's documented termux-sms-list output, but I have not run it
against a real device. Confirm on first use:

```
termux-sms-list -l 3 | python3 -m json.tool
```

If a key name differs, fix KEY_CANDIDATES in fetch_and_parse.py. A
wrong field name means silent data loss, not a crash, so check this
before trusting a full backfill.

## Setup, one time

```
pkg install termux-api python gnupg
pip install openpyxl
```

Install Termux:API from F-Droid, not Play Store. Open it once, grant
SMS permission when Android prompts. No Shizuku, no root.

## First run, backfill

```
cd mpesa_tracker
python3 fetch_and_parse.py --limit 0
python3 export_ledger.py
```

If the output says unparsed greater than zero, that is expected for
message types outside the 5 already built, most likely received
money, paybill, till, withdrawal. Pull them:

```
python3 -c "
import sqlite3
c = sqlite3.connect('mpesa.db')
for r in c.execute('select msg_id, raw_text from unparsed where reviewed=0'):
    print(r)
"
```

Send me a real example of each unparsed type, wording and punctuation
intact, and I add it to patterns.py.

## Ongoing, automated

```
chmod +x run_all.sh
termux-job-scheduler --script $(pwd)/run_all.sh --period-ms 900000 --persisted true
```

900000 ms is 15 minutes, Android JobScheduler's minimum periodic
interval, cannot go lower. persisted true survives a reboot. crond in
Termux was rejected on purpose, JobScheduler is OS integrated and
survives Android's battery manager killing background processes,
plain cron in Termux does not.

Check registration: `termux-job-scheduler -p`

Manual run any time: `./run_all.sh`, safe to rerun, dedup is on the
sms provider's message id.

## Git backup, read this before you push anything

Two separate mechanisms, deliberately not combined:

1. Code auto-push, already wired into run_all.sh. Every run commits
   and pushes patterns.py, db.py, fetch_and_parse.py, export_ledger.py,
   run_all.sh, README.md if any changed. .gitignore excludes mpesa.db,
   mpesa_ledger.csv, mpesa_ledger.xlsx, they are never staged.

2. Data backup, backup.sh, run manually. Encrypts mpesa.db with gpg
   AES256 before it touches git. Run it weekly, not on every poll.

Do not remove mpesa.db from .gitignore and push it plain. Git history
is permanent, deleting a file in a later commit does not remove it
from history, anyone with repo access or a leaked clone gets every
balance, every counterparty name, every transaction, forever, not
just the current state. Even a private repo is one leaked token or
one wrong collaborator invite away from that being your entire
financial history in the open. Encrypted snapshot in git, or no
financial data in git at all and a manual encrypted copy on external
storage instead, either is fine. Plaintext financial data in any git
repo is not.

Setup:
```
cd mpesa_tracker
git init
git remote add origin <your-repo-url>
git add patterns.py db.py fetch_and_parse.py export_ledger.py run_all.sh backup.sh README.md .gitignore
git commit -m "init"
git push -u origin main
```
Make the repo private regardless of the encryption, no reason to make
this discoverable.

## Files this produces

- mpesa.db, the real data, back this up via backup.sh, not git directly
- mpesa_ledger.csv, flat export, all transactions
- mpesa_ledger.xlsx, Transactions sheet, Summary sheet with totals,
  spend by type, spend by counterparty, and 3 charts

## When a message does not parse

It lands in the unparsed table instead of being silently dropped or
mis-parsed. run_all.sh prints the count every run. That is your signal
Safaricom changed wording or you hit a new transaction type, not a bug
to ignore.
