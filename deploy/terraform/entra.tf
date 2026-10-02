# The registration is shared with other apps, so the callback is appended with `az` instead of managed as a whole.
resource "terraform_data" "entra_redirect_uri" {
  triggers_replace = [local.web_url]

  input = {
    client_id = var.entra_client_id
    uri       = "${local.web_url}/api/auth/entra/callback/"
  }

  provisioner "local-exec" {
    command = "${path.module}/../scripts/entra_redirect.sh add ${self.input.client_id} ${self.input.uri}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "${path.module}/../scripts/entra_redirect.sh remove ${self.input.client_id} ${self.input.uri}"
  }
}

resource "terraform_data" "static_redirect_uri" {
  triggers_replace = [azurerm_static_web_app.main.default_host_name]

  input = {
    client_id = var.entra_client_id
    uri       = "https://${azurerm_static_web_app.main.default_host_name}/api/auth/entra/callback/"
  }

  provisioner "local-exec" {
    command = "${path.module}/../scripts/entra_redirect.sh add ${self.input.client_id} ${self.input.uri}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "${path.module}/../scripts/entra_redirect.sh remove ${self.input.client_id} ${self.input.uri}"
  }
}
