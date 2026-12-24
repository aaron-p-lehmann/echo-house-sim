#!/bin/sh
# The linters (Joseph, Dec 24: lint the JSON and Python files, not test them). Needs flake8 and pylint
# (golem/requirements-dev.txt).
#   ./lint.sh            all three
#   ./lint.sh json       every JSON file in the repo is in lib/jsonfmt.py's layout (two-space indents,
#                        arrays of numbers on one line)
#   ./lint.sh flake8     flake8 on every Python file (settings in .flake8)
#   ./lint.sh pylint     pylint on every Python file (settings in .pylintrc)
# Each prints what it found; the script fails if any of them found something.
cd "$(dirname "$0")"
which="${1:-all}"; status=0
if [ "$which" = all ] || [ "$which" = json ]; then
    echo "== JSON"
    git ls-files -z '*.json' | xargs -0 python3 lib/jsonfmt.py --check || status=1
fi
if [ "$which" = all ] || [ "$which" = flake8 ]; then echo "== flake8"; python3 -m flake8 . || status=1; fi
if [ "$which" = all ] || [ "$which" = pylint ]; then echo "== pylint"; python3 -m pylint --recursive=y . || status=1; fi
exit "$status"
