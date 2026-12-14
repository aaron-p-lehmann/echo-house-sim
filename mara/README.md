# mara

Mara's echo at breakfast in the Master's Library (Room 15, 20 x 30 ft; Joseph moved her there from Room 68, 2026-12-13) vs the level-2 party, with fresh belladonna out so her echo is solid
(Estate Metaphysics). Plain Python 3, stdlib only. Runs on the general engine in `../lib/engine.py`.

- `python3 mara.py --log --seed 7`: one fight, blow by blow
- `python3 mara.py '{"guards": 3, "haste": "always"}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_mara`

## Model (assumptions marked *)
- Mara: Joseph's D&D Beyond sheet (Fighter 5, Battle Master), in `../lib/monsters/lady_mara_silva.json`: HP 65, AC 18 (splint mail + Defense; no shield at breakfast), Alert (+6 initiative).
- Each turn: Second Wind once she's at half HP, Action Surge on her first turn, two attacks with her +1 longsword (+8, 1d10+5 two-handed, magical). Each hit spends a superiority die on Trip Attack (DC 15 Str save or prone; the d8s first, then the d6), keeping one die back for Riposte when a melee attack misses her. *She doesn't use Commander's Strike: her own swing beats a guard's.
- Targets: whoever is fighting her in melee, lowest AC first (Joseph's preference); otherwise a random standing PC. Nobody attacks a downed character.
- Guards (Joseph, 2026-12-13): two human fighters (lib/monsters/mara_guard.json: chain mail, halberd with 10-ft reach, Interception, Sentinel; level 2 and ability scores are a guess), inside the hall door, but the whole party is in the room before the fight starts, so nobody starts in melee. Each turn they stay at Mara's side and swing at whoever is closest to her. Guard 1 keeps its reaction for Interception on Mara; Guard 2 makes Sentinel attacks and an opportunity attack on anyone walking up to her (a hit stops them, so they fight the guard instead). They give up the moment she falls, so the fight is won when she does.
- Screen (Joseph, 2026-12-13): a large decorative screen across most of Room 15 hides her breakfast table from the hall door (map: `f2_furniture`). While she's behind it, no one can target her with a spell or a ranged attack; melee can walk around it. She comes around it to attack (option `tactics.wait_behind_screen`: she stays put until someone reaches her). A PC who has nothing else to shoot at knocks it over (an action; `tactics.knock_screen`: a PC who does it on their first turn). Option `screen`: false = no screen.
- Option `tactics.focus`: a foe the whole party attacks first (`"Lady Mara Silva"`); by default each PC hits the weakest foe, which means the guards.
- The door between Room 15 and the east guest bedroom is gone (Joseph, 2026-12-13; removed from the map). Room 15's other door leads to the Master Bedroom (16).
- Options: `guards`, `haste` (a ring Joseph left off: "always" = +2 AC and one more attack every turn; "concentration" = like the spell: a Con save when hit, and a lost turn of lethargy if it drops).
- *An echo has no hit points and can't be killed (Estate Metaphysics). Until Joseph decides, her HP is the pain she can take before she breaks off and goes back to breakfast; that's the party's "win". Guards work the same way.
- Party: the shared sheets (`../party`), played by the table tactics in `engine.pc_brain`: Thun's Booming Blade + Martial Arts + Flurry, Blaze's javelins until she's on him (then smites), G'Norma's Laughter, Mockery and inspiration, Nokka's Faerie Fire then rifle, Itet's Magic Missile. Healing magic before potions; one potion each.
- Positions are abstract (a small room): a melee attack puts two side by side; a ranged attack with an enemy next to you has disadvantage; a prone target gives melee attackers advantage until it stands up on its turn.
- Results are counts out of the fights run (`used_potion` of `had_potion` and so on).
