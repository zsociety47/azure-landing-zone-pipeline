#!/bin/bash
# Run the labs check, the network apply check, then the proofs only
# while the firewall is on. Side effects: proofs use Run Command when
# the firewall is on. Exit 1 if any script failed.
set -u
set -o pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
failed=0

python3 "$root/scripts/verify-labs.py" || failed=1

firewall_state="false"
if az network firewall show -g rg-network-zeon01 -n afw-hub -o none >/dev/null 2>&1; then
  firewall_state="true"
fi

FIREWALL_ENABLED="$firewall_state" python3 "$root/scripts/verify-network.py" || failed=1

if [[ "$firewall_state" == "true" ]]; then
  python3 "$root/scripts/verify-network-proofs.py" || failed=1
else
  echo "proofs: SKIP (firewall is off)"
fi

if [[ "$failed" -eq 0 ]]; then
  echo "verify-all-network: PASS"
else
  echo "verify-all-network: FAIL"
fi
exit "$failed"
