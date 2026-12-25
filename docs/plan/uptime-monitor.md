# Uptime monitor: one-page plan

Status, 25 December 2026: designed, not built. The platform has already made the lab's resource group and identity.

**Claim:** when the patient site goes down, staff hear about it from the monitor before a patient calls.

```mermaid
flowchart LR
T["Timer, every 5 minutes"] --> F["Python 3.13 function<br/>(Flex Consumption)"]
F -->|check status and page text| P["Throwaway test page"]
F -->|result of each check| L["Logs"]
W["Azure web test<br/>(lab days only)"] --> P
L --> A1["Alert: page is down"]
L --> A2["Alert: checks stopped"]
A1 --> G["Action group<br/>email and text"]
A2 --> G
W --> G
F -. later .-> I["Inventory app health address"]
```

## What gets built
- A function that checks a list of addresses from settings. Adding a target needs no code change, and each alert names the target.
- A stricter check: the right status code **and** expected words on the page.
- Check logs go to the shared platform workspace. Alerts read only this monitor's own logs, and the access granted for this is the narrowest that works.
- Sign-in by identity only. No stored keys.
- The test page is a static website on its own storage account, separate from the checker.
- The operator gets a data role on that one account, granted by hand, to break and restore the page. It is removed before teardown.
- Email and text alerts. The phone number is passed as a secret and never written in the repository.

## What the operator does, and the proof
| Action | Proof | Video clip |
|---|---|---|
| Break the page on purpose and note the time | Email and text arrive; measured minutes from break to alert | "It caught it" |
| Restore the page | Checks pass again; alert resolves | "Back up" |
| Stop the function | The checks-stopped alert arrives | "Who watches the watcher" |
| Compare with the Azure web test | Which notice arrived first | "Built-in against my own" |

**Needs days?** No, one session should be enough (assumed).

## Later, with the inventory tracker
- Add the app's health address as a second target. That address should check the database and the queue, not only the home page.
- Before destroying the inventory lab, remove its target so the monitor does not raise false alerts.
- Choose the database tier with this in mind: a check every 5 minutes may keep a pause-when-idle database awake and raise cost.

## Checks before the build (25 December)
- The Microsoft.App resource provider is registered, and the monitor's identity holds its two roles.
- Static website: the Azure action it needs is in the deploy identity's Contributor role (Microsoft documentation). The first apply proves it.
- Logs: the shared workspace allows access by resource, so alerts can be scoped to the monitor's own Application Insights. The apply proves no extra grant is needed (assumed until then).
- Prices, East US list: web test $0.0005 per run (five locations every 5 minutes is about $0.03 an hour); United States texts are free for the first 100 a month, then $0.00645; a 5-minute log alert rule is $1.50 a month.
- The shared workspace has a 0.1 GB daily cap. If it is reached, checks stop being logged and the checks-stopped alert would fire.

**Teardown:** destroy the lab after the proofs, then confirm its resource group is empty.
