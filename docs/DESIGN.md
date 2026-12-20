# Design record: Azure Landing Zone (KAN-40, Lab 25) · draft 1.0 (decisions 1-35 agreed)

Drafted by Claude on 10 Dec 2026 for Zeon, before any build. Status: **draft 1.0.** Decisions 1-35 agreed. Zeon agreed decisions 1-10 on 10 Dec 2026 after three-way reviews (Claude, Gemini, DeepSeek) of the draft and of diagram v1. The current picture is docs/design/architecture-v6.png.

## Why this lab moves to the front

The Cost Dashboard rebuild kept hitting the same three problems: each lab re-creates shared pieces (workspace, budget, alert email), a pipeline scoped to one resource group cannot create role assignments or reach subscription-level resources, and the fix each time was a two-pass apply. Microsoft's landing zone model solves exactly this: a **platform landing zone** owns shared services, identity and access, and **application landing zones** are handed out to workloads, which deploy inside them. Gemini, DeepSeek and Claude all pointed here on 10 Dec 2026.

## Scope (one personal subscription)

Real landing zones use management groups and one subscription per workload. With one subscription, the same idea is scaled down: **resource-group vending** instead of subscription vending. The split of responsibilities is the same, and the README says so plainly.

## Layers

**0. Bootstrap (once, from the laptop, kept between sessions, near-zero cost)**
- Terraform state storage `sttfstatezeon01` (already exists in `rg-tfstate-zeon01`). Entra ID sign-in only, shared key access off. A CanNotDelete lock on `rg-tfstate-zeon01` is planned for stage 4, not present.
- Two pipeline identities, OpenID Connect (OIDC) federated, no stored secrets:
  - `id-platform`: Contributor and Resource Policy Contributor on the subscription (Contributor alone cannot write policy assignments), Storage Blob Data Contributor on the state container, plus Role Based Access Control (RBAC) Administrator **with a condition** limiting the roles it may assign to an allow-list: reader roles, Storage Blob Data roles, and Contributor (decision 6). Never Owner, User Access Administrator or RBAC Administrator. Azure enforces the condition on the role, not on where it is assigned, so the plan job on `main` and the role-change alert cover scope.
  - A break-glass Owner account stays outside Terraform.
  - `id-workload-<lab>`: created per lab by vending (layer 2), not here.

**1. Platform landing zone (`rg-platform-zeon01`, applied by the platform pipeline)**
- Management: Log Analytics workspace, subscription activity-log diagnostic setting, an activity-log alert on role-assignment and policy-assignment writes, subscription budget and the email action group (the current `platform-baseline` module moves here).
- Governance: Azure Policy assignments at subscription scope: allowed regions, required tags (owner, project, expires-on), audit public network access on storage and Key Vault. Missing tags are denied on lab groups; other findings are audit only (decision 25). The audit rules exclude the bootstrap and platform groups, so a finding means something. No deployIfNotExists policy: vending already creates each lab's diagnostic setting, and the policy would need its own remediation identity.
- Security: Microsoft Defender for Cloud free tier on. Key Vault deferred until a lab needs a secret (pipelines use OIDC, so stage 1 has none).
- Connectivity (hub) is a **switch, off by default**: hub virtual network, Azure Bastion, Azure Firewall with policy attached (Source Lab finding 1), user-defined routes from spokes to the firewall. Turned on only for the networking stage, because Azure Firewall Standard is about $900 a month if left running.

**2. Application landing zone vending (one module, one call per lab)**
Input: lab name, owner, budget amount, needs_network (yes/no). Output for each lab:
- Resource group `rg-<lab>-zeon01` with tags. If the lab lists an alert action group in the vending file (Cost Dashboard: `ag-cost-logic`), the platform budget notifies it too: the subscription budget is the guardrail, the lab's receiver is the product feature.
- Workload runtime identity `uami-<lab>` (user-assigned managed identity, UAMI), created by the platform so its id is known up front. The lab's resources attach it; no two-pass apply.
- Workload pipeline identity `id-workload-<lab>`: a user-assigned identity with a GitHub federated credential for the lab repo (no app registration, so no directory role is needed); Storage Blob Data Contributor on its own state key (OIDC to the lab's repo): Contributor on its group only, Storage Blob Data Contributor on its own state key's container, read on the platform outputs.
- Lab plan identity `id-plan-<lab>`: the lab's read-only plan identity (decision 15).
- Any **subscription-scope** roles a lab needs (Cost Management Reader for the Cost Dashboard) are granted **by the platform** to `uami-<lab>`, from a request in the vending file, each with its own scope: Log Analytics Data Reader on the workspace, Cost Management Reader on the subscription. Workloads never grant access.
- Optional spoke virtual network (needs_network): its own /24 from one shared /16, deny-by-default network security group, no public IPs; peered to the hub only once the hub is switched on (decision 12).
- Default diagnostic setting to the platform workspace.

**3. Workloads (each existing lab)**
Each lab repo keeps only its own resources and reads platform outputs. Cost Dashboard becomes: Logic App, its trigger and its Logic App action group. Backup, Uptime and Inventory follow the same pattern. A lab still deploys, records and tears down on its own; the platform is applied first and destroyed last.

## Delivery

- Platform repo: `azure-landing-zone-pipeline` (this repo). Platform pipeline: GitHub Actions. Pull requests run format, validate and lint with no Azure sign-in. After merge, a plan job on `main`, approval, then apply.
- Lab repos: the shared plan/apply workflow from Project 7, using that lab's own identity.
- Checks: today, format, validate and TFLint (`scripts/check.sh`). Trivy comes with the workflows. Infracost later.
- Verify scripts per the VERIFY standard: one per apply, a verify-all, a teardown check.

## Cost and teardown

Default cost when idle: budget, workspace (pay per GB), Key Vault, policy and identities are near-zero. The firewall is the only large cost and is off by default. Session order: apply lab, record, destroy lab. Platform and bootstrap stay up (decision 7).

## Carried over from earlier decisions (still valid)

- ADR-0001: regulated financial-workload framing, hub-and-spoke, no compliance claims.
- Source Lab Review findings 1-8 apply to the hub stage.

ADR-0001, and the crosscheck/ and work-orchestration/briefs files cited below, are working notes kept outside this repository.

## Decisions (10 Dec 2026, Zeon)

1. **Language: Terraform everywhere.** One toolchain with `platform-baseline` and every lab. A Bicep port of the platform (Azure Verified Modules) is listed as a later stage, and the README says why.
2. **Pipeline: GitHub Actions.** Reuses the Project 7 OIDC workflow. Azure DevOps noted in the README as known, not used.
3. **Hub: stage 2.** Management, governance and vending ship first; the hub is built behind its off-by-default switch afterwards.
4. **Lab identity: vended UAMI.** Platform creates `uami-<lab>` and grants its subscription-scope roles from the vending file.
5. **Cost Dashboard: finish today's rebuild, capped at 1-2 hours,** verify, tear down, then migrate it as the first lab vended on the landing zone.
6. **Lab grant: Contributor joins id-platform's allow-list,** so vending is fully automated. Risk accepted: the platform could grant Contributor anywhere in the subscription; watched by plan review and the role-change alert.
7. **Platform lifetime: platform stays up; only labs are torn down** (Zeon, 10 Dec 2026, 5:20 PM ET; revised from "destroy each session" at 5:00 PM after DeepSeek's challenge in the three-way check). Bootstrap and platform persist (near-zero cost: workspace pay-per-GB, budget, policy, alerts); every lab is destroyed at session end. Avoids recreating role and policy assignments each session and keeps the log history. Hub stays off by default.

8. **Lab teardown: terraform destroy first, expires-on sweep as backstop** (5:25 PM ET). Destroy runs as id-platform so subscription-level pieces and state stay consistent; the sweep only catches leftovers.
9. **Nightly job: scheduled GitHub Actions workflow in this repo** (OIDC), running lab destroys, the sweep and a leftover check that opens a GitHub issue. The laptop envctl check stays as a second net (GitHub cron is best effort and pauses after 60 days without repo activity).
10. **Repos: this landing zone repo plus one labs repo** (one folder and one federated identity per lab, one pipeline that loops over lab folders).

11. **State: keep the existing shared state account as layer 0** (Zeon, 10 Dec 2026, 11:37 PM ET; three-way check, all picked it: crosscheck/2026-12-10-lz-state-crosscheck.md). `sttfstatezeon01` was built on 26 Oct from cloud-projects `pipeline-foundation` and is separate from Lab 7's own state account. Its state stays where it is (no import or state mv: a root should not own the backend it initializes from). Its code is copied into this repo as `layer0/`, marked "applied once by hand, do not re-apply blindly", with a pointer to the source. Add the missing safeguards: CanNotDelete lock on `rg-tfstate-zeon01`, blob versioning and soft delete, no `expires-on` tag and on the sweep's never-touch list. Risk accepted: drift, because nothing runs it automatically. Mitigated by the label, a verify check of the lock, versioning and shared-key settings, and fixes being planned changes.

12. **Network: a per-lab spoke virtual network from the vending module, unpeered while the hub is off** (Zeon, 10 Dec 2026, 11:45 PM ET; Claude, Gemini and DeepSeek all picked this). Vending creates the virtual network only when a lab sets `needs_network = true`, inside `rg-<lab>-zeon01`, so it is destroyed with the lab. Each lab gets its own /24 from one shared /16, assigned by the module (not hard-coded by the lab), so ranges never overlap when the hub arrives. Network security groups deny by default; no public IPs. The module takes an optional `hub_vnet_id`: turning the hub on later only adds peering. Spot VM checks run through `az vm run-command invoke` from the verify script (free, no inbound ports); Bastion Developer only if a live shell is ever wanted. Rejected: one shared labs network kept by the platform (shared state, orphan subnets) and a minimal hub now (exists only to make the diagram true).

13. **Separate plan and apply identities for the platform** (Zeon, 12 Dec 2026). Pull requests sign in as a new `id-platform-plan`: Reader on the subscription and Storage Blob Data Reader on the state container, planning with `-lock=false`. `id-platform` keeps the write roles and loses its pull-request credential, so it can be used only from the `platform-apply` environment after approval. Why: a same-repo pull request can edit its own workflow file, so the identity it can reach must not be able to write. Not yet tested: whether a read-only identity can complete the plan (check after the first apply). The lab pipeline identities had the same pattern; decision 15 settles it.

14. **Lab state gets its own home** (Zeon, 12 Dec 2026). A new resource group and storage account for lab state, not locked, with one blob container per lab. A lab identity gets Blob Data access to its own container only. Platform state stays in `rg-tfstate-zeon01` with its CanNotDelete lock. Why: a shared container let any lab overwrite any state, and the lock would block deleting a lab's role assignment at teardown. Revises the state-key wording in Layer 2; decision 11 still holds for platform state. Names: `rg-labstate-zeon01`, `stlabstatezeon01`. Same safeguards as layer 0 except the lock: Entra ID only, shared key off, versioning, soft delete, never-touch list.

15. **Lab plans wait for approval, in every lab** (Zeon, 12 Dec 2026; three-way check in crosscheck/2026-12-12-lz-lab-plan-identity-crosscheck.md). Pull requests get format and validity checks with no Azure sign-in. A plan runs only from that lab's `lab-plan-<lab>` GitHub environment, with Zeon as required reviewer ("prevent self-review" off), signing in as a read-only identity for that lab. Lab identities have no general pull-request credential. Applies use a separate `lab-apply-<lab>` environment. Only the Cost Dashboard gets the extra callback-URL permission, on its one Logic App. All three reviewers agreed that per-lab identities alone isolate nothing in one repository.

Zeon approved picture v4 (docs/design/architecture-v4.png) and the names `rg-labstate-zeon01`, `stlabstatezeon01` and `id-plan-<lab>` on 12 Dec 2026.

### Agreed in the three-way check (10 Dec 2026, 5:15 PM ET; brief: work-orchestration/briefs/2026-12-10-lz-pipeline-standards.md)
- Tags: one `expires-on` date tag (set as a variable, not `timestamp()`) replaces `lifetime` and `created`; `owner` and `project` stay. Azure Policy denies vended `rg-*` groups missing required tags; no tag-inheritance policy.
- Sweep safety: CanNotDelete locks on bootstrap and platform groups, a hard-coded never-touch list, blob versioning and soft delete on state; unique name suffixes and a purge step for soft-deleted Key Vault and backup vault names; delete a lab's state key with the lab.
- Pipeline: plan on pull request for review, then re-plan on main and apply behind a GitHub environment approval with a concurrency lock (no plan files uploaded on the public repo). Checks: fmt, validate, TFLint, Trivy, GitHub secret scanning with push protection, committed lock file and pinned versions, actions pinned to full commit SHAs, Dependabot. No drift detection (reversed by decision 33). Infracost and terraform test on shared modules later.
- Open source: stay on Terraform, keep code OpenTofu-compatible, add a LICENSE.
- AI agent (later, after the template is used for about three labs): one GitHub Agentic Workflows job that posts an advisory plain-English risk summary on pull requests from a sanitized plan (addresses, actions, counts only), comment-only, never a required check, no Azure credentials. Nightly report stays deterministic; READMEs use terraform-docs plus a template.
- Order: vending module and one golden lab built and torn down twice, then teardown automation, then the pipeline, then guardrails and scanners, AI last.

## Still open
- Per-stage definition of done (diagram, ADRs, runbook, cost and teardown evidence).

16. **Nightly teardown has its own identity and a custom role** (Zeon, 12 Dec 2026; three-way check in crosscheck/2026-12-12-lz-nightly-teardown-crosscheck.md). `id-teardown` signs in only from the `lab-teardown` GitHub environment (`main` only, no reviewer). Its custom role on each lab group is read and delete, without deleting the group or changing access; writes are added only if a destroy test shows they are needed. It reaches lab state containers only. Each lab's `id-teardown` also gets Storage Blob Data Contributor on that lab's own state container, because destroy has to write state. It still cannot reach any other container (20 Dec 2026). It removes what a lab deployed and leaves the vended group and identities. A failed run opens a GitHub issue; manual rerun, the laptop check and the budget alert are backups. Revises decision 8 (destroy no longer runs as `id-platform`). The role definition is created once from the laptop. Not tested: whether `terraform destroy` completes with this role. A tag sweep by this identity cannot delete whole groups.

17. **Lab state containers stay deletable** (Zeon, 12 Dec 2026). Removing a lab also removes its container. The lab state storage account and the layer 0 state container are protected with `prevent_destroy`.
18. **Apply in four stages, one small pull request each** (Zeon, 12 Dec 2026; cross-check in crosscheck/2026-12-12-lz-staged-apply-crosscheck.md). (1) By hand with remote state: platform group, lab state storage, pipeline identities and role assignments, teardown role. (2) Pipeline: logs, diagnostic setting, budget, alerts, Defender free. (3) Pipeline: audit policies. (4) One test lab and the teardown test, then the delete lock by hand.
19. **The pipeline may give or remove roles only for app identities** (Zeon, 12 Dec 2026). The role-administrator condition now requires the principal type ServicePrincipal as well as an allow-listed role. It does not limit which app identity.
20. **The landing zone has its own state container** (Zeon, 12 Dec 2026; Gemini and DeepSeek agreed). `tfstate-landingzone` in `sttfstatezeon01`, created by hand with `az`, not yet in layer 0 code. A real boundary for `id-platform-plan`. For `id-platform`, which holds subscription Contributor, it prevents accidents only.
21. **`id-platform` has no standing access to lab state blobs** (Zeon, 12 Dec 2026; Claude, Gemini and DeepSeek agreed). The Storage Blob Data Contributor grant on `stlabstatezeon01` is removed. It lowers standing access but is not a hard boundary: `id-platform` can still grant itself the role.
22. **`id-platform-plan` cannot read platform state** (Zeon, 14 Dec 2026; Claude and Gemini said keep, DeepSeek said remove). The Storage Blob Data Reader grant on `tfstate-landingzone` is removed, so a pull request that edits its workflow cannot read the state file. It keeps Reader on the subscription. Cost: a pull request cannot plan against the real state. Revises decision 13. Open for stage 2: what the pull request check runs, and where the real plan is read before approval.
23. **Cost Dashboard uses the landing zone's budget and log workspace** (Zeon, 14 Dec 2026, not cross-checked). It stays its own lab and does not create its own copies once it is vended. It keeps its Logic App, trigger and action group. Nothing has been moved yet.
24. **Pull requests never sign in to Azure; the real plan runs on `main` before approval** (Zeon, 14 Dec 2026; Claude, Gemini and DeepSeek agreed). The pull request check is format, validate and lint only. After merge, a plan job on `main` shows the changes, Zeon reads them and approves, then the apply job runs. `id-platform-plan` is kept: it trusts `main` only, not pull requests, and gets Storage Blob Data Reader on `tfstate-landingzone` back. The repo is public, so the plan job prints only resource addresses and actions, and the plan file is never uploaded. So the apply plans again, and could differ from what was read if something changed in between. Revises decisions 13 and 22. Applied 14 Dec 2026. Not yet tested: whether the plan job completes with this identity.
25. **Missing tags are denied on lab groups; other policy findings are audit only** (Zeon, 14 Dec 2026; Claude, Gemini and DeepSeek agreed). A custom Azure Policy at subscription scope denies a lab resource group (`rg-<lab>-zeon01`) without owner, project and expires-on tags, with a name condition that excludes the platform, tfstate and labstate groups. Regions and public network access stay audit only. Built in stage 3.
26. **GitHub is protected before any workflow exists** (Zeon, 14 Dec 2026; Claude, Gemini and DeepSeek agreed). Ruleset on `main`: pull request required with no approvals, no force-push, no deletion. Environment `platform-apply`: Zeon reviews, self-review allowed, `main` only. Environment `lab-teardown`: `main` only, no reviewer. Workflow token read-only. A status check is added to the ruleset once the pull request workflow exists. The delete lock stays in stage 4 because it would also block removing role assignments inside that group while permissions still change.

27. **Stage 2 has its own Terraform folder and state** (Zeon, 14 Dec 2026; Claude, Gemini and DeepSeek agreed).
28. **Stage 2 state has its own storage container** (Zeon, 14 Dec 2026). Needs a by-hand stage 1 change when built: the container and role assignments for `id-platform` and `id-platform-plan`.
29. **Log workspace: 0.1 GB daily cap, 30-day retention** (Zeon, 14 Dec 2026; all three agreed).
30. **Budget of $25 a month** with email alerts at 25, 50, 80 and 100 percent (Zeon, 14 Dec 2026, not cross-checked).
31. **The alert email comes from a GitHub repository secret** (Zeon, 14 Dec 2026). The secret is not created yet.
32. **Terraform does not manage Defender for Cloud** (Zeon, 14 Dec 2026). The verify script fails if a paid plan is switched on; Terraform will not switch it back.
33. **Weekly drift check with our own scheduled `terraform plan`** (Zeon, 14 Dec 2026, "for now"; Claude, Gemini and DeepSeek agreed on the tool: crosscheck/2026-12-14-lz-drift-tool-crosscheck.md). Read-only, one GitHub issue with names and actions only. Built after the main pipeline works. It does not cover the hand-applied stage 1 or see resources created by hand. Reverses "No drift detection".
34. **Remove the Lab 8 subscription diagnostic setting `diag-cost-zeon01` when stage 2 goes in** (Zeon, 14 Dec 2026).
35. **Shut down the old Cost Dashboard (Lab 8) when stage 2 goes in, and rebuild it from scratch on the landing zone** (Zeon, 14 Dec 2026). The old code is a reference only. Shut it down after the new budget and alerts are confirmed working. Revises decision 23: nothing from the old deployment is carried over.
36. **Activity log alerts fire on success only** (Zeon, 15 Dec 2026; Gemini kept the filter, DeepSeek wanted failures too: crosscheck/2026-12-15-lz-stage2-fixes-crosscheck.md). One change sends one email. Failed attempts stay in the log workspace.
37. **Delete alerts for policy assignments and locks; none for role assignments yet** (Zeon, 15 Dec 2026). Every lab teardown deletes role assignments and would email each time. Revisit once lab teardown is automated.
38. **No forecast budget alert yet** (Zeon, 15 Dec 2026; Claude, Gemini and DeepSeek agreed it will not fire at near-zero spend). The fifth budget slot stays free. It comes back with the networking stage, or through the new Cost Dashboard.
39. **Lab state storage account has no network rules; Trivy rule AVD-AZU-0012 is ignored on that one resource** (Zeon, 15 Dec 2026; Claude, Gemini and DeepSeek agreed: crosscheck/2026-12-15-lz-trivy-azu0012-crosscheck.md). Callers are GitHub runners and a laptop with changing addresses, so an allow-list would break lab runs. Access needs Entra sign-in and a role; shared keys, public blob access and local users are off. Review when the networking stage starts. Diagnostic logs on the account are a later addition.

### Stage 3 decisions (Zeon, 16 Dec 2026; Claude, Gemini and DeepSeek agreed on each)

40. The policies live in the existing management root and are applied through the same pipeline.
41. The only allowed region is East US, audit only. The Cloud Shell storage account in South Central US is a known, expected finding.
42. The tag rule ships as Audit. After a compliance scan and the test in decision 45, a second pull request switches it to Deny.
43. `rg-staticweb-poc-zeon01` is permanent and is excluded by exact name from the tag rule. The future expiry sweep must skip it too.
44. The storage public access audit excludes only the static website's storage account, in addition to the bootstrap and platform groups already excluded. The Cloud Shell account stays flagged as proof the audit is running.
45. The tag rule is proven with a throwaway empty lab-named group: untagged is flagged under Audit, untagged is refused under Deny, fully tagged is allowed, and the static website group is not flagged. Test groups are deleted afterward.

### Stage 4 decisions (Zeon, 18 Dec 2026)

46. The Cost Dashboard is the first lab and the stage 4 test lab. It is rebuilt from scratch on the landing zone (decision 35); the old code is reference only. Its callback-URL permission (decision 15) is the one lab exception.
47. The platform budget reaches the lab's action group through an optional list of lab action group names in the management root (default empty). The ids are built at plan time from the subscription and the names; none go in the repo. After the lab applies, one small pull request adds its name. The verify script checks that each listed group exists, and teardown removes the name from the list first. (Claude, Gemini and DeepSeek agreed: crosscheck/2026-12-18-lz-stage4-budgetwiring-crosscheck.md.)
48. The Outlook.com connection is made by hand once, in `rg-platform-zeon01`, and kept. The teardown identity cannot reach that group. The verify script checks the connection reads Connected, and it has a delete lock. (All three agreed: crosscheck/2026-12-18-lz-stage4-outlook-crosscheck.md.)
49. A failed-run alert on the Cost Dashboard's Logic App emails through `ag-platform-zeon01`. It lives with the lab. Not yet tested: whether a lab alert may use the platform action group.
50. Labs are vended from a new third root, `infra/environments/labs`, with its own state container, through the same plan, read, approve, apply pipeline. Adding a lab is one map entry and one pull request. The container and its role assignments are made by hand once. (All three agreed: crosscheck/2026-12-18-lz-stage4-vending-crosscheck.md.)
51. The labs root applies as its own identity, `id-labs`, with narrow rights (a custom role or a tight allow-list) and its own GitHub environment, `labs-apply`, which needs approval. It is made by hand once, with the labs state container. (All three agreed: crosscheck/2026-12-18-lz-stage4-labsidentity-crosscheck.md.)
52. The nightly teardown workflow is built in stage 4 with its schedule off. It is run by hand on the test lab. The schedule goes on only after two clean build-and-destroy runs. Not yet tested: whether `terraform destroy` completes with the read-and-delete role (decision 16).
53. The delete lock on `rg-tfstate-zeon01` goes on last, by hand, after the labs state container and the `id-labs` roles exist and the test lab has been built and torn down twice. Completes decision 26.

54. What `id-labs` is allowed to do. It gets two roles at subscription scope and nothing broader. (a) Two custom roles. `labs-vending` at subscription scope lists only the actions vending needs: resource groups, user-assigned managed identities, their sign-in trusts, and tags. `labs-vending-state` is assigned only on `stlabstatezeon01` and covers creating and deleting lab state containers, so `id-labs` cannot create containers on the main state account. Neither can read secrets, change policy or touch the platform groups. (b) The built-in Role Based Access Control Administrator role, limited by a condition, so `id-labs` can only grant roles from an allow-list (starting with Cost Management Reader, Log Analytics Data Reader, and Contributor on a lab's own group). It can only grant roles on the list, and only to app identities. It can still grant itself a listed role, such as Contributor, at any scope, because Azure's condition does not limit scope or the receiver. The `labs-apply` approval and the pull request review are what stop that. Accepted, 20 Dec 2026. Adding a role to the allow-list is a reviewed pull request in the platform root, applied by hand from the laptop. Neither a lab nor the pipeline can change it. Not yet tested: that the allow-list roles can be granted under the condition, and that `terraform destroy` works within these rights (ties to decision 52). Completes decision 51. (Zeon's pick, no cross-check.)
55. Teardown runs destroy through each lab's own code. Each lab's workload code lives in `infra/labs/<lab>/`, with its state in that lab's container. The `lab-teardown` workflow runs `terraform destroy` there as `id-teardown`. By hand, you give a lab name and choose plan-only or destroy. The nightly schedule is off. It stays a commented line, and turning it on is a reviewed pull request. When on, it destroys the labs in `labs.auto.tfvars.json` whose `expires_on` has passed, read only from the merged file on `main`. A missing or unreadable date means skip and open an issue. It never means destroy. Platform groups are never targets. A tag sweep for leftovers is a later backstop: after destroy, alert first. (Zeon's pick; all three agreed: `crosscheck/2026-12-20-lz-stage4-teardown-crosscheck.md`.)
