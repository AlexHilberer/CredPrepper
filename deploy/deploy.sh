#!/usr/bin/env bash
# Deploys CertPrepper to Azure. Usage: deploy/deploy.sh plan|up|apply|data|all|destroy
#   up   = registry -> build both images in it -> everything else (a new image tag makes the apps roll a new revision)
#   apply = just the Terraform step, for images that are already built: IMAGE_TAG=<tag> deploy/deploy.sh apply (e.g. to retry after a network error)
#   data = import the question banks from ./exam_questions into the Azure storage account (idempotent)
#   all  = up + data
# Needs: `az login`, Terraform, Docker, and the ENTRA_* values in .env. AUTO_APPROVE=1 skips Terraform's confirmation.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; source .env; set +a
export ARM_SUBSCRIPTION_ID="${ARM_SUBSCRIPTION_ID:-$(az account show --query id -o tsv)}"
export TF_VAR_entra_tenant_id="$ENTRA_TENANT_ID"
export TF_VAR_entra_client_id="$ENTRA_BACKEND_CLIENT_ID"
export TF_VAR_entra_client_secret="$ENTRA_BACKEND_CLIENT_SECRET"
terraform="terraform -chdir=deploy/terraform"
approve="${AUTO_APPROVE:+-auto-approve}"
tag="${IMAGE_TAG:-$(date +%Y%m%d%H%M%S)}"
output() { $terraform output -raw "$1"; }

up() {
  $terraform init -input=false >/dev/null
  # A first deployment needs the registry before the images, and the images before the apps that run them.
  if ! $terraform state list 2>/dev/null | grep -qx azurerm_container_registry.main; then
    $terraform apply -target=azurerm_container_registry.main $approve
  fi
  local registry; registry="$(output registry_name)"
  az acr build --registry "$registry" --image "certprepper-web:$tag" --file deploy/web.Dockerfile .
  az acr build --registry "$registry" --image "certprepper-exporter:$tag" --file deploy/exporter.Dockerfile .
  TF_VAR_image_tag="$tag" $terraform apply $approve
}

data() {
  local connection
  connection="$(az storage account show-connection-string --resource-group "$(output resource_group_name)" --name "$(output storage_account_name)" --query connectionString -o tsv)"
  STORAGE_CONNECTION_STRING="$connection" docker compose run --rm --no-deps backend python manage.py import_exams /data
}

case "${1:-}" in
  plan) $terraform init -input=false >/dev/null && $terraform plan ;;
  up) up ;;
  apply) : "${IMAGE_TAG:?set IMAGE_TAG to the tag of the images already in the registry}"; TF_VAR_image_tag="$tag" $terraform apply $approve ;;
  data) data ;;
  all) up && data && echo "Open $(output web_url) and sign in with Entra ID" ;;
  destroy) $terraform destroy $approve ;;
  *) echo "usage: $0 plan|up|apply|data|all|destroy" >&2; exit 2 ;;
esac
