# Stage 4 runbook

Do these in order. Every step needs Zeon's yes before it starts. Stop when a step does not match what is written here.

This file covers the labs state container, `id-labs`, the labs root, and the teardown workflow. A later task adds the Cost Dashboard lab.

The platform root is applied by hand from the laptop. The labs root applies through the `labs` workflow. Pull request checks do not sign in to Azure.

## 1. Bootstrap the labs state container and `id-labs`

### a. Plan and apply the platform root

Needs Zeon's yes. Changes Azure.

From the laptop, in `infra/environments/platform`, plan and then apply. Read the plan first. It adds these ten resources and nothing else:

```
azurerm_storage_container.labs: create
azurerm_role_assignment.labs_state: create
azurerm_role_assignment.platform_plan_labs_state: create
azurerm_user_assigned_identity.labs: create
azurerm_federated_identity_credential.labs_apply: create
azurerm_role_definition.labs_vending: create
azurerm_role_assignment.labs_vending: create
azurerm_role_definition.labs_vending_state: create
azurerm_role_assignment.labs_vending_state: create
azurerm_role_assignment.labs_role_admin: create
```

- `azurerm_storage_container.labs` — container `tfstate-labs` on the existing state account `sttfstatezeon01`
- `azurerm_role_assignment.labs_state` — Storage Blob Data Contributor for `id-labs` on that container
- `azurerm_role_assignment.platform_plan_labs_state` — Storage Blob Data Reader for `id-platform-plan` on that container
- `azurerm_user_assigned_identity.labs` — `id-labs` in `rg-platform-zeon01`
- `azurerm_federated_identity_credential.labs_apply` — GitHub sign-in for environment `labs-apply`
- `azurerm_role_definition.labs_vending` — custom role `Labs Vending (zeon01)`
- `azurerm_role_assignment.labs_vending` — that role for `id-labs` at subscription scope
- `azurerm_role_definition.labs_vending_state` — custom role `Labs Vending State (zeon01)`
- `azurerm_role_assignment.labs_vending_state` — that role for `id-labs` on `stlabstatezeon01` only
- `azurerm_role_assignment.labs_role_admin` — Role Based Access Control Administrator for `id-labs` at subscription scope, with the same grant condition as `id-platform`

The container has `prevent_destroy`, so a later destroy of this root stops there on purpose. This step does not apply `infra/environments/management`. Do not print sensitive outputs.

### b. Create the GitHub environment `labs-apply`

Needs Zeon's yes. Changes GitHub.

Create environment `labs-apply` on this repository. Required reviewer: Zeon. Deployment branches: `main` only. Self-review stays allowed, the same as `platform-apply`.

### c. Add repository secret `AZURE_LABS_CLIENT_ID`

Needs Zeon's yes. Changes GitHub.

The value is the sensitive output `labs_identity_client_id`. Copy it straight into GitHub as repository secret `AZURE_LABS_CLIENT_ID`. Keep the client id out of the terminal scrollback, the workflow log, and the repo. Do not run `terraform output` in a way that prints it.

### d. Check list

No Azure change. After the apply, confirm:

- `id-labs` exists in `rg-platform-zeon01`, with one federated credential whose subject is the `labs-apply` environment
- custom roles `Labs Vending (zeon01)` and `Labs Vending State (zeon01)` exist
- these scoped assignments exist:
  - Storage Blob Data Contributor for `id-labs` on container `tfstate-labs`
  - Storage Blob Data Reader for `id-platform-plan` on container `tfstate-labs`
  - `Labs Vending State (zeon01)` for `id-labs` on storage account `stlabstatezeon01`
- `id-labs` holds nothing at subscription scope except `Labs Vending (zeon01)` and Role Based Access Control Administrator, and that Administrator assignment has the grant condition
- `Labs Vending State (zeon01)` is not assigned on `sttfstatezeon01`

`scripts/verify-platform.py` is the stage 1 check. It now also looks for the items above. Run it only after Zeon's yes:

```
python3 scripts/verify-platform.py
```

## 2. First labs run

Needs Zeon's yes.

One-time bootstrap, before the first run: from the laptop, in `infra/environments/labs`, run `terraform init`. This writes an empty state blob into `tfstate-labs`. The plan job signs in as a reader and cannot create it. Done 20 Dec 2026.

Merging the labs-root pull request starts the `labs` workflow, because it watches `infra/environments/labs/` and `infra/modules/lab/`. The lab list is empty on purpose. Read the plan job log. The address list must be empty. That is the proof that sign-in and `tfstate-labs` work with nothing created.

Then reject the waiting apply job (Review deployments, Reject). Do not leave it waiting. Do not approve `labs-apply` on this first run.

If init fails because the labs state blob does not exist yet, stop and do the one-time bootstrap above. The plan identity can read that container and cannot create the first blob.

## 3. A lab's first apply

Needs Zeon's yes. Changes Azure and GitHub.

Add one entry to `infra/environments/labs/labs.auto.tfvars.json` in a pull request. Merge it. Read the plan list. Approve `labs-apply` only when that list is the lab the pull request named.

After the apply finishes, from the laptop:

```
scripts/new-lab-github.sh <lab>
python3 scripts/verify-labs.py
```

The helper creates `lab-plan-<lab>` and `lab-apply-<lab>` and stores the client ids as environment secrets. Do not print those ids. Every verify line has to pass.

## 4. Teardown

Before tearing down a lab, set its entry out of `infra/environments/management/lab-action-groups.auto.tfvars.json` by pull request and apply management first.

### a. Environment secret

Needs Zeon's yes. Changes GitHub.

Set environment secret `AZURE_TEARDOWN_CLIENT_ID` on `lab-teardown`. The value is the sensitive output `teardown_identity_client_id`. Pipe it straight into `gh secret set --env`. Do not print it.

### b. First run, plan

Needs Zeon's yes.

Run the `lab-teardown` workflow by hand on `main`. Lab name: the test lab. Mode: `plan`. Read the address list. If `infra/labs/<lab>/` is not there yet, the job prints `nothing to destroy` and succeeds.

### c. Destroy the test lab

Needs Zeon's yes. Changes Azure.

Run the workflow again with mode `destroy`. Then:

```
python3 scripts/verify-teardown.py <lab>
```

Every verify line has to pass. The schedule stays off. Turning it on is a reviewed pull request after two clean build-and-destroy runs.
