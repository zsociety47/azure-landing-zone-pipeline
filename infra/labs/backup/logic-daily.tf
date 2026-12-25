# logic-backup-daily runs as uami-backup. The Outlook connection id is built, never read.
# Recurrence: 8:00 AM Eastern Standard Time.
# A failed query fails the run and sends no email.

resource "azurerm_logic_app_workflow" "daily" {
  name                = "logic-backup-daily"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.backup.id]
  }

  workflow_parameters = {
    "$connections" = jsonencode({
      defaultValue = {}
      type         = "Object"
    })
  }

  parameters = {
    "$connections" = jsonencode({
      (var.outlook_connection_name) = {
        connectionId   = local.outlook_connection_id
        connectionName = var.outlook_connection_name
        id             = local.outlook_managed_api_id
      }
    })
  }
}

resource "azurerm_logic_app_trigger_recurrence" "daily" {
  name         = "Every_day_at_8"
  logic_app_id = azurerm_logic_app_workflow.daily.id
  frequency    = "Day"
  interval     = 1
  time_zone    = "Eastern Standard Time"

  schedule {
    at_these_hours   = [8]
    at_these_minutes = [0]
  }
}

# The query API needs the workspace GUID (customerId). Plan identities
# cannot read rg-platform-zeon01, so this reads it at run time.
# Log Analytics Data Reader includes Microsoft.OperationalInsights/workspaces/read.
resource "azurerm_logic_app_action_custom" "read_workspace" {
  name         = "Read_workspace"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "GET"
      uri    = "https://management.azure.com/subscriptions/@{${local.subscription_from_workflow}}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}?api-version=2026-03-01"
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://management.azure.com/"
        identity = data.azurerm_user_assigned_identity.backup.id
      }
    }
    runAfter = {}
  })
}

# Logs query API host and audience: this tenant needs the .io host.
# POST https://api.loganalytics.io/v1/workspaces/{workspaceId}/query
resource "azurerm_logic_app_action_custom" "query_uploads" {
  name         = "Query_uploads"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.read_workspace,
  ]

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "POST"
      uri    = "https://api.loganalytics.io/v1/workspaces/@{body('Read_workspace')?['properties']?['customerId']}/query"
      headers = {
        "Content-Type" = "application/json"
      }
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://api.loganalytics.io"
        identity = data.azurerm_user_assigned_identity.backup.id
      }
      body = {
        query = local.uploads_query
      }
    }
    runAfter = {
      Read_workspace = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "send_daily_email" {
  name         = "Send_daily_email"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.query_uploads,
  ]

  body = jsonencode({
    type = "ApiConnection"
    inputs = {
      host = {
        connection = {
          name = "@parameters('$connections')['${var.outlook_connection_name}']['connectionId']"
        }
      }
      method = "post"
      path   = "/v2/Mail"
      body = {
        To         = var.alert_email
        Subject    = "Daily backup uploads from logic-backup-daily"
        Importance = "Normal"
        Body = join("", [
          "<p>Daily backup uploads from logic-backup-daily</p>",
          "<p>Successful uploads in the last 24 hours: @{body('Query_uploads')?['tables']?[0]?['rows']?[0]?[0]}</p>",
          "<p>documents/: @{body('Query_uploads')?['tables']?[0]?['rows']?[0]?[1]}</p>",
          "<p>database-exports/: @{body('Query_uploads')?['tables']?[0]?['rows']?[0]?[2]}</p>",
          "<p>application-files/: @{body('Query_uploads')?['tables']?[0]?['rows']?[0]?[3]}</p>",
          "<p>Last upload: @{if(empty(body('Query_uploads')?['tables']?[0]?['rows']?[0]?[4]), 'none', body('Query_uploads')?['tables']?[0]?['rows']?[0]?[4])}</p>",
          "<p>Logs can lag a few minutes. Zero means no successful upload was logged.</p>",
          "<p>as of @{convertTimeZone(utcNow(), 'UTC', 'Eastern Standard Time', 'MMM d, h:mm tt')}</p>",
        ])
      }
    }
    runAfter = {
      Query_uploads = ["Succeeded"]
    }
  })
}
