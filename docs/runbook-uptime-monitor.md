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
