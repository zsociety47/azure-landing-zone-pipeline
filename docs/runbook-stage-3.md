# Stage 3 runbook

Do these in order. Every step needs Zeon's yes before it starts. Stop when a step does not match what is written here.

Part 1 ships every policy as Audit. Nothing here sets Deny. The tag rule reads `tag_policy_effect`, whose default is Audit. A later pull request changes that one value.

The management workflow plans and applies `infra/environments/management` only. The plan log shows `address: action` lines. It does not show resource ids.

## 1. Pull request

No Azure change.

Open the pull request from `lz-stage3-policies` into `main`. The pull request checks do not sign in to Azure. Do not merge until they pass.

## 2. Approve the apply

Changes Azure.

Merging starts the management workflow, because it watches `infra/environments/management/`. Read the plan. Approve `platform-apply` only when the list is:

```
azurerm_policy_definition.lab_tags: create
azurerm_subscription_policy_assignment.key_vault_public: create
azurerm_subscription_policy_assignment.lab_tags: create
azurerm_subscription_policy_assignment.locations: create
azurerm_subscription_policy_assignment.storage_public: create
```

If the list differs, stop and do not approve. The apply job plans again and stops if its list differs from the one you read.

## 3. Verify

No Azure change.

```
python3 scripts/verify-management.py
```

Every line has to pass, including the four assignment checks. Each effect is Audit. The exclusion names match `infra/environments/management/policy.tf`.

## 4. Scan and test in Audit

The compliance scan does not create resources. The tag test does: it creates one empty group and deletes it.

Start a subscription policy compliance scan (`az policy state trigger-scan`, or the scan button in the portal). Wait until it finishes.

Confirm both of these, and stop if either is wrong:

- The storage account whose resource group name starts with `cloud-shell-storage` (South Central US) is non-compliant for allowed locations and for storage public network access.
- `ststaticwebpoczeon01` is not non-compliant for storage public network access.

Then run:

```
python3 scripts/test-tag-policy.py --expect audit
```

It refuses to start if `rg-policytest-zeon01` already exists. It asks for a typed `yes`, creates that untagged group, waits until `audit-lab-tags-zeon01` reports it non-compliant, checks that `rg-staticweb-poc-zeon01` is not non-compliant on that assignment, and deletes the test group. If the delete fails, the script exits non-zero and says so.

## 5. Flip pull request

The file edit is not an Azure change. Merging and approving the apply changes Azure.

A later pull request sets the `tag_policy_effect` default to `Deny` in `infra/environments/management/variables.tf`, and sets `TAG_EFFECT` in `scripts/verify-management.py` to `Deny`. No other effect changes. Do not do that in this part.

Merge that pull request only after this part's Audit test passed. Approve `platform-apply` only when the plan changes the tag assignment's effect and nothing else.

## 6. Test in Deny

Changes Azure. Wait about 30 minutes after the apply first: Azure can take that long to start enforcing a changed effect. The script creates one tagged group and deletes it. The untagged create must be refused.

```
python3 scripts/test-tag-policy.py --expect deny
```

Untagged `rg-policytest-zeon01` is refused by `audit-lab-tags-zeon01`. The same name with `owner`, `project` and `expires-on` set is created, then deleted.

## 7. Verify again

No Azure change.

```
python3 scripts/verify-management.py
```

The tag assignment's effect is Deny. The other three stay Audit.
