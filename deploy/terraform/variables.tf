variable "app_service_sku" {
  description = "Plan for the site: F1 is free (no Always On, 60 CPU minutes a day, no SLA); B1 is about 12 EUR a month, always on, with an SLA"
  type        = string
  default     = "F1"
}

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

variable "entra_tenant_id" {
  type = string
}

variable "entra_client_id" {
  description = "Application (client) id of the Entra app registration used for sign-in"
  type        = string
}

variable "entra_client_secret" {
  description = "Client secret of that registration; stored in Key Vault"
  type        = string
  sensitive   = true
}

variable "entra_admin_emails" {
  description = "Addresses that become admin when they sign in"
  type        = list(string)
  default     = []
}

variable "image_tag" {
  type    = string
  default = "latest"
}
