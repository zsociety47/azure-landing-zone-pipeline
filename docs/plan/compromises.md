# Choices a company would make differently

28 December 2026. One developer, one subscription, made-up data. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind; no compliance claim.

How to say it: "I chose this as an individual cloud developer. With more resources, or for real patient data, I would take the other route."

Built means it has been applied in Azure. Designed means it is on paper only.

## Kept as good practice (not compromises)
- GitHub signs in with OpenID Connect; no stored Azure password (built)
- Storage accounts use identity sign-in with shared keys off, except flow log storage `stflowzeon01`, which keeps shared keys on so Network Watcher can write (designed)
- An apply stops if its plan differs from the approved one (built)
- The pipeline does not permanently purge AI accounts (decided, not built)

## Cost
| Choice | A company would | Status |
| --- | --- | --- |
| Basic firewall, on only for proof sessions | Standard or Premium, always on | Built |
| Firewall on or off is a lab workflow input, default off | Change the firewall in a reviewed pull request, not with a workflow input | Built |
| Network allow to `AzureCloud` on TCP 443, so Run Command can return | Do not allow the whole `AzureCloud` tag, or put the site filter first. Network rules run before application rules, so an Azure-hosted site bypasses the site filter | Built |
| Run Command through the firewall, no Bastion, no NAT gateway | Bastion with session recording | Built |
| Flow logs to storage only | Add traffic analytics and alerts | Built |
| Flow log storage `stflowzeon01` keeps shared keys on. Logs only | Shared keys off, and a managed identity | Built |
| Machine network security groups allow outbound TCP 443 so the firewall can log the deny | Deny that traffic on the network security group as well | Built |
| Test machines `Standard_D2as_v4`, chosen because East US quota for the cheaper burstable size is 0 | Request quota and use the cheaper burstable size | Built |
| Disk test machine `Standard_D2als_v6`, chosen because cheaper burstable sizes are blocked for this subscription or have family quota 0 | Request quota and use the cheaper burstable size | Designed |
| One resource group for the hub and both wings | Connectivity subscription for the hub, and a subscription per team | Built |
| No key vault, no paid Defender plan (nothing needs a stored secret) | Vault with its own encryption keys, Defender plans | Built; Defender paid plans off (built) |
| Log store capped at 0.1 GB a day, 30 days. Logs past the cap are lost | A cap that cannot silently drop audit logs, multi-year retention | Built |
| Free web app, Basic database and queue, one region, no web application firewall | Zone-redundant paid tiers, private networking, a web application firewall | Built |
| Backup copies stay in one region | Cross-region copies | Designed |

## One person, one subscription
| Choice | A company would | Status |
| --- | --- | --- |
| Resource group per lab | Management groups and a subscription per workload | Built |
| I approve my own pipeline runs | A second person approves | Built |
| One break-glass owner | Two, kept outside normal sign-in rules and monitored | Built |
| Alerts through a personal Outlook connection | Organisation mail and an on-call tool | Built |
| Drift check planned weekly, not built | Frequent scheduled plans plus policy checks | Designed |

## Security gaps accepted for a lab (not cost savings)
| Gap | A company would | Status |
| --- | --- | --- |
| The role-granting condition limits which role and identity type, not where | Limit scope too, with separate subscriptions | Built |
| Public endpoints on state and backup storage; the database allows any Azure service | Private endpoints, which need self-hosted build machines | Built |
| The storage public network access policy only reports. Deny would block every lab storage account as built | Private endpoints first, then deny | Built |
| Only successful changes alert; failed attempts stay in the log store | Alert on failed attempts too | Built |
| The state group delete lock was added by hand late (28 December), not from the start | Lock it from the start, in code | Built by hand |
| Backup soft delete and vault lock off so teardown can finish | Both on | Designed |
| Restore of a disk not yet tested; one file data role granted by hand | Regular restore tests; access through reviewed groups | Disk designed; role built |
| Lab plan identities that read app settings can see any value kept there | Keep read access apart from settings that could hold secrets | Built |
| Backup test machine reaches Azure through its own NAT gateway, filtered to AzureCloud on TCP 443 | Route through a central hub firewall with tighter filtering and flow logs | Designed |

## Questions to expect
- **Can your pipeline give itself more access?** Yes, within the allowed list, because the condition does not limit where. Review and approval stop it; a company would separate subscriptions.
- **Why public endpoints in a health story?** The build machines change address and private links need my own machines. Sign-in is by identity. A company would use private endpoints.
- **Why is backup deletion protection off?** So a test vault can be removed the same day. With real records it stays on.
