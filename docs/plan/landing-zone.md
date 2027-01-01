# Azure landing zone: the whole plan

Status as of 31 December 2026. Decisions are in [DESIGN.md](../DESIGN.md); lab checklists are in [build-order.md](build-order.md); the story is in [story.md](story.md).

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
| Platform | Built; delete lock on the state group added 28 December | Inventory platform change applied; checks passed |
| Lab vending | Cost, backup, uptime and inventory groups and identities exist | 41 lab checks passed |
| Cost dashboard | Proven and torn down 28 December | 26 to 28 December emails arrived; portal December totals by resource group matched a Cost Management query on 28 December |
| Backup, phase 1 | Running; uploads-stopped alert fired 26 December | Daily email arrived; restore tests passed |
| Uptime monitor | Proven and torn down | Alerts fired; teardown 7 of 7 after one manual delete |
| Inventory tracker | Proven and torn down | Teardown verify 5 of 5 on 28 December; Smart Detection was removed by hand |
| Network | Built and proven 31 December; torn down 31 December | 26 of 26 checks and 3 of 3 proofs passed |
| Backup phase 2 (disk restore) | Proven on 31 December: [backup phase 2](backup-phase-2.md) | Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven |

## Proof saved in this repository

All in [docs/screenshots](../screenshots):

- Inventory tracker: `inventory-01` to `inventory-09`
- Backup: `backup-01` to `backup-09`
- Disk restore: `disk-01` to `disk-05`
- Uptime monitor: `uptime-01` to `uptime-11`
- Cost dashboard: `cost-02`, `cost-03` (dashboard picture still to be cropped and added)
- Platform: `step-01` to `step-10d`

## What is left, in order

Every commit, merge, apply, Azure change and teardown waits for approval.

1. Inventory teardown: done 28 December. A fix for the AI account purge is still needed before the next build.
2. Cost: done 28 December.
3. Backup: remove the access role, switch off the log link, teardown.
4. Network: built, proven, and torn down 31 December. Backup phase 2: disk restore proven on 31 December. Failure email and vault logs stay designed, not proven. Teardown is still open.
5. Delete lock on the state group: added by hand 28 December.
6. A README-only repo per lab, then video and LinkedIn post.

## Open and not yet proven

- Backup teardown is untested.
- The backup alert's Resolved email arrived 25 December; its screenshot is not saved yet.
- The Smart Detection cleanup in teardown is not yet proven. On inventory, that action group was removed by hand.
- The inventory app was not added to the uptime monitor.
- Scheduled lab teardown stays off until two clean build-and-destroy runs.
- Choices a company would make differently: [compromises.md](compromises.md).
