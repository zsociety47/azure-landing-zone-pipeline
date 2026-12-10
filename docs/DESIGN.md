# Design record: Azure Landing Zone (KAN-40, Lab 25) · draft 0.3 (decisions 1-6 agreed, review fixes in)

Drafted by Claude on 10 Dec 2026 for Zeon, before any build. Status: **draft 0.3.** Zeon agreed decisions 1-6 on 10 Dec 2026 after three-way reviews (Claude, Gemini, DeepSeek) of the draft and of diagram v1. Picture: docs/design/architecture-v2.png.

## Why this lab moves to the front

The Cost Dashboard rebuild kept hitting the same three problems: each lab re-creates shared pieces (workspace, budget, alert email), a pipeline scoped to one resource group cannot create role assignments or reach subscription-level resources, and the fix each time was a two-pass apply. Microsoft's landing zone model solves exactly this: a **platform landing zone** owns shared services, identity and access, and **application landing zones** are handed out to workloads, which deploy inside them. Gemini, DeepSeek and Claude all pointed here on 10 Dec 2026.

## Scope (one personal subscription)

Real landing zones use management groups and one subscription per workload. With one subscription, the same idea is scaled down: **resource-group vending** instead of subscription vending. The split of responsibilities is the same, and the README says so plainly.

## Layers

**0. Bootstrap (once, from the laptop, kept between sessions, near-zero cost)**
- Terraform state storage `sttfstatezeon01` (already exists in `rg-tfstate-zeon01`). Entra ID sign-in only, shared key access off. CanNotDelete lock on `rg-tfstate-zeon01`.
- Two pipeline identities, OpenID Connect (OIDC) federated, no stored secrets:
  - `id-platform`: Contributor and Resource Policy Contributor on the subscription (Contributor alone cannot write policy assignments), Storage Blob Data Contributor on the state container, plus Role Based Access Control (RBAC) Administrator **with a condition** limiting the roles it may assign to an allow-list: reader roles, Storage Blob Data roles, and Contributor (decision 6). Never Owner, User Access Administrator or RBAC Administrator. Azure enforces the condition on the role, not on where it is assigned, so pull-request plan review and the role-change alert cover scope.
  - A break-glass Owner account stays outside Terraform.
  - `id-workload-<lab>`: created per lab by vending (layer 2), not here.

**1. Platform landing zone (`rg-platform-zeon01`, applied by the platform pipeline)**
- Management: Log Analytics workspace, subscription activity-log diagnostic setting, an activity-log alert on role-assignment and policy-assignment writes, subscription budget and the email action group (the current `platform-baseline` module moves here).
- Governance: Azure Policy assignments at subscription scope: allowed regions, required tags (owner, lab, lifetime), audit public network access on storage and Key Vault, excluding the bootstrap and platform groups so a finding means something (audit only: a subscription-wide deny would break plain labs and the state account). No deployIfNotExists policy: vending already creates each lab's diagnostic setting, and the policy would need its own remediation identity.
- Security: Microsoft Defender for Cloud free tier on. Key Vault deferred until a lab needs a secret (pipelines use OIDC, so stage 1 has none).
- Connectivity (hub) is a **switch, off by default**: hub virtual network, Azure Bastion, Azure Firewall with policy attached (Source Lab finding 1), user-defined routes from spokes to the firewall. Turned on only for the networking stage, because Azure Firewall Standard is about $900 a month if left running.

**2. Application landing zone vending (one module, one call per lab)**
Input: lab name, owner, budget amount, needs_network (yes/no). Output for each lab:
- Resource group `rg-<lab>-zeon01` with tags. If the lab lists an alert action group in the vending file (Cost Dashboard: `ag-cost-logic`), the platform budget notifies it too: the subscription budget is the guardrail, the lab's receiver is the product feature.
- Workload runtime identity `uami-<lab>` (user-assigned managed identity, UAMI), created by the platform so its id is known up front. The lab's resources attach it; no two-pass apply.
- Workload pipeline identity `id-workload-<lab>`: a user-assigned identity with a GitHub federated credential for the lab repo (no app registration, so no directory role is needed); Storage Blob Data Contributor on its own state key (OIDC to the lab's repo): Contributor on its group only, Storage Blob Data Contributor on its own state key's container, read on the platform outputs.
- Any **subscription-scope** roles a lab needs (Cost Management Reader for the Cost Dashboard) are granted **by the platform** to `uami-<lab>`, from a request in the vending file, each with its own scope: Log Analytics Data Reader on the workspace, Cost Management Reader on the subscription. Workloads never grant access.
- Optional spoke virtual network peered to the hub, only if the hub is switched on.
- Default diagnostic setting to the platform workspace.

**3. Workloads (each existing lab)**
Each lab repo keeps only its own resources and reads platform outputs. Cost Dashboard becomes: Logic App, its trigger and its Logic App action group. Backup, Uptime and Inventory follow the same pattern. A lab still deploys, records and tears down on its own; the platform is applied first and destroyed last.

## Delivery

- Platform repo: `azure-landing-zone-pipeline` (this repo). Platform pipeline: GitHub Actions: plan on pull request, apply on merge with a manual approval.
- Lab repos: the shared plan/apply workflow from Project 7, using that lab's own identity.
- Checks in every plan: formatting, validation, a policy-as-code scan (Checkov), and a cost estimate line.
- Verify scripts per the VERIFY standard: one per apply, a verify-all, a teardown check.

## Cost and teardown

Default cost when idle: budget, workspace (pay per GB), Key Vault, policy and identities are near-zero. The firewall is the only large cost and is off by default. Session order: apply platform, apply lab, record, destroy lab, destroy platform (keep bootstrap).

## Carried over from earlier decisions (still valid)

- ADR-0001: regulated financial-workload framing, hub-and-spoke, no compliance claims.
- Source Lab Review findings 1-8 apply to the hub stage.

## Decisions (10 Dec 2026, Zeon)

1. **Language: Terraform everywhere.** One toolchain with `platform-baseline` and every lab. A Bicep port of the platform (Azure Verified Modules) is listed as a later stage, and the README says why.
2. **Pipeline: GitHub Actions.** Reuses the Project 7 OIDC workflow. Azure DevOps noted in the README as known, not used.
3. **Hub: stage 2.** Management, governance and vending ship first; the hub is built behind its off-by-default switch afterwards.
4. **Lab identity: vended UAMI.** Platform creates `uami-<lab>` and grants its subscription-scope roles from the vending file.
5. **Cost Dashboard: finish today's rebuild, capped at 1-2 hours,** verify, tear down, then migrate it as the first lab vended on the landing zone.
6. **Lab grant: Contributor joins id-platform's allow-list,** so vending is fully automated. Risk accepted: the platform could grant Contributor anywhere in the subscription; watched by plan review and the role-change alert.

## Still open
- Keep the platform layer running between sessions (DeepSeek: near-zero idle cost) or destroy it each session (standing no-lingering-resources rule).
- Lifetime-tag nightly teardown, and a per-stage definition of done (diagram, ADRs, runbook, cost and teardown evidence).
- Stage numbering: the README's stages 0-3 (Bicep, Azure DevOps, hub first) need rewriting to match these decisions.
