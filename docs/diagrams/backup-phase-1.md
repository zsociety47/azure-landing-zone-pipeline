# Backup lab phase 1: architecture

**Status, 31 December 2026:** built and proven; still running. Made-up data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

## In everyday words

```mermaid
flowchart TB
a["You put made-up clinic records in a locked online filing cabinet"] --> b["The cabinet keeps earlier copies, and a spare in a second region"]
b --> c["You change or delete a record on purpose"]
c --> d["You follow a one-page guide and bring the earlier copy back"]
d --> e["Fingerprints match: it is the same record"]
b --> f["A morning email says what arrived"]
b --> g["A warning arrives if nothing new shows up for a day"]
```

## Technical

```mermaid
flowchart TB
you["Upload script, run by hand<br/>Microsoft Entra ID sign-in, role granted by hand"]
subgraph LAB["rg-backup-zeon01 (the lab)"]
  st[("Storage account, shared keys off, GRS<br/>1 container: documents/, database-exports/, application-files/<br/>versioning, soft delete 30 days<br/>cool 30, archive 90, delete 365, old versions 365")]
  la["Logic App, daily 8 AM Eastern<br/>runs as uami-backup"]
  q["Log search alert: no uploads in 24 hours"]
  fail["Metric alert: Logic App run failed"]
end
subgraph PLAT["Platform"]
  law[("log-platform-zeon01")]
  mail["Outlook connection"]
  ag["ag-platform-zeon01"]
end
you --> st
st -->|"diagnostic setting, made by the platform management code"| law
la -->|queries| law
la -->|sends through| mail
q -->|emails| ag
fail -->|emails| ag
q -->|"reads this account's logs only"| st
```

GRS means geo-redundant storage: a copy in a second region.

Delivery: Terraform through GitHub Actions with OpenID Connect (OIDC), approval before plan and before apply.

The uploads-stopped alert is scoped to the storage account, so no identity gets a new permission. Not yet tested: creating it before any logs exist, and firing when there are none.

The diagnostic setting comes from the platform's management code, behind a switch that is off by default: on after the lab's first apply, off before teardown.
