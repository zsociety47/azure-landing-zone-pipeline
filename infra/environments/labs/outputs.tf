# Client ids are sensitive. Do not print this output.

output "labs" {
  description = "Per lab: client ids, resource group name, and state container name. Do not print it."
  sensitive   = true
  value = {
    for name, lab in module.lab : name => {
      plan_client_id         = lab.plan_client_id
      workload_client_id     = lab.workload_client_id
      uami_client_id         = lab.uami_client_id
      sql_admin_client_id    = lab.sql_admin_client_id
      sql_admin_principal_id = lab.sql_admin_principal_id
      resource_group_name    = lab.resource_group_name
      state_container_name   = lab.state_container_name
    }
  }
}
