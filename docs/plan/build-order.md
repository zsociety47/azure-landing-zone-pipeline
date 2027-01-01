# Azure lab series: build order

Status as of 31 December 2026.

**Scenario:** a regional health system buys a group of outpatient clinics and moves them into Azure without exposing patient records or losing control of the bill. No real patient data. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

Every step ends the same way: each change is reviewed and approved, verify scripts pass, and evidence is captured while the lab is up.

---

## Step 1. Platform additions (DONE)
**Status:** done 24 December. All 29 lab checks passed.

- [x] Code written and checked: group-scoped roles, the new storage role, backup and uptime labs
- [x] Microsoft documentation checked: the storage role is still the minimum
- [x] Merged
- [x] Platform part applied locally, before the labs run
- [x] Labs apply approved
- [x] GitHub sign-in setup for backup and uptime
- [x] Verify scripts pass

**Done when:** the plan for labs only created things, the cost lab was untouched, and each identity holds only its listed access.

## Step 2. Cost dashboard (DONE, torn down 28 December)
**Status:** proofs saved; emails for 26 to 28 December arrived; torn down 28 December (run 52382830954, verify 4 of 4).

- [x] Weekly panel chosen: query by day, add the days into weeks
- [x] Read-only cost query approved and run
- [x] Daily 8 AM email: last 7 days against the 7 before, by service (manual run 25 Dec; scheduled proof on 26 and 27 Dec)
- [x] Dashboard as code: spend by service, by resource group, by week, and recent changes
- [x] Apply the lab and leave it up

**Done when:** numbers match Cost analysis in the portal, a known change shows in the panel, two scheduled emails arrive two days in a row, and a later teardown is clean.

## Step 3. Backup, phase one: cloud files (BUILT, final proofs left)
**Status:** applied 25 December; 15 of 15 checks and both restore tests passed. Left: scheduled email and uploads-stopped alert (26 December), teardown later.

- [x] Storage account, sign-in by identity only, no stored keys
- [x] Old versions kept 365 days; soft delete 30 days; lifecycle tiers; second-region copy
- [x] Platform links the storage logs to the shared workspace
- [ ] Log-based alert when uploads stop: built, not yet seen firing (the brief's metric alert is left out, and the write-up says so)
- [ ] Daily confirmation email with real numbers, plus an alert if it fails: built, first scheduled email not yet seen
- [x] One-page recovery runbook, followed during the restore

**Done when:** overwritten and deleted files come back with matching fingerprints within one hour, the alert fires when uploads stop, the email count matches Azure, and teardown leaves nothing.

## Step 4. Uptime monitor
**Status:** proven and torn down. Code lives in this repo under `infra/labs/uptime/`.

- [ ] Check whether the Microsoft.App provider must be registered before the function is created (a platform change approved)
- [ ] Python 3.13 function on the Flex Consumption plan, checks every 5 minutes, no stored keys
- [ ] Later, after step 5: add the inventory app's health address as a second target
- [ ] Throwaway test page that can be broken on purpose
- [ ] Azure's built-in website check beside it (lab days only)
- [ ] Email and text alerts (phone number kept as a secret)
- [ ] Alert if the checks themselves stop, and a stricter page content check

**Done when:** the page is broken on purpose, both alerts arrive, there is a measured detection time, and stopping the checks raises its own alert.

## Step 5. Inventory tracker
**Status:** proven 26 December, torn down, teardown verified 28 December. Code lives in `infra/labs/inventory`. Details: `docs/plan/inventory.md`.

- [x] Second platform change: queue and AI permissions, and switching on those Azure services (26 December)
- [x] Small web app: see stock, add a product, record a sale, log a shipment, set a minimum level
- [x] Azure SQL (Structured Query Language) Database, Service Bus queue, stock function
- [x] A sale counts only once; alert on a failed sale
- [x] Daily AI (artificial intelligence) restock email, checked against 30 days of made-up sales
- [x] Teardown verify passed 5 of 5 on 28 December (run 52336271696). Smart Detection was removed by hand on 26 December; automatic cleanup of it is not proven.

**Done when:** a sale lowers stock once even if sent twice, a failed sale raises an alert, and the restock email matches the data.

## Step 6. Networking, then backup phase two
**Status:** built and proven 31 December (26 of 26 checks, 3 of 3 proofs); torn down 31 December. Disk restore proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven.

- [ ] Hub and spoke: records wing and reporting wing
- [ ] Basic Azure Firewall, on only for proof sessions, torn down after each
- [ ] Proof: records cannot reach reporting
- [ ] Proof: an unapproved website is blocked and logged
- [ ] Proof: records storage cannot be reached from the internet
- [x] Backup phase two: small virtual machine, disk, backup vault (one location, vault lock off with a written caveat); the private endpoint moved to the networking lab (26 December)
- [x] Restore the overwritten and deleted disk records. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time).
- [ ] Update the design document from Standard to Basic firewall

### Backup phase two, in order (drafted 26 December)
Comes after the networking items above. Cursor builds; Zeon approves every commit, merge, apply and Azure change.

1. Turn on the backup service with one approved command. Done when it shows as registered.
2. Platform change, applied by hand: three disk backup roles on the pipeline's allowed list, vault log switch (off), and anything the pipeline needs to build and tear down. Done when the plan shows only those changes.
3. Lab code, with teardown steps written at the same time: temporary computer (nothing inbound), test disk, vault, group for disk copies, roles, failure email. Done when the first backup job succeeds and soft delete reads as off.
4. Switch the vault logs on. Done when real log rows appear.
5. Test from the Mac: overwrite, restore, compare; delete, restore, compare. Done 31 December: fingerprints matched. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time).
6. Force one backup failure. Done when the email arrives. Failure email stays designed, not proven.
7. Save screenshots and results in the repo. Done 31 December: `docs/screenshots/disk-01` to `disk-05`.
8. Teardown, only on Zeon's word. Done when the teardown check passes (or the vault is waiting out 14 days).

**Done when:** all three network proofs are checked against real logs and the disk restore matches.
