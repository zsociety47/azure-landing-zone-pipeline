#!/usr/bin/env bash
# Local checks: format, validate, lint. Changes nothing in Azure.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== format"
terraform fmt -check -recursive

echo "== validate"
terraform -chdir=infra/environments/platform init -backend=false -input=false >/dev/null
terraform -chdir=infra/environments/platform validate
terraform -chdir=infra/environments/management init -backend=false -input=false >/dev/null
terraform -chdir=infra/environments/management validate
terraform -chdir=infra/modules/lab init -backend=false -input=false >/dev/null
terraform -chdir=infra/modules/lab validate
terraform -chdir=infra/environments/labs init -backend=false -input=false >/dev/null
terraform -chdir=infra/environments/labs validate
terraform -chdir=infra/labs/backup init -backend=false -input=false >/dev/null
terraform -chdir=infra/labs/backup validate
terraform -chdir=infra/labs/uptime init -backend=false -input=false >/dev/null
terraform -chdir=infra/labs/uptime validate
terraform -chdir=infra/labs/inventory init -backend=false -input=false >/dev/null
terraform -chdir=infra/labs/inventory validate
terraform -chdir=infra/labs/network init -backend=false -input=false >/dev/null
terraform -chdir=infra/labs/network validate
terraform -chdir=infra/labs/disk init -backend=false -input=false >/dev/null
terraform -chdir=infra/labs/disk validate

echo "== test"
terraform -chdir=infra/modules/lab test
python3 -m unittest discover -s scripts/tests

echo "== lint"
tflint --init --config "$PWD/.tflint.hcl" >/dev/null
tflint --recursive --config "$PWD/.tflint.hcl"

echo "== python"
python3 -c '
import pathlib, sys
for name in sys.argv[1:]:
    compile(pathlib.Path(name).read_text(), name, "exec")
' scripts/terraform-public.py scripts/verify-management.py scripts/verify-platform.py scripts/verify-labs.py scripts/verify-teardown.py scripts/verify-backup.py scripts/verify-backup-restore.py scripts/upload-backup.py scripts/teardown-targets.py scripts/teardown-state.py scripts/tests/test_teardown_targets.py scripts/tests/test_teardown_state.py scripts/tests/test_lab_workflow.py scripts/tests/test_verify_labs.py scripts/tests/test_verify_teardown.py scripts/tests/test_cost_dashboard.py scripts/verify-uptime.py scripts/tests/test_verify_uptime.py scripts/publish-uptime.py scripts/tests/test_publish_uptime.py scripts/tests/test_backup_lab.py scripts/tests/test_uptime_platform.py scripts/tests/test_uptime_check.py scripts/tests/test_uptime_lab.py scripts/tests/test_inventory_platform.py scripts/tests/test_inventory_lab.py scripts/tests/test_inventory_stock.py scripts/verify-inventory.py scripts/setup-inventory-db.py scripts/publish-inventory.py scripts/load-inventory-sales.py scripts/verify-network.py scripts/verify-network-proofs.py scripts/tests/test_network_lab.py scripts/tests/test_verify_network.py scripts/verify-disk.py scripts/teardown-disk.py scripts/test-disk-restore.py scripts/tests/test_disk_lab.py scripts/tests/test_verify_disk.py scripts/tests/test_teardown_disk.py scripts/tests/test_disk_restore.py scripts/test-tag-policy.py infra/labs/uptime/src/check.py infra/labs/uptime/src/function_app.py infra/labs/inventory/src/stock.py infra/labs/inventory/src/db.py infra/labs/inventory/src/function_app.py infra/labs/inventory/web/app.py


echo "== shell"
bash -n scripts/new-lab-github.sh
bash -n scripts/verify-all-backup.sh
bash -n scripts/verify-all-network.sh

echo "All checks passed."
