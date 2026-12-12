# sim

Joseph's encounter sims for Echo House. Plain Python 3; only the golem tests need pytest.

- `lib/`: shared code. `statblock.py` loads a stat block from `lib/monsters/*.json` and prints it in D&D Beyond's Create Monster form order; the sims read their numbers from the same files.
- `golem/`: the golem fights (its own README). Tests: `cd golem && ../.venv/bin/pytest`
- `peryton/`: the brass peryton in the Foyer (its own README). Tests: `cd peryton && python3 -m unittest test_peryton`
- A new monster gets its own folder next to these, and its stat block in `lib/monsters/`.

Setup once: `python3 -m venv .venv && .venv/bin/pip install -r golem/requirements-dev.txt`
