# gremlins

The gremlins in the Wine Cellar (Room 27) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out). Plain Python 3, stdlib only. Runs on the general engine (`../lib/engine.py`) through `../lib/haunts.py`.

- `python3 gremlins.py --log --seed 7`: one fight, blow by blow
- `python3 gremlins.py '{"hold_spells": true}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_gremlins`

## Model (assumptions marked *)
- Stats: the gremishka from Van Richten's Guide (Room Directory, Room 27), in `../lib/monsters/gremishka.json`. *Only part of it is checked (AC 12, 10 HP, 30 ft, Magic Allergy); the ability scores and the Bite (+4, 1d4+2) are a guess. Max HP 15 (3d4+3, Joseph's maximum-HP rule).
- *How many: `count` 6 (the docs don't say).
- *"Come back stronger": `returns` 1 (killed once, on October 24), and each return adds `stronger` (+5 HP, +1 to hit, +1 damage). A guess at Joseph's rule.
- Magic Allergy (once a day each): right after a PC casts a spell within 30 ft (any slot spell or cantrip, Thun's Booming Blade included), each gremlin rolls a d6: 1-2 a burst of raw magic (everyone within 30 ft, DC 10 Con or 1d6 force), 3-4 it heals 1d6, 5-6 it explodes into a swarm of gremlins that acts right after it.
- The swarm (`../lib/monsters/gremishka_swarm.json`): AC 12, *24 HP (printed; its Hit Dice weren't in what I could read, so it isn't Joseph's maximum yet), speed 25 ft, Bites +4* for 3d6+2 piercing plus 2d6 force (1d6+2 plus 2d6 at half HP or less*). Weapons do half; it passes saves against spells, and spell attacks (Starry Wisp, Sorcerous Burst) miss it. Magic Missile still works.
- `hold_spells`: the casters cast nothing at all (no Cure Wounds either) and throw or swing their dagger or spear; Thun drops Booming Blade.
- Cold iron (the only way to kill them for good) isn't modelled: nobody carries any.
