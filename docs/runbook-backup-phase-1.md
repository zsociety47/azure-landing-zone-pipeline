# Backup phase 1 recovery runbook

One page. Made-up files only. Restore by copying an earlier version over the current file. Soft delete keeps deleted files for 30 days; this runbook does not undelete.

A version close to 365 days old has little protection. Azure counts version age from when that version was written, and the lifecycle rule deletes old versions at 365 days.

## Before the first upload

1. Grant Storage Blob Data Contributor by hand, on `stbackupzeon01` only, to the signed-in operator.

```bash
resource_group_name=rg-backup-zeon01
storage_account_name=stbackupzeon01
assignee_object_id="$(az ad signed-in-user show --query id --output tsv)"
storage_account_id="$(az storage account show --resource-group "$resource_group_name" --name "$storage_account_name" --query id --output tsv)"
az role assignment create \
  --assignee-object-id "$assignee_object_id" \
  --assignee-principal-type User \
  --role "Storage Blob Data Contributor" \
  --scope "$storage_account_id"
```

2. Confirm the log link is still off (`lab_storage_log_links` empty) until the first apply has finished.

## After the first apply

1. In a second pull request, set `lab_storage_log_links` to `["backup/stbackupzeon01"]` and apply the management root.
2. Run `python3 scripts/upload-backup.py`.
3. Run `python3 scripts/verify-backup.py`.

## Overwrite restore

1. Overwrite one file, for example `documents/sample-1.txt`.
2. List versions: `az storage blob list --account-name stbackupzeon01 --container-name files --prefix documents/sample-1.txt --include v --auth-mode login`.
3. Copy the earlier version over the current blob with identity sign-in (`az storage blob copy start` from the version URL, or download that version and upload it with `--overwrite`).
4. Run `python3 scripts/verify-backup-restore.py`. Expect 9 of 9 fingerprints within one hour.

## Delete restore

1. Delete one file, for example `database-exports/sample-1.txt`.
2. Copy the earlier version back to the same name. Do not use undelete.
3. Run `python3 scripts/verify-backup-restore.py` again. Expect 9 of 9.

## Key sign-in

Try one read with `--auth-mode key`. It must be refused. Identity sign-in must still work.

## Before teardown

1. Remove the by-hand Storage Blob Data Contributor assignment from `stbackupzeon01`.

```bash
resource_group_name=rg-backup-zeon01
storage_account_name=stbackupzeon01
assignee_object_id="$(az ad signed-in-user show --query id --output tsv)"
storage_account_id="$(az storage account show --resource-group "$resource_group_name" --name "$storage_account_name" --query id --output tsv)"
az role assignment delete \
  --assignee "$assignee_object_id" \
  --role "Storage Blob Data Contributor" \
  --scope "$storage_account_id"
```

2. In a pull request, set `lab_storage_log_links` back to `[]` and apply the management root. The diagnostic setting must be gone before teardown.
3. Then run lab teardown. `scripts/verify-teardown.py backup` fails if the storage account, a `backup/` log-link entry, the diagnostic setting, or the by-hand role is still there.
