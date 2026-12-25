# ghouls

Four ghouls in the Family Room (Room 22, third floor), two at a time. Joseph, 2026-12-22: "4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a time". Not in the campaign docs yet. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- Settings: `../lib/configs/fights/ghouls.*` (where the party starts, the two pairs, and `next_group`: when the later ones come in). The ghoul's own settings are in `../lib/configs/monsters/ghoul.*`.
- The party and its level are given when it runs: `python3 -m ghouls.ghouls --log --seed 7`, `python3 -m ghouls.ghouls --fights 2000 --party Thun,Nokka,Iver --level 3`, `python3 -m ghouls.ghouls '{"next_group": "one for each that drops"}'`
- Tests of its rules: `./run_tests.sh ghoul` from the top folder.

## Model (assumptions marked *)
- The ghoul: the Monster Manual ghoul at full HP (40), AC 12. It always uses its Claws (+4, 2d4+2). A hit makes the target save (DC 10*, the ghoul's paralysis DC) against its `claw_effect`: poisoned (a Con save; disadvantage on attack rolls) or frightened (a Wis save), never paralyzed (Joseph). The target saves again at the end of each of its turns. Elves aren't immune to the poison (Thun is a high elf). Nobody in the party resists poison.
- `next_group`: "once the group before is down" (default*): the first pair starts; the second comes in once both are down. "one for each that drops": the next ghoul comes in each time one drops, so two are up until all four have come. A newcomer acts right after the ghoul it replaces.
- *Where they start and come in: the far east end of the room (the docs don't say). The party comes in from the hall door at (8, 6).
- A ghoul goes for its `goes_for` character if it has one (none by default), else as every monster picks. It never attacks a downed character (the engine's rule, `attacks_downed` off).
- No surprise rule and no late waking (`wakes` above 1): the fight refuses those settings.
