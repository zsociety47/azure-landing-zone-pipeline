# Backup lab: two phases on one platform

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

**Status, 31 December 2026:** phase 1 built and proven; phase 2 disk restore proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven. Gray is the platform, blue is phase 1 (cloud files), purple is phase 2 (disk proof).

```mermaid
flowchart TB
subgraph PT["Platform today"]
  s["Resource group, identities, state"]
  p["Pipeline: plan, approve, apply, teardown"]
  logs[("Shared log store")]
  al["Alert group, budget, email connection"]
end
subgraph P1["Phase 1: cloud files"]
  up["Sample records uploaded<br/>public address, identity sign-in only"]
  st[("Storage account: no stored keys,<br/>old versions, soft delete,<br/>second-region copy")]
  proof["Restore by runbook after overwrite<br/>and delete: fingerprints match"]
  tier["Cheaper tiers at 30 and 90 days"]
  mail["Daily email with real numbers,<br/>plus failed-run alert"]
  quiet["Log alert: uploads stopped"]
  up --> st --> proof
  st --> tier
  st --> mail
end
subgraph P2["Phase 2: computer disk"]
  vm["Small temporary virtual machine<br/>with test disk, nothing inbound"]
  vault["Backup vault, hourly, own identity"]
  copies["Disk copies, same region"]
  restored[("Restored disk: fingerprints match")]
  vault -->|backs up| vm
  vault --> copies
  vault -->|restores| restored
end
st -->|"logs, linked by the platform"| logs
logs --> quiet
quiet -->|emails| al
classDef platform fill:#e5e7eb,stroke:#4b5563,color:#111
classDef lab fill:#dbeafe,stroke:#1d4ed8,color:#111
classDef todo fill:#ffedd5,stroke:#c2410c,color:#111
classDef phase2 fill:#ede9fe,stroke:#6d28d9,color:#111
class s,p,logs,al platform
class up,st,proof,tier,mail,quiet lab
class vm,vault,copies,restored phase2
```

## Decided

- The platform links the storage logs through a switch that is turned on after the lab's first apply and off before teardown.
- One container, with three name prefixes: documents, database exports and application files.
- Old versions are removed at 365 days, counted from when the version was written.
- The daily email is sent by a Logic App that uses the platform's shared Outlook connection.
- The person running the test grants their own file access by hand, on the one storage account only, and removes it before teardown.
- Test files are uploaded by a script, run by hand with identity sign-in, which saves their fingerprints.
- Finish phase 1, from build to recording, before starting phase 2.
- Uploads are public with identity sign-in only. A private endpoint moved to the networking lab (26 December).
- One log-based alert. The metric alert in the original brief is left out, based on Microsoft's documentation, and was not tested here.
- The platform, not the lab, creates the log link.
- The backup vault uses one location (phase 2).

## Caveat: backup vault lock

The lock is off for this lab so teardown can finish. Anyone with delete rights could erase the disk backups. A real system holding health records should have it on.

## Still to close

- Phase 1: testing that the alert fires on an empty result.
- Phase 2: the design choices are made, see [the plan](../plan/backup-phase-2.md). Still to check at build: Azure accepts soft delete off, and what permission teardown needs.
