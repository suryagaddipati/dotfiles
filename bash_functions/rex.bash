#!/usr/bin/env bash

# Rex's macOS app manages its CLI version; follow Current across updates.
rex_cli_dir="$HOME/Library/Application Support/com.superlogical.rex/RexServer/Versions/Current/Rex Server.app/Contents/MacOS"
if ! command -v rex >/dev/null 2>&1 && [ -x "$rex_cli_dir/rex" ]; then
  export PATH="$rex_cli_dir:$PATH"
fi
unset rex_cli_dir

rex_select_session() {
  local session_id="$1"
  # REX_CLIENT can select an app explicitly when several clients are connected.
  if [ -n "${REX_CLIENT:-}" ]; then
    rex -C "$REX_CLIENT" do session.select session_id="$session_id"
  else
    rex do session.select session_id="$session_id"
  fi
}

rex_smart_session() {
  local name="${1:-$(basename "${PWD:-.}")}" sessions session_id
  name="${name// /-}"
  [ -n "$name" ] && [ "$name" != / ] || name=main
  command -v jq >/dev/null 2>&1 || { echo 'Rex helpers require jq' >&2; return 1; }
  sessions=$(rex ls --json) || return
  session_id=$(printf '%s' "$sessions" | jq -r --arg name "$name" '.sessions[] | select(.label == $name) | .session_id')
  if [[ "$session_id" == *$'\n'* ]]; then
    echo "Multiple Rex sessions named $name; select one in Rex" >&2
    return 1
  fi
  if [ -z "$session_id" ]; then
    session_id=$(rex new "$name" -c "$PWD" --json | jq -er '.session_id') || return
  fi
  rex_select_session "$session_id"
}

terminal_smart_session() {
  if [ -n "${REX_BLOCK:-}" ] && [ -z "${TMUX:-}" ]; then
    rex_smart_session "$@"
  else
    tmux_smart_session "$@"
  fi
}

rex_worktree_window() {
  local branch="$1" worktree_path="$2" background="${3:-false}" windows window_id
  windows=$(rex window ls -s "$REX_BLOCK" --json) || return
  window_id=$(printf '%s' "$windows" | jq -r --arg name "$branch" '.windows[] | select(.label == $name) | .window_id')
  if [[ "$window_id" == *$'\n'* ]]; then
    echo "Multiple Rex tabs named $branch; select one in Rex" >&2
    return 1
  fi
  if [ -n "$window_id" ]; then
    if [ "$background" != true ]; then
      rex focus -s "$REX_BLOCK" "$window_id"
    fi
  else
    rex window new "$branch" -s "$REX_BLOCK" -c "$worktree_path" --focus="$([ "$background" = true ] && echo false || echo true)"
  fi
}
