# Azure backup phase two: the plan

26 December 2026. Disk restore proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven.

Phase 1 protects cloud files. Phase 2 proves a computer's disk can be brought back after an overwrite or a delete. Made-up data, designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

Diagrams: [phase two](../diagrams/backup-phase-2.md), [both phases](../diagrams/backup-two-phases.md)

## Design
- Small temporary virtual machine with a test disk, nothing inbound
- Backup vault: hourly, own identity, one location, lock off
- Disk copies in the same region; restored disk must match fingerprints
- Outbound (decided 31 December): a NAT (network address translation) gateway on the test subnet, no public IP (Internet Protocol) address on the machine, outbound limited to Azure on TCP 443 so Run Command can return results. Claude first picked a public address on the machine; DeepSeek and Gemini picked the gateway. A company would route through a central firewall with tighter filtering
- Teardown rights (decided 31 December, option A): add `Microsoft.Network/natGateways/write`, `Microsoft.Network/natGateways/join/action`, and `Microsoft.Network/publicIPAddresses/join/action` to the existing Lab Network Teardown role, and switch that role on for the `disk` lab. Those three actions are assumed needed to detach the NAT (network address translation) gateway and its public IP (Internet Protocol) address. They have not been proven by a failed destroy. Gemini, DeepSeek and Claude picked A over a delete-only teardown that removes state, which has never been run here. A company would test teardown rights in a non-production subscription first
- Home (decided 31 December): its own lab, `disk`, so it builds and tears down apart from phase one. Needs its own identity and a platform change. A company would more likely keep backup with each workload, with central policy and monitoring
- Copies group (stage 2): the lab module can create `rg-diskcopies-zeon01` when the `disk` lab sets `copies_group`. `id-teardown` gets Lab Teardown on that group. `id-plan-disk` gets Reader. Nothing else is assigned there yet. The apply identity will need write access when the vault is built
- Recovery (decided 26 December): detach the damaged disk, attach the restored disk, check fingerprints. Keep the removed disk until they match, then delete it
- To check before building: the restored disk is in the same availability zone as the test computer
- Disk copies (decided 26 December): a new resource group only for the copies, apart from the test disk and phase 1. It cannot be changed once set
- Backup roles (decided 26 December): the pipeline grants the three disk backup roles to the vault's software identity, never to people. They are first added to its allowed list, applied by hand
- Who grants the vault roles (decided 31 December, option B): the labs pipeline grants Disk Backup Reader, Disk Snapshot Contributor, and Disk Restore Operator to the vault identity in a second approved run. Those three roles go on the labs allow-list only. The platform identity list does not change. Claude and DeepSeek picked B. Gemini picked A, a limited role-granting right for the disk identity. Corner cut: three steps run by hand-approved pipeline runs. A company would automate them as one approved workflow
- Vault role flag (stage 4): the disk entry in the labs list sets `disk_backup_roles`. The flag is off by default. With the flag off, the labs root does not look up the vault, so a torn-down disk lab cannot break the labs run. Turn the flag off and apply the labs root BEFORE the disk lab is torn down. If the flag stays on after teardown, the labs plan fails looking up `bvault-disk`
- Vault logs (decided 26 December): the platform code connects them to the central log store through a switch, off by default, as in phase 1
- Turning on the service (decided 26 December): one approved command, run once by hand, registers the backup service. Free, stays on after teardown, not run yet
- Soft delete (decided 26 December): off for this test vault so teardown can finish the same day; a real health system keeps it on. Check at first build that Azure accepts it; if not, remove the vault 14 days later
- Private connection (decided 26 December): moved to the networking lab
- Restored disk (decided 26 December): same resource group as the test computer, clear name; teardown removes it because it is created outside the code
- Running the tests (decided 26 December): a script on the Mac using Azure Run Command; nothing inbound, no new pipeline permission
- Fingerprints (decided 26 December): saved on the Mac by the test script, off the test computer; a copy goes in the repo as proof
- Failure alert (decided 26 December): email when a backup job fails, proved by forcing one failure
- Teardown (decided 26 December): the teardown workflow stops the backup, deletes its copies and removes the restored disk before destroy; extra pipeline permission still to check
- Time goals (decided 26 December): the test script records times; report the real restore time, even if over one hour
- One-time setup (decided 26 December): by hand before the first build, one approved command turns on the backup service and one change adds the three disk backup roles to the pipeline's allowed list; vault network access left to the networking lab

Targets: lose at most one hour of data, restore within one hour.
Proofs: backup with a timestamp, overwrite and delete recovery, matching fingerprints, real log rows, clean teardown.
Caveat: the vault lock is off so teardown can finish. A real system holding health records should have it on.
