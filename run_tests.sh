#!/bin/sh
# Every test in the repo: each folder's unittest files, the shared fight checks and test_lineup.py, then the golem's
# pytest suite. python3 must have pytest (golem/requirements-dev.txt). Stops at the first folder that fails.
#   ./run_tests.sh                    everything (what GitHub runs)
#   ./run_tests.sh ghoul room-4       only tests labelled ghoul or room-4 (lib/labels.py)
#   ./run_tests.sh --labels           the labels and what each covers
# With COVERAGE=1 (needs pytest-cov), it also writes coverage.xml, a Cobertura report for the whole repo,
# and fails if line coverage is under the fail_under floor in .coveragerc (full runs only).
set -e
cd "$(dirname "$0")"
root="$(pwd)"
if [ "$1" = "--labels" ]; then python3 lib/labels.py --labels; exit 0; fi
if [ $# -gt 0 ]; then TEST_LABELS="$*"; fi
export TEST_LABELS
python3 lib/labels.py --check
if [ -n "$TEST_LABELS" ]; then echo "Only tests labelled: $TEST_LABELS"; fi
if [ "$COVERAGE" = 1 ]; then
    export COVERAGE_RCFILE="$root/.coveragerc" COVERAGE_FILE="$root/.coverage"
    rm -f "$root"/.coverage "$root"/.coverage.* "$root"/coverage.xml
    run="python3 -m coverage run --source=$root"
else
    run="python3"
fi
# lib first, then every other folder with unittest files (golem runs on pytest, below)
for d in lib $(ls -d */ | tr -d / | grep -v -x -e lib -e golem); do
    tests=$(cd "$d" && ls test_*.py 2>/dev/null | sed 's/\.py$//')
    [ -n "$tests" ] || continue
    echo "== $d"
    (cd "$d" && $run "$root/lib/labels.py" $tests)
done
echo "== shared fight checks and lineup"
$run lib/labels.py test_fights test_lineup
echo "== golem"
(cd golem && $run -m pytest -q)
if [ "$COVERAGE" = 1 ]; then
    cd "$root"
    python3 -m coverage combine -q
    python3 -m coverage xml -q --fail-under=0 -o coverage.xml
    if [ -n "$TEST_LABELS" ]; then echo "Some tests only, so no coverage floor."; exit 0; fi
    if ! python3 -m coverage report > .coverage-report.txt; then
        tail -2 .coverage-report.txt
        echo "Coverage is under the floor set in .coveragerc (fail_under)."
        exit 1
    fi
    tail -1 .coverage-report.txt
fi
