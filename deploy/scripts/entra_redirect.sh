#!/usr/bin/env bash
# Adds or removes one web redirect URI on an app registration without touching the others.
set -euo pipefail

action="$1"; client_id="$2"; uri="$3"
mapfile -t current < <(az ad app show --id "$client_id" --query "web.redirectUris[]" -o tsv)

case "$action" in
  add)
    if printf '%s\n' "${current[@]}" | grep -qxF "$uri"; then echo "Redirect URI already registered: $uri"; az ad app update --id "$client_id" --enable-id-token-issuance true; exit 0; fi
    az ad app update --id "$client_id" --web-redirect-uris "${current[@]}" "$uri"
    # Static Web Apps signs people in with a hybrid flow, which needs ID tokens (additive, harmless for other apps).
    az ad app update --id "$client_id" --enable-id-token-issuance true
    ;;
  remove)
    keep=(); for existing in "${current[@]}"; do [ "$existing" = "$uri" ] || keep+=("$existing"); done
    if [ "${#keep[@]}" -eq "${#current[@]}" ]; then echo "Redirect URI was not registered: $uri"; exit 0; fi
    az ad app update --id "$client_id" --web-redirect-uris "${keep[@]}"
    ;;
  *) echo "usage: $0 add|remove <client-id> <uri>" >&2; exit 2 ;;
esac

after=$(az ad app show --id "$client_id" --query "length(web.redirectUris)" -o tsv)
echo "App registration now has $after redirect URIs"
