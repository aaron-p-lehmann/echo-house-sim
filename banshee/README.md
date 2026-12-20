# banshee

Mara's banshee vs the level-2 party, in the Amethyst Cavity (Room 31, an 8 x 8 cave*) or on the face-stairs (Room 30). Plain Python 3, stdlib only. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 banshee.py --log --seed 7`: one fight, blow by blow
- `python3 banshee.py '{"place": "stairs", "deaf": ["Thun", "Nokka"]}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_banshee`

## Model (assumptions marked *)
- Stats: the Monster Manual banshee at maximum HP (104), per NPCs & Entities, in `../lib/monsters/mara_banshee.json`.
- She wails once (DC 13 Con: drop to 0, or 3d6 psychic on a save), as soon as `wail_at` (2) characters who can hear her are within 30 ft; otherwise Corrupting Touch (+4, 3d6 necrotic) on the nearest character. `visage`: she spends an action on Horrifying Visage first (frightened: disadvantage on attacks, Wis save at the end of each turn).
- `belladonna` (on): G'Norma's flower is out, so she's solid: she walks at 30 ft and loses her resistances (Estate Metaphysics). Off: she resists nonmagical weapon damage and Booming Blade's thunder. `immobile`: Joseph's "forced to the ground, where she is immobile" (the docs say she walks).
- `deaf`: who has stopped their ears (Branz's clue in Room 28); the Wail can't touch them.
- `place: "stairs"`: anyone the Wail drops also falls (2d6, which counts as a failed death save while down; Puzzles & Secrets). *The false steps and the hands' Dex save aren't modelled; everyone starts close together on the 4 x 4 shaft.
- `iago`: Iago fights beside the party (his stat block is partly a guess; he counts in the party's numbers). `dampen_wail`: his Scream Dampener also works on the Wail (the docs give it only for Mara's Agonized Scream).
