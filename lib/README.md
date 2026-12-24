# lib

Shared code for Joseph's encounter sims (peryton/ and golem/). Plain Python 3, no installs.

- `statblock.py`: loads a monster (`find(key)`: its settings in `configs/monsters/` if it has them, else `monsters/<key>.json`) and prints it field by field in the order of D&D Beyond's homebrew Create Monster form. `python3 statblock.py brass_peryton`. In code, `ddb("brass_peryton")` (a name or the stat block dict) returns the form fields as JSON-ready data for an API, and `ddb_text()` the same as Markdown. Test: `python3 -m pytest lib/test_statblock.py`
- `monsters/*.json`: one stat block per file, for the monsters that don't have settings yet. Sims read their numbers through `find` (and `attack`, `mod`, `avg`), so the sim and the printed stat block can't drift apart. A monster that gets settings moves its stat block into them, and its file here goes (the scarecrow and the carrionette so far).
- `brass_peryton_ddb.md`: the peryton, ready to type into D&D Beyond.

To use it from another sim, add `../lib` to `sys.path` and `import statblock`.

## Settings (`settings.py`, `configs/`)

Checked settings, built from plain data (Joseph, Dec 23). Each set of settings has a defaults file and a schema file, both JSON:

- `configs/monster.schema.json`: the settings every monster has: its whole stat block (`name`, `size`, `ac`, `hp` (the maximum of its hit dice), `abilities`, `actions` and the rest; the optional parts, like `languages` or `traits`, may be left out), `description` (what it is in the game fiction) and `source` (a web address of the source monster). Their tests are in `COMMON` in `test_monster_settings.py`, and every monster type gets them.
- `configs/fight.schema.json` and `configs/fights/<fight>.defaults.json` and `.schema.json`: a fight's settings (the bedroom fight so far): its room, era, where each place in the marching order starts, surprise, and its monsters, each with its kind, name, square, the round it wakes and this fight's `changes` to its settings, checked against that monster's schema (`settings.fight("spirits", changes)`). The party and its level are never in a fight's settings (Joseph, Dec 23): they're given when the fight is run.
- `configs/monsters/<monster>.defaults.json` and `.schema.json`: one monster type's settings, e.g. the scarecrow's glare and claws. Its schema starts with `"inherits": "monster"`, which gives it every setting of `monster.schema.json`; the defaults file gives all of them values. A fight can change any of them for its own monsters, and the change is checked the same way.
- In code: `settings.monster("scarecrow", {"ac": 13, "hp": 48})` gives the checked settings, or raises `settings.SettingError` naming the setting, the value and what's allowed. `settings.load(defaults_file, schema_file)` does the same for any pair of files; a file that isn't JSON or a schema the checker doesn't understand raises `settings.SchemaError`.
- A schema uses a small part of JSON Schema: `type`, `enum`, `minimum`, `maximum`, `items`, `minItems`, `maxItems`, `format: "uri"` and `description` (what the setting is for, and Joseph's ruling). Every setting in a schema must be given, unless it has `required`, a list of the ones that must be; the rest may be left out (a stat block's optional parts). One keyword of its own: `inherits`, at the top of a schema file, names another schema file by its path under `configs/` without `.schema.json` (`"monster"`, or `"monsters/scarecrow"` for a monster built on the scarecrow). Chains work. A setting the file gives again takes the inherited one's place, with its own rule (Joseph, Dec 23). A name with no file, or a loop, raises `settings.SchemaError`.
- Tests: `test_settings.py` (the checker) and `test_monster_settings.py`, where each monster's settings get their tests from one table of good and bad values (`CASES`). A new monster type with settings files needs its line in `MONSTERS` there, with its labels, and its settings in `CASES` (`./run_tests.sh settings`, or `./run_tests.sh scarecrow`).
- The fights don't read these files yet; they still use the settings in their own code, and switch over one at a time.
