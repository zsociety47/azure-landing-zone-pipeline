# Azure Landing Zone and Delivery Pipeline

A scaled-down Azure landing zone for regulated (financial services style) workloads, written in Terraform and delivered through GitHub Actions with OpenID Connect (OIDC), so no secrets are stored.

**The problem:** every lab re-created the same shared pieces (logging workspace, budget, alert email), and a pipeline scoped to one resource group could not grant the access its own app needed. This repo is the shared platform. It owns logging, budget, policy and identity, and it vends each lab a resource group with identities and the access that lab asked for. Labs deploy only their own resources on top of it.

**Scope:** Microsoft's landing zone model uses management groups and one subscription per workload. With one personal subscription, this project uses **resource-group vending** instead of subscription vending. The split of responsibilities is the same.

Design and decisions: [docs/DESIGN.md](docs/DESIGN.md), [ADR-0002](docs/adr/ADR-0002-landing-zone-stage-1.md). Picture: [docs/design/architecture-v6.png](docs/design/architecture-v6.png), with one picture per stage in [docs/design/stages](docs/design/stages).

## Layers

| Layer | What it holds | Lifetime |
|---|---|---|
| 0 Bootstrap | Terraform state storage (Entra ID sign-in only, delete lock added in stage 4), platform pipeline identity with limited role-granting rights | Kept between sessions, near-zero cost |
| 1 Platform | Read-only plan identity, nightly teardown identity, lab state account, Log Analytics workspace, activity-log export and role/policy change alert, subscription budget and email alerts, Azure Policy (region, public network access, lab-group tags; Audit first), Microsoft Defender for Cloud free tier | Applied first, destroyed last |
| 2 Vending | Per lab: resource group, runtime, plan and apply managed identities (plan and apply wait for approval), its own state container, read roles the lab requests, budget link to the lab's alert receiver | One module call per lab |
| 3 Workloads | Each lab repo's own resources (first: Cost Dashboard) | Applied, recorded, destroyed per session |

## Stages

| Stage | What | Status |
|---|---|---|
| 1 | By hand: platform group, lab state storage, identities, roles, teardown role | applied |
| 2 | Pipeline, GitHub Actions on main: management folder (log workspace, activity log diagnostic setting, email action group, four activity log alerts, $25 budget) | applied and verified |
| 3 | Audit policies (region, public network access) and the lab-group tag rule | applied and verified; tag rule is Deny, the other three Audit |
| 4 | One test lab, teardown test, delete lock | not started |

After these come the connectivity hub, operations, and a Bicep port, none started.

## Stage 3

Audit policies live in the management root and apply through the same pipeline. Four subscription assignments ship with effect Audit: East US (`eastus`), storage public network access, Key Vault public network access, and required tags (`owner`, `project`, `expires-on`) on lab groups named `rg-*-zeon01`. The tag rule ran as Audit first and was tested there, then switched to Deny by one variable and tested again: an untagged lab group is refused, a fully tagged one is allowed. The other three stay Audit. Steps: [docs/runbook-stage-3.md](docs/runbook-stage-3.md). The hand-run tag test is `scripts/test-tag-policy.py` (not part of the pull request checks).

Azure DevOps is a known alternative to GitHub Actions; GitHub Actions is used to keep one workflow across every lab.

## Layout

- `layer0/` (added later) copy of the shared state account, applied once by hand. The pipeline does not apply it.
- `infra/modules/vending/` (added later) one lab: resource group, identities, optional spoke
- `infra/environments/platform/` platform root. The labs map is empty until a lab is vended.
- `infra/environments/management/` stage 2 and the stage 3 audit policies: log workspace, activity log diagnostic setting, email action group, four activity log alerts, $25 budget, run by GitHub Actions on main
- `.github/workflows/` `pr-checks.yml` (format, validate, lint and Trivy on pull request, no Azure sign-in) and `management.yml` (after merge: plan, approval, then apply). The nightly lab teardown is not written yet (off until enabled).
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
