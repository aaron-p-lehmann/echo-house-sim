# sim
D&D encounter simulator.

Joseph's encounter sims for Echo House. Plain Python 3; only the golem tests need pytest.

- `lib/`: shared code. `statblock.py` loads a stat block from `lib/monsters/*.json` and prints it in D&D Beyond's Create Monster form order; the sims read their numbers from the same files. `statblock.ddb(name)` returns the D&D Beyond fields as JSON-ready data. Tests: `cd lib && python3 -m unittest test_statblock`
- `party/`: the characters, shared by every sim: sheets, build plans, and the built party at each level (its own README).
- `golem/`: the golem fights (its own README). Tests: `cd golem && ../.venv/bin/pytest`
- `peryton/`: the brass peryton in the Foyer (its own README). Tests: `cd peryton && python3 -m unittest test_peryton`
- `mara/`: Mara's echo in Room 15, on the general engine (its own README). Tests: `cd mara && python3 -m unittest test_mara`
- `lib/engine.py`: a general fight engine for any combatants on two sides (PCs from `party/`, monsters from `lib/monsters/`). New sims should use it.
- `gremlins/`, `banshee/`, `iago/` and `mara/armor.py`: the Wine Cellar gremlins, Mara's banshee, Iago, and Mara's physical form. They run on `lib/engine.py` through `lib/haunts.py` (resistances, parts, Magic Allergy, fear, deafness, lair actions).
- `gallery/`, `ghouls/`, `scullery/`, `spirits/`: the Gallery warden and death's heads (Room 4), Joseph's poison ghouls in the Family Room (Room 22), Mother Scullery in the Kitchen (Room 10), and the angry spirits from the nursery ward in the Children's Bedroom (Room 23), on `lib/engine.py`. Tests that check Joseph's rulings for the tuned fights: `cd gallery && python3 -m unittest test_gallery`, likewise `spirits` (`test_spirits`) and `banshee` (`test_banshee`, the face-stairs fight as `lineup.py` runs it).
- `lineup.py`: fights in any order, back to back or with rests, carrying HP, slots, Lay on Hands, potions and deaths from one to the next: `python3 lineup.py "gallery, gremlins, short rest, ghouls" --runs 2000` (run it with no arguments for the fight and rest names). `house_fights.py` runs each lineup fight on its own.
- Each sim has an `api.py` with one function, `simulate(request) -> dict`: a JSON-style request in, JSON-style results out, no printing or file writes, each run on its own random generator. The command-line scripts are thin wrappers around it, so a web page or REST API can call it directly later.
- A new monster gets its own folder next to these, its stat block in `lib/monsters/`, and an `api.py` the same way.

Setup once: `python3 -m venv .venv && .venv/bin/pip install -r golem/requirements-dev.txt`

All the tests at once: `./run_tests.sh` (needs pytest for the golem). GitHub runs it on every push (`.github/workflows/tests.yml`).
