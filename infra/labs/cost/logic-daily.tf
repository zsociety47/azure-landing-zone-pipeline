# logic-cost-daily runs as uami-cost. logic-cost stays the budget-alert app.
# The Outlook connection id is built, never read.
# Recurrence: 8:00 AM Eastern Standard Time.

resource "azurerm_logic_app_workflow" "daily" {
  name                = "logic-cost-daily"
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

# Cost Management rows are arrays: Cost, ServiceName, Currency.
# Live query 24 Dec 2026 printed those three columns.
resource "azurerm_logic_app_action_custom" "query_last7" {
  name         = "Query_last7"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "POST"
      uri    = "https://management.azure.com/subscriptions/@{${local.subscription_from_workflow}}/providers/Microsoft.CostManagement/query?api-version=2023-03-01"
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
        timeframe = "Custom"
        timePeriod = {
          from = "@{${local.last7_from}}"
          to   = "@{${local.last7_to}}"
        }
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

resource "azurerm_logic_app_action_custom" "query_prev7" {
  name         = "Query_prev7"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  body = jsonencode({
    type = "Http"
    inputs = {
      method = "POST"
      uri    = "https://management.azure.com/subscriptions/@{${local.subscription_from_workflow}}/providers/Microsoft.CostManagement/query?api-version=2023-03-01"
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
        timeframe = "Custom"
        timePeriod = {
          from = "@{${local.prev7_from}}"
          to   = "@{${local.prev7_to}}"
        }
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

resource "azurerm_logic_app_action_custom" "select_last7" {
  name         = "Select_last7"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.query_last7,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from = "@if(empty(body('Query_last7')?['properties']?['rows']), json('[]'), body('Query_last7')?['properties']?['rows'])"
      select = {
        Service  = "@string(item()?[1])"
        Cost     = "@float(item()?[0])"
        Currency = "@string(item()?[2])"
      }
    }
    runAfter = {
      Query_last7 = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "select_prev7" {
  name         = "Select_prev7"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.query_prev7,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from = "@if(empty(body('Query_prev7')?['properties']?['rows']), json('[]'), body('Query_prev7')?['properties']?['rows'])"
      select = {
        Service  = "@string(item()?[1])"
        Cost     = "@float(item()?[0])"
        Currency = "@string(item()?[2])"
      }
    }
    runAfter = {
      Query_prev7 = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "select_last7_names" {
  name         = "Select_last7_names"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.select_last7,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from   = "@body('Select_last7')"
      select = "@item()?['Service']"
    }
    runAfter = {
      Select_last7 = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "select_prev7_names" {
  name         = "Select_prev7_names"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.select_prev7,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from   = "@body('Select_prev7')"
      select = "@item()?['Service']"
    }
    runAfter = {
      Select_prev7 = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "compose_services" {
  name         = "Compose_services"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.select_last7_names,
    azurerm_logic_app_action_custom.select_prev7_names,
  ]

  body = jsonencode({
    type   = "Compose"
    inputs = "@union(body('Select_last7_names'), body('Select_prev7_names'))"
    runAfter = {
      Select_last7_names = ["Succeeded"]
      Select_prev7_names = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "initialize_compare" {
  name         = "Initialize_compare"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.compose_services,
  ]

  body = jsonencode({
    type = "InitializeVariable"
    inputs = {
      variables = [
        {
          name  = "CompareRows"
          type  = "Array"
          value = []
        },
        {
          name  = "Last7Total"
          type  = "Float"
          value = 0
        },
        {
          name  = "Prev7Total"
          type  = "Float"
          value = 0
        }
      ]
    }
    runAfter = {
      Compose_services = ["Succeeded"]
    }
  })
}

# One service at a time so a name that appears in only one period still
# gets a row. Missing side is 0.
resource "azurerm_logic_app_action_custom" "join_services" {
  name         = "Join_services"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.initialize_compare,
  ]

  body = jsonencode({
    type    = "Foreach"
    foreach = "@body('Compose_services')"
    actions = {
      Filter_last7 = {
        type = "Query"
        inputs = {
          from  = "@body('Select_last7')"
          where = "@equals(item()?['Service'], items('Join_services'))"
        }
      }
      Filter_prev7 = {
        type = "Query"
        inputs = {
          from  = "@body('Select_prev7')"
          where = "@equals(item()?['Service'], items('Join_services'))"
        }
        runAfter = {
          Filter_last7 = ["Succeeded"]
        }
      }
      Compose_last7_cost = {
        type   = "Compose"
        inputs = "@if(empty(body('Filter_last7')), 0, float(first(body('Filter_last7'))?['Cost']))"
        runAfter = {
          Filter_prev7 = ["Succeeded"]
        }
      }
      Compose_prev7_cost = {
        type   = "Compose"
        inputs = "@if(empty(body('Filter_prev7')), 0, float(first(body('Filter_prev7'))?['Cost']))"
        runAfter = {
          Compose_last7_cost = ["Succeeded"]
        }
      }
      Append_compare_row = {
        type = "AppendToArrayVariable"
        inputs = {
          name = "CompareRows"
          value = {
            Service   = "@items('Join_services')"
            Last7     = "@outputs('Compose_last7_cost')"
            Previous7 = "@outputs('Compose_prev7_cost')"
            Change    = "@sub(float(outputs('Compose_last7_cost')), float(outputs('Compose_prev7_cost')))"
            Currency  = "@if(empty(body('Filter_last7')), if(empty(body('Filter_prev7')), 'USD', string(first(body('Filter_prev7'))?['Currency'])), string(first(body('Filter_last7'))?['Currency']))"
          }
        }
        runAfter = {
          Compose_prev7_cost = ["Succeeded"]
        }
      }
      Add_last7_total = {
        type = "SetVariable"
        inputs = {
          name  = "Last7Total"
          value = "@add(float(variables('Last7Total')), float(outputs('Compose_last7_cost')))"
        }
        runAfter = {
          Append_compare_row = ["Succeeded"]
        }
      }
      Add_prev7_total = {
        type = "SetVariable"
        inputs = {
          name  = "Prev7Total"
          value = "@add(float(variables('Prev7Total')), float(outputs('Compose_prev7_cost')))"
        }
        runAfter = {
          Add_last7_total = ["Succeeded"]
        }
      }
    }
    runAfter = {
      Initialize_compare = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "append_total" {
  name         = "Append_total"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.join_services,
  ]

  body = jsonencode({
    type = "AppendToArrayVariable"
    inputs = {
      name = "CompareRows"
      value = {
        Service   = "Total"
        Last7     = "@float(variables('Last7Total'))"
        Previous7 = "@float(variables('Prev7Total'))"
        Change    = "@sub(float(variables('Last7Total')), float(variables('Prev7Total')))"
        Currency  = "USD"
      }
    }
    runAfter = {
      Join_services = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "select_compare" {
  name         = "Select_compare"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.append_total,
  ]

  body = jsonencode({
    type = "Select"
    inputs = {
      from = "@variables('CompareRows')"
      select = {
        Service       = "@item()?['Service']"
        Last7Days     = "@if(less(float(item()?['Last7']), 0.01), if(less(float(item()?['Last7']), 0), concat('-', if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Last7']), '0.00')), concat(formatNumber(float(item()?['Last7']), '0.00'), ' ', string(item()?['Currency']))))"
        Previous7Days = "@if(less(float(item()?['Previous7']), 0.01), if(less(float(item()?['Previous7']), 0), concat('-', if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency'])))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Previous7']), '0.00')), concat(formatNumber(float(item()?['Previous7']), '0.00'), ' ', string(item()?['Currency']))))"
        Change        = "@if(less(float(item()?['Change']), 0), concat('-', if(less(abs(float(item()?['Change'])), 0.01), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency']))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(abs(float(item()?['Change'])), '0.00')), concat(formatNumber(abs(float(item()?['Change'])), '0.00'), ' ', string(item()?['Currency']))))), if(less(float(item()?['Change']), 0.01), if(equals(toUpper(string(item()?['Currency'])), 'USD'), 'less than $0.01', concat('less than 0.01 ', string(item()?['Currency']))), if(equals(toUpper(string(item()?['Currency'])), 'USD'), concat('$', formatNumber(float(item()?['Change']), '0.00')), concat(formatNumber(float(item()?['Change']), '0.00'), ' ', string(item()?['Currency'])))))"
      }
    }
    runAfter = {
      Append_total = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "table_compare" {
  name         = "Table_compare"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.select_compare,
  ]

  body = jsonencode({
    type = "Table"
    inputs = {
      format = "HTML"
      from   = "@body('Select_compare')"
      columns = [
        {
          header = "Service"
          value  = "@item()?['Service']"
        },
        {
          header = "Last 7 days"
          value  = "@item()?['Last7Days']"
        },
        {
          header = "Previous 7 days"
          value  = "@item()?['Previous7Days']"
        },
        {
          header = "Change"
          value  = "@item()?['Change']"
        }
      ]
    }
    runAfter = {
      Select_compare = ["Succeeded"]
    }
  })
}

resource "azurerm_logic_app_action_custom" "send_daily_email" {
  name         = "Send_daily_email"
  logic_app_id = azurerm_logic_app_workflow.daily.id

  depends_on = [
    azurerm_logic_app_action_custom.table_compare,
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
        Subject    = "Daily cost from logic-cost-daily"
        Importance = "Normal"
        Body = join("", [
          "<p>Daily cost from logic-cost-daily</p>",
          "<p>Last 7 days: @{${local.last7_label}}. Previous 7 days: @{${local.prev7_label}}.</p>",
          "@{if(empty(body('Query_last7')?['properties']?['rows']), '<p>No cost rows for the last 7 days.</p>', '')}",
          "@{if(empty(body('Query_prev7')?['properties']?['rows']), '<p>No cost rows for the previous 7 days.</p>', '')}",
          "@{if(and(empty(body('Query_last7')?['properties']?['rows']), empty(body('Query_prev7')?['properties']?['rows'])), '', body('Table_compare'))}",
          "<p>Cost data can lag up to a day.</p>",
          "<p>as of @{convertTimeZone(utcNow(), 'UTC', 'Eastern Standard Time', 'MMM d, h:mm tt')}</p>",
        ])
      }
    }
    # If either query fails, the run fails and no email is sent.
    runAfter = {
      Table_compare = ["Succeeded"]
    }
  })
}
