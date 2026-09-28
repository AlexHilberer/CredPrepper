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

variable "app_service_sku" {
  description = "App Service plan size shared by the site and the PDF exporter (B1 = 1.75 GB RAM, B2 = 3.5 GB)"
  type        = string
  default     = "B1"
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
