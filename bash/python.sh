# Compiled bytecode goes to one cache folder, not __pycache__ dirs in repos.
# Roughly halves pytest startup (2.5 s -> 1.2 s measured in inventory).
export PYTHONPYCACHEPREFIX="$HOME/.cache/pycache"
unset PYTHONDONTWRITEBYTECODE
export PYTHONWARNINGS="ignore"

# pipsi
if [ -d ~/.local/bin ];then
    export PATH=~/.local/bin:$PATH
fi

if [ -f ~/.pythonstartup ]; then
    export PYTHONSTARTUP=~/.pythonstartup
fi

# pip bash completion start
# _pip_completion()
# {
#     COMPREPLY=( $( COMP_WORDS="${COMP_WORDS[*]}" \
#                     COMP_CWORD=$COMP_CWORD \
#                     PIP_AUTO_COMPLETE=1 $1 ) )
# }
# complete -o default -F _pip_completion pip
# pip bash completion end
