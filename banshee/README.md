# banshee

Mara's banshee vs the level-2 party, in the Amethyst Cavity (Room 31, an 8 x 8 cave*) or on the face-stairs (Room 30). Plain Python 3, stdlib only. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 banshee.py --log --seed 7`: one fight, blow by blow
- `python3 banshee.py '{"place": "stairs", "deaf": ["Thun", "Nokka"]}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_banshee`

## Model (assumptions marked *)
- Stats: the Monster Manual banshee at maximum HP (104), per NPCs & Entities, in `../lib/monsters/mara_banshee.json`.
- She wails once (DC 13 Con: drop to 0, or 3d6 psychic on a save), as soon as `wail_at` (2) characters who can hear her are within 30 ft; otherwise Corrupting Touch (+4, 3d6 necrotic) on the nearest character. `visage`: she spends an action on Horrifying Visage first (frightened: disadvantage on attacks, Wis save at the end of each turn).
- Without belladonna (`belladonna: false`; Joseph, Dec 20: they put it away so G'Norma can play the harp): she's incorporeal, flies 40 ft through people and the open shaft beside the steps, so she can reach anyone on the stairs, and resists nonmagical weapons and thunder.
- `belladonna` (on): G'Norma's flower is out, so she's solid and loses her resistances (Estate Metaphysics). `immobile` (on, Joseph, Dec 20): solid, she can't move at all, because her legs are horribly broken. Off: she resists nonmagical weapon damage and Booming Blade's thunder, and flies.
- Off by default (Joseph gave them to Mara in the tower; see ../mara/armor.py): `legendary` (2 a round, spent at the end of others' turns): Quake (costs 2: everyone on the stairs makes a DC 13 Dex save or falls prone; failing by 5 or more slips off their step) when three or more are still standing on the steps, else Kick (costs 1: the character beside her makes a DC 13 Str save or is kicked off the stairs). Going over the edge: a DC 12 Dex save catches a hand in the wall (prone, stays put), else they land on the turn below: 2d6, prone, out of the fight. `fortitude`: Undead Fortitude, as a zombie's: damage that would drop her to 0 lets her make a Con save (DC 5 + the damage) to drop to 1 instead; radiant damage (a smite, Starry Wisp) stops it (*crits aren't seen by the sim, so they don't).
- `muffled`: wax in their ears gives advantage on the Wail's save (a stricter ruling than `deaf`, which makes them immune). `wail_recharge`: her Wail comes back on a 5-6 at the start of her turn.
- `no_potion`: Thun has none (he drank it fighting the peryton).
- `deaf`: who has stopped their ears (Branz's clue in Room 28); the Wail can't touch them.
- `place: "stairs"`: the face-stairs, single file (`file`, Thun first), with her lying on the step below the first of them. Nobody can move (Joseph: no mobility on the trapped stairs), so only the front character reaches her in melee, healing by touch reaches only the next step, and anyone who falls is out of reach. Anyone the Wail drops falls too (2d6, a failed death save while down; Puzzles & Secrets). *The false steps themselves aren't modelled.
- `pattern` (Joseph, Dec 22): round 1 she touches the front character, and Quake goes off as a lair action (initiative 20); round 2 she wails; after that she uses Agonized Scream when it's ready, else touches, preferring characters who attack from range (everyone but Thun, and Blaze while he has javelins). Quake: round 1, none in round 2, then any round when three or more still stand* (DC `quake_dc` 13 Dex, prone; failing by 5 or more goes over the edge).
- `catch` (Joseph, Dec 22): when anyone falls, the characters on the steps above and below each get an Athletics check, DC `catch_check_dc` (12*), using their reaction*, to catch them and lay them on their own step. The old "catch a hand in the wall" Dex save is gone (Puzzles & Secrets, Dec 22). Saves against the Wail, the Scream and the Quake are all rolled before anyone falls.
- `flier` (Joseph, Dec 22: Nokka): flies down first and hangs in the well, off the steps; the Quake and the catch rule don't touch her.
- `hover`: she hangs in the middle of the well, 10 ft off the steps, flies in to touch and back out (a melee target who can react gets a swing as she goes), and can reach anyone, the fallen included. With nobody in reach, melee characters throw instead (Thun's darts, Blaze's javelins while they last). *Throw ranges aren't checked.
- `visage_start` (Joseph, Dec 22): coming down, everyone beholds her Horrifying Visage: DC 13 Wis or frightened for 10 rounds, a save at the end of each of their turns. Frightened: disadvantage on attacks and on catch checks.
- The bottom of the well (where the fallen land) is within her 30 ft, so the Wail and the Scream still reach them.
- Softer options: `scream_once` (no recharge), `scream_min_dice` (she holds the Scream until it rolls this many d10; Joseph's Dec 22 pick reads as 3), `wail_dc`, `hp` (Joseph's Dec 22 pick: 80).
- Joseph's Dec 22 version: `{"place": "stairs", "belladonna": false, "pattern": true, "catch": true, "flier": "Nokka", "hover": true, "visage_start": true, "hp": 80, "scream_min_dice": 3}`.
- `iago`: Iago fights beside the party (his stat block is partly a guess; he counts in the party's numbers). `dampen_wail`: his Scream Dampener also works on the Wail (the docs give it only for Mara's Agonized Scream).
