# Azure landing zone network: the plan

Designed 26 December 2026. Built and proven 31 December 2026 (26 of 26 checks, 3 of 3 proofs). Firewall now off; not torn down.

A health system brings acquired clinics into Azure. Made-up data, designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

Diagram: [hub and spoke](../diagrams/network-hub-spoke.md)

## Agreed
- Hub and two spokes, peering, forced routes (28 December; in the design since 10 December)
- Hub and both wings in one resource group, `rg-network-zeon01` (28 December). A company would put the hub and each team in separate subscriptions
- Address space `10.80.0.0/16` (28 December)
- Test machines `Standard_D2as_v4` (29 December). East US quota for the cheaper burstable size is 0, so this size follows available quota. A company would request quota and use the cheaper burstable size
- Network security groups with inbound deny rules, no public addresses, run command instead of paid Bastion (10 December)
- Machine network security groups allow outbound Transmission Control Protocol (TCP) 443 to Internet and the other wing, so the firewall blocks and logs. An explicit rule denies inbound traffic from the other wing, because Azure's built-in rules would let it in. The store subnet allows the records machines and then denies the rest of the virtual network (28 December)
- Run Command goes through the firewall only, during proof sessions. No NAT gateway (28 December)
- Private endpoint for the file store (26 December)
- Basic Azure Firewall, on only for proof sessions ($0.395 an hour list price, re-checked 28 December; platform budget $25 a month). A company would leave Standard or Premium on
- Flow logs saved to a storage account (28 December). The platform identity creates and deletes them. A company would add traffic analytics with alerts
- Flow log storage `stflowzeon01` keeps shared keys on. Logs only. A company would keep keys off and use a managed identity (28 December)
- Allow `www.microsoft.com`, deny `example.com` (28 December)
- No key vault and no paid Defender plan (28 December). Nothing here needs a stored secret. A company holding patient data would use a key vault with its own encryption keys, plus Defender
- Proof: the records wing cannot reach the reporting wing
- Proof: an unapproved website is blocked and logged
- Proof: the records store has public access off and cannot be reached from the internet. The records machine reaches it privately and reads no files, because it has no identity
- Lab Network Teardown holds subnet write plus `Microsoft.Network/networkSecurityGroups/join/action` and `Microsoft.Network/routeTables/join/action` (31 December). The first destroy detached the store subnet, which held only a network security group. Both spoke subnets still held a network security group and a route table, and those detaches failed. Microsoft lists join/action as the permission to join those two resources. The join actions are added only after that destroy asked for them. Lab Teardown stays read and delete

Build plan: [network-build.md](network-build.md).

## Cost compromises (rule, 28 December)
Where a choice is made for cost, the docs, script comments and diagrams say so and name what a company would do instead. Reviewed once all design decisions are made.

All cost and solo compromises: [compromises.md](compromises.md).
Next: build from [network-build.md](network-build.md). The platform identity deletes the flow log settings before lab teardown, because those settings sit outside the lab group.
