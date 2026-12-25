# scullery

Mother Scullery (the fallen brownie, NPCs & Entities) vs the party, in the Kitchen (Room 10, her home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on `../lib/engine.py` through `../lib/haunts.py`. Its settings are `../lib/configs/fights/scullery.*`, and her stat block is in her own settings, `../lib/configs/monsters/mother_scullery.*`. The party is given when it's run (Joseph's party at level 2 by default).

- `python3 -m scullery.scullery --log --seed 7`, `python3 -m scullery.scullery --fights 2000`, `python3 -m scullery.scullery --party Thun,Nokka,Iver`, `python3 -m scullery.scullery '{"flee_at": 0}'`
- Tests: `scullery/test_scullery.py` (`./run_tests.sh scullery` from the top folder runs them)

## Model (assumptions marked *)
- Multiattack = Hammered Copper Skillet plus Scorching Cinders (with a foe beside her it has disadvantage).
- Scorching Grease (Recharge 5-6: 15-ft cone, DC 13 Dex or 3d6 fire and prone) first, then Soot and Cinder Cloud (Recharge 5-6: 15-ft cone, DC 12 Con or 2d6 fire and blinded for 1 minute, no repeat save, as written), whenever a cone would catch two or more. Both start charged*. *A cone is everyone within 15 ft of her within about 27 degrees of the line to her target.
- Blinded: disadvantage on its attacks, advantage against it. A character whose sheet resists fire (Blaze, a tiefling) halves her fire damage.
- Joseph, 2026-12-22: she doesn't fight to the end, and always stays within reach of the chimney so she can duck out. She keeps to the fight's `hearth` square (12,12, the map's stack 6) and the squares beside it, picking the one that puts the most characters in reach* (moving among them draws no opportunity attacks*). `flee_at`: at that share of her HP or less she steps into the hearth on her turn and smoke-rides away (Smoke Ride needs no recharge); counted as `fled`. It's 1 for now (Joseph, Dec 25: she leaves as soon as her turn comes, since the characters don't look interested in fighting her). `{"flee_at": 0.5}` has her leave at half HP, and `{"flee_at": 0}` keeps her fighting.
- Not modelled: goodberry muffins, mending, Larder Magic, Bite (she always uses the skillet), cold iron (nobody carries any).
- *She starts beside the kitchen hearth (12,11); the party comes from the hall in a column two wide, the first two at the kitchen door.
