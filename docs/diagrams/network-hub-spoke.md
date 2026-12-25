# A health system's network: hub and spoke

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

**Status:** draft design, nothing built. A front security desk (the hub) and separate locked wings (the spokes). The records wing and the reporting wing never talk to each other directly. An acquired clinic would be added as another wing.

```mermaid
flowchart TB
subgraph R["Records wing"]
  r1["Records test machine and disk"]
  r2[("Records file store,<br/>reached by a private endpoint")]
  r3["Network security group rules"]
end
subgraph H["Front desk (hub)"]
  fw["Firewall: every exit is checked"]
  log["Flow logs: who connected,<br/>allowed or blocked"]
end
subgraph S["Reporting wing"]
  s1["Reporting test machine,<br/>names removed from data"]
  s2["Network security group rules"]
end
R <-->|peering| H
H <-->|peering| S
fw --> net(("Internet"))
classDef platform fill:#e5e7eb,stroke:#4b5563,color:#111
classDef lab fill:#dbeafe,stroke:#1d4ed8,color:#111
classDef todo fill:#ffedd5,stroke:#c2410c,color:#111
classDef phase2 fill:#ede9fe,stroke:#6d28d9,color:#111
class r1,r2,r3,s1,s2 lab
class fw,log platform
```

## What we must prove

- The records wing cannot reach the reporting wing.
- An unapproved website is blocked and shows in the log.
- The records store cannot be reached from the internet.

## Choices

| Piece | Why a clinic needs it | Proposed |
|---|---|---|
| Hub | One place for shared security | Build |
| Two spokes | A break-in in reporting does not reach patient records | Build |
| Peering | Wings connect to the hub, never to each other | Build |
| Firewall and rules | Stops records going somewhere unapproved | Basic tier, proof sessions only |
| Forced routes | Nobody walks around the firewall | Build |
| Network security groups | Only needed traffic gets in | Build |
| Private endpoint | Records do not travel by a public address | Build for the file store |
| No public addresses | Machines cannot be reached from the internet | Build |
| Admin access | No shared password or open port | Run command, no paid Bastion |
| Flow logs | Evidence of what connected | Build |
| Key vault and own encryption keys | The clinic holds its keys | Skipped in this lab |
| Defender and compliance report | Watches for threats | Paid plan skipped |

Firewall list price noted 24 December 2026 (not re-checked): $0.395 an hour Basic, $1.25 Standard. The platform budget is $25 a month.

## What the law asks

HIPAA asks for access control, records of activity, protection from alteration and protection in transit. It does not name hub and spoke, so this is described as designed with HIPAA safeguards in mind.
