# scullery

Mother Scullery (the fallen brownie, NPCs & Entities) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out), in the Kitchen (Room 10, her home hearth) and the First-Floor Hall (Room 9) outside it*. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 scullery.py --log --seed 7`, `python3 scullery.py --fights 2000`, `python3 scullery.py '{"flee_at": 0.5}'`
- Tests: `python3 -m unittest test_scullery`

## Model (assumptions marked *)
- Stats from NPCs & Entities (`../lib/monsters/mother_scullery.json`): AC 13, 70 HP, Multiattack = Hammered Copper Skillet (+5, 1d6+3 plus 1d6 fire) plus Scorching Cinders (+4 ranged spell attack, 2d4+2 fire; with a foe beside her it has disadvantage).
- Scorching Grease (Recharge 5-6: 15-ft cone, DC 13 Dex or 3d6 fire and prone) first, then Soot and Cinder Cloud (Recharge 5-6: 15-ft cone, DC 12 Con or 2d6 fire and blinded for 1 minute, no repeat save, as written), whenever a cone would catch two or more. Both start charged*. *A cone is everyone within 15 ft of her within about 27 degrees of the line to her target.
- Blinded: disadvantage on its attacks, advantage against it. Blaze (tiefling) halves her fire damage.
- `flee_at` (off by default*): at that fraction of her HP, if Flue Stride (Recharge 4-6) is ready, she leaves up the chimney; counted as `fled`.
- Not modelled: goodberry muffins, mending, Larder Magic, Bite (she always uses the skillet), cold iron (nobody carries any).
- *She starts at the kitchen hearth (12,12); the party comes from the hall, two at the kitchen door.
