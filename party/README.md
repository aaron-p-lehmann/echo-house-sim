# party

The characters, shared by every sim. Plain Python 3, no installs.

- `characters/<name>.json`: the level-2 numbers from the sheet, plus what the class adds at each level. `characters/subclasses/` holds what each subclass adds, and `<name>.choices.json` holds the player's choices (subclass, ability score increases, spells, infusions).
- `plans/*.json`: builds the players haven't chosen yet (subclass, ability score increases, items), for trying future levels.
- `parties/party_l2.json` … `party_l10.json`: the party at each level, written by `python3 build_parties.py`. Don't edit these. Edit `characters/` and rebuild.
- `load.py`: `load_party(level)` returns the built party as a dict, and `hit_dice()` returns each character's Hit Die and Con modifier. A sim converts these into its own shape: the golem sim uses the party files as they are, and the peryton sim converts them with `from_sheet()` in `peryton/peryton.py`.

The level-builder tests live with the golem sim (`golem/tests/test_levels.py`).

`load.py` also has `PARTY`, Joseph's party in marching order (Fauna out): the default the runners use (`lineup.py`, a sim's command line). A fight's settings never name a party; it's given when the fight is run (Joseph, Dec 23).
