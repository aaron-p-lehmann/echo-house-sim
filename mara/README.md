# mara

Mara's echo at breakfast in the Master's Library (Room 15, 20 x 30 ft; Joseph moved her there from Room 68, 2026-12-13) vs the level-2 party, with fresh belladonna out so her echo is solid
(Estate Metaphysics). Plain Python 3, stdlib only. Runs on the general engine in `../lib/engine.py`.

- `python3 mara.py --log --seed 7`: one fight, blow by blow
- `python3 mara.py '{"guards": 3, "haste": "always"}' --fights 2000`: counts over many fights
- Tests: `python3 -m unittest test_mara`

## Model (assumptions marked *)
- Mara: Joseph's D&D Beyond sheet (Fighter 5, Battle Master), in `../lib/monsters/lady_mara_silva.json`: HP 65, AC 18 (splint mail + Defense; no shield at breakfast), Alert (+6 initiative).
- Each turn: Second Wind once she's at half HP, Action Surge on her first turn, two attacks with her +1 longsword (+8, 1d10+5 two-handed, magical). Each hit spends a superiority die on Trip Attack (DC 15 Str save or prone; the d8s first, then the d6), keeping one die back for Riposte when a melee attack misses her. *She doesn't use Commander's Strike: her own swing beats a guard's.
- Targets: a foe in her reach, lowest AC first (Joseph's preference); otherwise she walks to the nearest one. Nobody attacks a downed character.
- Guards (Joseph, 2026-12-13): two human fighters (lib/monsters/mara_guard.json: chain mail, halberd with 10-ft reach, Interception, Sentinel; level 2 and ability scores are a guess), one each side of the hall door. Each turn they keep near Mara and swing at the foe in reach nearest her. Guard 1 keeps its reaction for Interception on Mara (when it's next to her); Guard 2 makes Sentinel attacks and opportunity attacks (a hit drops the mover's speed to 0). They give up the moment she falls, so the fight is won when she does.
- Screen (Joseph, 2026-12-13): a large decorative screen across most of Room 15 just north of the Master Bedroom door (map: `f2_furniture`; `../lib/rooms/15.json` "furniture"). It blocks sight and movement: no spell or ranged attack through it, and anyone going around uses the gap at the end away from the doors*. Mara walks around it to attack (option `tactics.wait_behind_screen`: she stays behind it until a foe is in sight). A PC with no foe in sight walks to it and knocks it over (an action). Option `screen`: false = no screen.
- Rescue (Joseph, 2026-12-13): the party is there to save Chamas, Mara's table (see the Room 15 write-up), not to kill guards. Option `rescue` (None = no Chamas, fight to drop her):
  - Freeing him from the copper frame is an action by someone next to him: d20 + Str or Dex + proficiency vs `dc` (15).
  - Freed, he limps 15 ft a turn toward the hall door; once he's had any healing he walks and dashes normally (60 ft). The party heals him (magic before potions) when he's down or not yet healed and no PC is down.
  - Mara's first job is keeping him in: while he's loose she attacks him, and he provokes her and the guards' opportunity attacks. At 0 HP he lies there until healed.
  - Once he's out of the room he vanishes until the echo restarts (everyone leaves and comes back). She shouts that she'll have him back and the guards block the two doors, one each. Joseph: no killing blows from her, on Chamas or the party (downed PCs still make death saves; Chamas just lies there until healed). The fight goes on until she drops or the party does. Counts: `captive_freed`, `captive_out`, `captive_out_and_win` / `_and_loss`.
  - *Guesses: his square (2,13), Thun and Blaze go for him (Joseph: to revisit), 58 max HP (a veteran's) with 1 left, AC 10. The party never tries to leave.
- Option `tactics.focus`: a foe the whole party attacks first (`"Lady Mara Silva"`); by default each PC hits the weakest foe, which means the guards.
- The door between Room 15 and the east guest bedroom is gone (Joseph, 2026-12-13; removed from the map). Room 15's other door leads to the Master Bedroom (16).
- Options: `guards`, `haste` (a ring Joseph left off: "always" = +2 AC and one more attack every turn; "concentration" = like the spell: a Con save when hit, and a lost turn of lethargy if it drops).
- *An echo has no hit points and can't be killed (Estate Metaphysics). Until Joseph decides, her HP is the pain she can take before she breaks off and goes back to breakfast; that's the party's "win". Guards work the same way.
- Party: the shared sheets (`../party`), played by the table tactics in `engine.pc_brain`: Thun's Booming Blade + Martial Arts + Flurry, Blaze's javelins until she's on him (then smites), G'Norma's Laughter, Mockery and inspiration, Nokka's Faerie Fire then rifle, Itet's Magic Missile. Healing magic before potions; one potion each.
- Positions (`../lib/grid.py`): Room 15 as 5-ft squares from the map; distance counts diagonals as 5 ft. Everyone moves 6 squares (30 ft); standing up from prone costs half. Opportunity attacks only when leaving a foe's reach (rules as written, so walking from 10 ft to 5 ft of a halberd doesn't provoke). Nobody ends in a friend's square. A ranged attack with a foe next to you has disadvantage; a prone target gives melee attackers advantage.
- *Start squares (a guess; option `at` in SCENE): Mara at her table (3,13) behind the screen, guards at (4,9) and (4,11) either side of the door at (5,10.5), the party between the door and the screen.
- Results are counts out of the fights run (`used_potion` of `had_potion` and so on).
