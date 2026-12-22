# spirits

The angry spirits that wake when the nursery ward breaks, fought in the Children's Bedroom (Room 23) vs the party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out). Joseph, 2026-12-22: two carrionettes and a scarecrow. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 spirits.py --log --seed 7`, `python3 spirits.py --fights 2000`, `python3 spirits.py '{"level": 2}'`
- Tests: `python3 -m unittest test_spirits`

## Model (assumptions marked *)
- Carrionettes (VRGtR, read from D&D Beyond's preview; `../lib/monsters/carrionette.json`): AC 15, 42 HP (6d6+6 at maximum), 25 ft, resist poison and psychic. Silver Needle +4: 1 piercing plus 1d6 necrotic, and a DC 12 Cha save or cursed (-1d4 on attack rolls; the 10-ft speed loss isn't modelled). Soul Swap (`soul_swap`, on): on a cursed character within 15 ft, a DC 12 Cha save or the carrionette takes their body. The body then fights for the spirits with its own weapon and no class features until it drops; the doll lies still. *After the fight the party pricks the body with the needle, which undoes the swap (the stat block's own rule).
- Scarecrow (Monster Manual; `../lib/monsters/scarecrow.json`): AC 11, 64 HP (8d8 at maximum), resists nonmagical weapons, vulnerable to fire (Fire Bolt does double). Two claws, +3, 2d4+1, each a DC 11 Wis save or frightened (disadvantage on attacks) until the end of its next turn. Terrifying Glare: DC 11 Wis or frightened and paralyzed until the end of its next turn (Joseph, Dec 22: it only lasts a round, so it can keep paralyzing; `glare_paralyzes`). A melee hit within 5 ft on a paralyzed character is a critical (the dice again). `glare_first` (on*): it glares every turn at the nearest character it can see within 30 ft who isn't already frightened of it, and claws only when there's nobody to glare at.
- *`level` 3 by default (the ward breaks after the first smash); `lineup.py` passes the level you give it.
- *Positions: the party has just opened the nursery door on Room 23's south side; the spirits are among the toys.
- Joseph's story, Dec 22: Earl the Conqueror holds Gustav's soul (a carrionette swapped with him and was killed in his body). Not modelled until he says whether Earl takes part.
- The docs (NPCs & Entities, Room Directory) put the spirits behind the nursery ward in Room 24; Joseph places this fight in Room 23.
