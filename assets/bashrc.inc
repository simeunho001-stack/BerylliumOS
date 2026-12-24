
# BerylliumOS — apply the selected prompt to new interactive Bash terminals.
if [[ $EUID -ne 0 && $- == *i* && -t 0 && -z ${TMIBO_BORROWED:-} ]] && /usr/local/bin/tmibo --is-guided; then
    exec /usr/local/bin/tmibo --guided
fi
unset TMIBO_BORROWED
