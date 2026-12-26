# CONFIG.md — how to set up a scenario

Commands (run from the golem folder):

- `python3 -m golem.run_one golem/scenarios/first_smash_thun_duck9.json 7` (from the repo's top folder, like the two below): one fight with a blow-by-blow log, saved to golem/logs/
- `python3 -m golem.run golem/scenarios/*.json --fights 2000`: many fights, saved under golem/results/; rerunning skips finished batches
- `python3 -m golem.report`: writes golem/reports/report.md, summary.csv and chart.svg

A scenario is one JSON file in `scenarios/`: a fight, and who fights it and how. Copy one and edit it. Every field must be given. Character numbers live in `party/parties/party_lN.json`, built from `party/characters/` (see README).

```
{
  "name": "first_smash_thun_duck9",   results go to results/<name>/
  "note": "free text for the report",
  "fight": "golem_first_smash",       which fight: lib/configs/fights/<fight>.defaults.json
  "level": 2,                         the party's level: party/parties/party_l<level>.json
  "party": ["Thun", "Blaze", "G'Norma", "Nokka"],   leave a character out to simulate their absence
  "strategies": { "<character>": {...} },          what each one's strategy changes (below)
  "changes": {}                       what this scenario changes in the fight's settings, e.g.
                                      {"golem_tactics": {"moves": true}}
}
```

The party, its level and the strategies are the party's side, given when the fight runs, so they're in the scenario, never in a fight's settings (Joseph, Dec 23).

## Fights (the modular golem)

Every golem fight's settings are in `lib/configs` (Joseph, Dec 25, issue #30), checked when a fight loads them (`golem_sim/settings.py`), and a bad value stops the run with an error that names it:

- `fights/golem.schema.json` lists every setting a golem fight has, with what each does, and `fights/golem.defaults.json` gives them the golem's **shared rules**, the same in every fight: the climbing package, staggering, the charged stake, the swat's reach, the bolt firing only once the crystal is uncovered, Knitting from round 13, and so on. It's built on `fight.schema.json`, like every fight: its room is 31, the Amethyst Cavity, and its one group holds the golem (a monster, with what the smash changes in it) in the cavity's high upper-right corner. The golem sim fights by climbing zones and areas, not squares, so the party's formation and the golem's place don't change the fight. On top of every fight's settings it has `golem_tactics`, `rules`, `mutations` and their `mutation_settings`, and `by_level`.
- `monsters/crystal_golem.*`: the golem as a monster, its stat block (the first smash's) and its own numbers (seal and crystal AC, swat, sweep, palm, climb DC). Each smash changes them in its fight's golem.
- Each smash is a file in `fights/` that `inherits` another and gives only what's its own: `golem_first_smash` (its numbers and its exceptions to the shared rules: no stake, the bolt from the start, swats that do no damage, two seals at 18 HP, a 25-HP crystal, stagger at 12, the palm's 2d6 throw), `golem_barovia`, `golem_tepest`, `golem_mordent`, `golem_heart`, and `golem_first_smash_original`, the first fight as originally written, for comparison. `golem_first_smash_blood`, `_mist`, `_heart`, `_wicker` and `_wicker_poppets` are test fights: the first fight plus one mutation.
- `by_level` changes a fight for a party of some levels (Tepest's and Barovia's seals): `{"from_level": 6, "to_level": 20, "changes": {"rules": {"seals": [...]}}}`, for a party whose highest level is in that range.
- `strategies/golem.*`: a character's strategy, every setting with what it does. A scenario's `strategies` give only what each character changes.

A setting with nothing to say has a value that means none: 0, empty text or an empty list, as its description says (Joseph, Dec 24: every setting is given).

## Roles and moves

On their turn a character goes down a list of **moves** (`golem_sim/moves.py`). A move that doesn't apply right now is skipped; a free or bonus-action move happens and the list goes on; the first move that takes the action ends the turn. Every role but two is a **tactics** list (next section), the same at every level: the usual start (stand, heal_low, pull_up, duck, class_action, take_stake, inspire), then each tactic's move (support → `buff`, debuff → `debuff`, attack → `attack_spell`), then `attack`.

| Role | Tactics, in order |
|---|---|
| `attack` (also `seals`, `body`, `spot` after spotting) | attack, support, heal, debuff |
| `support` | support, heal, debuff, attack |
| `heal` | heal, support, debuff, attack |
| `debuff` | debuff, support, heal, attack |
| `climb` | its own list: heal_low, rescue, climb |
| `spot` | its own list: stand, heal_low, spot, then the attack list |

Give anyone their own list with `"moves"`, e.g. `"G'Norma": {"moves": ["heal_low", "stand", "faerie_fire", "inspire", "attack"]}`. An unknown move stops the run with the list of moves.

| Move | Kind | What it does |
|---|---|---|
| `pull_up` | action | haul a stuck ally out from under deep blood (Strength (Athletics) check vs the blood's DC) |
| `duck` | free | under the ceiling at `cover_at` HP or below; back out once healed above it |
| `stand` | free | stand up from prone |
| `class_action` | action, when needed | a class feature's action (Countercharm while an ally is frightened) |
| `take_stake` | action | a `stake_backup` character picks up a dropped stake and starts climbing |
| `rescue` | move + action | a climber climbs down when someone is down on the ground and nobody on the ground can heal, then heals if the action is still free (Joseph) |
| `heal_low` | action (Healing Word: bonus, then the action may heal the next) | heal the wounded character with the lowest HP, the nearest among equals (wounded = at or below their `cover_at`, else `heal_at` HP, 9; the dying are at 0), with the first usable source in `heal_with`. Ground characters heal only ground characters, climbers only climbers (Joseph) |
| `inspire` | bonus | Bardic Inspiration, to a climber first |
| `faerie_fire`, `bane`, `heroism` | action, concentration | on the golem (Faerie Fire lights one seal), or Heroism on the first climber |
| `buff` | action (Shield of Faith: bonus) | support tactic: the best support spell not up yet (Bless on three, Spider Climb, Enhance Ability or Haste on the climber, Heroism, Shield of Faith) |
| `debuff` | action | debuff tactic: Faerie Fire, Slow, Bane on the golem |
| `attack_spell` | action (Divine Favor: bonus) | attack tactic: Divine Favor, then Shatter (at their target) or Thunderwave (the body, in sword reach), keeping a slot for healing |
| `attack` | action | attack the best ground target (`body` role: the body) |
| `climb` | move + action | climb toward the next seal, find it, smash it |
| `spot` | move + action | a flyer marks a seal hidden in the blood (does nothing when nothing is hidden) |

## Tactics and spell loadouts

`"tactics": ["heal", "support", "debuff", "attack"]` (any order, any subset) does two things (`golem_sim/spellbook.py`):

- **Loadout** (from level 3; level 2 is the real sheets): the caster's known or prepared spells are the useful ones in their choices file, then the best spells of their first tactic that they can cast, then the next tactic's, until the class's limit is full (bard: spells known; paladin and artificer: Cha or Int mod + half level; druid: Wis mod + level). Subclass spells come on top. Spells with no use against the golem (charm, psychic) are dropped.
- **Turn order:** heal_low and the usual start, then each tactic's move (support → `buff`, debuff → `debuff`, attack → `attack_spell`), then `attack`.

Without `tactics`, a caster from level 3 uses their role's: attack/seals/body/spot → attack, support, heal, debuff; support → support, heal, debuff, attack; heal → heal, support, debuff, attack; debuff → debuff, support, heal, attack; climb → support, heal, attack, debuff. Rules `auto_loadout` (on) and `prebuff` (on: Aid and Longstrider are cast before the fight) switch it off.

Healing (heal_low) also plays it smart from these loadouts: Mass Healing Word (bonus action) whenever two or more are wounded; Mass Cure Wounds and Aura of Vitality only when two or more of the wounded stand together (`shares_area`), or as a last resort when no single-target heal is left; Aura of Vitality's free bonus-action heal once it's up, Healing Word first for someone dying (it leaves the action free), touch heals (potions, Cure Wounds, Lay on Hands) only on someone a restrained healer is standing with (stuck in the blood, a healer heals in reach first and only then tries to break free), Magical Secrets picks for bards (Lore at 6, everyone at 10), and Cure Wounds upcast to the lowest slot whose average covers the missing HP.

Class and subclass features are plugins in `golem_sim/features/` (one file per class or subclass); the moves and the fight call their hooks, so a feature works whatever the role.

### Mutation settings

Each mutation's settings are in a fight's `mutation_settings` (`lib/configs/fights/golem.schema.json` says what each does); a smash or a scenario's `changes` can change them:

```
"changes": {"mutation_settings": {"blood_mutation": {"web_dc": 14, "web_hits_climbers": true}}}
```

The mutations: `blood_mutation` (Barovia; test fight `golem_first_smash_blood`), `mist_mutation` (Mordent; `golem_first_smash_mist`), `heart_mutation` (the Heart smash; `golem_first_smash_heart`), `wicker_mutation` (Tepest, its difficult terrain, fire and cage; `golem_first_smash_wicker`) and `poppets` (Tepest, listed with `wicker_mutation`; `golem_first_smash_wicker_poppets`). The poppet itself is a monster, `lib/configs/monsters/wicker_poppet.*` (a ghoul's stat block, with its grapple and what its claws do), which a fight's `mutation_settings.poppets.poppet` changes (Joseph, PR 37).

A mutation (blood, wicker, mist, heart) is a small class with hooks: start of round, start of a character's turn, start of the golem's turn, end of any turn, the lair action, legendary actions, damage to a target, a ground character's target, and extra creatures with their own initiative (for the wicker poppets). Written so far: `blood_mutation`, `mist_mutation`, `heart_mutation`, `wicker_mutation`, `poppets`.

## Per-character strategy

Every strategy setting, its default and what it does: `lib/configs/strategies/golem.schema.json` and `golem.defaults.json`.

## Build plans

`plans/<name>.json` tries builds the players haven't chosen yet: per character file name, `subclass`, `asi` (e.g. `{"4": {"cha": 2}}`) and `item` (`weapon`: +1 to the melee weapon; `armor`: +1 AC) and, for a sorcerer, `metamagic` (e.g. `{"twinned": true, "quickened": true}`; the choices file holds the real picks). `compare.py --plan tepest` uses one; a variant can change it with `"_plan"`. The choices files stay the players' real decisions (their `asi` works the same way).

## Golem tactics and rules

The golem's tactics are a fight's `golem_tactics` and its rules switches are its `rules`: every one, its default and what it does, in `lib/configs/fights/golem.schema.json` and `golem.defaults.json`.

## Starting resources

What the characters have going in can be given to a fight (resources.py, lineup.py) as a scenario's `"start"`: `{"<name>": {"hp": 30, "slots": {"1": 2, "3": 1}, "ki": 2, "sorcery_points": 1, "lay_on_hands": 10, "bardic_inspiration": 1, "free_smite": 0, "potions": 0, "buffs": {"aid": 5, "longstrider": true, "fire_resistance": true}}}`. Buffs listed are already up and aren't cast again (Aid's value is its bonus HP, which `hp` includes). Only what's listed changes; everything else starts full. Applied before pre-fight buffs. Each fight's result has `start` and `left` (the same keys per character). `resources.py --start FILE` sets it from a file.
