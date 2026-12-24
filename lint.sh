#!/bin/sh
# The linters (Joseph, Dec 24: lint the JSON and Python files, not test them). Needs flake8 and pylint
# (golem/requirements-dev.txt).
#   ./lint.sh            all three
#   ./lint.sh json       every JSON file in the repo is indented two spaces, as python3 -m json.tool --indent 2 writes it
#   ./lint.sh flake8     flake8 on every Python file (settings in .flake8)
#   ./lint.sh pylint     pylint on every Python file (settings in .pylintrc)
# Each prints what it found; the script fails if any of them found something.
cd "$(dirname "$0")"
which="${1:-all}"; status=0
if [ "$which" = all ] || [ "$which" = json ]; then
    echo "== JSON"
    for f in $(git ls-files '*.json'); do
        python3 -m json.tool --indent 2 --no-ensure-ascii "$f" | cmp -s - "$f" || { echo "$f: not indented two spaces (python3 -m json.tool --indent 2 --no-ensure-ascii $f)"; status=1; }
    done
fi
if [ "$which" = all ] || [ "$which" = flake8 ]; then echo "== flake8"; python3 -m flake8 . || status=1; fi
if [ "$which" = all ] || [ "$which" = pylint ]; then echo "== pylint"; python3 -m pylint --recursive=y . || status=1; fi
exit "$status"
