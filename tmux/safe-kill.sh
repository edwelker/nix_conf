#!/bin/bash
# Kill a tmux pane or window, but ask first if an AI agent (claude/copilot) is running in it.
# usage: safe-kill.sh pane|window <target-id>
kind=$1 target=$2
if [ "$kind" = window ]; then
  agents=$(tmux list-panes -t "$target" -F '#{pane_current_command}' | grep -Ec '^(claude|copilot)$')
else
  agents=$(tmux display-message -p -t "$target" '#{pane_current_command}' | grep -Ec '^(claude|copilot)$')
fi
if [ "$agents" -gt 0 ]; then
  tmux confirm-before -p "Agent running in this $kind ($agents). Kill it anyway? (y/n)" "kill-$kind -t $target"
elif [ "$kind" = window ]; then
  tmux confirm-before -p "kill-window $(tmux display-message -p -t "$target" '#W')? (y/n)" "kill-window -t $target"
else
  tmux kill-pane -t "$target"
fi
