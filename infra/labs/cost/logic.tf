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

# Logs query API host and audience:
# https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/access-api
# https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/overview
# Live test 24 Dec 2026: Query_changes failed with AADSTS500011
# (resource https://api.loganalytics.azure.com not found in the tenant).
# That error proves this tenant needs the .io host and audience together:
# POST https://api.loganalytics.io/v1/workspaces/{workspaceId}/query
# Token audience: https://api.loganalytics.io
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
      uri    = "https://api.loganalytics.io/v1/workspaces/@{body('Read_workspace')?['properties']?['customerId']}/query"
      headers = {
        "Content-Type" = "application/json"
      }
      authentication = {
        type     = "ManagedServiceIdentity"
        audience = "https://api.loganalytics.io"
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

# Built-in Select and Create HTML table. No connector.
# https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-workflow-actions-triggers#select-action
# https://learn.microsoft.com/en-us/azure/logic-apps/logic-apps-perform-data-operations
# Cost Management rows are arrays: Cost, ServiceName, Currency.
resource "azurerm_logic_app_action_custom" "select_cost" {
  name         = "Select_cost"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.query_cost,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from = "@take(body('Query_cost')?['properties']?['rows'], 5)"
      select = {
        Service = "@item()?[1]"
        Cost    = "@if(less(float(item()?[0]), 0.01), if(equals(toUpper(string(item()?[2])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?[2]))), if(equals(toUpper(string(item()?[2])), 'USD'), concat('$', formatNumber(float(item()?[0]), '0.00')), concat(formatNumber(float(item()?[0]), '0.00'), ' ', string(item()?[2]))))"
      }
    }
    runAfter = {
      Query_cost = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "table_cost" {
  name         = "Table_cost"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.select_cost,
  ]

  body = jsonencode({
    type = "Table"
    inputs = {
      format = "HTML"
      from   = "@body('Select_cost')"
      columns = [
        {
          header = "Service"
          value  = "@item()?['Service']"
        },
        {
          header = "Cost"
          value  = "@item()?['Cost']"
        }
      ]
    }
    runAfter = {
      Select_cost = ["Succeeded"]
    }
  })
}

# When uses Eastern Standard Time, the Logic Apps zone name for America/New_York.
# https://learn.microsoft.com/en-us/azure/logic-apps/expression-functions-reference
# Live test 24 Dec 2026: the query API returns Recent as a JSON string,
# not an array. json() parses that string. An empty cell becomes [].
resource "azurerm_logic_app_action_custom" "select_changes" {
  name         = "Select_changes"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.query_changes,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from = "@if(empty(body('Query_changes')?['tables']?[0]?['rows']?[0]?[1]), json('[]'), json(body('Query_changes')?['tables']?[0]?['rows']?[0]?[1]))"
      select = {
        When     = "@convertTimeZone(item()?['time'], 'UTC', 'Eastern Standard Time', 'MMM d, h:mm tt')"
        What     = "@concat(if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'workflows'), 'Logic App', if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'budgets'), 'Budget', if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'actiongroups'), 'Action group', if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'metricalerts'), 'Alert', if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'roleassignments'), 'Permission', split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)]))))), ' ', if(endsWith(toLower(string(item()?['operation'])), '/delete'), 'deleted', 'created or updated'))"
        Resource = "@if(equals(split(toLower(string(item()?['operation'])), '/')[sub(length(split(toLower(string(item()?['operation'])), '/')), 2)], 'roleassignments'), '(role assignment)', string(item()?['resource']))"
      }
    }
    runAfter = {
      Query_changes = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "table_changes" {
  name         = "Table_changes"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.select_changes,
  ]

  body = jsonencode({
    type = "Table"
    inputs = {
      format = "HTML"
      from   = "@body('Select_changes')"
      columns = [
        {
          header = "When (Eastern)"
          value  = "@item()?['When']"
        },
        {
          header = "What changed"
          value  = "@item()?['What']"
        },
        {
          header = "Resource"
          value  = "@item()?['Resource']"
        }
      ]
    }
    runAfter = {
      Select_changes = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "send_email" {
  name         = "Send_an_email_(V2)"
  logic_app_id = azurerm_logic_app_workflow.cost.id

  depends_on = [
    azurerm_logic_app_action_custom.table_cost,
    azurerm_logic_app_action_custom.table_changes,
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
          "<p>Cost alert from logic-cost</p>",
          "<p>Cost this month</p>",
          "@{if(empty(body('Select_cost')), '<p>No cost rows for this month.</p>', body('Table_cost'))}",
          "<p>Cost data can lag up to a day.</p>",
          "<p>Changes since the 1st: @{body('Query_changes')?['tables']?[0]?['rows']?[0]?[0]}</p>",
          "@{if(equals(body('Query_changes')?['tables']?[0]?['rows']?[0]?[0], 0), '<p>No changes recorded</p>', concat('<p>10 most recent</p>', body('Table_changes')))}",
          "<p>Logs can lag a few minutes.</p>",
          "<p>as of @{convertTimeZone(utcNow(), 'UTC', 'Eastern Standard Time', 'MMM d, h:mm tt')}</p>",
        ])
      }
    }
    # Zeon, 24 Dec: wait until both queries succeed. If the log query
    # fails, the run fails and the failed-run alert fires. No email.
    runAfter = {
      Table_cost    = ["Succeeded"]
      Table_changes = ["Succeeded"]
    }
  })
}
