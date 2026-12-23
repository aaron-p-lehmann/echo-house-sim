# lib

Shared code for Joseph's encounter sims (peryton/ and golem/). Plain Python 3, no installs.

- `statblock.py`: loads a monster from `monsters/*.json` and prints it field by field in the order of D&D Beyond's homebrew Create Monster form. `python3 statblock.py brass_peryton`. In code, `ddb("brass_peryton")` (a name or the stat block dict) returns the form fields as JSON-ready data for an API, and `ddb_text()` the same as Markdown. Test: `python3 -m pytest lib/test_statblock.py`
- `monsters/*.json`: one stat block per file. Sims read their numbers from here (`load`, `attack`, `mod`, `avg`), so the sim and the printed stat block can't drift apart.
- `brass_peryton_ddb.md`: the peryton, ready to type into D&D Beyond.

To use it from another sim, add `../lib` to `sys.path` and `import statblock`.
