# Optional shell integration. Source after installing zero-intent.
zero() {
    if [ "${1-}" = intent ]; then
        shift
        command zero-intent "$@"
    else
        command zero "$@"
    fi
}
