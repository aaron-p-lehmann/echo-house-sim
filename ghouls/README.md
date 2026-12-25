# ghouls

Four ghouls in the Family Room (Room 22, third floor), two at a time. Joseph, 2026-12-22: "4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a time". Not in the campaign docs yet. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- Settings: `../lib/configs/fights/ghouls.*` (where the party starts, the two pairs, and `next_group`: when the later ones come in). The ghoul's own settings are in `../lib/configs/monsters/ghoul.*`.
- The party and its level are given when it runs: `python3 -m ghouls.ghouls --log --seed 7`, `python3 -m ghouls.ghouls --fights 2000 --party Thun,Nokka,Iver --level 3`, `python3 -m ghouls.ghouls '{"next_group": "one for each that drops"}'`
- Tests of its rules: `./run_tests.sh ghoul` from the top folder.

## Model (assumptions marked *)
- The ghoul: the Monster Manual ghoul at full HP (40), AC 12. It always uses its Claws (+4, 2d4+2). A hit makes the target save (DC 10) against its `claw_effect`: poisoned (a Con save; disadvantage on attack rolls), frightened (a Wis save) or paralyzed (a Con save; elves and undead are immune). Joseph ruled out paralysis on Dec 22 and asked to try it on Dec 25; poisoned stays the default until he picks. The target saves again at the end of each of its turns. A paralyzed character loses its turns, fails Str and Dex saves, and is hit with advantage, critically from within 5 ft. Elves aren't immune to the poison (Thun is a high elf). Nobody in the party resists poison.
- `next_group`: "once the group before is down" (default*): the first pair starts; the second comes in once both are down. "one for each that drops": the next ghoul comes in each time one drops, so two are up until all four have come. A newcomer acts right after the ghoul it replaces.
- *Where they start and come in: the far east end of the room (the docs don't say). The party comes in from the hall door at (8, 6).
- A ghoul goes for its `goes_for` character if it has one (none by default; "casters": the nearest spellcaster), else as every monster picks. With `avoid_elves` it leaves elves alone while anyone else stands. It never claws a downed character (the engine's rule, `attacks_downed` off).
- `painting` (Joseph, Dec 25): with `shove` on, a ghoul grabs a character at 0 HP or paralyzed (no roll, Joseph, Dec 25), drags them at half speed to the fireplace's square, under the painting (`at`, (11, 6), Joseph, Dec 25) and shoves them through as its action. They're lost: they can't be revived, and their potion goes with them (the sim counts them as dead). The catch stays held until the ghoul drops or they break free: on their turn, once up and not paralyzed, their Athletics (or Str) against the ghoul's Str, winning ties* (Joseph, Dec 25). Shoving someone awake through takes the ghoul's Str against their Athletics or Acrobatics*.
- A ghoul whose `wakes` is above 1 comes in at the start of that round, whatever `next_group` says.
- No surprise rule: the fight refuses a surprise other than "none".
