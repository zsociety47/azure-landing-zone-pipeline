# expires-on comes from the lab list, so it is not typed twice.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.backup.expires_on
  }

  storage_account_name = "stbackup${var.name_suffix}"
  container_name       = "files"

  # logic-backup-daily has no alert body. The workflow id holds the subscription.
  subscription_from_workflow = "split(workflow()?['id'], '/')[2]"

  # Successful writes in the last 24 hours. StatusCode is a string.
  # print always returns one row, so a quiet day still has totals of 0.
  # ObjectKey can include quotes. Prefixes are documents/,
  # database-exports/, and application-files/.
  uploads_query = <<-QUERY
    let logs =
        StorageBlobLogs
        | where TimeGenerated > ago(24h)
        | where toint(StatusCode) >= 200 and toint(StatusCode) < 300
        | where OperationName in ("PutBlob", "PutBlockList")
        | extend BlobPath = trim(@'"', ObjectKey);
    print Total = toscalar(logs | count),
          Documents = toscalar(logs | where BlobPath has "documents/" | count),
          DatabaseExports = toscalar(logs | where BlobPath has "database-exports/" | count),
          ApplicationFiles = toscalar(logs | where BlobPath has "application-files/" | count),
          LastUpload = tostring(toscalar(logs | summarize max(TimeGenerated)))
  QUERY

  # Empty StorageBlobLogs still yields Uploads = 0, so the alert can fire
  # when there is no data. Scoped to the storage account, not the workspace.
  uploads_stopped_query = <<-QUERY
    print Uploads = toscalar(
        StorageBlobLogs
        | where TimeGenerated > ago(24h)
        | where toint(StatusCode) >= 200 and toint(StatusCode) < 300
        | where OperationName in ("PutBlob", "PutBlockList")
        | summarize count()
    )
    | where Uploads == 0
  QUERY
}
