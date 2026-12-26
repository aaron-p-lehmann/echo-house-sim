# ghouls

Six ghouls in the Family Room (Room 22, third floor), three from the start and three more on round 2, with claws that paralyze; they leave elves alone and go for casters (Joseph, Dec 25: "let it be 6 and no painting"). It began on Dec 22 as four ghouls two at a time whose claws poisoned. Not in the campaign docs yet. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- Settings: `../lib/configs/fights/ghouls.*` (where the party starts, the two groups of three, and `next_group`, `avoid_elves` and `painting`). The ghoul's own settings are in `../lib/configs/monsters/ghoul.*`.
- The party and its level are given when it runs: `python3 -m ghouls.ghouls --log --seed 7`, `python3 -m ghouls.ghouls --fights 2000 --party Thun,Nokka,Iver --level 3`, `python3 -m ghouls.ghouls '{"next_group": "one for each that drops"}'`
- Tests of its rules: `./run_tests.sh ghoul` from the top folder.

## Model (assumptions marked *)
- The ghoul: the Monster Manual ghoul at full HP (40), AC 12. It always uses its Claws (+4, 2d4+2). A hit makes the target save (DC 10) against its `claw_effect`: poisoned (a Con save; disadvantage on attack rolls), frightened (a Wis save) or paralyzed (a Con save; elves and undead are immune). Paralyzed is the default (Joseph, Dec 25; on Dec 22 it was poisoned). The target saves again at the end of each of its turns. A paralyzed character loses its turns, fails Str and Dex saves, and is hit with advantage, critically from within 5 ft. Elves aren't immune to the poison (Thun is a high elf). Nobody in the party resists poison.
- `next_group`, for later ghouls whose `wakes` is 1: "once the group before is down": the whole next group comes in once every ghoul of the one before is down. "one for each that drops": the next ghoul comes in each time one drops. A newcomer acts right after the ghoul it replaces. The standard fight doesn't use it: its second group wakes on round 2.
- *Where they start and come in: the far east end of the room, by the fireplace (the docs don't say). The party comes in from the hall door at (8, 6).
- Each ghoul goes for casters (`goes_for: "casters"`: the nearest spellcaster), else as every monster picks, and with `avoid_elves` (on) it leaves elves alone while anyone else stands. It never claws a downed character (the engine's rule, `attacks_downed` off).
- `painting` (Joseph, Dec 25; off in the standard fight: "no painting"): with `shove` on, a ghoul grabs a character at 0 HP or paralyzed (no roll, Joseph, Dec 25), drags them at half speed to the fireplace's square, under the painting (`at`, (11, 6), Joseph, Dec 25) and shoves them through as its action. They're lost: they can't be revived, and their potion goes with them (the sim counts them as dead). The catch stays held until the ghoul drops or they break free: on their turn, once up and not paralyzed, their Athletics (or Str) against the ghoul's Str, winning ties* (Joseph, Dec 25). Shoving someone awake through takes the ghoul's Str against their Athletics or Acrobatics*.
- A ghoul whose `wakes` is above 1 comes in at the start of that round, whatever `next_group` says.
- No surprise rule: the fight refuses a surprise other than "none".

## Results
3000 fights, Joseph's party at level 2: 95% wins, 5% losses, 0.22 deaths, 10.4 rounds, 39 of 104 HP lost, 9.8 of 10 slots, 9.8 Lay on Hands, 3.1 potions. With the painting on as well, 98.9% wins but 0.96 characters a fight lost through it. Four poisoning ghouls two at a time, the old fight, won every time for about 10 HP.
