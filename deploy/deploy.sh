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
  static
}

static() {
  local archive_dir archive
  archive_dir="$(mktemp -d)"
  archive="$archive_dir/api.zip"
  (cd backend && zip -qr "$archive" . -x '*.pyc' '*/__pycache__/*')
  az functionapp deployment source config-zip --resource-group "$(output resource_group_name)" --name "$(output function_app_name)" --src "$archive" --build-remote true
  rm -f "$archive"
  rmdir "$archive_dir"
  npm ci --prefix frontend
  npm run build --prefix frontend
  SWA_CLI_DEPLOYMENT_TOKEN="$(output static_web_deployment_token)" frontend/node_modules/.bin/swa deploy frontend/dist --env production
  local url; url="$(output static_web_url)"
  for attempt in {1..20}; do
    if curl -fsS "$url/" | grep -q '<title>CertPrepper</title>' && curl -fsS "$url/api/health/" | grep -q '"status":"ok"'; then
      echo "Static Web App and Function API are ready: $url"
      return
    fi
    sleep 15
  done
  echo "Static Web App or Function API did not become ready: $url" >&2
  return 1
}

data() {
  test -d exam_questions || { echo "Copy exam_questions/ into the repository first" >&2; exit 2; }
  local context group job execution state
  context="$(mktemp -d)"
  cp -a backend exam_questions "$context/"
  cp deploy/importer.Dockerfile "$context/Dockerfile"
  az acr build --registry "$(output registry_name)" --image certprepper-importer:import --file Dockerfile "$context"
  rm -rf "$context"
  group="$(output resource_group_name)"
  job="$(output importer_job_name)"
  execution="$(az containerapp job start --resource-group "$group" --name "$job" --query name -o tsv)"
  test -n "$execution" || { echo "The import job did not return an execution name" >&2; exit 1; }
  while :; do
    state="$(az containerapp job execution show --resource-group "$group" --name "$job" --job-execution-name "$execution" --query properties.status -o tsv)"
    case "$state" in
      Succeeded) echo "Import completed: $execution"; break ;;
      Failed|Stopped) echo "Import $state: $execution" >&2; exit 1 ;;
      *) sleep 15 ;;
    esac
  done
}

case "${1:-}" in
  plan) $terraform init -input=false >/dev/null && $terraform plan ;;
  up) up ;;
  apply) : "${IMAGE_TAG:?set IMAGE_TAG to the tag of the images already in the registry}"; TF_VAR_image_tag="$tag" $terraform apply $approve ;;
  static) static ;;
  data) data ;;
  all) up && data && echo "Open $(output static_web_url) and sign in with Entra ID" ;;
  destroy) $terraform destroy $approve ;;
  *) echo "usage: $0 plan|up|apply|static|data|all|destroy" >&2; exit 2 ;;
esac
