#!/bin/sh
# Keep the demo database and its random local password across restarts.
set -eu
umask 077
cd "$(dirname "$0")/.."
action=${1:-start}
project=release-intelligence-demo
password_file=.local/compose/db-password
case "$action" in
    start|stop|status) ;;
    *) echo "Usage: sh scripts/docker-demo.sh [start|stop|status]" >&2; exit 2 ;;
esac
port=${RI_DASHBOARD_PORT:-3000}
case "$port" in
    *[!0-9]*|0*|??????*) echo 'Choose a port from 1 to 65535.' >&2; exit 2 ;;
esac
if [ "$port" -gt 65535 ]; then echo 'Choose a port from 1 to 65535.' >&2; exit 2; fi
if ! docker compose version >/dev/null 2>&1 || ! docker info >/dev/null 2>&1; then
    echo "Start your Docker engine with the Compose plugin, then try again." >&2
    exit 1
fi
if [ -L .local ] || [ -L .local/compose ] || [ -L "$password_file" ]; then
    echo "The local demo password and its folders must not be symbolic links." >&2
    exit 1
fi
if [ -e "$password_file" ] && { [ ! -f "$password_file" ] || [ ! -s "$password_file" ]; }; then
    echo "Invalid or empty demo password file. Restore $password_file from the original demo." >&2
    exit 1
fi
if [ ! -e "$password_file" ]; then
    volumes=$(docker volume ls --format '{{.Name}}')
    if printf '%s\n' "$volumes" | grep -Fxq "${project}_records"; then
        echo "Existing demo volume detected. Restore $password_file before restarting." >&2
        exit 1
    fi
    if [ "$action" != start ]; then echo 'No local demo has been started.'; exit 0; fi
    mkdir -p .local/compose
    secret=$(od -An -N24 -tx1 /dev/urandom | tr -d '[:space:]')
    [ "${#secret}" -eq 48 ] || exit 1
    (set -C; printf '%s\n' "$secret" > "$password_file")
fi
RI_DB_PASSWORD=$(cat "$password_file")
case "$RI_DB_PASSWORD" in
    ''|*[!0-9a-f]*) echo "Invalid demo password file." >&2; exit 1 ;;
esac
if [ "${#RI_DB_PASSWORD}" -ne 48 ]; then echo "Incomplete demo password file." >&2; exit 1; fi
chmod 600 "$password_file"
export RI_DB_PASSWORD RI_DASHBOARD_PORT="$port"
compose_demo() {
    docker compose --env-file /dev/null -p "$project" -f compose.yaml "$@"
}
case "$action" in
    stop) compose_demo down ;;
    status) compose_demo ps ;;
    start)
        compose_demo up --build --wait
        printf 'Open http://127.0.0.1:%s/decision\n' "$port"
        printf 'Five-minute guide http://127.0.0.1:%s/start\n' "$port"
        printf 'Evidence lab http://127.0.0.1:%s/lab\n' "$port"
        printf 'Stop with sh scripts/docker-demo.sh stop\n'
        ;;
esac
