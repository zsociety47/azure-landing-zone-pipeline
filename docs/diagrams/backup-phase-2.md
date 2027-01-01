# Backup phase two: bringing a disk back

26 December 2026. Disk restore proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven. Made-up data only, designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

```mermaid
flowchart TB
mac["Your Mac: test script<br/>saves fingerprints and times"]
subgraph g["Test computer resource group"]
  vm["Temporary computer<br/>test disk, nothing inbound"]
  restored["Restored disk<br/>fingerprints must match"]
end
vault["Backup vault<br/>every hour, own identity<br/>one location, lock off"]
copies["Disk copies<br/>own resource group, same region"]
alert["Email when a backup job fails"]
logs[("Central log store")]
mac -->|Run Command through Azure| vm
nat["NAT gateway<br/>outbound to Azure only<br/>solo lab: company would use a central firewall"]
vm -->|port 443| nat
vm -->|backup| vault
vault --> copies
vault -->|restore, goal within one hour| restored
restored -->|swapped in for the damaged disk| vm
vault --> alert
vault -->|logs, linked by the platform| logs
```

Teardown: stop the backup, delete its copies, remove the restored disk, then destroy.

Solo lab choices shown here (cost or teardown), and what a company would do instead: [compromises](../plan/compromises.md).
