#!/usr/bin/env bash
# Deploys CertPrepper to Azure. Usage: deploy/deploy.sh plan|infra|images|data|all|destroy
# Needs: `az login`, Terraform, Docker, and the ENTRA_* values in .env.
set -euo pipefail
cd "$(dirname "$0")/.."

set -a; source .env; set +a
export ARM_SUBSCRIPTION_ID="${ARM_SUBSCRIPTION_ID:-$(az account show --query id -o tsv)}"
export TF_VAR_entra_tenant_id="$ENTRA_TENANT_ID"
export TF_VAR_entra_client_id="$ENTRA_BACKEND_CLIENT_ID"
export TF_VAR_entra_client_secret="$ENTRA_BACKEND_CLIENT_SECRET"
terraform="terraform -chdir=deploy/terraform"
output() { $terraform output -raw "$1"; }

infra() { $terraform init -input=false >/dev/null && $terraform apply ${AUTO_APPROVE:+-auto-approve}; }

images() {
  local registry; registry="$(output registry_name)"
  az acr build --registry "$registry" --image certprepper-web:latest --file deploy/web.Dockerfile .
  az acr build --registry "$registry" --image certprepper-exporter:latest --file deploy/exporter.Dockerfile .
  for app in web_app_name exporter_app_name; do az webapp restart --resource-group "$(output resource_group_name)" --name "$(output $app)"; done
}

data() {
  local connection
  connection="$(az storage account show-connection-string --resource-group "$(output resource_group_name)" --name "$(output storage_account_name)" --query connectionString -o tsv)"
  STORAGE_CONNECTION_STRING="$connection" docker compose run --rm --no-deps backend python manage.py import_exams /data
}

case "${1:-}" in
  plan) $terraform init -input=false >/dev/null && $terraform plan ;;
  infra) infra ;;
  images) images ;;
  data) data ;;
  all) infra && images && data && echo "Open $(output web_url) and sign in with Entra ID" ;;
  destroy) $terraform destroy ${AUTO_APPROVE:+-auto-approve} ;;
  *) echo "usage: $0 plan|infra|images|data|all|destroy" >&2; exit 2 ;;
esac
