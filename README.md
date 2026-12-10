# Azure Landing Zone and Delivery Pipeline

A scaled-down Azure landing zone for regulated (financial services style) workloads, written in Terraform and delivered through GitHub Actions with OpenID Connect (OIDC), so no secrets are stored.

**The problem:** every lab re-created the same shared pieces (logging workspace, budget, alert email), and a pipeline scoped to one resource group could not grant the access its own app needed. This repo is the shared platform. It owns logging, budget, policy and identity, and it vends each lab a resource group with identities and the access that lab asked for. Labs deploy only their own resources on top of it.

**Scope:** Microsoft's landing zone model uses management groups and one subscription per workload. With one personal subscription, this project uses **resource-group vending** instead of subscription vending. The split of responsibilities is the same.

Design and decisions: [docs/DESIGN.md](docs/DESIGN.md), [ADR-0002](docs/adr/ADR-0002-landing-zone-stage-1.md). Picture: [docs/design/architecture-v2.png](docs/design/architecture-v2.png).

## Layers

| Layer | What it holds | Lifetime |
|---|---|---|
| 0 Bootstrap | Terraform state storage (Entra ID sign-in only, delete lock), platform pipeline identity with limited role-granting rights | Kept between sessions, near-zero cost |
| 1 Platform | Log Analytics workspace, activity-log export and role/policy change alert, subscription budget and email alerts, audit-only Azure Policy, Microsoft Defender for Cloud free tier | Applied first, destroyed last |
| 2 Vending | Per lab: resource group, runtime and pipeline managed identities (GitHub federated credential), read roles the lab requests, budget link to the lab's alert receiver | One module call per lab |
| 3 Workloads | Each lab repo's own resources (first: Cost Dashboard) | Applied, recorded, destroyed per session |

## Stages

| Stage | What it proves | Status |
|---|---|---|
| 1 Platform and vending | Layers 0-2 above, with the Cost Dashboard as the first vended lab | not started |
| 2 Connectivity | Hub network behind an off-by-default switch: Azure Firewall with policy, Azure Bastion, spoke peering and routes | not started |
| 3 Operate | Azure Monitor, Application Insights, service level objectives, backup and disaster recovery test | not started |
| Later | Bicep port of the platform with Azure Verified Modules | not started |

Azure DevOps is a known alternative to GitHub Actions; GitHub Actions is used to keep one workflow across every lab.

## Layout

- `infra/modules/` Terraform modules (platform, vending, hub)
- `infra/environments/` root configurations per layer
- `.github/workflows/` plan on pull request, apply on merge with approval (added in stage 1)
- `scripts/` one verify script per apply, a verify-all, and a teardown check
- `docs/` design record, decision records, architecture pictures

## Rules

- Nothing is listed as built unless a verify script or dated screenshot proves it.
- No resources left running: labs are destroyed after each session, the platform after the last lab; the firewall is off by default.
- No secrets, subscription ids or state files in Git.
