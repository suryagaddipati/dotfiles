#!/bin/bash

GIT_WT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/git-commands/git-wt"

twc() {
    local branch="$1"
    local repo_root=$(git worktree list | head -1 | awk '{print $1}')
    local worktree_path="$repo_root/.worktrees/$branch"
    
    "$GIT_WT" cr "$branch" || return
    [ -d "$worktree_path" ] || return 1
    
    if [ -n "${REX_BLOCK:-}" ] && [ -z "${TMUX:-}" ]; then
        rex_worktree_window "$branch" "$worktree_path"
    elif [ -n "${TMUX:-}" ]; then
        if ! tmux list-windows -F '#W' | grep -q "^${branch}$"; then
            tmux new-window -n "$branch" -c "$worktree_path"
        else
            tmux select-window -t ":$branch"
        fi
    fi
}

tws() {
    local branch="$1"
    local repo_root=$(git worktree list | head -1 | awk '{print $1}')
    local worktree_path="$repo_root/.worktrees/$branch"
    
    if [ "$branch" = "master" ] || [ "$branch" = "main" ]; then
        worktree_path="$repo_root"
    fi
    
    cd "$worktree_path" || return
    
    if [ -n "${REX_BLOCK:-}" ] && [ -z "${TMUX:-}" ]; then
        rex_worktree_window "$branch" "$worktree_path"
    elif [ -n "${TMUX:-}" ]; then
        if ! tmux list-windows -F '#W' | grep -q "^${branch}$"; then
            tmux new-window -n "$branch" -c "$worktree_path"
        else
            tmux select-window -t ":$branch"
        fi
    fi
}

twd() {
    local branch="$1"
    
    # Native Rex tabs remain open so deletion cannot close this shell mid-command.
    if [ -n "${TMUX:-}" ] && tmux list-windows -F '#W' | grep -q "^${branch}$"; then
        tmux kill-window -t ":$branch"
    fi
    
    "$GIT_WT" d "$branch"
}

twl() {
    "$GIT_WT" l
}

twsync() {
    local repo_root=$(git worktree list | head -1 | awk '{print $1}')
    
    if [ -d "$repo_root/.worktrees" ]; then
        for worktree_path in "$repo_root"/.worktrees/*/; do
            if [ -d "$worktree_path" ]; then
                local branch=$(basename "$worktree_path")
                if [ -n "${REX_BLOCK:-}" ] && [ -z "${TMUX:-}" ]; then
                    rex_worktree_window "$branch" "$worktree_path" true || return
                elif ! tmux list-windows -F '#W' | grep -q "^${branch}$"; then
                    tmux new-window -n "$branch" -c "$worktree_path"
                fi
            fi
        done
    fi
}

twi() {
    local repo_root=$(git worktree list | head -1 | awk '{print $1}')
    local worktrees=()
    
    worktrees+=("master")
    
    if [ -d "$repo_root/.worktrees" ]; then
        for dir in "$repo_root"/.worktrees/*/; do
            if [ -d "$dir" ]; then
                worktrees+=($(basename "$dir"))
            fi
        done
    fi
    
    local selected=$(printf '%s\n' "${worktrees[@]}" | fzf --height=40% --reverse)
    
    if [ -n "$selected" ]; then
        tws "$selected"
    fi
}

