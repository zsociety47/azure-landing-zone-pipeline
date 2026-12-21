# expires-on comes from the lab list, so it is not typed twice.

locals {
  lab_list = jsondecode(file("${path.module}/../../environments/labs/labs.auto.tfvars.json"))

  tags = {
    owner        = var.owner
    project      = var.project
    "expires-on" = local.lab_list.labs.cost.expires_on
  }

  cost_text = "@{if(empty(body('Query_cost')?['properties']?['rows']), 'No cost rows for this month.', string(take(body('Query_cost')?['properties']?['rows'], 5)))}"
}
