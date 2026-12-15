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

echo "== lint"
tflint --init --config "$PWD/.tflint.hcl" >/dev/null
tflint --recursive --config "$PWD/.tflint.hcl"

echo "All checks passed."
