# Checklist: what is left

Updated 31 December 2026. Each commit, merge, apply, Azure change and teardown waits for approval.

## 26 and 27 December
- [x] Cost: 8:00 AM Eastern email, 26 December
- [x] Cost: 8:00 AM Eastern emails, 27 and 28 December (confirmed by Zeon)
- [x] Backup: 8:00 AM email on 26 December shows 12 uploads (5 documents, 4 database exports, 3 application files)
- [x] Backup: uploads-stopped alert fired on 26 December at 1:44 PM Eastern (email received)

## Uptime monitor
- [x] One-page plan, test page choice and log location
- [x] Cursor: platform change in a draft pull request
- [x] Review and merge
- [x] Apply the platform part, then run its verify script
- [x] Register the Microsoft.App provider
- [x] Approve the labs apply, then run its verify script
- [x] Cursor: monitor code built, committed and pushed
- [x] Review fixes: alert queries, alert window, publish step
- [x] Set the alert phone secret (lab-plan-uptime, lab-apply-uptime, lab-teardown)
- [x] Pull request for the monitor code, reviewed and merged
- [x] Create the lab's first state file (one-time step for each new lab)
- [x] Apply, upload the test page, first green check, verify 22/22
- [x] Text alert received (page down, while the page was missing)
- [x] Workflow fix: delete the empty storage key setting before publishing
- [x] Page-down "Resolved" message received
- [x] Screenshots: page-down text, check results (crop the account email)
- [x] Prior page-down alert shows Resolved in the live alert list before any break
- [x] Break the page, time the alert, restore it
- [x] Stop the function, confirm the checks-stopped alert fires
- [x] Fix the plan failure: the plan identity cannot read the function app settings (blocks re-runs)
- [x] Draft pull request for the plan role, password sign-in off, and the second plan after apply
- [x] Merge, then platform apply, then labs apply (do not approve labs before the platform apply)
- [x] Prove the publish fix on the next lab workflow run
- [x] Publish script: also remove the second storage setting (empty key)
- [x] Plan-only teardown check
- [x] Teardown and confirm the group is empty (only the three platform identities remain, verify 7 of 7)

## Close out backup and cost
- [ ] Screenshots while the labs are up
- [ ] Backup: remove the by-hand data role, switch off the log link, then tear down
- [x] Cost: teardown (28 December, run 52382830954, verify 4 of 4; only the three identities remain)

## Later
- [x] Inventory platform change: queue and AI permissions, database admin identity, services switched on, verify scripts pass (26 December)
- [x] Inventory: applied and verify script passed
- [x] Inventory: proofs run, screenshots and results saved in docs/screenshots (inventory-01 to 09)
- [x] Inventory: teardown (verify 5 of 5 on 28 December; Smart Detection removed by hand)
- [ ] Inventory tracker: add it to the uptime monitor
- [x] Network (hub and spoke): built, proven, and torn down 31 December
- [ ] Backup phase 2: disk restore proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven. Teardown still open
- [x] Delete lock on the state group (added by hand, 28 December)
- [ ] README-only repo per lab
- [ ] Videos and LinkedIn posts
- [ ] Bring the two backup explainer documents up to date
