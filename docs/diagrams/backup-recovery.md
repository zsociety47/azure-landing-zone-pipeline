# Can we get the records back?

**Scenario:** a regional health system has bought a group of outpatient clinics. Their servers are old and their security is unknown. Leadership wants them in Azure without exposing patient records or losing control of the bill.

Made-up company and sample data only. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind.

The backup idea in everyday words. The file part is built and proven; the disk part is not built yet.

## The idea

```mermaid
flowchart LR
a["Important records"] --> b["Keep a safe copy"] --> c["Changed or deleted"] --> d["Bring the good copy back"]
```

## How we know it worked

```mermaid
flowchart LR
a["Take a fingerprint of the records"] --> b["Take another after getting them back"] --> c["They match: same records"]
```

## Our test

```mermaid
flowchart LR
a["Change a file on a small temporary computer, then rewind it"] --> b["Delete the records, then bring them back"]
```

