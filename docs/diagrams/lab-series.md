# The lab series on one platform

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

**Status, 25 December 2026:** the landing zone is built. The cost lab is applied, with final proofs left. Backup, uptime, inventory and network are designs. This is a scaled-down model on one subscription.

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
P --> C2["2. Cost dashboard (applied)<br/>Where the money goes"]
P --> C3["3. Backup (next)<br/>Get records back"]
P --> C4["4. Uptime monitor (designed)<br/>Know the patient site is down"]
P --> C5["5. Inventory tracker (designed)<br/>Clinic supplies"]
P --> C6["6. Network (designed)<br/>Keep records separate"]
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

## Platform work still ahead

- Inventory: switch on the queue and AI services, and allow their permissions.
- Backup: link its storage logs to the shared workspace, and allow its email connection.
- Later: the backup service (disk phase) and a private network per lab.

## Network decisions

Each lab gets its own private address range, no public addresses on machines, and nothing comes in by default. The central firewall stays off until the network stage. Still to decide: address ranges, subnets, which services go private, and how long the firewall runs.
