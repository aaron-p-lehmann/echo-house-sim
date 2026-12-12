# peryton

Monte Carlo sim of the brass peryton vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Itet; Fauna out) in the Foyer.
Plain Python 3, standard library only, same style as golem/.

- `python3 peryton.py --log --seed 7` : one fight, blow by blow (add a scenario .json first to change settings)
- `python3 sweep.py scenarios/variants.json --fights 4000` : table of variants (results.md is the last run)
- Settings: `PERYTON` (defaults = the final build in NPCs & Entities), `PARTY` (level 2) and `TACTICS` at the top of peryton.py; a scenario JSON overrides any of them, e.g. `{"party": {"Thun": {"hp": 33}}}` for a higher-level rematch.
- Tests: `python3 -m unittest test_peryton`
- The peryton's HP, AC, attack bonus and damage come from `../lib/monsters/brass_peryton.json`, the same file that prints the D&D Beyond form (`python3 ../lib/statblock.py ../lib/monsters/brass_peryton.json`).

## Model (assumptions marked *)
- Stat block from NPCs & Entities (150 HP, AC 15, +5, Gore 1d8+3, Talons 2d6+3, resists nonmagical B/P/S, immune to fire).
- Dive at 20 ft (Joseph): +1d8 on its first hit every turn (Joseph chose 1d8 over 2d8). The Foyer (10 x 15 ft) is open to the second floor; between dives it flies up there, where melee characters can reach it from the curved stair (Joseph, 2026-12-12). Flyby: no opportunity attacks.
- Searing Plumage (Joseph chose it over heat metal): bonus action, Recharge 5-6, lasts 2 of its turns (Joseph, 2026-12-12); used on its first turn and whenever recharged: +1d8 fire on each Gore and Talons hit; a grappler takes 1d8 fire each of its turns. Nobody hits it with a metal melee weapon in these tactics. `heat_metal` "2d8" is still an option.
- Fire breath: 15-ft cone, 3d6, Recharge 5-6, DC 12 Dex, half on success, catches 2-3 characters (2 in the tower).
- Legendary actions: 1 Dash a round.
- At half HP it flees north into the Parlor ward, falls prone in the doorway (1d6 fall, AC 12). On its next turn it flies off to the tower (= escaped) unless grappled; fleeing counts as a party win, reported separately as "fled". It flees at once with its legendary Dash, at the end of the turn that bloodied it (Joseph, 2026-12-12; `flee_with_legendary` false = on its own turn).
- Targets (Joseph, 2026-12-12): Nokka on its first turn, then the melee characters attacking it (lowest AC first), since they screen the others; *if none are, Nokka again. Never a downed character (Monsters fight fair).
- Party: Thun and Blaze run up the stair and attack it each turn (`upstairs_reach` false = they ready attacks instead); Blaze smites on hits (free smite, then slots); Nokka starts with no slots (both spent on Detect Magic before the fight), G'Norma casts Bane, then they shoot (rifle +6 1d10+4 magical; Starry Wisp 1d8 radiant). Once it's prone everyone piles on with advantage in melee; Thun spends ki on Flurry. Cure Wounds / Lay on Hands on downed allies; one potion each, drunk at 40% HP.
- Resources = average (results also break out each kind; Nokka's two Detect Magic slots aren't counted) of party HP lost and expendables spent (slots, ki, Lay on Hands /5, Bardic Inspiration, free smite, potions).
- Tower (Joseph, 2026-12-12: if it flees it goes to the tower; both sides carry over what they have left). *Starts right away; downed characters stay behind; it keeps its HP, plumage and breath, and fights to the death, perching at the top (4th story) between dives (Joseph confirmed). Thun and Blaze climb the stairs, one floor per move (two with a Dash), and attack it on its perch once at the top. The first time each reaches the 3rd floor: DC 12 Athletics or the tower's poltergeist pushes them off (20-ft fall, 2d6, back to the bottom; floors are 10 ft, Joseph). Nokka and G'Norma shoot up the shaft.
- Itet (Paul; numbers from golem/): Human Sorcerer 2, 12 HP, AC 14 (*Draconic subclass assumed; 11 without), +5 spells, 3 slots + 2 sorcery points (one more slot). Magic Missile 3d4+3 while slots last, then Sorcerous Burst 1d8 (non-fire; its extra dice on 8s not modelled). Feather Fall for anyone pushed off the tower stairs. Burning Hands is useless (fire immunity).
- Parlor retreat (Joseph, 2026-12-12): *a character at 25% HP or less with no potion left retreats into the Parlor (the ward keeps the peryton out) and rejoins for the tower fight. `retreat_at` null turns it off.
