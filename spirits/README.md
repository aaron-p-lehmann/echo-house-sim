# spirits

The angry spirits that wake when the nursery ward breaks, fought in the Children's Bedroom (Room 23; Joseph, 2026-12-22) vs the party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out). Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 spirits.py --log --seed 7`, `python3 spirits.py --fights 2000`, `python3 spirits.py '{"count": 3, "level": 2}'`
- Tests: `python3 -m unittest test_spirits`

## Model (assumptions marked *)
- *Stats: the docs give the spirits none. For now they're Monster Manual specters (its "angry, unfettered spirit") at max HP (5d8 = 40), AC 12, fly 50 ft, in `../lib/monsters/angry_spirit.json`: Life Drain +4, 3d6 necrotic, DC 10 Con or the target's HP maximum drops by the damage (until a long rest; at 0 it dies). They resist nonmagical weapons and thunder and fire (Booming Blade's thunder, Fire Bolt), and are immune to necrotic. Thun's unarmed strikes aren't magical until level 6.
- *`count` 4 (the docs say "many"). *`level` 3: the ward breaks after the first smash and before the children's burial in Mordent 1.
- *Positions: the party has just opened the nursery door on Room 23's south side; the spirits come up through it and the walls.
- Not modelled: incorporeal movement through walls (they just fly), sunlight.
- The docs (NPCs & Entities, Room Directory) put the spirits behind the nursery ward in Room 24; Joseph places this fight in Room 23.
