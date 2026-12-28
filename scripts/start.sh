#!/bin/sh
# Use a single supervisor for local and Docker launches, including interrupted seeds.
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/python -m scripts.dashboard "$@"
