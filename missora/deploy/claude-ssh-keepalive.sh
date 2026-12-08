#!/usr/bin/env bash
# Keeps the "itkeys-ssh" Claude Code session running: starts it in tmux whenever it is not running.
# The conversation to reopen is read from ~/.config/itkeys/ssh-session-id (one session ID).
SESSION="${KEEPALIVE_SESSION:-itkeys-ssh}"
PATTERN="${KEEPALIVE_PATTERN:-claude --remote-control itkeys-ssh}"
ID_FILE="${KEEPALIVE_ID_FILE:-$HOME/.config/itkeys/ssh-session-id}"
TRANSCRIPTS="$HOME/.claude/projects/-home-omarajraoui5-ITKEYS"

default_command() {
  local id
  id="$(cat "$ID_FILE" 2>/dev/null)"
  if [ -n "$id" ] && [ -f "$TRANSCRIPTS/$id.jsonl" ]; then
    echo "claude --remote-control itkeys-ssh --resume $id --permission-mode bypassPermissions"
  else
    echo "claude --remote-control itkeys-ssh --permission-mode bypassPermissions"
  fi
}

while true; do
  if ! pgrep -u "$(id -u)" -f "$PATTERN" >/dev/null; then
    tmux kill-session -t "=$SESSION" 2>/dev/null
    echo "Starting $SESSION"
    tmux new-session -d -s "$SESSION" -c "$HOME/ITKEYS" "${KEEPALIVE_COMMAND:-$(default_command)}"
  fi
  [ -n "$KEEPALIVE_ONCE" ] && exit 0
  sleep 30
done
