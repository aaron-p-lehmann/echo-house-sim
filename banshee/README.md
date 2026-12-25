# banshee

Mara's banshee vs the party on the face-stairs (Room 30). She haunts the Amethyst Cavity (Room 31) but comes up to the tower to fight them (Joseph, Dec 23), so the old fight in the cavity is gone. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 -m banshee.banshee --log --seed 7`: one fight, blow by blow
- `python3 -m banshee.banshee '{"deaf": [1, 4]}' --fights 2000`: counts over many fights, with any of the fight's settings changed
- `--party Thun,Nokka,Iver` and `--level 3`: another party, in marching order, or another level (Joseph's party at level 2 by default)
- Tests: `./run_tests.sh banshee` from the top folder

## Settings

- The fight: `../lib/configs/fights/mara_banshee.defaults.json`, checked against `mara_banshee.schema.json`, which says what each setting does. Its defaults are Joseph's Dec 22 version: no belladonna (`belladonna` is off by default, Joseph, Dec 25). Turn it on to give the party the flower; `belladonna_when` ("after drop" by default, his Dec 23 pick) says when they pull it out.
- The banshee: `../lib/configs/monsters/mara_banshee.*`, which inherits the plain Monster Manual banshee (`monsters/banshee.*`, at full HP) and changes what's hers: 80 HP (NPCs & Entities, Joseph's Dec 22 pick), the belladonna trait, and Agonized Scream held until it rolls 3d10 and recharging on a 6. The Wail is once a day for both. Any banshee can fight on the stairs; a plain one has no Agonized Scream. The fight's one group holds her; a change there (`{"inherits": "monsters/mara_banshee", "hp": 60}`) is checked like any monster.
- The party and its level aren't in the settings: they're given when the fight is run. Settings about characters name places in the marching order (1 is the first). Whether the party has the belladonna is the fight's `belladonna` setting (Joseph, Dec 25), not a character's.

## Model (assumptions marked *)

- The face-stairs: single file down the steps in marching order, with her below the first of them. Nobody can move (Joseph: no mobility on the trapped stairs), so only the front character reaches her in melee, healing by touch reaches only the next step, and anyone who falls is out of reach. Anyone the Wail drops falls too (2d6, a failed death save while down; Puzzles & Secrets). *The false steps themselves aren't modelled. She waits until the characters are all on the stairs (Joseph, Dec 23; a flier hanging in the well counts), so the fight starts with everyone in place; in a lineup that's whoever is still standing.
- Without the belladonna she's incorporeal: she flies 40 ft through people and the open shaft beside the steps, so she can reach anyone on the stairs, and resists nonmagical weapons and thunder.
- The belladonna drop (Joseph, Dec 23): a free object interaction at the start of a character's turn, if she's within its 10 ft; the first character whose turn comes with her that close, once it's time, pulls it out. She turns solid and loses her resistances (Estate Metaphysics), falls to the base of the stairs (the bottom of the well, still Room 30) and takes `drop_fall` (2d6*). There she can't move (her legs are broken), so she touches only whoever is beside her, preferring characters who attack from range; the Wail and the Scream still reach the stairs. *She isn't prone at the base.
- Who she prefers to touch: characters who attack from range, which is everyone but the melee fighters, and a melee fighter while they still have javelins to throw. A character who fell off the stairs is still a target while they're up; she leaves anyone at 0 HP alone (Joseph, Dec 25).
- The catch: saves against the Wail, the Scream and the Quake are all rolled before anyone falls. The old "catch a hand in the wall" Dex save is gone (Puzzles & Secrets, Dec 22). *The catch uses the catcher's reaction.
- The way down (`descend`, `go_down`)*: the bottom is 10 ft below the front of the line and each place up the line 5 ft more; going past another character costs half your speed (Joseph). If they get there on their speed they act that turn, else they Dash and act the turn after. The descent check (DC 12, Acrobatics or Athletics) is made once at the start; a failure falls the rest of the way (2d6). From the last flight they jump, with no damage and no check.
- With `hover`, melee characters with nobody in reach throw instead (darts, javelins while they last). *Throw ranges aren't checked.
- The bottom of the well (where the fallen land) is within her 30 ft, so the Wail and the Scream still reach them.
- Joseph's version, 3000 fights (Dec 25: a potion for everyone but the first in line, the fallen still targets while they're up, Corrupting Touch at 3d6 + 2 as printed): with no belladonna (the default) 56% wins, 0.67 deaths, 5.9 rounds. After the Gallery and a short rest (`lineup.py`, 2000 runs), 38% get through both. With `belladonna` on, any character pulling it out: after drop 71% wins, 0.49 deaths, 4.5 rounds (54% after the Gallery); first turn 87%, 0.18 deaths, 2.7 rounds. While only G'Norma could pull it out (Dec 23 to 25), after drop gave 68% (55% after the Gallery); after wail 68%; first turn 83%, 0.24 deaths, 3.1 rounds.
- `iago`: Iago fights beside the party (his stat block is partly a guess; he counts in the party's numbers).
