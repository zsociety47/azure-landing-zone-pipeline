# The lab series on one platform

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

**Status, 31 December 2026:** the landing zone is built. Cost, uptime, inventory and networking were proven and torn down. File backup is proven and running. Disk restore is proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven. This is a scaled-down model on one subscription.

The platform is like an office building: a room for each team, keys, house rules, a logbook and a cleanup crew. Each lab is a team in one of those rooms.

## Platform and labs

```mermaid
flowchart TB
subgraph P["1. Landing zone: the platform (built)"]
  direction LR
  A["A resource group per lab"]
  B["Identities and permissions"]
  C["Policies: region and tags"]
  D["Shared logs"]
  E["Email, alerts, budget"]
  F["Approval to build, cleanup after"]
end
P --> C2["2. Cost dashboard (proven)<br/>Where the money goes"]
P --> C3["3. Backup (files proven)<br/>Get records back"]
P --> C4["4. Uptime monitor (proven)<br/>Know the patient site is down"]
P --> C5["5. Inventory tracker (proven)<br/>Clinic supplies"]
P --> C6["6. Network (proven)<br/>Keep records separate"]
classDef platform fill:#e5e7eb,stroke:#4b5563,color:#111
classDef lab fill:#dbeafe,stroke:#1d4ed8,color:#111
classDef todo fill:#ffedd5,stroke:#c2410c,color:#111
classDef phase2 fill:#ede9fe,stroke:#6d28d9,color:#111
class A,B,C,D,E,F platform
class C2,C3,C4,C5,C6 lab
```

## What each lab does

```mermaid
flowchart TB
subgraph L2["2. Cost dashboard"]
  a1["Azure spending records"] --> a2["Dashboard: service, group, week, changes"] --> a3["Morning email"]
end
subgraph L3["3. Backup"]
  b1["Sample records uploaded"] --> b2["Old versions and a second copy"] --> b3["Restore and prove it matches"]
end
subgraph L4["4. Uptime monitor"]
  c1["Test web page we can break"] --> c2["Checked every five minutes"] --> c3["Email and text when broken"]
end
subgraph L5["5. Inventory tracker"]
  d1["Staff web app"] --> d2["Sales wait in a queue"] --> d3["Stock updated once"] --> d4["Morning reorder advice from AI (artificial intelligence)"]
end
classDef platform fill:#e5e7eb,stroke:#4b5563,color:#111
classDef lab fill:#dbeafe,stroke:#1d4ed8,color:#111
classDef todo fill:#ffedd5,stroke:#c2410c,color:#111
classDef phase2 fill:#ede9fe,stroke:#6d28d9,color:#111
class a1,a2,a3,b1,b2,b3,c1,c2,c3,d1,d2,d3,d4 lab
```

## Still ahead

- Disk restore (backup phase two): proven on 31 December. Failure email, vault logs, and teardown stay open.
- Teardown of the file backup and network labs.
