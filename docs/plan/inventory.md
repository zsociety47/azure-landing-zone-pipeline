# Inventory tracker plan

Status: approved 26 December. Nothing is built.

## Claim

A sale lowers stock exactly once, even if it is sent twice. A sale that fails is not lost, and it raises an alert.

## How it fits together

```mermaid
flowchart LR
  you([Owner]) -->|Microsoft sign-in| web[Web app<br/>App Service]
  monitor[Uptime monitor] -->|/health, no sign-in| web
  web -->|reads stock, products,<br/>shipments, minimums| db[(Azure SQL Database)]
  web -->|a sale| queue[[Service Bus queue]]
  queue --> fn[Stock function<br/>Python 3.13]
  fn -->|lower stock once| db
  queue -.->|sale fails repeatedly| dead[[Dead-letter queue]] -.-> alert[Alert]
  timer[Daily timer] --> fn
  fn -->|sales and stock| ai[GPT-5.4 mini]
  ai --> mail[Restock email]
```

Short terms: SQL is Structured Query Language; AI is artificial intelligence.

## Pieces

| Piece | What it does |
| --- | --- |
| Web app (App Service) | See stock, add a product, record a sale, log a shipment, set a minimum level |
| Azure SQL Database | Holds products, stock and sales |
| Service Bus queue (basic tier) | Carries each sale |
| Stock function (Flex plan) | Lowers stock; runs the daily restock email |
| Azure AI model (GPT-5.4 mini) | Writes the restock advice |

Each sale carries its own ID. The database accepts an ID only once, so a repeat changes nothing. The basic queue tier does not remove duplicates itself.

## Decided (26 December)

- Code lives under `infra/labs/inventory`.
- Database sign-in: a dedicated pipeline identity is the server's Microsoft Entra admin. After each apply it gives the web app and the function read and write access only. Only the approved apply job on `main` can use it.
- Database network: the firewall allows Azure services. Accepted risk: any Azure resource can reach the server, so password sign-in stays off.
- Runtime identity: the web app and the function both run as `uami-inventory`, like the other labs (proposed with the platform change).
- AI model: GPT-5.4 mini, data zone deployment. Nano was planned, but its quota was zero in East US on 26 December.
- Web app: built-in Microsoft Entra sign-in, owner only. `/health` stays open. The owner registers the app once by hand. No stored secret.
- Tiers: free web app (F1) and Basic SQL database, about $0.16 a day while the lab is up (Azure public prices, East US, 26 December).
- Restock email: a Logic App with the owner's Outlook connection, like the earlier lab emails.

Left out on purpose: private networking, supplier ordering, extra dashboards, Key Vault.

## Proof

| You do | Proof |
| --- | --- |
| Record one sale, then send the same sale again | Stock drops once |
| Send a sale that cannot be processed | It lands in the dead-letter queue and the alert arrives |
| Open the app signed out | Sign-in page; `/health` still answers |
| Load 30 days of made-up sales and run the daily email | Advice matches the numbers in the database |
| Tear the lab down | Verify script passes |

Every apply also gets a verify script.

## Order

1. Platform change: database admin identity, queue and AI permissions, switching on the Azure services (check AI quota right after).
2. Lab: database, queue, function, web app.
3. Verify, proof, screenshots, teardown when the owner says.
4. Add `/health` to the uptime monitor; remove it before this lab is destroyed.

## To check while building

- The pipeline can create the database users without a tenant-wide directory role, and which identity ID the database expects.
- The temporary firewall opening for the pipeline is removed even when a run fails.
- Sign-in works with no secret, and Terraform can set the `/health` exception.
- The free web app tier supports the sign-in and is enough for this lab; queue, function and alert costs.
