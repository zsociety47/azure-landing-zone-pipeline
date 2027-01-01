# The story: how I built it, and how I would build it for a business

Made-up data. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind; no compliance claim.

**Business problem:** a health system is buying clinics and moving them into Azure. Each new system needs safe sign-in, cost control, monitoring, private networking and a way to get data back.

## Plain language

```mermaid
flowchart TB
  subgraph B["How I built it"]
    b1["One person, paying the bill"] --> b2["Shared basics set up once"] --> b3["One lab per problem"] --> b4["Switched off after proof"]
  end
  subgraph C["For a business"]
    c1["Platform team and app teams"] --> c2["A shared core every app uses"] --> c3["Each app in its own space"] --> c4["Always running, someone on call"]
  end
```

## Technical view

```mermaid
flowchart TB
  subgraph B["As built: one subscription"]
    t1["Terraform, GitHub Actions, OIDC (OpenID Connect)<br/>I approve my own runs"] --> t2["Central logs, budget, policy<br/>resource group and identity per lab"] --> t3["Hub and two spokes in one lab group<br/>Basic firewall, on only for proof"] --> t4["Small tiers, one region<br/>some public endpoints, identity sign-in"]
  end
  subgraph C["Target: many subscriptions"]
    u1["Same pipeline pattern<br/>second approver, self-hosted runners"] --> u2["Management groups and policy<br/>a subscription per application"] --> u3["Shared hub, connectivity subscription<br/>Standard or Premium firewall, always on"] --> u4["Zone redundancy, cross-region copies<br/>private endpoints"]
  end
```

## Lab by lab

| Lab | Problem | What I built and how it solves it | Proof | Corner cut, and why | For a business |
| --- | --- | --- | --- | --- | --- |
| Platform | Shared pieces re-created each time | Logs, budget and alerts once; a group and identity per lab | Lab checks; policy refusing an untagged group | One subscription and self-approval: I work alone | Management groups, a subscription per application |
| Cost dashboard | A budget alert does not say where money goes | Email of top services and changes, plus a dashboard; totals matched a cost query | Daily emails; totals matched a cost query | Personal email connection: no company mail | Cost by team, each owning its budget |
| Uptime monitor | Staff should know before a patient calls | Five-minute check; alerts for page down and checks stopped | Alerts fired; teardown screenshots | Throwaway test page; extra web test on lab days only, for cost | Several regions, on-call tool |
| Inventory tracker | A repeated sale must count once; a failed sale must not vanish | Queue, single stock change, failed sales set aside with an alert | Screenshots; teardown check passed | Small tiers, one region, database open to Azure services, for cost | Zone-redundant tiers, private networking, web application firewall |
| Network | Wings must be separated, outbound traffic controlled | Hub and spokes through a firewall; wing-to-wing and blocked-site tests passed; private records store | 26 of 26 checks, 3 of 3 tests; torn down 31 December | Basic firewall on only for tests, one resource group, for cost | Always-on shared hub, stronger firewall, traffic alerts |
| File backup | Overwritten or deleted records must come back | Versions restored and checked by fingerprint; daily report; alert when uploads stop | Restore tests, daily email, uploads-stopped alert | Public address with identity sign-in; one role granted by hand | Required by policy, deletion protection, cross-region copies |
| Disk restore | A damaged disk must be replaced with a good copy | Hourly backup, restore, swap, check fingerprints | Proven on 31 December. Made-up files. One restore covered both the overwrite and the delete. The restore job took 3.72 minutes (not the full recovery time). Failure email and vault logs stay designed, not proven | Deletion protection off so the test vault can be removed | Every important machine, central firewall, restore drills |

Another cloud is a later option: the design, decisions and checks carry over; the code would be rewritten for that provider's services.
