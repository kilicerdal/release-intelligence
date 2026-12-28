#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = full ]; then
  sh scripts/verify_launch.sh
fi
exec .venv/bin/python scripts/verify.py "$@"
