# iago

Iago Drastrom vs the level-2 party, the night he climbs out of the grave they dug for Loren (an 8 x 8 patch of the grounds*). Plain Python 3, stdlib only. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 -m iago.iago --log --seed 7`, `python3 -m iago.iago '{"gasping": true}' --fights 2000`
- Tests: the checks every fight gets, in ../test_fights.py (`./run_tests.sh iago` from the top folder runs them)

## Model (assumptions marked *)
- Stats: NPCs & Entities (Level 3 Paladin (Blackguard), AC 18, HP 39, one weapon attack a turn), in `../lib/monsters/iago_drastrom.json`. *His other ability scores, his greataxe (+5, 1d12+3) and three first-level slots for smites (2d8) are a guess.
- He swings at whoever he can reach (lowest AC first), else walks to the nearest character, and smites on every hit while he has slots.
- `gasping`: he's still half-suffocated and starts at half HP.
- He comes back at the next moonrise wherever his axe is, so a win here only buys a day.
