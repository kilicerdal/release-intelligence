#!/bin/sh
# Extra release gates stay separate from the historical unit-test inventory.
set -eu
cd "$(dirname "$0")/.."
exec .venv/bin/python -I -S scripts/release_stages.py launch
