# Helpers shared by deploy.sh and its tests; expects `output` (a terraform output reader) and `tag` to be defined by the caller.

tmp_dirs=()
trap 'rm -rf "${tmp_dirs[@]}"' EXIT
make_tmp() { TMP="$(mktemp -d)"; tmp_dirs+=("$TMP"); }

# acr_build image dockerfile dir... [-- az-args...]: uploads only the listed folders, because the repository root would also send the question banks (hundreds of MB) with every build. The build is queued and its status polled, so the call neither hangs on a log stream nor needs a shared temporary folder (builds can run side by side).
acr_build() {
  local image="$1" dockerfile="$2" dirs=() extra=() registry context queued run status
  shift 2
  while [ $# -gt 0 ] && [ "$1" != -- ]; do dirs+=("$1"); shift; done
  [ $# -gt 0 ] && extra=("${@:2}")
  registry="$(output registry_name)"
  context="$(mktemp -d)"
  mkdir "$context/deploy"
  cp -a "${dirs[@]}" "$context/"
  cp "deployment/azure/$dockerfile" "$context/deploy/"
  # Workaround: az looks for the Dockerfile relative to the current folder, not to the uploaded one.
  queued="$(cd "$context" && az acr build --registry "$registry" --image "$image" --file "deploy/$dockerfile" ${extra[@]+"${extra[@]}"} --no-wait . 2>&1)" || { rm -rf "$context"; echo "$queued" >&2; return 1; }
  rm -rf "$context"
  run="$(sed -n 's/.*Queued a build with ID: \([A-Za-z0-9]*\).*/\1/p' <<<"$queued")"
  [ -n "$run" ] || { echo "No build id in: $queued" >&2; return 1; }
  echo "Building $image (run $run)"
  for _ in $(seq 1 120); do
    status="$(az acr task show-run --registry "$registry" --run-id "$run" --query status -o tsv)"
    case "$status" in
      Succeeded) echo "Built $image (run $run)"; return 0 ;;
      Failed | Error | Canceled | Timeout) az acr task logs --registry "$registry" --run-id "$run" >&2 || true; echo "Build $image failed: $status" >&2; return 1 ;;
    esac
    sleep 10
  done
  echo "Build $image did not finish in 20 minutes (run $run)" >&2
  return 1
}

# in_parallel command...: runs each argument (a command line) in the background and fails when any of them fails.
in_parallel() {
  local pids=() command pid failed=0
  for command in "$@"; do
    eval "$command" &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
  return "$failed"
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
