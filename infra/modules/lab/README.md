# Lab vending module

One call of this module vends one lab. It is not used by a root yet.

It creates a tagged resource group, three user-assigned identities, two GitHub OpenID Connect (OIDC) federated credentials, one private state container, and the role assignments those identities need. When `sql_admin` is true, it also creates `id-sqladmin-<name>` with one federated credential for `lab-apply-<name>` and no Azure roles. When `copies_group` is true, it also creates `rg-<name>copies-<name_suffix>` and gives Reader to the plan identity and Lab Teardown to `id-teardown` on that group only. It does not create policy, a network, a budget, or a Key Vault.

## Names

| What | Name |
|---|---|
| Resource group | `rg-<name>-<name_suffix>` |
| Copies group | `rg-<name>copies-<name_suffix>`, only when `copies_group` is true |
| Plan identity | `id-plan-<name>` |
| Apply identity | `id-workload-<name>` |
| Runtime identity | `uami-<name>` |
| Database admin identity | `id-sqladmin-<name>`, only when `sql_admin` is true |
| State container | `lab-<name>` |

The resource group tags are `owner`, `project`, and `expires-on`. `expires_on` is a date typed in the pull request. The module does not call `timestamp()`.

## Sign-in

`id-plan-<name>` trusts `<github_repository_subject_prefix>:environment:lab-plan-<name>`.
`id-workload-<name>` trusts `<github_repository_subject_prefix>:environment:lab-apply-<name>`.
`uami-<name>` has no federated credential. It is what the lab app runs as.
`id-sqladmin-<name>` trusts `<github_repository_subject_prefix>:environment:lab-apply-<name>` and holds no Azure role.

## Access

- Plan identity: Reader on the lab group, Storage Blob Data Reader on that lab's container only.
- Apply identity: Contributor on the lab group, Storage Blob Data Contributor on that lab's container only.
- Runtime identity: each role in `subscription_roles` at subscription scope, each role in `workspace_roles` on `log-platform-<suffix>` only, and each role in `group_roles` on the lab group only. The allow-list must match `grantable_role_names` in the platform root. Azure's grant condition on `id-labs` is the real guard.
- `id-teardown`: the Lab Teardown custom role on the lab group, and Storage Blob Data Contributor on that lab's container. Destroy has to write state. Decision 16 described teardown as read and delete. When `copies_group` is true, Lab Teardown is also assigned on the copies group.
- Plan identity, when `copies_group` is true: Reader on the copies group. The apply identity gets nothing on that group in this stage.

The state container has no `prevent_destroy`, so removing a lab can remove its container (decisions 14 and 17).

## Tests

From this folder, after `terraform init -backend=false`:

```
terraform test
```

The tests use a mock Azure provider and `command = plan`. They do not sign in to Azure.
