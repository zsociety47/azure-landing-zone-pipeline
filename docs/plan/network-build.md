# Network build plan: hub and two spokes

28 December 2026. Built, proven, and torn down 31 December 2026. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind. Made-up data only.

Agreed design: [network.md](network.md). Picture: [hub and spoke](../diagrams/network-hub-spoke.md). Cost and solo choices: [compromises.md](compromises.md).

Zeon's decisions from 28 December are in section 8. Sections 4, 5 and 7 follow those decisions.

## 1. Resources, names, region, addresses

Region for every resource: East US. Top-level names keep `zeon01`. Names inside the group stay short.

Shared address space: `10.80.0.0/16`.

| Place | Resource | Name | Address or size |
|---|---|---|---|
| Lab group | Resource group | `rg-network-zeon01` | East US. Tags: `owner`, `project`, `expires-on`. Holds the hub and both wings |
| Lab group | Plan identity | `id-plan-network` | Read the group and the state container |
| Lab group | Apply identity | `id-workload-network` | Contributor on the group only |
| Lab group | Runtime identity | `uami-network` | No GitHub sign-in |
| Hub | Virtual network | `vnet-hub` | `10.80.0.0/24` |
| Hub | Firewall subnet | `AzureFirewallSubnet` | `10.80.0.0/26`. Name is required by Azure. `default_outbound_access_enabled = false` |
| Hub | Firewall management subnet | `AzureFirewallManagementSubnet` | `10.80.0.64/26`. Required for Basic. `default_outbound_access_enabled = false` |
| Hub | Firewall policy | `afwp-hub` | Basic tier, same region. No DNS proxy, because Basic does not offer one |
| Hub | Firewall | `afw-hub` | Basic. Created only while a proof session is on |
| Hub | Firewall public Internet Protocol (IP) address | `pip-afw-hub` | Standard, static |
| Hub | Firewall management public IP address | `pip-afw-mgmt-hub` | Standard, static. Required for Basic |
| Records wing | Virtual network | `vnet-records` | `10.80.1.0/24` |
| Records wing | Workload subnet | `snet-records` | `10.80.1.0/26`. `default_outbound_access_enabled = false` |
| Records wing | Private endpoint subnet | `snet-records-store` | `10.80.1.64/26`. `default_outbound_access_enabled = false` |
| Records wing | Network security group | `nsg-records` | Explicit inbound deny from the reporting wing. Outbound rules in section 3 |
| Records wing | Route table | `rt-records` | See section 3 |
| Records wing | Network card, machine | `nic-records`, `vm-records` | No public IP. `Standard_D2as_v4` |
| Records wing | File store | `strecordszeon01` | Public network access off. Shared keys off |
| Records wing | Private endpoint | `pep-records-store` | Blob, on `snet-records-store` |
| Records wing | Private Domain Name System (DNS) zone | `privatelink.blob.core.windows.net` | Linked to `vnet-records` and `vnet-hub` |
| Reporting wing | Virtual network | `vnet-reporting` | `10.80.2.0/24` |
| Reporting wing | Workload subnet | `snet-reporting` | `10.80.2.0/26`. `default_outbound_access_enabled = false` |
| Reporting wing | Network security group | `nsg-reporting` | Explicit inbound deny from the records wing. Outbound rules in section 3 |
| Reporting wing | Route table | `rt-reporting` | See section 3 |
| Reporting wing | Network card, machine | `nic-reporting`, `vm-reporting` | No public IP. `Standard_D2as_v4` |
| Flow logs | Storage account | `stflowzeon01` | Standard, East US, logs only. Shared keys on, so Network Watcher can write. No managed identity |
| Outside the lab group | Network Watcher | `NetworkWatcher_eastus` | Already exists in `NetworkWatcherRG` |
| Outside the lab group | Virtual network flow logs | one per virtual network | Live under Network Watcher. Created and deleted by `id-platform` |

Peering: `vnet-records` to `vnet-hub`, and `vnet-reporting` to `vnet-hub`. The two wings are not peered to each other.

No public IP on either test machine. No NAT (Network Address Translation) gateway. Admin checks use Run Command, and only while the firewall is on.

## 2. Terraform roots and hand-applied platform changes

| Piece | Where it lives | Who applies it |
|---|---|---|
| Lab group, identities, state container `lab-network`, group roles including Lab Teardown | Labs root, `infra/environments/labs` | `id-labs`, after a `labs-apply` approval |
| GitHub environments `lab-plan-network` and `lab-apply-network` | GitHub, by hand | `scripts/new-lab-github.sh network`, once |
| Hub, both wings, machines, file store, private endpoint, route tables, firewall switch, flow log storage | New lab root, `infra/labs/network` | `id-workload-network`, after `lab-apply-network` |
| Firewall logs linked to `log-platform-zeon01` | Management root, same switch pattern as the backup storage logs | `id-platform`, after `platform-apply`, once the firewall exists |
| Virtual network flow logs | Management root | `id-platform`, after `platform-apply`. The lab apply identity cannot write `NetworkWatcherRG` |
| Disk backup roles and vault | Backup phase two, later | Not this build |

Hand-applied, once, before the first network apply:

1. Add `network` to `labs.auto.tfvars.json` with `expires_on`, and apply the labs root. The lab module already assigns `id-teardown` the Lab Teardown role on the new group, the same way cost, backup, uptime and inventory got theirs. Checked 28 December: `id-teardown` holds Lab Teardown on those four groups, and holds nothing on a network group because that group does not exist yet.
2. Run `scripts/new-lab-github.sh network` so the two GitHub environments point at `id-plan-network` and `id-workload-network`.
3. Widen `id-labs` only if a later check shows vending cannot create the new group. Today it can create groups and identities.

`id-workload-network` stays Contributor on `rg-network-zeon01` and Storage Blob Data Contributor on `lab-network`. It does not get subscription rights and does not write Network Watcher.

The vending module still has no `needs_network` switch. Decision 12 said each lab would get a spoke from that module. This first network build puts the hub and both wings in `rg-network-zeon01` instead, as Zeon decided.

## 3. Firewall on only for proof sessions

Azure Firewall cannot be stopped. Off means the firewall resource is deleted. The two firewall subnets stay. Every subnet sets `default_outbound_access_enabled = false`.

A variable `firewall_enabled` (yes or no) in the network lab root.

**On, for a proof session**

1. Create `pip-afw-hub`, `pip-afw-mgmt-hub`, `afwp-hub` and `afw-hub`.
2. Both spoke route tables hold:
   - `0.0.0.0/0` to the firewall private IP
   - the other wing's `/24` to the same next hop
3. Firewall policy:
   - Application rule: allow `www.microsoft.com` from the two machine subnets
   - Application rule: deny `example.com` from the two machine subnets
   - Network rule: allow Transmission Control Protocol (TCP) 443 from the two machine subnets to the `AzureCloud` service tag, so Run Command can return results
   - Network rule: deny the other wing's `/24`
   - Default action remains deny
4. Network security groups on `snet-records` and `snet-reporting`:
   - Outbound allow TCP 443 to Internet
   - Outbound allow TCP 443 to the other wing's address range
   - Inbound: an explicit rule denies all traffic from the other wing's `/24`. No inbound allow from the internet or the other wing
5. Network security group `nsg-records-store` on `snet-records-store`:
   - Inbound allow TCP 443 from `snet-records`
   - Below that allow, an explicit rule denies all inbound traffic from the `VirtualNetwork` service tag
6. Extra outbound on `nsg-records` only:
   - Outbound allow TCP 443 from `snet-records` to `snet-records-store`, so proof 3 can reach the file store through the private endpoint

The explicit inbound deny rules are needed because Azure's built-in `AllowVNetInBound` rule admits every range in the `VirtualNetwork` tag, and the spoke route puts the other wing's range in that tag. The built-in deny alone would not stop that traffic.

The outbound opening on the machine subnets relies on the firewall. The network security group lets the packet leave. The route table sends it to the firewall. The firewall is what blocks and logs. With the firewall off there is no outbound path: default outbound access is off, and the route tables hold no user-defined route.

**How each proof reaches the log**

Proof 1, records cannot reach reporting, TCP 443:
1. `vm-records` sends TCP 443 to the private address of `vm-reporting`.
2. `nsg-records` outbound allows TCP 443 to `10.80.2.0/24`, so the packet leaves the subnet.
3. `rt-records` sends `10.80.2.0/24` to the firewall private address.
4. The firewall network rule denies the other wing's `/24`. The packet stops here and is written to `AZFWNetworkRule`.
5. The explicit inbound deny on `nsg-reporting` for `10.80.1.0/24` is a second lock. The packet never arrives there, because the firewall already dropped it.

Proof 2, unapproved website, TCP 443:
1. `vm-records` requests `https://example.com` and `https://www.microsoft.com`.
2. `nsg-records` outbound allows TCP 443 to Internet, so each packet leaves the subnet.
3. `rt-records` sends `0.0.0.0/0` to the firewall private address.
4. The firewall application rule allows `www.microsoft.com` and denies `example.com`. The deny is written to `AZFWApplicationRule`.

Proof 3, records store:
1. `strecordszeon01` has public network access off, and a request from the Mac to its public blob address is refused. That path does not use the machine network security groups.
2. From `vm-records`, the store name resolves inside `snet-records-store` and a TCP 443 connection to the private endpoint opens. The machine reaches the store privately. It reads no files, because it has no identity. `nsg-records` outbound allows that. The store subnet inbound allows TCP 443 from `snet-records`. Same-wing traffic stays in `vnet-records` and does not need the firewall.

Run Command needs outbound 443 to Azure. If that path is blocked, the script may run and still return no result. Source: [Run Command for Linux](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command). The guest agent talks to `168.63.129.16` on TCP 80 and 32526. That address is not subject to network security groups or user-defined routes, so those packets do not go through the firewall. Source: [Azure IP address 168.63.129.16](https://learn.microsoft.com/en-us/azure/virtual-network/what-is-ip-address-168-63-129-16).

**Off, after the proofs**

1. Both spoke route tables keep the tables and their subnet links, and hold **no** user-defined route. They do not name the firewall.
2. Then delete `afw-hub`, the policy, and the two public IPs.
3. Apply and teardown both work in this state, because nothing points at a missing next hop.
4. With the firewall off, default outbound access off, and no user-defined route, the machines have no outbound path. The network security group outbound allow does not create a path by itself. No Run Command check runs while the firewall is off.

The wing-to-wing proof and the unapproved-website proof run only while the firewall is on.

Partial hours bill as a full hour. A proof session should start and finish in as few hours as the checks need, then turn the firewall off the same day.

## 4. Teardown order

1. If the firewall is still on, apply the network lab with `firewall_enabled = false`. Confirm both route tables hold no user-defined route.
2. Apply the management root with the flow log switch off. That apply signs in as `id-platform` after `platform-apply` and deletes the three virtual network flow log settings under `NetworkWatcher_eastus`. `lab-teardown` signs in as `id-teardown`, which cannot write `NetworkWatcherRG`, so it must not be the step that removes flow logs.
3. Turn off the management-root link that sends firewall logs to the platform workspace, if that link was turned on.
4. Run `lab-teardown` for `network`, destroy mode, as `id-teardown`. The labs-root apply in section 2 is what grants Lab Teardown on `rg-network-zeon01`. That destroy removes what the network lab root created, including `stflowzeon01`.
5. Run the teardown check. It must show: no `afw-hub`, no public IPs, no flow log settings, no `stflowzeon01`, no machines, and `rg-network-zeon01` left with only the lab identities.
6. Leave `NetworkWatcher_eastus` in place. It existed before this build.

If a destroy fails after flow logs are gone, run teardown again before applying the lab.

## 5. Verify scripts and the three proofs

Follow VERIFY-STANDARD: read only, numbered PASS or FAIL, no public address or subscription id printed.

| Script | When | What it checks |
|---|---|---|
| `scripts/verify-labs.py` | After the labs-root apply | `rg-network-zeon01`, the identities, and Lab Teardown on that group |
| `scripts/verify-network.py` | After each network apply, firewall on or off | Names, address ranges, peerings, no public IP, `default_outbound_access_enabled` false, file store public access off, `stflowzeon01` shared keys on, machine network security groups allow outbound TCP 443 to Internet and the other wing, explicit inbound deny rules are in place, firewall present or absent to match `firewall_enabled`, route tables match section 3. Does not call Run Command |
| `scripts/verify-network-proofs.py` | Only while the firewall is on | The three proofs below. If the firewall is off, every proof prints SKIP with that reason, not PASS |
| `scripts/verify-all-network.sh` | When the lab is up | Labs check, network check, then proofs only if the firewall is on |
| `scripts/verify-teardown.py` | After destroy | Extended for `network`: lab group leftovers, plus no flow logs and no `stflowzeon01` |

Proofs. Run Command is used only while the firewall is on. Each guest check prints labelled results, and the script reads only those labels. Empty output is FAIL. A missing log row is not a pass.

1. **Records cannot reach reporting.** From `vm-records`, try TCP 443 to the private address of `vm-reporting`. The connection must fail. Then the firewall network rule log must show a deny or default-action row for that pair. Query:

```kusto
AZFWNetworkRule
| where TimeGenerated > datetime(<run-start>)
| where SourceIp == "<records-private-ip>" and DestinationIp == "<reporting-private-ip>"
| where DestinationPort == 443
| where Action has "Deny" or ActionReason has "Default Action"
| project TimeGenerated
```

The script reads the IPs inside the check and does not print them. Pass: the connection fails **and** at least one matching deny row exists. No row: FAIL. Table: [AZFWNetworkRule](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/azfwnetworkrule). Do not query `NTANetAnalytics`; that table needs traffic analytics, which this build does not turn on.

2. **An unapproved website is blocked and logged.** From `vm-records`, request `https://www.microsoft.com` (must succeed) and `https://example.com` (must fail). Then:

```kusto
AZFWApplicationRule
| where TimeGenerated > datetime(<run-start>)
| where SourceIp == "<records-private-ip>"
| where Fqdn has "example.com"
| where Action has "Deny" or ActionReason has "Default Action"
| project TimeGenerated
```

The guest prints `MS=<status>` and `EX=<status>`, with the curl exit code beside each. Pass: `www.microsoft.com` succeeds, `example.com` is cut off or refused, **and** at least one matching deny row exists. A failed name lookup does not count as blocked. No row: FAIL. Table: [AZFWApplicationRule](https://learn.microsoft.com/en-us/azure/azure-monitor/reference/tables/azfwapplicationrule).

3. **The records store cannot be reached from the internet.** Public half: the account must report `publicNetworkAccess` as `Disabled`, and a request from the Mac to the public blob address of `strecordszeon01` must be refused with status 403. A refusal alone proves nothing, because an anonymous request is refused even with public access on. Private half, while the firewall is on: from `vm-records`, the store name must resolve inside `10.80.1.64/26` and TCP 443 must connect. The machine reaches the store privately and reads no files, because it has no identity. The script does not print the address.

Only rows generated after the run started count. If a table is empty because diagnostics are late, the script queries again for up to 10 minutes. Still empty: FAIL, not PASS and not SKIP.

## 6. Cost

List prices checked 28 December 2026. Machine price re-checked 29 December 2026. East US retail Application Programming Interface (API) unless noted. Partial hours bill as a full hour.

| Item | Price | Source |
|---|---|---|
| Azure Firewall Basic deployment | $0.395 per hour | [Azure Firewall pricing](https://azure.microsoft.com/en-us/pricing/details/azure-firewall/) and East US retail meter `Basic Deployment` |
| Azure Firewall Basic data | $0.065 per GB | Same pages, meter `Basic Data Processed` |
| Standard static public IPv4 | $0.005 per hour each | [IP addresses pricing](https://azure.microsoft.com/en-us/pricing/details/ip-addresses/) |
| `Standard_D2as_v4` Linux | $0.096 per hour | East US retail API, product Virtual Machines Dasv4 Series, checked 29 December 2026 |
| Private endpoint | $0.01 per hour, plus $0.01 per GB processed | [Private Link pricing](https://azure.microsoft.com/en-us/pricing/details/private-link/) |
| Virtual network flow logs | First 5 GB per month free, then $0.50 per GB | [Network Watcher pricing](https://azure.microsoft.com/en-us/pricing/details/network-watcher/) |
| Flow log storage, Hot locally redundant | $0.0184 per GB per month | [Blob Storage pricing](https://azure.microsoft.com/en-us/pricing/details/storage/blobs/) |
| Test machine disks | Not checked this pass | Recheck before the first apply |

Firewall on, two public IPs, two `Standard_D2as_v4` machines, one private endpoint, ignoring disks and tiny data:

`$0.395 + $0.010 + $0.192 + $0.01` = about **$0.61 per hour**.

A four-hour proof session is about **$2.50**, plus any firewall data above a few megabytes. The platform budget is $25 a month, so the firewall must not stay on overnight.

Firewall off, machines still up: about **$0.20 per hour** for the two machines and the private endpoint, plus disks. Run Command is not used in that state.

## 7. Build stages

Each stage stops for Zeon's yes. No apply, commit, or Azure change without that yes.

1. Write the network lab code, the labs-list entry, the management-root flow log switch, and the verify scripts. Checks only. No apply.
2. Apply the labs root so `rg-network-zeon01` exists and `id-teardown` gets Lab Teardown on that group. Run `scripts/new-lab-github.sh network`. Run `verify-labs.py`.
3. Apply the network lab with `firewall_enabled = false`. Route tables hold no user-defined route. Run `verify-network.py`. Do not run proof scripts.
4. Apply the management root with the flow log switch on, as `id-platform`. The switch lives in `infra/environments/management/network-logs.auto.tfvars.json`. Confirm the three flow log settings appear under Network Watcher and that `stflowzeon01` receives files with shared keys on. Flow files appear only while the machines run.
5. Turn the firewall on. Link firewall logs. Run `verify-network.py` and `verify-network-proofs.py`. Save screenshots while it is up.
6. Turn the firewall off the same day. Confirm the route tables hold no user-defined route. Run `verify-network.py` only.
7. Teardown only when Zeon says so: management apply deletes the flow logs, then `lab-teardown` destroys the network lab, then the teardown check.

Backup phase two stays after these network proofs.

## 8. Decisions, 28 December

These are decided. They are no longer open.

1. Hub and both wings live in `rg-network-zeon01`.
2. Address space is `10.80.0.0/16`.
3. Test machines are `Standard_D2as_v4`. East US quota for `Standard_B2als_v2` is 0, so the size follows available quota (29 December). A company would request quota and use the cheaper burstable size.
4. `id-platform` creates and deletes the virtual network flow logs, through the management root.
5. Allow `www.microsoft.com`. Deny `example.com`.
6. Run Command goes through the firewall only, during proof sessions. No NAT gateway.
7. Machine network security groups allow outbound TCP 443 to Internet and to the other wing, so the firewall can block and log. Explicit rules deny inbound traffic from the other wing.
8. `stflowzeon01` keeps shared keys on. Logs only. No managed identity. No AzAPI.

Network Watcher flow logs list the storage account keys and write with a shared access signature. Source: [Azure RBAC permissions for Network Watcher](https://learn.microsoft.com/en-us/azure/network-watcher/rbac-permissions). The first management apply checks that `NetworkWatcher_eastus` can write to `stflowzeon01`.

## 9. Compromises

| Choice | A company would |
|---|---|
| Basic firewall, on only for proof sessions | Standard or Premium, always on |
| Run Command through the firewall, no Bastion, no NAT gateway | Bastion with session recording |
| Virtual network flow logs to storage only | Add traffic analytics and alerts |
| No key vault and no paid Defender plan | Vault with its own keys, paid Defender |
| One resource group for hub and both wings | Hub in a connectivity subscription, each wing or team in its own subscription |
| Firewall logs kept for the platform workspace limit | Longer retention that cannot silently drop audit logs |
| Machine network security groups allow outbound TCP 443 so the firewall can log the deny | Deny that traffic on the network security group as well, and accept that the firewall never sees it |
| Flow log storage `stflowzeon01` keeps shared keys on | Shared keys off, and a managed identity for Network Watcher |
| Test machines `Standard_D2as_v4`, chosen because East US quota for the cheaper burstable size is 0 | Request quota and use the cheaper burstable size |

## Read-only check, 28 December 2026

Printed values, no subscription or tenant ids. Role check repeated 28 December evening.

- `id-teardown`: Lab Teardown on `rg-backup-zeon01`, `rg-cost-zeon01`, `rg-inventory-zeon01`, `rg-uptime-zeon01`. Extra read roles on some of those groups. Storage Blob Data Contributor on the lab state account. No role on `rg-network-zeon01` or `NetworkWatcherRG`.
- `id-platform`: Contributor, Resource Policy Contributor, and Role Based Access Control Administrator on the subscription. Storage Blob Data Contributor on the platform state account. This is the identity the management apply uses.
- `id-platform-plan`: Reader on the subscription. Storage Blob Data Reader on the platform state account.
- `id-labs`: Labs Vending on the subscription, Labs Vending State on the lab state account, Role Based Access Control Administrator on the subscription.

Earlier the same day: Network Watcher present, zero virtual networks, zero firewalls, zero flow logs. `Standard_B2als_v2` listed in East US with no restrictions.

Read-only check, 29 December 2026: East US `Standard_D2as_v4` listed with no restrictions. Family `standardDASv4Family` quota current 0, limit 10. Family `standardBasv2Family` quota current 0, limit 0. Linux retail price `$0.096` per hour.

Policy check, 28 December evening, names and effects only: five subscription assignments. `audit-locations-zeon01` Audit. `audit-keyvault-public-zeon01` Audit. `audit-storage-public-zeon01` Audit. `audit-lab-tags-zeon01` Deny, and it applies to lab resource groups, not to storage keys. `SecurityCenterBuiltIn` (Microsoft cloud security benchmark) includes `Storage accounts should prevent shared key access` with default effect Audit. No assigned policy has effect Deny on shared key access.

Could not be checked: a live create of Azure Firewall Basic. Whether Network Watcher can write to `stflowzeon01` until the first apply. Disk prices. Whether a later change of the Defender shared-key policy from Audit to Deny would block the account.

Next: Claude reviews this revision. No code until Zeon's yes.
