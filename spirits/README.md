# spirits

The angry spirits that wake when the nursery ward breaks, fought in the Children's Bedroom (Room 23) vs the party (by default Thun, Blaze, G'Norma, Nokka, Iver, in that marching order; Fauna out). The fight's code and tests name no character: the first carrionette goes for a place in the marching order (`first_target`, the front by default), and the tests use plain test characters (`testkit.party`). Joseph, 2026-12-22: two carrionettes and a scarecrow. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 spirits.py --log --seed 7`, `python3 spirits.py --fights 2000`, `python3 spirits.py '{"level": 2}'`
- Tests: `./run_tests.sh spirits` from the top folder (or `python3 -m pytest spirits`)

## Model (assumptions marked *)
- Carrionettes (VRGtR, read from D&D Beyond's preview; `../lib/monsters/carrionette.json`): AC 15, 42 HP (6d6+6 at maximum), 25 ft, resist poison and psychic. Silver Needle +4: 1 piercing plus 1d6 necrotic, and a DC 12 Cha save or cursed (-1d4 on attack rolls; the 10-ft speed loss isn't modelled). Soul Swap (`soul_swap`, on): on a cursed character within 15 ft, a DC 12 Cha save or the carrionette takes their body. The body then fights for the spirits with its own weapon and no class features until it drops; the doll lies still. *After the fight the party pricks the body with the needle, which undoes the swap (the stat block's own rule).
- Scarecrow (Monster Manual; `../lib/monsters/scarecrow.json`): AC 11, 64 HP (8d8 at maximum), resists nonmagical weapons, vulnerable to fire (Fire Bolt does double). Two claws, +3, 2d4+1, each a DC 11 Wis save or frightened (disadvantage on attacks) until the end of its next turn. Terrifying Glare: DC 11 Wis or frightened and paralyzed until the end of its next turn (Joseph, Dec 22: it only lasts a round, so it can keep paralyzing; `glare_paralyzes`). A melee hit within 5 ft on a paralyzed character is a critical (the dice again). `glare_first` (on*): it glares every turn at the nearest character it can see within 30 ft who isn't already frightened of it, and claws only when there's nobody to glare at.
- *`level` 3 by default (the ward breaks after the first smash); `lineup.py` passes the level you give it.
- *Positions: the party has just opened the nursery door on Room 23's south side; the spirits are among the toys.
- Joseph's story, Dec 22: Earl the Conqueror holds Gustav's soul (a carrionette swapped with him and was killed in his body). Not modelled until he says whether Earl takes part.
- The docs (NPCs & Entities, Room Directory) put the spirits behind the nursery ward in Room 24; Joseph places this fight in Room 23.

## Harder versions (Joseph, Dec 22: a near-certain win that uses up more)
Monsters are at full HP unless Joseph says otherwise. Settings: `needle_dc` (12), `claw_dc` (11), `scarecrow` (how many, 1), `scarecrow_hp` (every scarecrow's HP, default the full 64), `scarecrow2_hp`, `scarecrow2_wakes` (the round the second scarecrow joins), `carrionettes` (2, up to 4).
Level 2, 3000 runs, scarecrow claws first and glares only when it reaches nobody:
- printed: 100% wins, 19 HP, 4.1 Lay on Hands, 0.26 potions
- needle 16, claws 15: 100%, 22 HP, 4.1 Lay on Hands, 0.32 potions
- two scarecrows at 48 HP (Joseph's 75%): 92%, 0.17 deaths, 40 HP, 9.0 Lay on Hands, 2.8 potions
- two at 48 HP, the second waking on round 3: 97%, 0.06 deaths, 28 HP, 8.2 Lay on Hands, 1.7 potions
- two full scarecrows: 85%, 0.33 deaths; the second waking on round 5: 97%, 0.07 deaths, 28 HP, 7.8 Lay on Hands, 1.7 potions
- third carrionette: 91%, 0.05 deaths, 40 HP, 6.2 Lay on Hands, 1.1 potions
