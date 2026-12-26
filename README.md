# sim
D&D encounter simulator.

Joseph's encounter sims for Echo House. Plain Python 3; only the golem tests need pytest.

Every code folder is a Python package (it has an `__init__.py`), and everything runs from this top folder. A script in a folder runs as a module, named by its folder and file: `python3 -m mara_banshee.mara_banshee --log --seed 7` runs `mara_banshee/mara_banshee.py`. Code imports the same way, by full path (`import lib.engine`, then `lib.engine.batch(...)`; see STYLE.md), with no changes to Python's import path. `lineup.py` and `house_fights.py` stay plain scripts at the top: `python3 lineup.py ...`.

- `lib/`: shared code. `statblock.py` loads a monster's stat block from its settings in `lib/configs/monsters/` and prints it in D&D Beyond's Create Monster form order; the sims read their numbers from the same files. `statblock.ddb(name)` returns the D&D Beyond fields as JSON-ready data. `python3 -m lib.statblock brass_peryton` prints one. Tests: `python3 -m pytest lib/test_statblock.py`
- `party/`: the characters, shared by every sim: sheets, build plans, and the built party at each level (its own README).
- `golem/`: the golem fights (its own README). Tests: `python3 -m pytest golem` (or `./run_tests.sh golem`)
- `peryton/`: the brass peryton (its own README and engine): a Foyer fight and a tower fight, `peryton foyer` and `peryton tower` in `lineup.py`. There's no peryton fight in the Gallery (Joseph, Dec 23). Tests: `./run_tests.sh peryton`
- `mara/`: Mara's echo in Room 15, on the general engine (its own README). Tests: `./run_tests.sh breakfast` and `./run_tests.sh tower`
- `lib/engine.py`: a general fight engine for any combatants on two sides (PCs from `party/`, monsters from `lib/configs/monsters/`). New sims should use it.
- `gremlins/`, `mara_banshee/`, `iago/` and `mara/armor.py`: the Wine Cellar gremlins, Mara's banshee, Iago, and Mara's physical form. They run on `lib/engine.py` through `lib/haunts.py` (resistances, parts, Magic Allergy, fear, deafness, lair actions).
- `gallery/`, `ghouls/`, `scullery/`, `spirits/`: the Gallery warden and death's heads (Room 4), Joseph's poison ghouls in the Family Room (Room 22), Mother Scullery in the Kitchen (Room 10), and the angry spirits from the nursery ward in the Children's Bedroom (Room 23), on `lib/engine.py`. Tests that check Joseph's rulings for the tuned fights: `./run_tests.sh gallery`, likewise `spirits`, `ghoul` and `mara_banshee` (the face-stairs fight as `lineup.py` runs it).
- `lineup.py`: fights in any order, back to back or with rests, carrying HP, slots, Lay on Hands, potions and deaths from one to the next: `python3 lineup.py "gallery, gremlins, short rest, ghouls" --runs 2000` (run it with no arguments for the fight and rest names). `house_fights.py` runs each lineup fight on its own.
- Each sim on `lib/engine.py` has `batch(settings, runs, seed)` (counts over many fights) and `one_fight(settings, seed)` (one fight with its log); its command line calls them.
- A new monster gets its own folder next to these and its stat block and settings in `lib/configs/monsters/`.

## Necessary tools

Python 3.13 and [tox](https://tox.wiki/) (`pip install tox`). Then, from this folder:

- `tox`: installs the dev tools (`golem/requirements-dev.txt`: pytest, pytest-cov, flake8, pylint, mypy) into `.tox/checks` and runs the same checks as GitHub's `tests` check: every test with the 90% coverage floor, then `./lint.sh`. GitHub runs `tox` on every push to this repo and on pull requests from forks; a pull request from this repo shows the push run for its latest commit (`.github/workflows/tests.yml`). The first run installs; later runs reuse the install.
- `tox exec -e checks -- ./run_tests.sh golem` (or `-- ./lint.sh pylint`, or `-- python3 -m pytest lib/test_engine.py`): one command with those tools, without running everything.

## Running things

All the tests at once: `./run_tests.sh`, or `python3 -m pytest` from this folder (`pytest.ini` puts this folder on the import path for the tests, `pythonpath = .`). Every test is a pytest test. It runs in two stages (Joseph, issue #12): every test but the end-to-end ones first, and then, only if they all pass, the tests labelled `end_to_end`, which run whole fights and check their results (seeded runs, win rates, the golem's and the peryton's golden files).

The linters: `./lint.sh` checks that every JSON file is in `lib/jsonfmt.py`'s layout (two-space indents, a coordinate such as `[4, 6]` on one line, since it's one value) and runs flake8 and pylint on the Python files (`./lint.sh json`, `flake8` or `pylint` for one; settings in `.flake8` and `.pylintrc`). They aren't tests, but GitHub runs them in the same `tests` check, after the tests. The coding style itself is in `STYLE.md`.

## Tests

- `lib/test_engine.py` and `lib/test_haunts.py`: the engine's rules one at a time, with the dice fixed: advantage, crits, death saves, opportunity attacks, line of sight, healing and potions, concentration, resistances, parts, fear, falls and legendary actions.
- `test_fights.py` (end-to-end): the tuned fights' results stay near what Joseph's picks gave when he chose them (`STANDARDS`; results to catch accidental changes, not targets he set). `lib/test_engine.py` tests the engine's own rules, and `test_lineup.py` tests `lineup.py`'s (repeatable runs, one outcome each, the party carried over, a character who's down sitting out, the log), each on a small test fight rather than on every real fight (Joseph, PR #21).
- Each fight's folder keeps only the tests of Joseph's rulings for that fight.
- `lib/testkit.py`: what the tests share: small fights to test one rule in (`foe`, `hero`, `room`, `fight`) and fixed dice (`d20s`, `damage`). Tests that only differ by their values are parametrized (`@pytest.mark.parametrize`), and pytest's own fixtures (`monkeypatch`, `tmp_path`) do the setting up.

## Running only some tests (labels)

Every test has labels, which are pytest markers: the engine, a monster, a room (by number only: rooms are used for different things in different eras) or an era. A fight is picked by its room, its monsters and its era, not by its name. `./run_tests.sh` with labels runs only the tests that have any of them:

- `./run_tests.sh mara_banshee`: everything about Mara's banshee (its rulings and its tuned fight)
- `./run_tests.sh room_4`: everything in Room 4 (today the Gallery)
- `./run_tests.sh present` or `antiquity`: every fight in that era of the house (all of them are present so far)
- `./run_tests.sh engine`: the engine's rule tests (after changing `lib/engine.py`, run everything, since every fight uses it)
- `./run_tests.sh warden deaths_head`: more than one label runs the tests with any of them
- `./run_tests.sh --labels`: every label and what it covers
- `./run_tests.sh mara_banshee -- -x -v`: anything after `--` goes to pytest as it is. `python3 -m pytest -m "mara_banshee and not end_to_end"` works too.

Labels are plain pytest markers, listed with what each covers in `pytest.ini` (`markers =`, grouped as the engine, monsters, rooms and eras; names use underscores, as `pytest.mark.<label>` needs). Every test writes its labels out in full (Joseph, Dec 23): a test module sets `pytestmark = [pytest.mark.mara_banshee, pytest.mark.room_30, pytest.mark.present]`, a test class can set its own `pytestmark`, a single test takes `@pytest.mark.<label>`, and the tuned fights' check gives each fight its labels on its line in `test_fights.py` (`TUNED`). A new label is a new line in `pytest.ini`. `--strict-markers` makes a label that isn't listed there an error on a test, and the root `conftest.py` does the same after `-m`. With no labels, `./run_tests.sh` runs everything, and that is what GitHub runs; the coverage floor only applies to that full run.
