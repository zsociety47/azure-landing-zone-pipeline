# ADR-0002: Landing zone stage 1 — Terraform, GitHub Actions, resource-group vending

Later decisions in docs/DESIGN.md revise parts of this record (plan review, policy, picture); DESIGN.md wins.

- **Status:** Accepted, Thu 2026-12-10, 2:55 PM ET. Supersedes the Bicep and Azure DevOps plan of 2 Dec. Partly amends ADR-0001: hub-and-spoke stays, but moves to stage 2.
- **Decider:** Zeon. **Cross-checked by:** Claude, Gemini notebook, DeepSeek (two rounds: draft 0.1 and diagram v1).
- **Design record:** docs/DESIGN.md draft 0.3. **Picture:** docs/design/architecture-v2.png.

## Context
The Cost Dashboard rebuild kept hitting the same problems: each lab re-created shared pieces (workspace, budget, alert email), a pipeline scoped to one resource group could not create role assignments or reach subscription-level resources, and the fix each time was a two-pass apply. A platform landing zone that owns shared services and access, and hands out application landing zones to labs, removes all three.

## Decisions
1. **Terraform everywhere.** One toolchain with the existing `platform-baseline` module and every lab. A Bicep port of the platform (Azure Verified Modules) is a later stage.
2. **GitHub Actions** with OpenID Connect (OIDC), reusing the Project 7 workflow. No stored secrets.
3. **Networking hub is stage 2**, behind a switch that is off by default (Azure Firewall Standard is about $900 a month if left on).
4. **The platform vends each lab's identities.** A user-assigned managed identity (UAMI) the workload attaches, and a lab pipeline identity with a GitHub federated credential. Subscription-scope roles a lab needs are listed in the vending file and granted by the platform. No second platform apply.
5. **Cost Dashboard:** finish today's rebuild (capped at 1-2 hours), verify, tear down, then migrate it as the first vended lab.
6. **Contributor joins id-platform's allow-list** so vending is fully automated.

## Review fixes adopted (not choices, corrections)
- `id-platform` also needs Resource Policy Contributor: Contributor's NotActions block `Microsoft.Authorization/*/Write`, so it cannot assign policy.
- State uses Entra ID sign-in with shared key off; Storage Blob Data Contributor for `id-platform` and for each lab identity on its own key. Delete lock on `rg-tfstate-zeon01`.
- Policy audits public network access, excludes bootstrap and platform groups, and never denies at subscription scope. No deployIfNotExists policy (vending already creates diagnostic settings). Key Vault deferred.
- Read roles carry their own scope: Log Analytics Data Reader on the workspace, Cost Management Reader on the subscription.
- The subscription budget is the guardrail; a lab's receiver (`ag-cost-logic`) is added to it from the vending file.
- Activity-log alert on role-assignment and policy-assignment writes; one break-glass Owner outside Terraform.

## Consequences
- The role-assignment condition limits which roles `id-platform` grants, not where. A Contributor grant outside a lab group is possible; pull-request plan review and the role-change alert are the controls.
- Resource-group vending is a single-subscription adaptation of Cloud Adoption Framework subscription vending; the README says so.

## Still open
- Keep the platform layer running between sessions (near-zero idle cost) or destroy it each session.
- Lifetime-tag nightly teardown and a per-stage definition of done.
- README rewrite (still says Bicep and Azure DevOps, hub first).
