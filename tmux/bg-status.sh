#!/usr/bin/env bash
out=""
if [ -f "/tmp/awake.${USER}.pid" ] && kill -0 "$(cat "/tmp/awake.${USER}.pid")" 2>/dev/null; then
    out+="#[fg=color220]☕#[default] "
fi
if [ -f "/tmp/greendot.${USER}.pid" ] && kill -0 "$(cat "/tmp/greendot.${USER}.pid")" 2>/dev/null; then
    out+="#[fg=color42]●#[default] "
fi
if [ -n "$out" ]; then
    printf ' %s' "$out"
fi
# tmux 3.8 reports any #() job that exits non-zero, so always succeed.
exit 0
