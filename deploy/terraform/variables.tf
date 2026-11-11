variable "location" {
  description = "Azure region for everything in the resource group"
  type        = string
  default     = "westeurope"
}

variable "resource_group_name" {
  description = "The one resource group that holds every resource of this stack"
  type        = string
  default     = "rg-certprepper"
}

variable "entra_client_id" {
  description = "Application (client) id of the Entra app registration used for sign-in"
  type        = string
}

variable "entra_client_secret" {
  description = "Client secret of that registration; the Static Web App uses it to sign people in"
  type        = string
  sensitive   = true
}

variable "entra_admin_emails" {
  description = "Addresses that become admin when they sign in"
  type        = list(string)
  default     = []
}

variable "image_tag" {
  description = "Tag of the exporter image the Container Apps jobs run"
  type        = string
  default     = "latest"
}

variable "function_max_instances" {
  description = "Upper limit of Function instances; 100 is the platform maximum, lower it to brake costs"
  type        = number
  default     = 100
}

variable "function_always_ready" {
  description = "Always-ready HTTP instances of the API Function (0 = scale to zero); each is billed for its memory (2 GB) around the clock with no free grant"
  type        = number
  default     = 0
}

variable "extra_tags" {
  description = "Tags the subscription adds to every resource (for example owner); declared here so Terraform stops removing them"
  type        = map(string)
  default     = {}
}

variable "backup_storage_account_id" {
  description = "Resource id of another storage account that receives the backups, so they survive the loss of this resource group; empty keeps them in the backups container of this account"
  type        = string
  default     = ""
}

variable "scheduled_jobs" {
  description = "Whether the weekly PDF rebuild and the weekly backup jobs exist; turn off for a temporary deployment"
  type        = bool
  default     = true
}

variable "backup_schedule" {
  description = "Cron expression (UTC) of the weekly backup job"
  type        = string
  default     = "0 3 * * 6"
}

variable "entra_tenant_id" {
  description = "Tenant of the Entra app registration when it differs from the subscription's tenant"
  type        = string
  default     = ""
}

variable "store_backend" {
  description = "Where catalog, questions, users, flags, attempts and export records live: sql (Azure SQL) or table (Table Storage)"
  type        = string
  default     = "sql"
  validation {
    condition     = contains(["sql", "table"], var.store_backend)
    error_message = "store_backend must be sql or table."
  }
}

variable "sql_location" {
  description = "Azure region of the SQL server (West Europe and North Europe refuse new SQL servers on some subscriptions)"
  type        = string
  default     = "swedencentral"
}

variable "sql_auto_pause_minutes" {
  description = "Minutes of inactivity before the serverless database pauses (-1 never pauses; a paused database needs about a minute to resume, longer than the site's 45 second request limit)"
  type        = number
  default     = -1
}

variable "import_workers" {
  description = "Most import workers (extractor job executions) running at the same time; raise it for a large bank load"
  type        = number
  default     = 3
}
