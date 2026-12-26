"""Stage mutations (blood, wicker, mist, heart...). A fight's settings list the ones it uses by
name.

Each mutation is a class that overrides whichever hooks it needs. self.fight is the Fight, so a
mutation can use its rng, log(), pcs, seals, crystal, hurt(), save(), check() and so on.
To add one: write a subclass in this folder and register it in MUTATIONS, in mutation_list.py.
"""
