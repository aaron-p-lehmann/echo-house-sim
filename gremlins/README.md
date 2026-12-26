# gremlins

The kitten-meowing gremlins in the Wine Cellar (Room 27) vs the party. Runs on `../lib/engine.py` through `../lib/haunts.py`, which has their brain (`gremlin`). Joseph calls the gremishkas gremlins.

- `python3 -m gremlins.gremlins --log --seed 7`, `python3 -m gremlins.gremlins '{"hold_spells": "from_start"}' --fights 2000 --party Thun,Nokka,Iver --level 3`
- Settings: the fight in `../lib/configs/fights/gremlins.*`; the gremlins in `../lib/configs/monsters/cellar_gremlin.*`, which inherits the plain gremishka (`gremishka.*`); the swarm a gremlin can explode into in `gremishka_swarm.*`. Each schema says what its settings do.
- Tests: `test_gremlins.py` (`./run_tests.sh gremlins` from the top folder)

## Model (assumptions marked *)
- The gremlins bite the nearest character, lowest AC first among those in reach.
- Magic Allergy: right after a character casts a spell within 30 ft (any slot spell or cantrip, Booming Blade included), each gremlin that still has its reaction for the day rolls the d6. A swarm acts right after the gremlin it came from.
- The swarm: weapons do half damage to it, it passes saves against spells, and the party's spell attacks miss it. Spell Redirection then turns the first one on the most hurt character within 30 ft, and it hits automatically. Magic Missile still works on it.
- *Its Bites reach 5 ft, not 0, since nobody shares a square in the sim.
- Coming back stronger (Joseph, Dec 25): each stronger return will be a new settings file inheriting `cellar_gremlin`'s, with code for any new abilities. None exists yet.
- Cold iron (the only way to kill them for good) isn't modelled: nobody carries any.
