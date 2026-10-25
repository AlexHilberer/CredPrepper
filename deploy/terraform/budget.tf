resource "azurerm_consumption_budget_resource_group" "main" {
  count             = length(var.entra_admin_emails) > 0 ? 1 : 0
  name              = "budget-certprepper"
  resource_group_id = azurerm_resource_group.main.id
  amount            = var.monthly_budget
  time_grain        = "Monthly"

  time_period {
    start_date = formatdate("YYYY-MM-01'T'00:00:00Z", timestamp())
  }

  notification {
    enabled        = true
    threshold      = 80
    operator       = "GreaterThan"
    threshold_type = "Actual"
    contact_emails = var.entra_admin_emails
  }

  notification {
    enabled        = true
    threshold      = 100
    operator       = "GreaterThan"
    threshold_type = "Forecasted"
    contact_emails = var.entra_admin_emails
  }

  lifecycle {
    ignore_changes = [time_period]
  }
}
