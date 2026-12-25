# Azure landing zone: the whole plan

Status as of 25 December 2026. Decisions are in [DESIGN.md](../DESIGN.md); lab checklists are in [build-order.md](build-order.md).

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
| Platform | Built; no delete lock on the state group yet | Management verify 13 of 13; last apply changed nothing |
| Lab vending | Cost, backup and uptime groups and identities exist | Azure resource list |
| Cost dashboard | Running; final proofs left | Manual email arrived 25 December |
| Backup, phase 1 | Applied; restore proofs passed | 15 of 15 checks; overwrite, delete and key refusal tests passed |
| Uptime monitor | Designed, [one-page plan](uptime-monitor.md); group vended, no code | No workload resources |
| Inventory tracker | Designed; not vended | Not in the lab list |
| Network and backup phase 2 | Designed on paper | No resources built |

## What is left, in order

Every commit, merge, apply, Azure change and teardown waits for approval.

1. Done: backup apply and the 15 checks.
2. Done: access role, log link, upload, overwrite and delete restores, key refusal.
3. Backup alert and daily email proofs (26 December).
4. Cost lab: email figures match Cost Management (done 25 December); 8:00 AM Eastern emails on 26 and 27 December.
5. Screenshots, then teardown. Before backup teardown, remove the access role and switch off the log link.
6. Uptime monitor.
7. Inventory tracker, after a second platform change.
8. Network (hub and spoke) and backup phase 2.
9. Delete lock on the state group, by hand, after two test-lab builds and teardowns.
10. A README-only repo per lab, then video and LinkedIn post.

## Open and not yet proven

- The uploads-stopped alert has not run against live data.
- Backup teardown is untested.
- Cost totals are not yet matched against Cost analysis.
- The backup lab's first plan run failed on state access; a second run passed.
- Inventory database sign-in is not decided.
- Scheduled lab teardown stays off until two clean build-and-destroy runs.
- DESIGN.md still names Azure Firewall Standard; the network plan is Basic.
