# Azure Landing Zone and Delivery Pipeline

## Watch the walkthrough

Not recorded yet.

**Author:** Zeon Stewart

## Plans and diagrams

[Build order, lab plans and diagrams](docs/README.md)

## At a glance

- **What it is:** a scaled-down Azure landing zone for a healthcare migration story: a made-up health system moves newly bought clinics into Azure (designed with HIPAA, the Health Insurance Portability and Accountability Act, safeguards in mind; sample data only), written in Terraform and delivered through GitHub Actions with OpenID Connect (OIDC), so no secrets are stored.
- **What's automated:** the shared platform owns logging, budget, policy and identity, and it vends each lab a resource group with identities and the access that lab asked for. Labs deploy only their own resources on top of it.
- **Why it's secure:** GitHub proves who it is with OpenID Connect. No secrets are stored. The alert address is not in the repository.
- **Status, 31 December 2026:** the platform is built. Cost dashboard, uptime monitor and inventory tracker were proven and torn down. File backup is proven and still running. The network lab is built and proven, with its firewall off. Disk restore is proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven.
- **The story:** the business problem, how each lab solves it, and how I would build it for a business: [docs/plan/story.md](docs/plan/story.md).

Part of [Cloud Projects](https://github.com/zsociety47/cloud-projects). Technical details are in [Technical findings](#technical-findings) at the bottom.

**The problem:** every lab re-created the same shared pieces (logging workspace, budget, alert email), and a pipeline scoped to one resource group could not grant the access its own app needed. This repo is the shared platform.

**Scope:** Microsoft's landing zone model uses management groups and one subscription per workload. With one personal subscription, this project uses **resource-group vending** instead of subscription vending. The split of responsibilities is the same.

Design and decisions: [docs/DESIGN.md](docs/DESIGN.md), [ADR-0002](docs/adr/ADR-0002-landing-zone-stage-1.md). Picture: [docs/design/architecture-v6.png](docs/design/architecture-v6.png), with one picture per stage in [docs/design/stages](docs/design/stages).

![Design picture of the Azure landing zone](docs/design/architecture-v6.png)

*Design picture from 14 Dec 2026. It does not show the cost lab or `ag-cost-logic` on the budget. A matching picture is still upcoming.*

---

## Project Steps

These steps follow the proof that is already built. Have Terraform and the Azure command-line interface (CLI) installed, and sign in before the checks. Later steps that are not written yet are marked upcoming.

### Step 1: Show the architecture

The design record and the stage pictures are linked above. The picture below is the landing zone while the cost lab was up. After teardown, the lab Logic App, action group, and failed-run alert are gone.

![Architecture picture matching what was built](docs/screenshots/step-01-architecture.png)

### Step 2: Show the platform budget

1. The budget is `budget-platform-zeon01`, at subscription scope. The amount stays $25. The billing-account scope shows none.
2. Alerts are set at 25, 50, 80 and 100 percent of actual spend.
3. The picture is from when the cost lab was up, and each alert then notified `ag-cost-logic`. After teardown, that lab action group is off the platform budget.

![Platform budget thresholds and ag-cost-logic](docs/screenshots/step-02-budget.png)

### Step 3: Show the tag rule refusing an untagged group

The tag rule ran as Audit first, then switched to Deny. An untagged lab group is refused. A fully tagged one is allowed.

![Untagged resource group refused by policy](docs/screenshots/step-03-denied.png)

### Step 4: Show the vended cost group

1. The group is `rg-cost-zeon01`.
2. While the cost lab was up, it held `ag-cost-logic`, `alert-logic-cost-failed`, `id-plan-cost`, `id-workload-cost`, `logic-cost`, and `uami-cost`. After teardown, the group still exists and holds the three vended identities.

![rg-cost-zeon01 resource list](docs/screenshots/step-04-vended.png)

### Step 5: Show the lab role assignments

The cost group role assignments show the lab identities and the scope of each role.

![Lab identity role assignments with scope visible](docs/screenshots/step-05-roles.png)

### Step 6: Check the labs

*Checked by `python3 scripts/verify-labs.py`.*

The script printed 11 of 11 PASS. It does not print subscription, tenant, client or principal ids.

![verify-labs.py with 11 PASS lines](docs/screenshots/step-05b-verify-labs.png)

### Step 7: Show the lab plan and apply approval

The `lab` workflow plan and apply for the cost lab were approved.

![lab plan run with approval](docs/screenshots/step-06-plan.png)

### Step 8: Show OpenID Connect sign-in

`lab.yml` uses `id-token: write` and `ARM_USE_OIDC`. `ARM` is the prefix the Azure Resource Manager provider uses. There is no client secret.

![lab.yml OpenID Connect login](docs/screenshots/step-06b-oidc.png)

### Step 9: Show the first lab run refused

The first `lab` run failed at Init with 403.

![lab run 1 Init 403](docs/screenshots/step-07-403.png)

### Step 10: Show the Logic App

`logic-cost` has the HTTP request trigger, the cost query, and the email step. The designer steps stay closed in the picture.

![logic-cost designer with steps closed](docs/screenshots/step-08-logicapp.png)

### Step 11: Show the run history

1. The 2:36 PM run Succeeded. That run was a manual budget-shaped payload, and the cost email arrived.
2. The 2:43 PM run Failed. That run was the action-group Budget sample.
3. Do not open a run for this picture.

![Run history with the 2:36 PM success and the 2:43 PM failure](docs/screenshots/step-09-run-history.png)

A later run on 24 Dec succeeded with the readable cost email. The budget alert email (`docs/screenshots/step-09d-budget-email.png`) is still to be captured. The real budget has not fired.

![Cost email from the 24 Dec readable run](docs/screenshots/step-09b-cost-email.png)
![Failure email from the failed-run alert](docs/screenshots/step-09c-failure-email.png)

### Step 12: Clean up when you're done

After the first build, the cost lab was torn down. The order that ran was: take `ag-cost-logic` off the platform budget, apply management, plan the cost lab teardown, destroy, then run the four teardown checks. Those four checks now run inside `lab-teardown` after a successful destroy. The destroy printed `3 destroyed`. Checks 01 to 04 printed PASS. There is one clean build-and-destroy run so far. The nightly schedule is still off. The platform budget stays at $25.

![Management apply after the budget is unhooked](docs/screenshots/step-10a-budget-unhooked.png)
![Teardown plan](docs/screenshots/step-10b-teardown-plan.png)
![Teardown destroy](docs/screenshots/step-10c-teardown-destroy.png)
![Teardown checks 01 to 04 PASS](docs/screenshots/step-10d-verify-teardown.png)

---

## Automated setup

### Run this as yourself

The names committed here stay this proof. Change only the owner slot (`zeon01`, and `owner = zeon`). The names follow the [naming standard](https://github.com/zsociety47/cloud-projects/blob/main/standards/NAMING-STANDARD.md).

| Open this | Do this |
|---|---|
| `layer0/variables.tf` (added later) | Replace `rg-tfstate-zeon01` and `sttfstatezeon01` with your short name and number. |
| [infra/environments/platform/variables.tf](infra/environments/platform/variables.tf) | Replace `rg-platform-zeon01` and `owner = zeon`. |
| `infra/modules/vending/variables.tf` (added later) | Replace `rg-<lab>-zeon01` (`name_suffix`). |

Files marked "added later" are not in the repository yet. They are published after they have been checked against the current design decisions.

Inside a group, `vnet-spoke`, `snet-spoke`, and `nsg-spoke` stay. The alert address is not in the repo. Pass it as `TF_VAR_alert_email`.

The rest of Automated setup is upcoming: sign in, init, plan, apply, verify, and teardown commands.

---

## Architecture

- [How the labs fit one landing zone](docs/diagrams/whole-landing-zone.md), as built and for a business
- [The story, lab by lab](docs/plan/story.md)
- [Choices a company would make differently](docs/plan/compromises.md)

The design picture near the top is from 14 December and shows only the early stages.

## Layers

| Layer | What it holds | Lifetime |
|---|---|---|
| 0 Bootstrap | Terraform state storage (Entra ID sign-in only, delete lock added in stage 4), platform pipeline identity with limited role-granting rights | Kept between sessions, near-zero cost |
| 1 Platform | Read-only plan identity, nightly teardown identity, lab state account, Log Analytics workspace, activity-log export and role/policy change alert, subscription budget and email alerts, Azure Policy (region, public network access, lab-group tags; Audit first), Microsoft Defender for Cloud free tier | Applied first, destroyed last |
| 2 Vending | Per lab: resource group, runtime, plan and apply managed identities (plan and apply wait for approval), its own state container, read roles the lab requests, budget link to the lab's alert receiver | One module call per lab |
| 3 Workloads | Each lab's own resources (`infra/labs/`): cost, uptime, inventory, backup, network | Applied, proven, then destroyed |

## Stages

| Stage | What | Status |
|---|---|---|
| 1 | By hand: platform group, lab state storage, identities, roles, teardown role | applied |
| 2 | Pipeline, GitHub Actions on main: management folder (log workspace, activity log diagnostic setting, email action group, four activity log alerts, $25 budget) | applied and verified |
| 3 | Audit policies (region, public network access) and the lab-group tag rule | applied and verified; tag rule is Deny, the other three Audit |
| 4 | First lab, teardown test, delete lock | cost lab applied, verified and torn down; delete lock on the state group added by hand 28 December; nightly schedule off |

After these: the network lab (hub and two spokes) is built and proven. Disk restore is proven on 31 December. A Bicep port is not built.

### Disk restore proof, 31 December

Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven. Fingerprints are in [docs/proofs/disk-restore-fingerprints.json](docs/proofs/disk-restore-fingerprints.json).

![Vault backup jobs with Backup and Restore completed](docs/screenshots/disk-01-backup-jobs.png)
![Recovery points for backup-disk-data](docs/screenshots/disk-02-recovery-point.png)
![policy-disk-hourly, every 1 hour, 7 day retention](docs/screenshots/disk-03-policy-hourly.png)
![disk-restored unattached](docs/screenshots/disk-04-disk-restored.png)
![vm-disk with disk-data attached](docs/screenshots/disk-05-vm-disk.png)

## Stage 3

Audit policies live in the management root and apply through the same pipeline. Four subscription assignments ship with effect Audit: East US (`eastus`), storage public network access, Key Vault public network access, and required tags (`owner`, `project`, `expires-on`) on lab groups named `rg-*-zeon01`. The tag rule ran as Audit first and was tested there, then switched to Deny by one variable and tested again: an untagged lab group is refused, a fully tagged one is allowed. The other three stay Audit. Steps: [docs/runbook-stage-3.md](docs/runbook-stage-3.md). The hand-run tag test is `scripts/test-tag-policy.py` (not part of the pull request checks).

Azure DevOps is a known alternative to GitHub Actions; GitHub Actions is used to keep one workflow across every lab.

## Hypothesis

Upcoming.

## Success criteria

Upcoming. Nothing is listed as built unless a verify script or dated screenshot proves it.

## What's in this repository

- `layer0/` (added later) copy of the shared state account, applied once by hand. The pipeline does not apply it.
- `infra/modules/vending/` (added later) one lab: resource group, identities, optional spoke
- `infra/environments/platform/` platform root. The labs map is empty until a lab is vended.
- `infra/environments/management/` stage 2 and the stage 3 audit policies: log workspace, activity log diagnostic setting, email action group, four activity log alerts, $25 budget, run by GitHub Actions on main
- `.github/workflows/` `pr-checks.yml` (format, validate, lint and Trivy on pull request, no Azure sign-in), `management.yml` (after merge: plan, approval, then apply), `lab.yml`, `labs.yml`, and `lab-teardown.yml`. After a destroy, `lab-teardown` runs the four teardown checks. The nightly schedule is still off.
- `scripts/` one verify script per apply, a verify-all, and a teardown check
- `docs/` design record, decision records, architecture pictures

## Security choices

- **No secrets in Git.** No secrets, subscription ids or state files in Git.
- **OpenID Connect.** GitHub Actions signs in with OpenID Connect, so no client secret is stored.
- **Alert address stays out of the repo.** Pass it as `TF_VAR_alert_email`.

## Cost

The platform budget stays at $25. The cost lab is applied as of 25 December 2026. The platform and state storage stay up. The firewall is off by default.

## Going further

Upcoming. After the current stages come the connectivity hub, operations, and a Bicep port, none started.

---

## Technical findings

*For engineers: what actually happened while building this, including the errors.*

Upcoming.
