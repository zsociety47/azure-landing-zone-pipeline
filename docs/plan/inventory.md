# Inventory tracker plan

Status: proven 26 December and torn down. The first destroy run failed while purging the Azure AI (artificial intelligence) account, which was then purged by hand. `rg-inventory-zeon01` holds the four identities. Teardown verify passed 5 of 5 on 28 December (run 52336271696). Smart Detection was removed by hand on 26 December; automatic cleanup of it is not proven.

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
- Tiers: free web app (F1) and Basic SQL database, about $0.16 a day while the lab is up (Azure public prices, West US 3, 26 December: F1 $0, SQL Basic $0.161 a day).
- Region: the SQL server, SQL database, web plan, and web app go in West US 3. Everything else stays in East US with the resource group. East US refused SQL for this subscription (`ProvisioningDisabled`) and had free web app (F1) quota 0. The allowed-locations policy is Audit only, so it will flag the West US 3 resources and will not block them.
- Restock email: a Logic App with the owner's Outlook connection, like the earlier lab emails.

Left out on purpose: private networking, supplier ordering, extra dashboards, Key Vault.

## AI account teardown fix (decided 28 December, not built)

- Teardown stops purging the deleted AI account (`purge_soft_delete_on_destroy = false`). Azure removes it after 48 hours
- Each build adds a short random ending to the account name and its custom subdomain, so a rebuild never waits on the held name
- Check script: `scripts/verify-inventory.py` finds the one AI account in the lab group whose name matches `oai-inventory-zeon01-` plus 4 characters, and fails if there are none or several. It no longer assumes a fixed name
- Solo lab choice: no extra permission for the pipeline. A company would keep deletes recoverable and have a person approve any permanent purge
- To check: deleted accounts may count against the regional account limit for 48 hours (not verified)

## Proof

| You do | Proof |
| --- | --- |
| Record one sale, then send the same sale again | Stock drops once |
| Send a sale that cannot be processed | It lands in the dead-letter queue and the alert arrives |
| Sell more than is in stock, then sell a product that does not exist | Stock does not change and no sale is recorded in Azure SQL |
| Open the app signed out | Sign-in page; `/health` still answers |
| Load 30 days of made-up sales and run the daily email | Advice matches the numbers in the database |
| Tear the lab down | Verify script passes |

Every apply also gets a verify script.

### Results, 26 December

- Resource list: [inventory-01-resources.png](../screenshots/inventory-01-resources.png)
- App table: [inventory-02-app.png](../screenshots/inventory-02-app.png). Test bandages 7/3, gauze 30/10, gloves 50/15, tape 15/20.
- Signed out: [inventory-03-signed-out.txt](../screenshots/inventory-03-signed-out.txt). The page redirects to Microsoft sign-in. `/health` returns 200.
- Sales: [inventory-04-sales.txt](../screenshots/inventory-04-sales.txt). `proof-duplicate-1` applied, then duplicate. Oversell and unknown product both failed.
- Queue: [inventory-05-dead-letter.png](../screenshots/inventory-05-dead-letter.png). `sbq-sales` has 0 active messages and 2 dead-lettered messages.
- Alert email: [inventory-06-alert-email.png](../screenshots/inventory-06-alert-email.png). `alert-inventory-deadletter` Fired at 3:32 PM Eastern.
- Restock email: [inventory-07-restock-email.png](../screenshots/inventory-07-restock-email.png). 32 sales. Only tape is below minimum. Gmail showed its "couldn't verify" warning. The email lists product numbers, not names.
- Logic App: [inventory-08-logic-run.png](../screenshots/inventory-08-logic-run.png). `logic-inventory` run at 3:46:04 PM succeeded. The run was not opened.
- Verify: [inventory-09-verify.txt](../screenshots/inventory-09-verify.txt). 25 of 25 checks passed.
- Teardown, 26 December: resources removed, state check pending. Destroy run failed on the AI account purge. The four identities remain. Smart Detection was removed by hand. Automatic Smart Detection cleanup is not proven. The Mac verify passed checks 01, 02, 03 and 05. Check 04 failed because this login cannot read the state blob, so the blob is not proven missing. The uptime monitor step was not done.
- Teardown check, 28 December: a destroy run with nothing left to delete (0 added, 0 changed, 0 destroyed) passed verify checks 01 to 05 as the pipeline identity.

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
