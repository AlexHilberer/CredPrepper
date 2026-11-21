# The registration is shared with other apps, so the callbacks are appended with `az` instead of managed as a whole.
resource "terraform_data" "entra_redirects" {
  for_each         = local.entra_redirects
  triggers_replace = [each.value.trigger]

  input = {
    client_id = var.entra_client_id
    uri       = each.value.uri
  }

  provisioner "local-exec" {
    command = "${path.module}/../scripts/entra_redirect.sh add ${self.input.client_id} ${self.input.uri}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "${path.module}/../scripts/entra_redirect.sh remove ${self.input.client_id} ${self.input.uri}"
  }
}

locals {
  entra_redirects = {
    sign_in     = { trigger = azurerm_static_web_app.main.default_host_name, uri = "https://${azurerm_static_web_app.main.default_host_name}/.auth/login/aad/callback" }
    mcp_sign_in = { trigger = local.mcp_url, uri = "${local.mcp_url}/oauth/callback" }
  }
}

moved {
  from = terraform_data.entra_sign_in
  to   = terraform_data.entra_redirects["sign_in"]
}

moved {
  from = terraform_data.entra_mcp_sign_in
  to   = terraform_data.entra_redirects["mcp_sign_in"]
}
