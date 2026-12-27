# Azure landing zone: the whole plan

Status as of 26 December 2026. Decisions are in [DESIGN.md](../DESIGN.md); lab checklists are in [build-order.md](build-order.md).

## Layers

| Layer | What it holds | How it changes |
| --- | --- | --- |
| Bootstrap | State storage and pipeline identities | By hand, once |
| Platform (`infra/environments/management`) | Central logs, budget, alerts, audit policies | Pipeline, after approval |
| Lab vending (`infra/environments/platform`, `labs`) | Each lab's resource group and identities | By hand, from a reviewed plan |
| Labs (`infra/labs/<lab>`) | The workload itself | Lab workflow, plan then approved apply |

GitHub Actions signs in with OpenID Connect (OIDC), so no Azure password is stored.

## Where each part stands

| Part | State | Evidence |
| --- | --- | --- |
| Platform | Built; no delete lock on the state group yet | Inventory platform change applied; checks passed |
| Lab vending | Cost, backup, uptime and inventory groups and identities exist | 41 lab checks passed |
| Cost dashboard | Running; 27 December email left | 26 December email arrived; email totals matched a Cost Management query on 25 December (portal screen not compared by eye) |
| Backup, phase 1 | Running; uploads-stopped alert fired 26 December | Daily email arrived; restore tests passed |
| Uptime monitor | Proven and torn down | Alerts fired; teardown 7 of 7 after one manual delete |
| Inventory tracker | Resources removed, state check pending | Four identities remain; Smart Detection was removed by hand; pipeline verify has not run |
| Network and backup phase 2 | Designed on paper: [network](network.md), [backup phase 2](backup-phase-2.md) | No resources built |

## Proof saved in this repository

All in [docs/screenshots](../screenshots):

- Inventory tracker: `inventory-01` to `inventory-09`
- Backup: `backup-01` to `backup-09`
- Uptime monitor: `uptime-01` to `uptime-11`
- Cost dashboard: `cost-02`, `cost-03` (dashboard picture still to be cropped and added)
- Platform: `step-01` to `step-10d`

## What is left, in order

Every commit, merge, apply, Azure change and teardown waits for approval.

1. Inventory teardown state check. The four identities remain. Smart Detection was removed by hand.
2. Cost: 27 December 8:00 AM Eastern email, dashboard picture, teardown.
3. Backup: remove the access role, switch off the log link, teardown.
4. Network (hub and spoke) and backup phase 2.
5. Delete lock on the state group, by hand, after two test-lab builds and teardowns.
6. A README-only repo per lab, then video and LinkedIn post.

## Open and not yet proven

- Backup teardown is untested.
- The backup alert's Resolved email arrived 25 December; its screenshot is not saved yet.
- The Smart Detection cleanup in teardown is not yet proven. On inventory, that action group was removed by hand.
- The inventory app was not added to the uptime monitor.
- Scheduled lab teardown stays off until two clean build-and-destroy runs.
- DESIGN.md still names Azure Firewall Standard; the network plan is Basic.
