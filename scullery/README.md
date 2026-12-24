# scullery

Mother Scullery (the fallen brownie, NPCs & Entities) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out), in the Kitchen (Room 10, her home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 -m scullery.scullery --log --seed 7`, `python3 -m scullery.scullery --fights 2000`, `python3 -m scullery.scullery '{"flee_at": null}'`
- Tests: the checks every fight gets, in ../test_fights.py (`./run_tests.sh scullery` from the top folder runs them)

## Model (assumptions marked *)
- Stats from NPCs & Entities (`../lib/monsters/mother_scullery.json`): AC 13, 70 HP, Multiattack = Hammered Copper Skillet (+5, 1d6+3 plus 1d6 fire) plus Scorching Cinders (+4 ranged spell attack, 2d4+2 fire; with a foe beside her it has disadvantage).
- Scorching Grease (Recharge 5-6: 15-ft cone, DC 13 Dex or 3d6 fire and prone) first, then Soot and Cinder Cloud (Recharge 5-6: 15-ft cone, DC 12 Con or 2d6 fire and blinded for 1 minute, no repeat save, as written), whenever a cone would catch two or more. Both start charged*. *A cone is everyone within 15 ft of her within about 27 degrees of the line to her target.
- Blinded: disadvantage on its attacks, advantage against it. Blaze (tiefling) halves her fire damage.
- Joseph, 2026-12-22: she doesn't fight to the end, and always stays within reach of the chimney so she can duck out. She keeps to the hearth (12,12, the map's stack 6) and the squares beside it, picking the one that puts the most characters in reach* (moving among them draws no opportunity attacks*). `flee_at` 0.5*: at half HP or less she steps into the hearth and smoke-rides away (Smoke Ride needs no recharge); counted as `fled`. `{"flee_at": null}` keeps her fighting.
- Not modelled: goodberry muffins, mending, Larder Magic, Bite (she always uses the skillet), cold iron (nobody carries any).
- *She starts at the kitchen hearth (12,12); the party comes from the hall, two at the kitchen door.
