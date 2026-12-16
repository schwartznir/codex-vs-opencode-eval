# Helpers shared by the diagnostics scripts; works with macOS bash 3.2 + BSD tools and Linux.

# run_limited SECONDS CMD...  -- like GNU `timeout`, which macOS lacks.
run_limited() {
  local secs=$1; shift
  if [ -z "${FORCE_PERL_TIMEOUT:-}" ] && command -v timeout >/dev/null 2>&1; then
    timeout "$secs" "$@"
  elif [ -z "${FORCE_PERL_TIMEOUT:-}" ] && command -v gtimeout >/dev/null 2>&1; then
    gtimeout "$secs" "$@"
  else
    perl -e 'alarm shift @ARGV; exec @ARGV or die "exec failed: $!"' "$secs" "$@"
  fi
}

# require CMD HINT...  -- fail loudly instead of letting `|| true` hide a missing tool.
require() {
  local cmd=$1; shift
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "missing: $cmd -- $*" >&2
    exit 1
  fi
}
