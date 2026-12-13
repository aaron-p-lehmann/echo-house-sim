# mara

Mara's echo at breakfast in the Master's Library (Room 15, 20 x 30 ft; Joseph moved her there from the Solar, 2026-12-13) vs the level-2 party, with fresh belladonna out so her echo is solid
(Estate Metaphysics). Plain Python 3, stdlib only. Runs on the general engine in `../lib/engine.py`.

- `python3 mara.py --log --seed 7`: one fight, blow by blow
- `python3 mara.py '{"guards": 3, "haste": "always"}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_mara`

## Model (assumptions marked *)
- Mara: Joseph's D&D Beyond sheet (Fighter 5, Battle Master), in `../lib/monsters/lady_mara_silva.json`: HP 65, AC 18 (splint mail + Defense; no shield at breakfast), Alert (+6 initiative).
- Each turn: Second Wind once she's at half HP, Action Surge on her first turn, two attacks with her +1 longsword (+8, 1d8+5, magical). Each hit spends a superiority die on Trip Attack (DC 15 Str save or prone; the d8s first, then the d6), keeping one die back for Riposte when a melee attack misses her. *She doesn't use Commander's Strike: her own swing beats a guard's.
- Targets: whoever is fighting her in melee, lowest AC first (Joseph's preference); otherwise a random standing PC. Nobody attacks a downed character.
- Guards (Joseph): two, standing inside the hall door, one on each side, but the whole party is in the room before the fight starts (Joseph), so nobody starts in melee. *SRD guards at max HP (18) until Joseph stats them.
- The door between Room 15 and the east guest bedroom (the map still calls it west) is gone (Joseph, 2026-12-13; removed from the map). Room 15's other door leads to the Master Bedroom (16).
- Options: `guards`, `haste` (a ring Joseph left off: "always" = +2 AC and one more attack every turn; "concentration" = like the spell: a Con save when hit, and a lost turn of lethargy if it drops).
- *An echo has no hit points and can't be killed (Estate Metaphysics). Until Joseph decides, her HP is the pain she can take before she breaks off and goes back to breakfast; that's the party's "win". Guards work the same way.
- Party: the shared sheets (`../party`), played by the table tactics in `engine.pc_brain`: Thun's Booming Blade + Martial Arts + Flurry, Blaze's javelins until she's on him (then smites), G'Norma's Laughter, Mockery and inspiration, Nokka's Faerie Fire then rifle, Itet's Magic Missile. Healing magic before potions; one potion each.
- Positions are abstract (a small room): a melee attack puts two side by side; a ranged attack with an enemy next to you has disadvantage; a prone target gives melee attackers advantage until it stands up on its turn.
- Results are counts out of the fights run (`used_potion` of `had_potion` and so on).
