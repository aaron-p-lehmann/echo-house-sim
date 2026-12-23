# gallery

The first warden and the four gnashing death's heads in the Gallery (Room 4) vs the level-2 party (Thun, Blaze, G'Norma, Nokka, Iver; Fauna out), on the general engine (`../lib/engine.py` through `../lib/haunts.py`). The older `../peryton/gallery.py` ran the heads as part of the peryton chase; this is the Gallery fight on its own.

- `python3 gallery.py --log --seed 7`, `python3 gallery.py --fights 2000`, `python3 gallery.py '{"heads": 0}'` (the warden alone)
- Tests: `python3 -m unittest test_gallery`

## Model (assumptions marked *)
- Warden (The Golem doc; `../lib/monsters/first_warden.json`): a longsword (Joseph, Dec 22), +3, 1d8+3 slashing, or 1d10+3 two-handed once the palm seal breaks. Its life is its parts, one at a time: palm seal (AC 13, 3 hp), forehead seal (AC 13, 3 hp), then the crystal (AC 12, 8 hp). Immune to psychic (Vicious Mockery does nothing). *Its ability scores are a guess (only saves and initiative use them).
- Warden HP: see below (the stat block and The Golem doc still say 3, 3, 8). Option `warden_parts_hp`. The seals turn aside the first hit on it, which is how the party learns they protect it (option `deflect_first`). Until then they swing at its body, AC 11; after it, at the seals. Blaze holds his smite on that hit, so he keeps the slot (Joseph, Dec 22).
- Warden targeting and Crystal Ray (Joseph, Dec 22): like the first golem (golem/RULES.md Q 9), it goes for whoever hurt its seals and crystal most since its last turn: a slam if they are in reach, else the Crystal Ray (+2, 1d6 force, scaled from the golem's 2d6 bolt at +5 beside its 2d8+4 sword at +6). Option `warden_ray` (on). Its seals are the palm and forehead, as on the first golem (The Golem doc).
- *Not modelled: staggering (10 damage to its body in a round); the party aims at the seals, not the body.
- Death's heads (`../lib/monsters/gnashing_deaths_head.json`): 25 HP (max), AC 16, Gnashing Bite +3, 1d6+1 plus 2d6 necrotic, fly 30 ft. All four are awake from round 1*.
- Positions (Joseph, Dec 22): the Gallery is a 2 x 2 main room plus a nook (5 squares). The fight starts when the room is full: the warden at the tower door (3,4), Thun (4,4), Blaze (4,5), G'Norma with the harp beside the warden (3,5) (they've come to play the harp for the tower ward), Nokka (5,5), and Iver in the hallway at the door (5,6)*. The heads start one in each corner of the main room. Walls block sight and movement between the hallway and the room except through the door (5 ft around x = 5)*, so from the hallway you can't see (3,4) or (3,5).
- Death's heads can fly through and stop in a character's square (Joseph, Dec 22: Tiny, in a tiny room). Option `heads_share_squares` (on). Engine: a unit with `shares_squares` passes and stops in enemy squares.
- Heads bite whoever is closest, and whoever shares a head's square is closest; among equals, a character who has cast a spell this fight comes first (Joseph, Dec 22). Option `caster_first` (off): a caster anywhere in reach beats a non-caster in the head's own square. The party is surprised (Joseph, Dec 22).
- A Divine Smite on a hit that breaks a seal is wasted, so Blaze doesn't spend it (the smite is part of the same hit).
- False Object (Joseph, Dec 22, as in the bedroom fight): the heads and the warden have advantage on initiative and the party doesn't target one until it acts. The party is surprised (2014 rules, as in the bedroom fight: no turn in round 1). Options `hidden`, `surprise` ("2014", "2024" or null).
- Party targets (Joseph, Dec 22): nobody can see hit points, so a character next to the warden goes for it; anyone else goes for whatever last attacked them, else the nearest foe. Option `party_targets` ("threat"; "weakest" = the engine's old fewest-hit-points rule). Otherwise the engine's table tactics.
