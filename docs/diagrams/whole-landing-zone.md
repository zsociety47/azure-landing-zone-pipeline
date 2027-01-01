# How the labs fit one landing zone

Target view: where each lab's idea would sit in a company. Today the labs share one subscription and are built and torn down one at a time; they are not all wired together. Made-up health data.

```mermaid
flowchart TB
  subgraph P["Platform: run once for everyone"]
    id["Identity and pipelines"]
    gov["Policy, budget, cost dashboard"]
    mon["Central logs, alerts, uptime checks"]
    hub["Network hub and firewall"]
  end
  subgraph A["Application landing zones"]
    inv["Inventory tracker (the application)"]
    wing["Network wings (spokes)"]
  end
  subgraph R["Protection for each application's data"]
    b1["File backup (phase one)"]
    b2["Disk restore (phase two, proven 31 December)"]
  end
  P --> A
  R --> A
```

A company would give each application its own subscription and would keep the hub in the platform layer, not inside a lab.

## Two ways to tell the story

| Topic | How I built it (keep cost down, prove each idea) | How I would build it for a business |
| --- | --- | --- |
| Separation | One subscription; a resource group and identity per lab | A subscription per application, under management groups |
| Network | Hub inside the network lab, firewall switched on only to test | A shared, always-on hub owned by the platform team |
| Lifetime | Labs torn down after proof; the platform stays | Applications stay running, with test and production copies |
| Monitoring | Each lab proves its own alerts | One central view with on-call routing |
| Protection | File backup and disk restore proven on their own | Backup required by policy for every application, with scheduled restore tests |

Another cloud: the design and the reasoning carry over. The Terraform resources are Azure-specific, so they would be rewritten.
