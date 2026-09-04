#!/data/data/com.termux/files/usr/bin/bash
# mpesa_tracker/run_all.sh
# what termux-job-scheduler calls. fetches new messages, parses them,
# regenerates csv/xlsx, then commits the code state to git if anything
# tracked changed (patterns.py edits, mainly). see backup.sh for the
# separate, deliberate step that backs up the actual transaction data.

set -e
cd "$(dirname "$0")"
python3 fetch_and_parse.py
python3 reparse_unparsed.py
python3 export_ledger.py
python3 generate_dashboard.py

if [ -d .git ] && ! git diff --quiet -- patterns.py db.py aggregates.py svg_charts.py goals.py fetch_and_parse.py export_ledger.py generate_dashboard.py reparse_unparsed.py review_unparsed.py set_goal.py mpesa_ctl.sh run_all.sh backup.sh README.md .gitignore; then
    git add patterns.py db.py aggregates.py svg_charts.py goals.py fetch_and_parse.py export_ledger.py generate_dashboard.py reparse_unparsed.py review_unparsed.py set_goal.py mpesa_ctl.sh run_all.sh backup.sh README.md .gitignore
    git commit -m "auto: code state $(date -Iseconds)" -q
    git push -q
fi
