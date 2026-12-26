# logic-inventory runs as uami-inventory. The Outlook connection id is
# built, never read. The HTTP trigger callback URL stays in this state.
# It is not written here. The function posts the restock body.

resource "azurerm_logic_app_workflow" "restock" {
  name                = local.logic_app_name
  location            = data.azurerm_resource_group.lab.location
  resource_group_name = data.azurerm_resource_group.lab.name
  tags                = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [data.azurerm_user_assigned_identity.inventory.id]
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

resource "azurerm_logic_app_trigger_http_request" "restock" {
  name         = "When_a_HTTP_request_is_received"
  logic_app_id = azurerm_logic_app_workflow.restock.id

  schema = jsonencode({
    type = "object"
    properties = {
      subject = { type = "string" }
      body    = { type = "string" }
    }
  })
}

resource "azurerm_logic_app_action_custom" "send_restock_email" {
  name         = "Send_an_email_(V2)"
  logic_app_id = azurerm_logic_app_workflow.restock.id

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
        Subject    = "@{triggerBody()?['subject']}"
        Importance = "Normal"
        Body       = "@{triggerBody()?['body']}"
      }
    }
    runAfter = {}
  })
}
