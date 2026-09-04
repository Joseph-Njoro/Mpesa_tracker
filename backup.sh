#!/data/data/com.termux/files/usr/bin/bash
# mpesa_tracker/backup.sh
# encrypts mpesa.db and pushes it to backups/. run manually, weekly is
# plenty, this is not wired into run_all.sh on purpose. financial data
# in git history is permanent even if you delete the file later, so
# this stays a deliberate action, not a side effect of every poll.
#
# requires: pkg install gnupg
# first run will ask you to set a passphrase, remember it, there is no
# recovery if you lose it.

set -e
cd "$(dirname "$0")"
mkdir -p backups

stamp=$(date +%Y%m%d_%H%M%S)
gpg --symmetric --cipher-algo AES256 --pinentry-mode loopback -o "backups/mpesa_${stamp}.db.gpg" mpesa.db

if [ -d .git ]; then
    git add "backups/mpesa_${stamp}.db.gpg"
    git commit -m "backup: encrypted db snapshot ${stamp}" -q
    git push -q
fi

echo "backed up to backups/mpesa_${stamp}.db.gpg"
