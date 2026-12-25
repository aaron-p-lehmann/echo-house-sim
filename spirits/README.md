# spirits

The angry spirits that wake when the nursery ward breaks, fought in the Children's Bedroom (Room 23) vs the party (by default Thun, Blaze, G'Norma, Nokka, Iver, in that marching order; Fauna out). The fight's code and tests name no character, and it works for any party size: the party stands in a formation by marching order, and the spirits come at it in a pincer (Joseph, Dec 23), a carrionette and a scarecrow at each end, the front team going for the first character and the back team for the last one still standing. The tests use plain test characters (`testkit.party`), in parties of 3 to 8. Joseph, 2026-12-22: two carrionettes and a scarecrow. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 -m spirits.spirits --log --seed 7`, `python3 -m spirits.spirits --fights 2000 --level 3`, `python3 -m spirits.spirits --party Thun,Nokka,Iver`. The party and its level aren't in the fight's settings (Joseph, Dec 23): they're given when it's run, and on the command line they default to Joseph's party (`party/load.py` `PARTY`) at level 2.
- Tests: `python3 -m pytest spirits` from the top folder (or `./run_tests.sh room_23`)

## Settings
The fight's settings are in `../lib/configs/fights/spirits.defaults.json`, checked against `spirits.schema.json` (which inherits `fight.schema.json`): `room`, `era`, `party_formation` (where the first character stands, how many to a row, and which way the rows run), `surprise`, `groups` (one per pincer, `front` and `back`; each monster is its `monster`, the kind it `inherits` and this fight's changes such as the scarecrows' AC 13 and 48 HP, its `position` from the party's `first` or `last` character or the `room`, who it `goes_for` (`""`: nobody in particular) and the round it `wakes`), `team_up` and `start_cursed`. Give changes as JSON on the command line (`'{"team_up": false}'`), or to `setup()`, `batch()` or `one_fight()`; they're checked the same way, so a misspelt setting is an error. The monsters' own settings, their stat blocks among them, are in `../lib/configs/monsters/`: the carrionette's `hidden`, `needle_dc`, `nimble_escape` and `soul_swap`, and the scarecrow's `hidden`, `glare`, `glare_paralyzes`, `claw_dc` and `claw_target`.

## Model (assumptions marked *)
- Carrionettes (VRGtR, read from D&D Beyond's preview; `../lib/configs/monsters/carrionette.defaults.json`): AC 15, 42 HP (6d6+6 at maximum), 25 ft, resist poison and psychic. Silver Needle +4: 1 piercing plus 1d6 necrotic, and a DC 12 Cha save or cursed (-1d4 on attack rolls; the 10-ft speed loss isn't modelled). Soul Swap (`soul_swap`, off: Joseph, Dec 22: never in a fight): on a cursed character within 15 ft, a DC 12 Cha save or the carrionette takes their body. The body then fights for the spirits with its own weapon and no class features until it drops; the doll lies still. *After the fight the party pricks the body with the needle, which undoes the swap (the stat block's own rule).
- Scarecrow (Monster Manual; `../lib/configs/monsters/scarecrow.defaults.json`): AC 11, 64 HP (8d8 at maximum), resists nonmagical weapons, vulnerable to fire (Fire Bolt does double). Two claws, +3, 2d4+1, each a DC 11 Wis save or frightened (disadvantage on attacks) until the end of its next turn. Terrifying Glare: DC 11 Wis or frightened and paralyzed until the end of its next turn (Joseph, Dec 22: it only lasts a round, so it can keep paralyzing; `glare_paralyzes`). A melee hit within 5 ft on a paralyzed character is a critical (the dice again). `glare` says when it glares at the nearest character it can see within 30 ft who isn't already frightened of it, instead of clawing: "first turn and out of reach" (Joseph, Dec 22: if it acts before every character, and whenever it can't reach anyone), "first turn only", "out of reach only", "every turn" or "never".
- Level 2 on the command line by default (Joseph, Dec 22: the nursery ward ran its course on December 12, so the toys are waking now); `lineup.py` passes the level you give it.
- *Positions: the party has just opened the nursery door on Room 23's south side; the spirits are among the toys.
- Joseph's story, Dec 22: Earl the Conqueror holds Gustav's soul (a carrionette swapped with him and was killed in his body). Not modelled until he says whether Earl takes part.
- The docs (NPCs & Entities, Room Directory) put the spirits behind the nursery ward in Room 24; Joseph places this fight in Room 23.

## Harder versions (Joseph, Dec 22: a near-certain win that uses up more)
Monsters are at full HP unless Joseph says otherwise. These runs are from Dec 22, before the settings files: today each is a change to `groups` (how many monsters, their settings, the round each `wakes`) or to a monster's `needle_dc` or `claw_dc`.
Level 2, 3000 runs, scarecrow claws first and glares only when it reaches nobody:
- printed: 100% wins, 19 HP, 4.1 Lay on Hands, 0.26 potions
- needle 16, claws 15: 100%, 22 HP, 4.1 Lay on Hands, 0.32 potions
- two scarecrows at 48 HP (Joseph's 75%): 92%, 0.17 deaths, 40 HP, 9.0 Lay on Hands, 2.8 potions
- two at 48 HP, the second waking on round 3: 97%, 0.06 deaths, 28 HP, 8.2 Lay on Hands, 1.7 potions
- two full scarecrows: 85%, 0.33 deaths; the second waking on round 5: 97%, 0.07 deaths, 28 HP, 7.8 Lay on Hands, 1.7 potions
- third carrionette: 91%, 0.05 deaths, 40 HP, 6.2 Lay on Hands, 1.1 potions
