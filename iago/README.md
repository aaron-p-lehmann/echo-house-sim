# iago

Iago Drastrom vs the party, the night he climbs out of the grave they dug for Loren (an 8 x 8 patch of open ground outdoors*). Runs on `../lib/engine.py` through `../lib/haunts.py`, which has his brain (`blackguard`), shared with the Iago who fights beside the party against Mara.

- `python3 -m iago.iago --log --seed 7`, `python3 -m iago.iago '{"gasping": true}' --fights 2000 --party Thun,Nokka,Iver --level 3`
- Settings: the fight in `../lib/configs/fights/iago.*`, Iago himself in `../lib/configs/monsters/iago_drastrom.*`
- Tests: `test_iago.py` (`./run_tests.sh iago` from the top folder)

## Model (assumptions marked *)
- Stats: NPCs & Entities (Level 5 Paladin (Blackguard), AC 18, HP 90, Extra Attack, Lay on Hands 25; Joseph, Dec 25). *His other ability scores, his greataxe (+7, 1d12+4), his smite slots (four first-level, two second-level) and saves are a guess.
- He swings twice a turn at his `goes_for` (`casters`: the nearest spellcaster), else whoever he can reach (lowest AC first), else walks to the nearest character, and smites on every hit while he has slots, second-level ones first.
- At 40% HP or less he spends his action on Lay on Hands. Dreadful Aspect is off (`aspect_dc` 0); with it, his first turn frightens everyone within 30 ft who fails the save, and a frightened character can't step closer to him.
- `gasping`: he's still half-suffocated and starts at half HP.
- *The grave isn't placed yet (NPCs & Entities: wherever the party buries Loren), so the fight is on generic open ground.
- He comes back at the next moonrise wherever his axe is, so a win here only buys a day.
