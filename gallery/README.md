# gallery

The first warden and the four gnashing death's heads in the Gallery (Room 4) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out), on the general engine (`../lib/engine.py` through `../lib/haunts.py`). The older `../peryton/gallery.py` ran the heads as part of the peryton chase; this is the Gallery fight on its own.

- `python3 gallery.py --log --seed 7`, `python3 gallery.py --fights 2000`, `python3 gallery.py '{"heads": 0}'` (the warden alone)
- Tests: `python3 -m unittest test_gallery`

## Model (assumptions marked *)
- Warden (The Golem doc; `../lib/monsters/first_warden.json`): one slam at a random character in reach, +3, 1d8+3, or 1d10+3 once the palm seal breaks. Its life is its parts, one at a time: palm seal (AC 13, 3 hp), forehead seal (AC 13, 3 hp), then the crystal (AC 12, 8 hp). Immune to psychic (Vicious Mockery does nothing). *Its ability scores are a guess (only saves and initiative use them).
- Warden targeting and Crystal Ray (Joseph, Dec 22): like the first golem (golem/RULES.md Q 9), it goes for whoever hurt its seals and crystal most since its last turn: a slam if they are in reach, else the Crystal Ray (+2, 1d6 force, scaled from the golem's 2d6 bolt at +5 beside its 2d8+4 sword at +6). Option `warden_ray` (on). Its seals are the palm and forehead, as on the first golem (The Golem doc).
- *Not modelled: staggering (10 damage to its body in a round); the party aims at the seals, not the body.
- Death's heads (`../lib/monsters/gnashing_deaths_head.json`): 25 HP (max), AC 16, Gnashing Bite +3, 1d6+1 plus 2d6 necrotic, fly 30 ft. All four are awake from round 1*.
- *Positions: the Gallery is a 2 x 2 main room plus a nook (5 squares), so the party starts in the hallway outside (Thun and Blaze at the door). The warden stands at the tower door (3,4). The heads start one in each corner of the main room (Joseph, Dec 22), so one shares the warden's square. Option `party_at` moves the party.
- Death's heads can fly through and stop in a character's square (Joseph, Dec 22: Tiny, in a tiny room). Option `heads_share_squares` (on). Engine: a unit with `shares_squares` passes and stops in enemy squares.
- Party tactics: the engine's table tactics; each PC goes for the weakest foe, which makes the warden (14 hp in parts) the first target.
