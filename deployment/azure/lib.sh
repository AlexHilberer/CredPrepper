# Helpers shared by deploy.sh and its tests; expects `output` (a terraform output reader) and `tag` to be defined by the caller.

tmp_dirs=()
trap 'rm -rf "${tmp_dirs[@]}"' EXIT
make_tmp() { TMP="$(mktemp -d)"; tmp_dirs+=("$TMP"); }

# acr_build image dockerfile dir... [-- az-args...]: uploads only the listed folders, because the repository root would also send the question banks (hundreds of MB) with every build.
acr_build() {
  local image="$1" dockerfile="$2" dirs=() extra=()
  shift 2
  while [ $# -gt 0 ] && [ "$1" != -- ]; do dirs+=("$1"); shift; done
  [ $# -gt 0 ] && extra=("${@:2}")
  make_tmp
  mkdir "$TMP/deploy"
  cp -a "${dirs[@]}" "$TMP/"
  cp "deployment/azure/$dockerfile" "$TMP/deploy/"
  az acr build --registry "$(output registry_name)" --image "$image" --file "deploy/$dockerfile" ${extra[@]+"${extra[@]}"} "$TMP"
}

# poll tries seconds command...: runs the command until it succeeds (its own variables are poll_-prefixed because bash scoping would let the command overwrite them); exit status 1 means it never did, any other status from the command stops the polling and is returned.
poll() {
  local poll_tries="$1" poll_seconds="$2" poll_attempt poll_rc
  shift 2
  for ((poll_attempt = 1; poll_attempt <= poll_tries; poll_attempt++)); do
    poll_rc=0
    "$@" || poll_rc=$?
    [ "$poll_rc" -eq 0 ] && return 0
    [ "$poll_rc" -ne 1 ] && return "$poll_rc"
    sleep "$poll_seconds"
  done
  return 1
}

# page_has url pattern: the page answers and contains the pattern.
page_has() { curl -fsS "$1" | grep -q "$2"; }
