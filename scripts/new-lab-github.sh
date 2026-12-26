#!/usr/bin/env bash
# Create the two GitHub environments for one applied lab and store its
# client ids as environment secrets. Never prints, logs, or stores the ids.
# Run by hand after the lab apply. Do not run from the pull request checks.
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: scripts/new-lab-github.sh <lab>"
  exit 1
fi

lab="$1"
if ! [[ "$lab" =~ ^[a-z0-9]{3,12}$ ]]; then
  echo "Lab name is lowercase letters and digits, 3 to 12 characters."
  exit 1
fi

repo="zsociety47/azure-landing-zone-pipeline"
root="$(cd "$(dirname "$0")/.." && pwd)"
labs_dir="$root/infra/environments/labs"
plan_env="lab-plan-${lab}"
apply_env="lab-apply-${lab}"

if ! command -v gh >/dev/null || ! command -v jq >/dev/null || ! command -v terraform >/dev/null; then
  echo "Need gh, jq, and terraform on PATH."
  exit 1
fi

# Copy labs-apply: same reviewer, self-review rule, and main-only branches.
if ! labs_apply="$(gh api "repos/${repo}/environments/labs-apply")"; then
  echo "GitHub environment labs-apply was not found. Create it before a lab."
  exit 1
fi

prevent_self_review="$(printf '%s' "$labs_apply" | jq -r '
  [.protection_rules[] | select(.type == "required_reviewers") | .prevent_self_review] | first
')"
reviewer_id="$(printf '%s' "$labs_apply" | jq -r '
  [.protection_rules[] | select(.type == "required_reviewers") | .reviewers[] | select(.type == "User") | .reviewer.id] | first // empty
')"
custom_branches="$(printf '%s' "$labs_apply" | jq -r '.deployment_branch_policy.custom_branch_policies // false')"
protected_branches="$(printf '%s' "$labs_apply" | jq -r '.deployment_branch_policy.protected_branches // false')"

if [ -z "$reviewer_id" ] || [ "$prevent_self_review" != "false" ]; then
  echo "labs-apply is missing the required reviewer, or self-review is blocked. Stop and match that first."
  exit 1
fi
if [ "$custom_branches" != "true" ] || [ "$protected_branches" != "false" ]; then
  echo "labs-apply is not using a custom branch policy. Stop and match that first."
  exit 1
fi
if ! gh api "repos/${repo}/environments/labs-apply/deployment-branch-policies" \
  --jq '.branch_policies[] | select(.name == "main" and .type == "branch") | .name' \
  | grep -qx main; then
  echo "labs-apply is not limited to the main branch. Stop and match that first."
  exit 1
fi

create_environment() {
  local env_name="$1"
  gh api --method PUT "repos/${repo}/environments/${env_name}" --input - >/dev/null <<EOF
{
  "wait_timer": 0,
  "prevent_self_review": ${prevent_self_review},
  "reviewers": [
    {
      "type": "User",
      "id": ${reviewer_id}
    }
  ],
  "deployment_branch_policy": {
    "protected_branches": ${protected_branches},
    "custom_branch_policies": ${custom_branches}
  }
}
EOF
  if ! gh api "repos/${repo}/environments/${env_name}/deployment-branch-policies" \
    --jq '.branch_policies[] | select(.name == "main" and .type == "branch") | .name' \
    | grep -qx main; then
    gh api --method POST "repos/${repo}/environments/${env_name}/deployment-branch-policies" \
      -f name=main -f type=branch >/dev/null
  fi
}

create_environment "$plan_env"
create_environment "$apply_env"

if ! terraform -chdir="$labs_dir" output -json labs >/dev/null 2>&1; then
  echo "terraform output labs is empty or unreadable. Apply the lab first."
  exit 1
fi

if ! terraform -chdir="$labs_dir" output -json labs \
  | jq -e --arg lab "$lab" '.[$lab] != null' >/dev/null; then
  echo "Lab ${lab} is not in the labs output. Apply that lab first."
  exit 1
fi

if ! terraform -chdir="$labs_dir" output -json labs \
  | jq -e --arg lab "$lab" '(.[$lab].plan_client_id | type == "string") and (.[$lab].plan_client_id | length > 0)' >/dev/null; then
  echo "Plan client id for ${lab} is missing from the labs output."
  exit 1
fi

if ! terraform -chdir="$labs_dir" output -json labs \
  | jq -e --arg lab "$lab" '(.[$lab].workload_client_id | type == "string") and (.[$lab].workload_client_id | length > 0)' >/dev/null; then
  echo "Workload client id for ${lab} is missing from the labs output."
  exit 1
fi

terraform -chdir="$labs_dir" output -json labs \
  | jq -r --arg lab "$lab" '.[$lab].plan_client_id' \
  | gh secret set AZURE_CLIENT_ID --env "$plan_env" --repo "$repo" >/dev/null

terraform -chdir="$labs_dir" output -json labs \
  | jq -r --arg lab "$lab" '.[$lab].workload_client_id' \
  | gh secret set AZURE_CLIENT_ID --env "$apply_env" --repo "$repo" >/dev/null

if terraform -chdir="$labs_dir" output -json labs \
  | jq -e --arg lab "$lab" '(.[$lab].sql_admin_client_id | type == "string") and (.[$lab].sql_admin_client_id | length > 0)' >/dev/null; then
  terraform -chdir="$labs_dir" output -json labs \
    | jq -r --arg lab "$lab" '.[$lab].sql_admin_client_id' \
    | gh secret set AZURE_SQL_ADMIN_CLIENT_ID --env "$apply_env" --repo "$repo" >/dev/null
  echo "Created ${plan_env} and ${apply_env}, and set AZURE_CLIENT_ID on each. Set AZURE_SQL_ADMIN_CLIENT_ID on ${apply_env}."
else
  echo "Created ${plan_env} and ${apply_env}, and set AZURE_CLIENT_ID on each."
fi
