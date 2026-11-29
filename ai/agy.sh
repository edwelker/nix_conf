export AGY_CLI_AUTO_COMPACT_OVERRIDE="150K"
export AGY_GEMINI_KEY_REF="op://Home CLI Secrets/Google AI Studio - Antigravity/credential"

unalias agy-api 2>/dev/null
function agy-api {
  for cmd in jq op; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
      echo "Error: $cmd is required (install via Homebrew)." >&2
      return 1
    fi
  done

  local token_file="$HOME/.config/agy/op-token"
  local api_key

  if [ -r "$token_file" ]; then
    api_key=$(OP_SERVICE_ACCOUNT_TOKEN="$(<"$token_file")" op read "$AGY_GEMINI_KEY_REF")
  else
    api_key=$(op read "$AGY_GEMINI_KEY_REF")
  fi

  if [ -z "$api_key" ]; then
    echo "Error: Failed to read API key from 1Password ($AGY_GEMINI_KEY_REF)." >&2
    return 1
  fi

  local settings="$HOME/.gemini/antigravity-cli/settings.json"
  mkdir -p "$(dirname "$settings")"
  [ -f "$settings" ] || echo '{}' > "$settings"

  local backup
  backup=$(mktemp)
  cp -f "$settings" "$backup"

  trap 'mv -f "$backup" "$settings" && chmod 600 "$settings"; trap - RETURN INT TERM' RETURN INT TERM

  local tmp
  tmp=$(mktemp)
  jq '.modelProvider = "gemini" | .model = "Gemini 4 Neon (Medium)"' "$settings" >| "$tmp" && mv -f "$tmp" "$settings"
  chmod 600 "$settings"

  GEMINI_API_KEY="$api_key" agy "$@"
}
