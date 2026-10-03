# The registration is shared with other apps, so the callback is appended with `az` instead of managed as a whole.
resource "terraform_data" "entra_sign_in" {
  triggers_replace = [azurerm_static_web_app.main.default_host_name]

  input = {
    client_id = var.entra_client_id
    uri       = "https://${azurerm_static_web_app.main.default_host_name}/.auth/login/aad/callback"
  }

  provisioner "local-exec" {
    command = "${path.module}/../scripts/entra_redirect.sh add ${self.input.client_id} ${self.input.uri}"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "${path.module}/../scripts/entra_redirect.sh remove ${self.input.client_id} ${self.input.uri}"
  }
}
