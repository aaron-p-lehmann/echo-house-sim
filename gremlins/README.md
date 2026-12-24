# gremlins

The gremlins in the Wine Cellar (Room 27) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out). Plain Python 3, stdlib only. Runs on the general engine (`../lib/engine.py`) through `../lib/haunts.py`.

- `python3 -m gremlins.gremlins --log --seed 7`: one fight, blow by blow
- `python3 -m gremlins.gremlins '{"hold_spells": true}' --fights 2000`: counts over many fights
- Tests: the checks every fight gets, in ../test_fights.py (`./run_tests.sh gremlins` from the top folder runs them)

## Model (assumptions marked *)
- Stats: the gremishka from Van Richten's Guide, read from D&D Beyond's preview (its stat block picture), in `../lib/monsters/gremishka.json`: AC 12, 16 HP (4d4 at maximum, Joseph's rule), 30 ft, Bite +4, 1d4+2 piercing plus 1d6 force. Joseph calls them gremlins.
- How many: `count` 3 (Joseph, 2026-12-22).
- *"Come back stronger": `returns` 1 (killed once, on October 24), and each return adds `stronger` (+5 HP, +1 to hit, +1 damage). A guess at Joseph's rule.
- Magic Allergy (once a day each): right after a PC casts a spell within 30 ft (any slot spell or cantrip, Thun's Booming Blade included), each gremlin rolls a d6: 1-2 a burst of raw magic (everyone within 30 ft, DC 10 Con or 1d6 force), 3-4 it heals 1d6, 5-6 it explodes into a swarm of gremlins that acts right after it.
- The swarm (`../lib/monsters/gremishka_swarm.json`, from the same preview): AC 12, 42 HP (7d6 at maximum), 25 ft, Bites +4 for 3d6+2 piercing plus 2d6 force (1d6+2 piercing plus 2d6 force at half HP or less). It resists bludgeoning, piercing and slashing, passes saves against spells, and spell attack rolls always miss it; Spell Redirection (its reaction) then turns that spell on the hurt-most character within 30 ft (it hits automatically). Magic Missile still works.
- `hold_spells`: the casters cast nothing at all (no Cure Wounds either) and throw or swing their dagger or spear; Thun drops Booming Blade.
- Cold iron (the only way to kill them for good) isn't modelled: nobody carries any.
