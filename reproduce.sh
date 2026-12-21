#!/bin/sh
set -eu
cd "$(dirname "$0")"
case "${1:-}" in
  '') python3 -m unittest discover -s tests; python3 run.py ;;
  --full|--original)
    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install --only-binary=:all: -r requirements.txt
    python fetch.py
    python prepare.py
    python search_output.py
    python run.py --rebuilt --out data/rebuilt
    diff -ru results data/rebuilt
    if [ "$1" = "--original" ]; then
      python -m pip install --only-binary=:all: -r original-requirements.txt
      python check_original.py
    fi ;;
  *) echo 'Usage: ./reproduce.sh [--full|--original]' >&2; exit 2 ;;
esac
