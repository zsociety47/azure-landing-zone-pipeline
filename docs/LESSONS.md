# Lessons

- A new resource type needs a second plan by the plan identity before the lab is called done.
- After a function app update, list setting names for both `AzureWebJobsStorage` and `DEPLOYMENT_STORAGE_CONNECTION_STRING`. The Azure Resource Manager (ARM) provider can leave either name with an empty account key. Terraform may still report no remaining changes. The publish script deletes those two exact names, leaves every `AzureWebJobsStorage__*` identity setting, and lists the names again after publish.
