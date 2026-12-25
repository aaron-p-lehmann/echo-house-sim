#!/bin/sh
# Every test in the repo, on pytest (python3 needs pytest: golem/requirements-dev.txt). Labels are the pytest markers listed in pytest.ini.
#   ./run_tests.sh                    everything (what GitHub runs)
#   ./run_tests.sh ghoul room_4       only the tests labelled ghoul or room_4 (python3 -m pytest -m "ghoul or room_4")
#   ./run_tests.sh --labels           the labels and what each covers
#   ./run_tests.sh ghoul -- -x -v     anything after -- goes to pytest as it is
# Two stages (Joseph, issue #12): every test but the end_to_end ones first, then, only if they all pass, the
# end_to_end ones (whole fights run and their results checked). Labels pick from both.
# With COVERAGE=1 (needs pytest-cov), it also writes coverage.xml, a Cobertura report for the whole repo from both
# stages, and fails if line coverage is under the fail_under floor in .coveragerc (full runs only).
set -e
cd "$(dirname "$0")"
if [ "$1" = "--labels" ]; then   # the markers list in pytest.ini, with its # group lines as headings
    echo "Labels (./run_tests.sh LABEL ... runs every test with any of them):"
    sed -n '/^markers *=/,/^[^ #]/s/^    //p' pytest.ini | sed -e 's/^# \(.*\)/\n\1:/' -e 's/^\([a-z]\)/  \1/'; exit 0
fi
marks=""
while [ $# -gt 0 ] && [ "$1" != "--" ]; do marks="${marks:+$marks or }$1"; shift; done
if [ "$1" = "--" ]; then shift; fi
if [ -n "$marks" ]; then echo "Only tests labelled: $marks"; fi
pick() { echo "${marks:+($marks) and }$1"; }   # the -m for one stage
first=""; second=""
if [ "$COVERAGE" = 1 ]; then
    rm -f .coverage .coverage.* coverage.xml
    floor=$(sed -n 's/^fail_under *= *//p' .coveragerc)
    if [ -n "$marks" ]; then floor=0; echo "Some tests only, so no coverage floor."; fi
    # the floor (also in .coveragerc) is checked once both stages have run
    first="--cov=. --cov-config=.coveragerc --cov-report= --cov-fail-under=0"
    second="--cov=. --cov-config=.coveragerc --cov-append --cov-report=xml:coverage.xml --cov-report=term"
    second="$second --cov-fail-under=$floor"
fi
stage() {   # stage NAME MARKS EXTRA...: one pytest run; 5 (no tests had the labels) counts as a pass
    name=$1; picked=$2; shift 2
    echo "== $name"
    status=0; python3 -m pytest -m "$picked" "$@" || status=$?
    if [ "$status" = 5 ]; then echo "No tests with those labels in this stage."; return 0; fi
    return "$status"
}
# shellcheck disable=SC2086  # the coverage options are separate words
stage "Every test but the end-to-end ones" "$(pick "not end_to_end")" $first "$@" || exit $?
# shellcheck disable=SC2086
stage "End-to-end: whole fights" "$(pick end_to_end)" $second "$@"
