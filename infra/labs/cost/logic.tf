# logic-cost runs as uami-cost. The Outlook connection id is built, never read.
# The HTTP trigger callback URL stays in this state. It is not written here.

resource "azurerm_logic_app_workflow" "cost" {
  name                = "logic-cost"
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.cost.id]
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

resource "azurerm_logic_app_trigger_http_request" "budget_alert" {
  name         = "When_a_HTTP_request_is_received"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  schema = jsonencode({
    type = "object"
  })
}

# Cost Management query for this month, grouped by service, highest cost first.
# The subscription id comes from the alert body at run time. It is not written here.
resource "azurerm_logic_app_action_custom" "query_cost" {
  name         = "Query_cost"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "POST"
      uri    = "https://management.azure.com/subscriptions/@{${local.subscription_from_alert}}/providers/Microsoft.CostManagement/query?api-version=2023-03-01"
      headers = {
        "Content-Type" = "application/json"
      }
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://management.azure.com/"
        identity = data.azurerm_user_assigned_identity.cost.id
      }
      body = {
        type      = "ActualCost"
        timeframe = "MonthToDate"
        dataset = {
          granularity = "None"
          aggregation = {
            totalCost = {
              name     = "Cost"
              function = "Sum"
            }
          }
          grouping = [
            {
              type = "Dimension"
              name = "ServiceName"
            }
          ]
          sorting = [
            {
              direction = "descending"
              name      = "Cost"
            }
          ]
        }
      }
    }
    runAfter = {}
  })
}

# The query API needs the workspace GUID (customerId). Plan identities
# cannot read rg-platform-zeon01, so this reads it at run time.
# Log Analytics Data Reader includes Microsoft.OperationalInsights/workspaces/read.
# Workspace GET: https://learn.microsoft.com/en-us/rest/api/loganalytics/workspaces/get
resource "azurerm_logic_app_action_custom" "read_workspace" {
  name         = "Read_workspace"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "GET"
      uri    = "https://management.azure.com/subscriptions/@{${local.subscription_from_alert}}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}?api-version=2026-03-01"
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://management.azure.com/"
        identity = data.azurerm_user_assigned_identity.cost.id
      }
    }
    runAfter = {}
  })
}

# Logs query API, current public host and audience:
# https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/access-api
# https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/overview
# POST https://api.loganalytics.azure.com/v1/workspaces/{workspaceId}/query
# Token audience: https://api.loganalytics.azure.com
# api.loganalytics.io is still supported. An earlier cost dashboard in this
# portfolio got AADSTS500011 with the azure.com audience; that is not proven
# here. If the first run fails that way, switch host and audience together.
resource "azurerm_logic_app_action_custom" "query_changes" {
  name         = "Query_changes"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.read_workspace,
  ]

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "POST"
      uri    = "https://api.loganalytics.azure.com/v1/workspaces/@{body('Read_workspace')?['properties']?['customerId']}/query"
      headers = {
        "Content-Type" = "application/json"
      }
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://api.loganalytics.azure.com"
        identity = data.azurerm_user_assigned_identity.cost.id
      }
      body = {
        query = local.changes_query
      }
    }
    runAfter = {
      Read_workspace = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "send_email" {
  name         = "Send_an_email_(V2)"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.query_cost,
    azurerm_logic_app_action_custom.query_changes,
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
        Subject    = "Cost alert from logic-cost"
        Importance = "Normal"
        Body = join("", [
          "<p>Top five services by cost, month to date.</p>",
          "<pre>",
          local.cost_text,
          "</pre>",
          "<p>Cost data can lag up to a day.</p>",
          "<p>Successful writes and deletes since the 1st. Logs can lag a few minutes.</p>",
          "<pre>",
          local.changes_text,
          "</pre>",
          "<p>as of @{utcNow()}</p>",
        ])
      }
    }
    # Zeon, 24 Dec: wait until both queries succeed. If the log query
    # fails, the run fails and the failed-run alert fires. No email.
    runAfter = {
      Query_cost    = ["Succeeded"]
      Query_changes = ["Succeeded"]
    }
  })
}
