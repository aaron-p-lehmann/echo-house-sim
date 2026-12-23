#!/bin/sh
# Every test in the repo: each folder's unittest files, test_lineup.py, then the golem's pytest suite.
# python3 must have pytest (golem/requirements-dev.txt). Stops at the first folder that fails.
# With COVERAGE=1 (needs pytest-cov), it also writes coverage.xml, a Cobertura report for the whole repo,
# and fails if line coverage is under the fail_under floor in .coveragerc.
set -e
cd "$(dirname "$0")"
root="$(pwd)"
if [ "$COVERAGE" = 1 ]; then
    export COVERAGE_RCFILE="$root/.coveragerc" COVERAGE_FILE="$root/.coverage"
    rm -f "$root"/.coverage "$root"/.coverage.* "$root"/coverage.xml
    run="python3 -m coverage run --source=$root"
else
    run="python3"
fi
for d in lib peryton mara gallery spirits banshee gremlins ghouls scullery iago; do
    echo "== $d"
    (cd "$d" && $run -m unittest $(ls test_*.py | sed 's/\.py$//'))
done
echo "== lineup"
$run -m unittest test_lineup
echo "== golem"
(cd golem && $run -m pytest -q)
if [ "$COVERAGE" = 1 ]; then
    cd "$root"
    python3 -m coverage combine -q
    python3 -m coverage xml -q --fail-under=0 -o coverage.xml
    if ! python3 -m coverage report > .coverage-report.txt; then
        tail -2 .coverage-report.txt
        echo "Coverage is under the floor set in .coveragerc (fail_under)."
        exit 1
    fi
    tail -1 .coverage-report.txt
fi
