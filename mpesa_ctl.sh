#!/data/data/com.termux/files/usr/bin/bash
# mpesa_tracker/mpesa_ctl.sh
# interactive control panel. run this when you want to do something by
# hand without remembering individual script names or flags.

cd "$(dirname "$0")"

show_summary() {
    python3 -c "
from export_ledger import fetch_rows, build_summary
import db
conn = db.connect()
rows = fetch_rows(conn)
conn.close()
if not rows:
    print('no transactions yet, run a fetch first')
else:
    total_in, total_out, total_fees, by_type, by_cp = build_summary(rows)
    print(f'transactions: {len(rows)}')
    print(f'total in:  Ksh {total_in:,.2f}')
    print(f'total out: Ksh {total_out:,.2f}')
    print(f'net:       Ksh {total_in - total_out:,.2f}')
    print(f'fees paid: Ksh {total_fees:,.2f}')
    print()
    print('top 5 by counterparty:')
    for name, amt in sorted(by_cp.items(), key=lambda x: -x[1])[:5]:
        print(f'  Ksh {amt:>10,.2f}  {name}')
"
}

check_automation() {
    if command -v termux-job-scheduler >/dev/null; then
        echo "registered jobs:"
        termux-job-scheduler -p
    else
        echo "termux-job-scheduler not found, install termux-api"
    fi
}

enable_automation() {
    termux-job-scheduler --script "$(pwd)/run_all.sh" --period-ms 900000 --persisted true
    echo "registered. re-run this if it ever shows unregistered after an app update or reboot."
}

last_sync() {
    echo "last transaction recorded:"
    python3 -c "
import sqlite3
c = sqlite3.connect('mpesa.db')
r = c.execute('select received_at from transactions order by received_at desc limit 1').fetchone()
print(r[0] if r else 'none yet')
"
    echo
    echo "last git commit:"
    git log -1 --format="%h %ci %s" 2>/dev/null || echo "not a git repo yet"
    echo
    echo "last backup:"
    ls -t backups/*.gpg 2>/dev/null | head -1 || echo "no backup taken yet, run backup from this menu"
}

open_file() {
    local shared="/sdcard/Download/mpesa_tracker/$1"
    if [ -f "$shared" ]; then
        termux-open "$shared" 2>/dev/null || echo "termux-open failed, is Termux:API app installed and granted?"
    elif [ -f "$1" ]; then
        termux-open "$1" 2>/dev/null || echo "termux-open failed, is Termux:API app installed and granted?"
    else
        echo "$1 not found, run export first (option 1)"
    fi
}

open_dashboard() {
    open_file dashboard.html
}

PS3=$'\nchoose an option: '
options=(
    "Run everything now (fetch, reparse, export, push)"
    "Open dashboard, html, fast, recommended"
    "Open ledger, xlsx"
    "Open ledger, csv"
    "Show quick summary"
    "Review unparsed messages"
    "Run encrypted backup now"
    "Check automation status"
    "Enable automation, job scheduler"
    "Show last sync, last commit, last backup"
    "Quit"
)

select opt in "${options[@]}"; do
    case $REPLY in
        1) ./run_all.sh ;;
        2) open_dashboard ;;
        3) open_file mpesa_ledger.xlsx ;;
        4) open_file mpesa_ledger.csv ;;
        5) show_summary ;;
        6) python3 review_unparsed.py ;;
        7) ./backup.sh ;;
        8) check_automation ;;
        9) enable_automation ;;
        10) last_sync ;;
        11) break ;;
        *) echo "not a valid option" ;;
    esac
done
