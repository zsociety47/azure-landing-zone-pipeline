# Uptime monitor runbook

One page. Made-up page only. These steps are written here and are not run until the uptime monitor is applied and Zeon says yes.

The test page lives on `stuptimepagezeon01`. The function and its host storage stay separate.

## After the first apply

1. Grant Storage Blob Data Contributor by hand, on `stuptimepagezeon01` only, to the signed-in operator.

```bash
resource_group_name=rg-uptime-zeon01
storage_account_name=stuptimepagezeon01
assignee_object_id="$(az ad signed-in-user show --query id --output tsv)"
storage_account_id="$(az storage account show --resource-group "$resource_group_name" --name "$storage_account_name" --query id --output tsv)"
az role assignment create \
  --assignee-object-id "$assignee_object_id" \
  --assignee-principal-type User \
  --role "Storage Blob Data Contributor" \
  --scope "$storage_account_id"
```

2. Upload the page.

```bash
az storage blob upload \
  --account-name stuptimepagezeon01 \
  --container-name '$web' \
  --name index.html \
  --file infra/labs/uptime/site/index.html \
  --auth-mode login \
  --overwrite
```

3. Run `python3 scripts/verify-uptime.py`.

4. Prove each alert query runs against Application Insights. These commands are not run until the monitor is applied.

```bash
az monitor app-insights query \
  --app appi-uptime-zeon01 \
  --resource-group rg-uptime-zeon01 \
  --offset 10m \
  --analytics-query 'traces | where timestamp > ago(10m) | where message startswith "UPTIME_CHECK " | extend payload = parse_json(trim_start("UPTIME_CHECK ", message)) | where tobool(payload.ok) == false | project timestamp, target = tostring(payload.target), reason = tostring(payload.reason), status = toint(payload.status)'

az monitor app-insights query \
  --app appi-uptime-zeon01 \
  --resource-group rg-uptime-zeon01 \
  --offset 15m \
  --analytics-query 'print Checks = toscalar(traces | where timestamp > ago(15m) | where message startswith "UPTIME_CHECK " | summarize count()) | where Checks == 0'
```

A query that fails to run is a stop. After a healthy check, the page-down query should return 0 rows. The checks-stopped query should return 0 rows once check lines have arrived, and 1 row while no check lines have arrived.

## Plan identity and publishing passwords

The plan identity has Reader, which cannot list function app settings. After the platform and labs applies, check that `id-plan-uptime` and `id-teardown` hold `Lab App Settings Read (zeon01)` on `rg-uptime-zeon01` only. That role has one action: `Microsoft.Web/sites/config/list/action`. If either assignment is missing, the next plan or teardown plan can fail on the function app settings read.

After the uptime apply, check the Source Control Manager (SCM) publishing policy on `func-uptime-zeon01`. If `allow` is false, password sign-in is off. If `allow` is true, password sign-in is still on. `scripts/publish-uptime.py` uses `az functionapp deployment source config-zip`, which Microsoft documents as falling back to Microsoft Entra sign-in when basic authentication is disabled. The script does not read publishing credentials.

After a successful apply, the `lab` workflow runs a second plan as the plan identity. Remaining changes fail that job and print addresses only.

## If publish fails on host key

Cause: the function app can receive app settings named `AzureWebJobsStorage` and `DEPLOYMENT_STORAGE_CONNECTION_STRING` with an empty account key. Shared keys are off, so the host cannot fetch keys, and blob sign-in fails. The identity settings named `AzureWebJobsStorage__accountName`, `AzureWebJobsStorage__clientId`, `AzureWebJobsStorage__credential`, and `AzureWebJobsStorage__blobServiceUri` stay.

`scripts/publish-uptime.py` deletes only the exact names `AzureWebJobsStorage` and `DEPLOYMENT_STORAGE_CONNECTION_STRING`, confirms by name that both are gone, then runs the zip deploy. It never prints setting values. After publish it syncs triggers, lists the names again, and stops if either name came back. If either setting is still present before publish, publish stops.

## Break the page

Overwrite `index.html` with a body that does not contain `Clinic status: open`. Note the time. Expect the page-down email and text. Restore the original file from `infra/labs/uptime/site/index.html`.

## Stop the checks

Stop `func-uptime-zeon01`. After 15 minutes the checks-stopped alert should arrive. Start the function again.

## Before teardown

1. Remove the by-hand Storage Blob Data Contributor assignment from `stuptimepagezeon01`.

```bash
resource_group_name=rg-uptime-zeon01
storage_account_name=stuptimepagezeon01
assignee_object_id="$(az ad signed-in-user show --query id --output tsv)"
storage_account_id="$(az storage account show --resource-group "$resource_group_name" --name "$storage_account_name" --query id --output tsv)"
az role assignment delete \
  --assignee "$assignee_object_id" \
  --role "Storage Blob Data Contributor" \
  --scope "$storage_account_id"
```

2. Then run teardown for `uptime`.
