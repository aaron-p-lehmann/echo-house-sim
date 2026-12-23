#!/bin/sh
# Every test in the repo: each folder's unittest files, test_lineup.py, then the golem's pytest suite.
# python3 must have pytest (golem/requirements-dev.txt). Stops at the first folder that fails.
set -e
cd "$(dirname "$0")"
for d in lib peryton mara gallery spirits banshee gremlins ghouls scullery iago; do
    echo "== $d"
    (cd "$d" && python3 -m unittest $(ls test_*.py | sed 's/\.py$//'))
done
echo "== lineup"
python3 -m unittest test_lineup
echo "== golem"
(cd golem && python3 -m pytest -q)
