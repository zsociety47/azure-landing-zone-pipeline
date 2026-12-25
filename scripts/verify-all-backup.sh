#!/bin/bash
# Run the backup apply check, then the restore fingerprint check.
# Side effects: none. Exit 1 if any script failed.
set -u
set -o pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
failed=0

python3 "$root/scripts/verify-backup.py" || failed=1
python3 "$root/scripts/verify-backup-restore.py" || failed=1

if [[ "$failed" -eq 0 ]]; then
  echo "verify-all-backup: PASS"
else
  echo "verify-all-backup: FAIL"
fi
exit "$failed"
