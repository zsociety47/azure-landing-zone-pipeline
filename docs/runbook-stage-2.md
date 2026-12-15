# Stage 2 runbook

Do these in order. Every step needs Zeon's yes before it starts. Stop when a step does not match what is written here.

The management workflow plans and applies `infra/environments/management` only. Terraform does not manage Defender for Cloud. There is no drift workflow yet.

The pipeline log shows `address: actions` lines. It does not show values, the alert email, or resource ids.

## 1. Apply the stage 1 root by hand

Needs Zeon's yes.

From the laptop, plan and apply `infra/environments/platform`, the same way stage 1 was applied. Read the plan first. It adds:

- `azurerm_storage_container.management` — container `tfstate-management` on the existing state account
- `azurerm_role_assignment.platform_management_state` — Storage Blob Data Contributor for `id-platform` on that container
- `azurerm_role_assignment.platform_plan_management_state` — Storage Blob Data Reader for `id-platform-plan` on that container

That is the whole change. The container has `prevent_destroy`, so a later destroy of this root stops there on purpose. This step does not apply `infra/environments/management`.

## 2. GitHub secrets

Needs Zeon's yes.

Create these as repository secrets. The plan job has no GitHub environment, so it can read repository secrets only. Copy each value straight into GitHub. Keep the client ids out of the terminal scrollback, the workflow log, and the repo.

- `AZURE_PLAN_CLIENT_ID` — sensitive output `platform_plan_identity_client_id`
- `AZURE_APPLY_CLIENT_ID` — sensitive output `platform_identity_client_id`
- `AZURE_TENANT_ID`
- `AZURE_SUBSCRIPTION_ID`
- `ALERT_EMAIL` — the alert email address

## 3. First pipeline apply

Needs Zeon's yes.

Merging the stage 2 pull request starts the management workflow, because it watches `infra/environments/management/`. Steps 1 and 2 (the by-hand stage 1 apply and the GitHub secrets) come before that merge. Before then, the first run fails at sign-in and does no harm.

Push to `main` with a change under `infra/environments/management/`, or run the `management` workflow with workflow_dispatch on `main`. Read the plan job log. Approve the `platform-apply` environment when the list is:

```
azurerm_consumption_budget_subscription.platform: create
azurerm_log_analytics_workspace.platform: create
azurerm_monitor_action_group.platform: create
azurerm_monitor_activity_log_alert.lock_deletes: create
azurerm_monitor_activity_log_alert.policy_assignment_deletes: create
azurerm_monitor_activity_log_alert.policy_assignments: create
azurerm_monitor_activity_log_alert.role_assignments: create
azurerm_monitor_diagnostic_setting.activity: create
```

The apply job plans again. When the list differs, it stops and applies nothing. When the list matches, it applies that local plan. The apply log shows address lines and redacted errors.

An empty plan log on this first run means the plan did not see these creates. Stop and show Zeon.

## 4. Second plan

Needs Zeon's yes.

Run the `management` workflow again from `main`. The plan job signs in as `id-platform-plan`. It has to finish, and the address list has to be empty. That is the proof the Reader identity can read `tfstate-management` and refresh.

After the second plan job finishes and shows an empty list, reject the waiting apply job (Review deployments, Reject). Do not leave it waiting.

## 5. Test alert email

Needs Zeon's yes.

Send a test notification for the action group `ag-platform-zeon01`. Zeon confirms the message arrived. Keep the address out of the repo.

## 6. AzureActivity rows

Needs Zeon's yes.

Run:

```
python3 scripts/verify-management.py
```

Every line has to pass, including AzureActivity rows in `log-platform-zeon01`. Activity can take a few minutes to arrive after the apply. When the AzureActivity line fails and the others pass, wait and run the script again.

When the Defender line fails, a paid plan is on. Terraform will leave it as it is. Stop and show Zeon.

Stay on this step until every line passes.

## 7. Remove diag-cost-zeon01 and shut down Lab 8

Needs Zeon's yes. Start this only after steps 1 to 6 have been confirmed.

- Remove the subscription diagnostic setting `diag-cost-zeon01`. Keep `diag-activity-zeon01`.
- Shut down the old Cost Dashboard (Lab 8) in its own project. The rebuild is a new lab, later. This repo does not import the old deployment.

## Not alerted on

Role assignment deletes, on purpose. Every lab teardown deletes role assignments, so that alert would email each time. Revisit once lab teardown is automated.

## After the workflow is on the repo

Decision 26: the `main` ruleset can require the `pr-checks` status check. That is a GitHub setting and needs Zeon's yes. It is separate from the apply order above.
