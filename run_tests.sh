#!/bin/sh
# Every test in the repo, on pytest (python3 needs pytest: golem/requirements-dev.txt). Labels are the pytest markers listed in pytest.ini.
#   ./run_tests.sh                    everything (what GitHub runs)
#   ./run_tests.sh ghoul room_4       only the tests labelled ghoul or room_4 (python3 -m pytest -m "ghoul or room_4")
#   ./run_tests.sh --labels           the labels and what each covers
#   ./run_tests.sh ghoul -- -x -v     anything after -- goes to pytest as it is
# With COVERAGE=1 (needs pytest-cov), it also writes coverage.xml, a Cobertura report for the whole repo, and fails if
# line coverage is under the fail_under floor in .coveragerc (full runs only).
set -e
cd "$(dirname "$0")"
if [ "$1" = "--labels" ]; then   # the markers list in pytest.ini, with its # group lines as headings
    echo "Labels (./run_tests.sh LABEL ... runs every test with any of them):"
    sed -n '/^markers *=/,/^[^ #]/s/^    //p' pytest.ini | sed -e 's/^# \(.*\)/\n\1:/' -e 's/^\([a-z]\)/  \1/'; exit 0
fi
marks=""
while [ $# -gt 0 ] && [ "$1" != "--" ]; do marks="${marks:+$marks or }$1"; shift; done
if [ "$1" = "--" ]; then shift; fi
if [ -n "$marks" ]; then set -- -m "$marks" "$@"; echo "Only tests labelled: $marks"; fi
if [ "$COVERAGE" = 1 ]; then
    rm -f .coverage .coverage.* coverage.xml
    floor=$(sed -n 's/^fail_under *= *//p' .coveragerc)
    if [ -n "$marks" ]; then floor=0; echo "Some tests only, so no coverage floor."; fi
    set -- --cov=. --cov-config=.coveragerc --cov-report=xml:coverage.xml --cov-report=term --cov-fail-under="$floor" "$@"
fi
status=0; python3 -m pytest "$@" || status=$?
if [ "$status" = 5 ] && [ -n "$marks" ]; then echo "No tests have those labels yet."; exit 0; fi   # pytest's "no tests ran"
exit "$status"
