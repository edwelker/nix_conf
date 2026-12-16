#!/usr/bin/env bash
# Tests for npmrc-env-auth. Runs entirely in a temp HOME with a fake npm.
set -euo pipefail

SCRIPT="$(CDPATH="" cd "$(dirname "$0")" && pwd)/npmrc-env-auth"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

export HOME="$WORK/home"
STUB_DIR="$WORK/stub"
export STUB_LOG="$WORK/npm.log"
mkdir -p "$HOME" "$STUB_DIR"
export PATH="$STUB_DIR:$PATH"
cd "$HOME" # so a check that runs in the caller's cwd is caught

REGISTRY="https://registry.example.com/npm/repo/"
FAKE_USER="fakeuser"
FAKE_KEY="FAKEKEY-not-a-real-secret"
NPMRC="$HOME/.npmrc"
CONF="$HOME/private.conf"

cat >"$STUB_DIR/npm" <<'EOF'
#!/usr/bin/env bash
{
  echo "args: $*"
  echo "cwd: $PWD"
  echo "auth: ${NPM_REGISTRY_AUTH-}"
} >>"$STUB_LOG"
if [ "${NPM_STUB_FAIL-}" = 1 ]; then
  echo "npm error code E401" >&2
  echo "npm error Unable to authenticate, token=leaky-value" >&2
  exit 1
fi
if [ "${NPM_STUB_FAIL-}" = 2 ]; then
  echo "npm error code ENOTFOUND" >&2
  exit 1
fi
echo "1.2.3"
EOF
chmod +x "$STUB_DIR/npm"

failures=0
pass() { echo "ok   - $1"; }
fail() { echo "FAIL - $1"; failures=$((failures + 1)); }

assert_eq() { # name expected actual
  if [ "$2" = "$3" ]; then pass "$1"; else fail "$1 (expected '$2', got '$3')"; fi
}
assert_contains() { # name haystack needle
  if grep -qF -- "$3" <<<"$2"; then pass "$1"; else fail "$1 (missing '$3')"; fi
}
assert_lacks() { # name haystack needle
  if grep -qF -- "$3" <<<"$2"; then fail "$1 (found '$3')"; else pass "$1"; fi
}

reset_fixtures() {
  rm -f "$HOME"/.npmrc.bak.* "$STUB_LOG"
  cat >"$NPMRC" <<'EOF'
registry=https://old.example.org/npm/
//registry.example.com/npm/repo/:_authToken=STALE-TOKEN
//registry.example.com/npm/repo/:_auth=STALE-AUTH
//registry.example.com/npm/repo/:_password=STALE-PASSWORD
//registry.example.com/npm/repo/:username=staleuser
//registry.example.com/npm/repo/:always-auth=true
//other.example.org/:_authToken=KEEP-OTHER-TOKEN
save-exact=true
EOF
  cat >"$CONF" <<EOF
export FAKE_USER_VAR="$FAKE_USER"
export FAKE_KEY_VAR="$FAKE_KEY"
EOF
  unset NPM_REGISTRY_AUTH NPM_STUB_FAIL || true
}

run_setup() {
  "$SCRIPT" --registry "$REGISTRY" --user-var FAKE_USER_VAR --key-var FAKE_KEY_VAR \
    --conf "$CONF"
}

mode_of() { stat -f %Lp "$1" 2>/dev/null || stat -c %a "$1"; }

echo "# setup rewrites npmrc"
reset_fixtures
out=$(run_setup 2>&1)
npmrc_text=$(cat "$NPMRC")
assert_lacks "stale _authToken removed" "$npmrc_text" "STALE-TOKEN"
assert_lacks "stale _auth removed" "$npmrc_text" "STALE-AUTH"
assert_lacks "stale _password removed" "$npmrc_text" "STALE-PASSWORD"
assert_lacks "stale username removed" "$npmrc_text" "staleuser"
assert_lacks "stale always-auth removed" "$npmrc_text" "always-auth"
assert_lacks "old registry line removed" "$npmrc_text" "old.example.org"
assert_contains "other host token kept" "$npmrc_text" "//other.example.org/:_authToken=KEEP-OTHER-TOKEN"
assert_contains "unrelated line kept" "$npmrc_text" "save-exact=true"
assert_contains "registry line added" "$npmrc_text" "registry=$REGISTRY"
# shellcheck disable=SC2016  # literal ${...} reference is what npm expands
auth_ref='//registry.example.com/npm/repo/:_auth=${NPM_REGISTRY_AUTH}'
assert_contains "auth reference added" "$npmrc_text" "$auth_ref"
assert_eq "npmrc mode" "600" "$(mode_of "$NPMRC")"
backups=("$HOME"/.npmrc.bak.*)
assert_eq "one backup created" "1" "${#backups[@]}"
assert_contains "backup holds the old token" "$(cat "${backups[0]}")" "STALE-TOKEN"
assert_eq "backup mode" "600" "$(mode_of "${backups[0]}")"
assert_contains "summary names the backup" "$out" "${backups[0]}"
assert_contains "summary says to open a new shell" "$out" "Open a new shell"

echo "# setup adds the conf line once"
marker_count() { grep -c '# npmrc-env-auth' "$CONF" || true; }
assert_eq "one conf line after first run" "1" "$(marker_count)"
run_setup >/dev/null 2>&1
assert_eq "one conf line after second run" "1" "$(marker_count)"
assert_contains "conf line has var names only" "$(cat "$CONF")" \
  "export NPM_REGISTRY_AUTH=\"\$(printf '%s:%s' \"\$FAKE_USER_VAR\" \"\$FAKE_KEY_VAR\" | base64 | tr -d '\\n')\"  # npmrc-env-auth"
assert_lacks "conf line has no key value" "$(grep '# npmrc-env-auth' "$CONF")" "$FAKE_KEY"
assert_contains "existing conf lines kept" "$(cat "$CONF")" "export FAKE_USER_VAR="

echo "# setup's check sees the base64 auth"
reset_fixtures
out=$(run_setup 2>&1)
expected=$(printf '%s:%s' "$FAKE_USER" "$FAKE_KEY" | base64 | tr -d '\n')
assert_contains "stub saw base64 user:key" "$(cat "$STUB_LOG")" "auth: $expected"
assert_contains "setup check reports OK" "$out" "npm auth: OK ($REGISTRY)"
assert_contains "check passes the registry" "$(cat "$STUB_LOG")" "--registry $REGISTRY"
assert_contains "check uses fetch-retries=0" "$(cat "$STUB_LOG")" "--fetch-retries=0"
assert_eq "check does not run in HOME" "0" "$(grep -cxF "cwd: $HOME" "$STUB_LOG" || true)"

echo "# --check failure modes"
export NPM_REGISTRY_AUTH="$expected"
NPM_STUB_FAIL=1 "$SCRIPT" --check >"$WORK/out" 2>&1 && status=0 || status=$?
assert_eq "E401 exits 1" "1" "$status"
assert_contains "E401 reported" "$(cat "$WORK/out")" "npm auth: FAILED (E401)"
assert_contains "stop-and-ask line printed" "$(cat "$WORK/out")" "Stop and ask the owner to refresh the registry key"
assert_lacks "npm's other output not echoed" "$(cat "$WORK/out")" "leaky-value"

NPM_STUB_FAIL=2 "$SCRIPT" --check >"$WORK/out" 2>&1 && status=0 || status=$?
assert_eq "ENOTFOUND exits 1" "1" "$status"
assert_contains "ENOTFOUND reported" "$(cat "$WORK/out")" "npm auth: FAILED (ENOTFOUND)"
assert_contains "non-auth failure says stop" "$(cat "$WORK/out")" "Stop and ask the owner"
assert_lacks "non-auth failure does not blame the key" "$(cat "$WORK/out")" "refresh the registry key"

unset NPM_REGISTRY_AUTH
"$SCRIPT" --check >"$WORK/out" 2>&1 && status=0 || status=$?
assert_eq "unset auth var exits 1" "1" "$status"
assert_contains "unset auth var reported" "$(cat "$WORK/out")" "npm auth: FAILED (NPM_REGISTRY_AUTH is not set"

NPM_REGISTRY_AUTH="" "$SCRIPT" --check >"$WORK/out" 2>&1 && status=0 || status=$?
assert_eq "empty auth var exits 1" "1" "$status"

OTHER_AUTH="$expected" "$SCRIPT" --check --auth-var OTHER_AUTH >"$WORK/out" 2>&1 && status=0 || status=$?
assert_eq "--auth-var honoured" "0" "$status"
assert_contains "--check OK message" "$(cat "$WORK/out")" "npm auth: OK"

echo "# secrets stay out of output"
reset_fixtures
{ run_setup 2>&1; NPM_STUB_FAIL=1 run_setup 2>&1 || true; } >"$WORK/all-out"
assert_lacks "key value absent from output" "$(cat "$WORK/all-out")" "$FAKE_KEY"
assert_lacks "encoded auth absent from output" "$(cat "$WORK/all-out")" "$expected"

echo "# bad args exit 2"
expect_exit_2() { # name args...
  local name="$1" status=0
  shift
  "$SCRIPT" "$@" >/dev/null 2>"$WORK/err" || status=$?
  assert_eq "$name" "2" "$status"
}
expect_exit_2 "unknown arg" --bogus
expect_exit_2 "no args"
expect_exit_2 "missing key-var" --registry "$REGISTRY" --user-var A --conf "$CONF"
expect_exit_2 "http registry" --registry http://registry.example.com/npm/ \
  --user-var A --key-var B --conf "$CONF"
expect_exit_2 "bad var name" --registry "$REGISTRY" --user-var 'A-B' --key-var B --conf "$CONF"
expect_exit_2 "bad auth var name" --registry "$REGISTRY" --user-var A --key-var B \
  --conf "$CONF" --auth-var '1BAD'
expect_exit_2 "missing conf file" --registry "$REGISTRY" --user-var A --key-var B \
  --conf "$WORK/nope.conf"
expect_exit_2 "flag without value" --registry

echo
if [ "$failures" -eq 0 ]; then echo "all tests passed"; else echo "$failures test(s) failed"; exit 1; fi
