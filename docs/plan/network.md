# Azure landing zone network: the plan

26 December 2026. Draft design on paper; nothing built.

A health system brings acquired clinics into Azure. Made-up data, designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

Diagram: [hub and spoke](../diagrams/network-hub-spoke.md)

## Agreed
- Basic Azure Firewall, on only for proof sessions ($0.395 an hour list price, noted 24 December, not re-checked; platform budget $25 a month)
- Proof: the records wing cannot reach the reporting wing
- Proof: an unapproved website is blocked and logged
- Proof: the records store cannot be reached from the internet

## Proposed, not yet agreed
- Hub and two spokes, peering, forced routes
- Network security groups, no public addresses
- Private endpoint for the file store
- Run command for admin access, no paid Bastion
- Flow logs
- Skip key vault and the paid Defender plan

DESIGN.md still names Azure Firewall Standard and Bastion; update it.
Next: confirm the hub and two spokes.
