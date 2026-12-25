# ghouls

Four ghouls, two at a time, in the Family Room (Room 22, third floor) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out). Joseph, 2026-12-22: "4 modified ghouls (cause poisoned on scratch rather than paralyzed), two at a time". Not in the docs yet. Runs on `../lib/engine.py` through `../lib/haunts.py`.

- `python3 -m ghouls.ghouls --log --seed 7`, `python3 -m ghouls.ghouls --fights 2000`, `python3 -m ghouls.ghouls '{"waves": "trickle"}'`
- Tests: the checks every fight gets, in ../test_fights.py (`./run_tests.sh ghouls` from the top folder runs them)

## Model (assumptions marked *)
- Stats: the Monster Manual ghoul at max HP (5d8 = 40), AC 12, in `../lib/monsters/ghoul_poison.json`. It always uses its Claws (+4, 2d4+2). A hit makes the target save (DC 10 Con*, the ghoul's paralysis DC) or be poisoned (disadvantage on attack rolls), repeating the save at the end of each of its turns. `effect` "frightened" makes the claws frighten instead (Wis save, same DC); never paralysis (Joseph). Elves aren't immune to the poison (Thun is a high elf). Nobody in the party resists poison.
- `waves`: "pairs" (default*): two start; the next two come in once both are down. "trickle": one comes in each time one drops, so two are always up until all four have come. Newcomers act right after the ghoul they replace.
- *Where they start and come in: the far east end of the room (the docs don't say). The party comes in from the hall door at (8,6).
- They never attack a downed character (the engine's rule for every monster).
