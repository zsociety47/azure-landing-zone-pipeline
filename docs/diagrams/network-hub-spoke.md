# A health system's network: hub and spoke

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

**Status:** draft design, nothing built. A front security desk (the hub) and separate locked wings (the spokes), all in one resource group. The records wing and the reporting wing never talk to each other directly. An acquired clinic would be added as another wing. Run Command reaches the test machines only through the firewall, during proof sessions.

```mermaid
flowchart TB
subgraph R["Records wing"]
  r1["Records test machine and disk<br/>Standard_D2as_v4"]
  r2[("Records file store,<br/>reached by a private endpoint")]
  r3["Network security group rules:<br/>explicit inbound deny from reporting"]
end
subgraph H["Front desk (hub)"]
  fw["Firewall: every exit is checked.<br/>Run Command uses this path"]
  log["Flow logs: who connected,<br/>allowed or blocked"]
end
subgraph S["Reporting wing"]
  s1["Reporting test machine,<br/>names removed from data<br/>Standard_D2as_v4"]
  s2["Network security group rules:<br/>explicit inbound deny from records"]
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
- The records store has public access off and cannot be reached from the internet. The records machine reaches it privately and reads no files, because it has no identity.

## Choices

| Piece | Why a clinic needs it | Proposed |
|---|---|---|
| Hub | One place for shared security | Build |
| Two spokes | A break-in in reporting does not reach patient records | Build |
| Peering | Wings connect to the hub, never to each other | Build |
| Firewall and rules | Stops records going somewhere unapproved | Basic tier, proof sessions only. On or off is a lab workflow input. A company would change the firewall in a pull request. The `AzureCloud` allow runs before application rules, so an Azure-hosted site bypasses the site filter. A company would not allow the whole `AzureCloud` tag, or would put the site filter first |
| Forced routes | Nobody walks around the firewall | Build |
| Network security groups | Explicit rules deny inbound traffic from the other wing. The store subnet allows only the records machines. Outbound Transmission Control Protocol (TCP) 443 is allowed so the firewall can block and log | Build |
| Private endpoint | Records do not travel by a public address | Build for the file store |
| No public addresses | Machines cannot be reached from the internet | Build |
| Test machine size | Enough cores to run the proof | `Standard_D2as_v4`, chosen because East US quota for the cheaper burstable size is 0. A company would request quota and use the cheaper burstable size |
| Admin access | No shared password or open port | Run Command through the firewall, proof sessions only, no paid Bastion, no NAT gateway |
| Flow logs | Evidence of what connected | Build. Platform identity writes them. Storage keeps shared keys on. A company would add traffic analytics and turn keys off |
| Key vault and own encryption keys | The clinic holds its keys | Skipped in this lab |
| Defender and compliance report | Watches for threats | Paid plan skipped |

Firewall list price re-checked 28 December 2026: $0.395 an hour Basic, $1.25 Standard. The platform budget is $25 a month. One resource group holds the hub and both wings. A company would use a connectivity subscription and a subscription per team.

## What the law asks

HIPAA asks for access control, records of activity, protection from alteration and protection in transit. It does not name hub and spoke, so this is described as designed with HIPAA safeguards in mind.

Solo lab choices shown here (cost or teardown), and what a company would do instead: [compromises](../plan/compromises.md).
