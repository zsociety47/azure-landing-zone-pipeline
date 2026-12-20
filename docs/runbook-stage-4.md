# Stage 4 runbook

Do these in order. Every step needs Zeon's yes before it starts. Stop when a step does not match what is written here.

This file covers task 1 only: the labs state container and `id-labs`. Later tasks add the vending module, the labs root, the teardown workflow, and the Cost Dashboard lab.

The platform root is applied by hand from the laptop, the same way `management_state.tf` and `teardown.tf` were applied. Merging this change does not start the management workflow. Pull request checks do not sign in to Azure.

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
