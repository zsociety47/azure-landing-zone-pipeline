# Azure Workbook. The resource name must be a lowercase GUID.
# The display name is workbook-cost. Microsoft's abbreviation list has
# no workbook prefix; the GUID is an Azure rule, not a choice.
# The viewer's sign-in reads Cost Management and the workspace.
# No identity and no extra role are added for this workbook.
# Subscription id and workspace id are filled at apply time.
# One Cost Management call fills DailyCost. The three spend panels
# read that parameter with Kusto Query Language (KQL).

locals {
  workbook_name = "7c0a57d0-14e2-4b8a-9c31-7b6e5d4a2f10"

  cost_query_path = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/providers/Microsoft.CostManagement/query"

  workspace_id = "/subscriptions/${data.azurerm_client_config.current.subscription_id}/resourceGroups/${var.platform_resource_group_name}/providers/Microsoft.OperationalInsights/workspaces/log-platform-${var.name_suffix}"

  workbook_arm_query = {
    version       = "ARMEndpoint/1.0"
    data          = null
    headers       = [{ name = "Content-Type", value = "application/json" }]
    method        = "POST"
    path          = local.cost_query_path
    urlParams     = [{ key = "api-version", value = "2023-03-01" }]
    batchDisabled = false
  }

  # Live query 24 Dec 2026: Cost, UsageDate, ServiceName, ResourceGroupName, Currency.
  daily_cost_rows = <<-QUERY
    let packed = '{DailyCost}';
    let failed = packed contains 'query failed';
    let rows = iff(failed or isempty(packed), dynamic([]), todynamic(strcat('[', replace_string(packed, '|', ','), ']')));
    let n = array_length(rows);
  QUERY

  spend_no_data_message = "No cost data to show. The cost query may have failed; wait a minute and refresh."

  spend_by_service_query = <<-QUERY
    ${local.daily_cost_rows}
    range i from 0 to iff(n == 0, 0, n - 1) step 1
    | where n > 0
    | extend row = rows[i]
    | extend Cost = todouble(row[0]), UsageDate = toint(row[1]), ServiceName = tostring(row[2]), Currency = tostring(row[4])
    | extend Day = todatetime(strcat(substring(tostring(UsageDate), 0, 4), "-", substring(tostring(UsageDate), 4, 2), "-", substring(tostring(UsageDate), 6, 2)))
    | where Day >= startofday(todatetime('{SpendRange:startISO}')) and Day < startofday(todatetime('{SpendRange:endISO}'))
    | summarize Cost = sum(Cost) by ServiceName, Currency
    | order by Cost desc
  QUERY

  spend_by_rg_query = <<-QUERY
    ${local.daily_cost_rows}
    range i from 0 to iff(n == 0, 0, n - 1) step 1
    | where n > 0
    | extend row = rows[i]
    | extend Cost = todouble(row[0]), UsageDate = toint(row[1]), ResourceGroupName = tostring(row[3]), Currency = tostring(row[4])
    | extend Day = todatetime(strcat(substring(tostring(UsageDate), 0, 4), "-", substring(tostring(UsageDate), 4, 2), "-", substring(tostring(UsageDate), 6, 2)))
    | where Day >= startofday(todatetime('{SpendRange:startISO}')) and Day < startofday(todatetime('{SpendRange:endISO}'))
    | summarize Cost = sum(Cost) by ResourceGroupName, Currency
    | order by Cost desc
  QUERY

  spend_by_week_query = <<-QUERY
    ${local.daily_cost_rows}
    range i from 0 to iff(n == 0, 0, n - 1) step 1
    | where n > 0
    | extend row = rows[i]
    | extend Cost = todouble(row[0]), UsageDate = toint(row[1]), Currency = tostring(row[4])
    | extend Day = todatetime(strcat(substring(tostring(UsageDate), 0, 4), "-", substring(tostring(UsageDate), 4, 2), "-", substring(tostring(UsageDate), 6, 2)))
    | extend WeekStart = startofweek(Day)
    | summarize Cost = sum(Cost) by WeekStart, Currency
    | order by WeekStart asc
  QUERY
}

resource "azurerm_application_insights_workbook" "cost" {
  name                = local.workbook_name
  resource_group_name = data.azurerm_resource_group.lab.name
  location            = data.azurerm_resource_group.lab.location
  display_name        = "workbook-cost"
  category            = "workbook"
  source_id           = "azure monitor"
  tags                = local.tags

  data_json = jsonencode({
    version  = "Notebook/1.0"
    isLocked = true
    fallbackResourceIds = [
      "Azure Monitor"
    ]
    items = [
      {
        type = 1
        name = "intro"
        content = {
          json = "Cost dashboard. Spend comes from the Cost Management query API. Recent changes come from log-platform. Cost data can lag up to a day. The first open may ask you to review the Cost Management POST."
        }
      },
      {
        type = 9
        name = "parameters"
        content = {
          version = "KqlParameterItem/1.0"
          style   = "pills"
          parameters = [
            {
              id         = "a1b2c3d4-1111-4aaa-8bbb-000000000001"
              version    = "KqlParameterItem/1.0"
              name       = "SpendRange"
              type       = 4
              isRequired = true
              value      = { durationMs = 604800000 }
              typeSettings = {
                selectableValues = [
                  { durationMs = 604800000 },
                  { durationMs = 1209600000 },
                  { durationMs = 2419200000 }
                ]
              }
            },
            {
              id         = "a1b2c3d4-1111-4aaa-8bbb-000000000002"
              version    = "KqlParameterItem/1.0"
              name       = "WeekRange"
              type       = 4
              isRequired = true
              value      = { durationMs = 2419200000 }
              typeSettings = {
                selectableValues = [
                  { durationMs = 2419200000 }
                ]
              }
            },
            {
              # Hidden ARM query. Multi-select with every row selected so
              # the spend KQL has the daily costs on first open, with no click.
              # This is the only Cost Management call in the workbook.
              id                 = "a1b2c3d4-1111-4aaa-8bbb-000000000003"
              version            = "KqlParameterItem/1.0"
              name               = "DailyCost"
              type               = 2
              isRequired         = false
              multiSelect        = true
              quote              = ""
              delimiter          = "|"
              isHiddenWhenLocked = true
              query = jsonencode(merge(local.workbook_arm_query, {
                data = jsonencode({
                  type      = "ActualCost"
                  timeframe = "Custom"
                  timePeriod = {
                    from = "{WeekRange:startISO}"
                    to   = "{WeekRange:endISO}"
                  }
                  dataset = {
                    granularity = "Daily"
                    aggregation = {
                      totalCost = {
                        name     = "Cost"
                        function = "Sum"
                      }
                    }
                    grouping = [
                      { type = "Dimension", name = "ServiceName" },
                      { type = "Dimension", name = "ResourceGroupName" }
                    ]
                  }
                })
                transformers = [{
                  type = "jsonpath"
                  settings = {
                    tablePath = "$.properties.rows[*]"
                    columns = [
                      { columnid = "value", path = "$" },
                      { columnid = "label", path = "$[1]" },
                      { columnid = "selected", path = "$[1]" }
                    ]
                  }
                }]
              }))
              queryType = 12
            }
          ]
        }
      },
      {
        type = 1
        name = "title-service"
        content = {
          json = "## Spend by service\n\nFull days, ending yesterday (UTC)."
        }
      },
      {
        type = 3
        name = "query-service"
        content = {
          version       = "KqlItem/1.0"
          query         = local.spend_by_service_query
          size          = 0
          queryType     = 0
          resourceType  = "microsoft.operationalinsights/workspaces"
          noDataMessage = local.spend_no_data_message
          crossComponentResources = [
            local.workspace_id
          ]
          visualization = "table"
        }
      },
      {
        type = 1
        name = "title-rg"
        content = {
          json = "## Spend by resource group\n\nFull days, ending yesterday (UTC)."
        }
      },
      {
        type = 3
        name = "query-rg"
        content = {
          version       = "KqlItem/1.0"
          query         = local.spend_by_rg_query
          size          = 0
          queryType     = 0
          resourceType  = "microsoft.operationalinsights/workspaces"
          noDataMessage = local.spend_no_data_message
          crossComponentResources = [
            local.workspace_id
          ]
          visualization = "table"
        }
      },
      {
        type = 1
        name = "title-week"
        content = {
          json = "## Spend by week"
        }
      },
      {
        type = 3
        name = "query-week"
        content = {
          version       = "KqlItem/1.0"
          query         = local.spend_by_week_query
          size          = 0
          queryType     = 0
          resourceType  = "microsoft.operationalinsights/workspaces"
          noDataMessage = local.spend_no_data_message
          crossComponentResources = [
            local.workspace_id
          ]
          visualization = "table"
        }
      },
      {
        type = 1
        name = "title-changes"
        content = {
          json = "## Recent changes"
        }
      },
      {
        type = 3
        name = "query-change-count"
        content = {
          version      = "KqlItem/1.0"
          query        = local.changes_count_query
          size         = 4
          queryType    = 0
          resourceType = "microsoft.operationalinsights/workspaces"
          crossComponentResources = [
            local.workspace_id
          ]
          visualization = "tiles"
          tileSettings = {
            titleContent = {
              columnMatch = "Label"
              formatter   = 1
            }
            leftContent = {
              columnMatch = "Count"
              formatter   = 12
              formatOptions = {
                palette = "auto"
              }
            }
            showBorder = true
          }
        }
      },
      {
        type = 3
        name = "query-changes"
        content = {
          version      = "KqlItem/1.0"
          query        = local.changes_table_query
          size         = 0
          queryType    = 0
          resourceType = "microsoft.operationalinsights/workspaces"
          crossComponentResources = [
            local.workspace_id
          ]
          visualization = "table"
        }
      }
    ]
  })
}
