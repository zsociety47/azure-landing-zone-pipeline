# Azure Landing Zone and Delivery Pipeline

A scaled-down Azure landing zone for regulated (financial services style) workloads, written in Terraform and delivered through GitHub Actions with OpenID Connect (OIDC), so no secrets are stored.

**The problem:** every lab re-created the same shared pieces (logging workspace, budget, alert email), and a pipeline scoped to one resource group could not grant the access its own app needed. This repo is the shared platform. It owns logging, budget, policy and identity, and it vends each lab a resource group with identities and the access that lab asked for. Labs deploy only their own resources on top of it.

**Scope:** Microsoft's landing zone model uses management groups and one subscription per workload. With one personal subscription, this project uses **resource-group vending** instead of subscription vending. The split of responsibilities is the same.

Design and decisions: [docs/DESIGN.md](docs/DESIGN.md), [ADR-0002](docs/adr/ADR-0002-landing-zone-stage-1.md). Picture: [docs/design/architecture-v5.png](docs/design/architecture-v5.png).

## Layers

| Layer | What it holds | Lifetime |
|---|---|---|
| 0 Bootstrap | Terraform state storage (Entra ID sign-in only, delete lock), platform pipeline identity with limited role-granting rights | Kept between sessions, near-zero cost |
| 1 Platform | Read-only plan identity, nightly teardown identity, lab state account, Log Analytics workspace, activity-log export and role/policy change alert, subscription budget and email alerts, audit-only Azure Policy, Microsoft Defender for Cloud free tier | Applied first, destroyed last |
| 2 Vending | Per lab: resource group, runtime, plan and apply managed identities (plan and apply wait for approval), its own state container, read roles the lab requests, budget link to the lab's alert receiver | One module call per lab |
| 3 Workloads | Each lab repo's own resources (first: Cost Dashboard) | Applied, recorded, destroyed per session |

## Stages

| Stage | What it proves | Status |
|---|---|---|
| 1 Platform and vending | Layers 0-2 above, with the Cost Dashboard as the first vended lab | in progress: platform identities, permissions and lab state storage applied |
| 2 Connectivity | Hub network behind an off-by-default switch: Azure Firewall with policy, Azure Bastion, spoke peering and routes | not started |
| 3 Operate | Azure Monitor, Application Insights, service level objectives, backup and disaster recovery test | not started |
| Later | Bicep port of the platform with Azure Verified Modules | not started |

Azure DevOps is a known alternative to GitHub Actions; GitHub Actions is used to keep one workflow across every lab.

## Layout

- `layer0/` copy of the shared state account, applied once by hand. The pipeline does not apply it.
- `infra/modules/vending/` one lab: resource group, identities, optional spoke
- `infra/environments/platform/` platform root. The labs map is empty until a lab is vended.
- `.github/workflows/` (not written yet): format, validate and lint on pull request with no Azure sign-in; after merge, plan, approval, then apply; nightly lab teardown (off until enabled)
- `scripts/` one verify script per apply, a verify-all, and a teardown check
- `docs/` design record, decision records, architecture pictures

## Run this as yourself

The names committed here stay this proof. Change only the owner slot (`zeon01`, and `owner = zeon`).

| This proof | Their copy | File |
|---|---|---|
| `rg-tfstate-zeon01`, `sttfstatezeon01` | `rg-tfstate-ada01`, `sttfstateada01` | `layer0/variables.tf` (added later) |
| `rg-platform-zeon01`, `owner = zeon` | `rg-platform-ada01`, `owner = ada` | [infra/environments/platform/variables.tf](infra/environments/platform/variables.tf) |
| `rg-<lab>-zeon01` | `rg-<lab>-ada01` | `infra/modules/vending/variables.tf` (added later) (`name_suffix`) |

Files marked "added later" are not in the repository yet. They are published after they have been checked against the current design decisions.

Inside a group, `vnet-spoke`, `snet-spoke`, and `nsg-spoke` stay. The alert address is not in the repo. Pass it as `TF_VAR_alert_email`.

Stage 1 is in progress: the platform identities, their permissions and the lab state storage are applied, and no lab is vended yet. The hub is off. `layer0/` has no backend block, so a plan of that folder does not adopt the live state file.

## Rules

- Nothing is listed as built unless a verify script or dated screenshot proves it.
- No lab resources left running: labs are destroyed after each session; the platform and state storage stay up; the firewall is off by default.
- No secrets, subscription ids or state files in Git.
