# Inventory tracker

A sale lowers stock exactly once, even if it is sent twice. A sale that fails is not lost, and it raises an alert.

This folder is the inventory root. Names use `zeon01`. A later operator replaces that slot only. The SQL server is `sql-inventory-zeon02`, because the failed East US create still holds `sql-inventory-zeon01`. The SQL server, SQL database, web plan, and web app use `data_location` (default West US 3). The function, storage, Service Bus, AI, Logic App, Application Insights, and alert stay in the resource group region (East US).

## Run this as yourself

| Open | Replace |
| --- | --- |
| [variables.tf](variables.tf) | `name_suffix` (`zeon01` → your short name and number). `data_location` only if you need a different SQL and web region |
| [locals.tf](locals.tf) | storage, app, queue, and OpenAI names that end in `zeon01`. SQL server is `sql-inventory-zeon02` |
| [backend.tf](backend.tf) | state account and container names that include `zeon01` |
| [../../environments/labs/labs.auto.tfvars.json](../../environments/labs/labs.auto.tfvars.json) | nothing in the inventory entry except a later expiry date |

## One-time app registration

The web app uses built-in Microsoft Entra sign-in. There is no client secret.

1. In Microsoft Entra ID, register an application named `app-inventory-zeon01`.
2. Set the redirect URI to `https://app-inventory-zeon01.azurewebsites.net/.auth/login/aad/callback`.
3. Turn on **Assignment required**. Assign only the owner. Under Authentication, turn on **ID tokens**. Grant tenant-wide admin consent for `openid`, `profile` and `email`, because apps that require assignment do not allow user consent.
4. Add a federated credential that trusts `uami-inventory`. Use the **Managed Identity** scenario.
   - Issuer: `https://login.microsoftonline.com/<tenant>/v2.0`. Use the tenant issuer from the app registration. Do not write the tenant id in this repository.
   - Subject: the object id of `uami-inventory`. Look it up in the portal. Do not write it here.
   - Audience: `api://AzureADTokenExchange`.
5. Store the application (client) id as the GitHub secret `WEB_APP_CLIENT_ID` on `lab-plan-inventory`, `lab-apply-inventory`, and `lab-teardown`. Do not write the id in this repository.

Terraform sets the application setting `OVERRIDE_USE_MI_FIC_ASSERTION_CLIENTID` to the client id of `uami-inventory`, and sets the sign-in **Client secret setting name** to that same setting. Token store stays on. `/health` is excluded from sign-in. The teardown job uses the GitHub environment named `lab-teardown`.

## Apply order

The plan identity can read this lab's state container. It cannot create the empty state file.

1. Once, before the first `lab.yml` run: grant the signed-in operator Storage Blob Data Contributor on the `lab-inventory` container only. From this folder, run `terraform init`. That writes the empty state file. Remove the temporary role.
2. Apply this root.
3. Run `scripts/setup-inventory-db.py` (firewall add, SQL, firewall remove).
4. Run `scripts/publish-inventory.py`.
5. Run `scripts/verify-inventory.py`.

The pipeline does steps 2 to 4 on the approved apply job only. Step 1 is a one-time laptop step.

## Checks

`scripts/verify-inventory.py` is read only. It checks that the SQL server and web app are in West US 3. After teardown, `scripts/verify-teardown.py inventory` checks that only the vended identities remain.
