# Load the Tinker credential before the Rex agent starts.
rex-agent() {
  local base_url="${REX_AGENT_BASE_URL:-https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1}"
  local model="${REX_AGENT_MODEL:-thinkingmachines/Inkling-2-Mini:peft:65536:free}"
  export REX_AGENT_BASE_URL="$base_url"
  export REX_AGENT_MODEL="$model"
  if [ -n "${REX_AGENT_API_KEY:-}" ] && [[ "$REX_AGENT_API_KEY" != op://* ]]; then
    python3 "$DOTFILES_DIR/agent/rex_agent.py" "$@"
    return $?
  fi
  if [ -n "${TINKER_API_KEY:-}" ] && [[ "$TINKER_API_KEY" != op://* ]]; then
    REX_AGENT_API_KEY="$TINKER_API_KEY" \
      python3 "$DOTFILES_DIR/agent/rex_agent.py" "$@"
    return $?
  fi
  if ! command -v op >/dev/null 2>&1; then
    printf '%s\n' 'rex-agent needs 1Password CLI: brew install --cask 1password-cli' >&2
    return 1
  fi
  REX_AGENT_API_KEY="${TINKER_API_KEY_REF:-op://Personal/Tinker/credential}" \
    op run --no-masking -- python3 "$DOTFILES_DIR/agent/rex_agent.py" "$@"
}
