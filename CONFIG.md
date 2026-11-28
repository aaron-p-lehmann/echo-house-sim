# CONFIG.md — how to set up a scenario

Commands (run from the golem-sim folder):

- `python3 run_one.py scenarios/thun_climbs.json 7`: one fight with a blow-by-blow log, saved to logs/
- `python3 run.py scenarios/*.json --fights 2000`: many fights, saved under results/; rerunning skips finished batches
- `python3 report.py`: writes reports/report.md, summary.csv and chart.svg

A scenario is one JSON file in `scenarios/`. Copy one and edit it. Every field except `name` and `party` is optional; anything left out uses the default shown here. Character numbers live in `party.json`.

```
{
  "name": "thun_climbs",              results go to results/<name>/
  "stage": "first_smash",            which golem: golems/<stage>.json (numbers, package rules, mutations)
  "note": "free text for the report",
  "party": ["Thun", "Blaze", "G'Norma", "Nokka"],   leave a character out to simulate their absence
  "formation": "spread",             "spread" (Sweep catches 2 at random) or "bunched" (catches everyone on the ground)
  "strategies": { "<character>": {...} },
  "golem": {...},
  "rules": {...}
}
```

## Stages (the modular golem)

Each smash is a file in `golems/`:

- `first_smash.json`: the fight as the First Smash doc has it now (climbing package included).
- `first_smash_original.json`: the fight as first written, kept for comparison.

The palm is set in a stage's (or scenario's) `stats`: `palm_crush` (dice, or `null` for no crush), `palm_throw` (dice, or `null` for no throw) and `palm_throw_dc` (`null` = the golem's usual DC). The first smash uses no separate crush and a 2d6 throw. For example, `"stats": {"palm_crush": "1d6", "palm_throw": "2d6", "palm_throw_dc": 14}`.

A stage file has `stats` (the golem's numbers: DCs, ACs, attacks, swat and sweep dice, palm crush, initiative, legendary pool, zones the swat can't reach; defaults in `DEFAULT_STATS` in `golem_sim/settings.py`), `golem` (tactics), `rules` (everything in the Rules switches table), `party_file` (which character file to use) and `mutations` (names of stage mechanics in `golem_sim/mutations/`). A scenario can override any of `stats`, `golem` and `rules`; the scenario wins.

### Mutation settings

Each mutation's settings can be overridden in a stage or a scenario:

```
"mutation_settings": {"blood_mutation": {"web_dc": 14, "web_hits_climbers": true}}
```

**blood_mutation** (Barovia): `spread_rounds` (even / odd / every), `obscures_seals`, `ground_disadvantage`, `find_seal_cost` (action / bonus / none), `web`, `web_dc` (null = golem DC), `web_hits_climbers`, `web_reaches_cover`, `draw`, `draw_cost`, `draw_ground_dice`, `draw_climber_dice`, `draw_heal_cap` (share of crystal max per draw), `draw_heals_seals`, `draw_uncovers`, `draw_clears_web`, `draw_when` (damaged / always), `draws_per_round`. Defaults and notes are at the top of `golem_sim/mutations/blood_mutation.py`. Test stage: `first_smash_blood`.

**mist_mutation** (Mordent): ghostly — `ghostly`, `belladonna`; the wind — `wind`, `wind_rounds`, `wind_dc`, `wind_moves_ground`, `wind_hits_climbers`, `wind_damage`; the chains — `chains`, `hold_chain_cost` (bonus / action / free), `holders_auto_save`, `loose_chain_attacks`, `chain_attack`; the toss — `toss`, `toss_cost`, `tosses_per_round`, `toss_when` (climbers / always), `toss_hold_dc`, `toss_others_catch`, `stone_chance`, `stone_dice`, `stone_choice` (hold / let_go / smart), `stagger_blocks_toss`. Belladonna: `belladonna` (true = solid all fight) or `belladonna_where` (climber / open_or_climber / anywhere) for characters with the `belladonna` strategy key. Characters' strategy key `hold_chain` (default true). Defaults and notes at the top of `golem_sim/mutations/mist_mutation.py`. Test stage: `first_smash_mist`.

**heart_mutation** (Heart smash): the coverings — `coverings`, `steps_per_covering`, `climber_only`; escalation per piece — `hit_bonus_at`, `fire_at`, `fire_on_sweep`, `burning_blade`; the zap — `zap`, `zap_cost`, `zaps_per_round`, `zap_dc`, `zap_target` (lowest_hp / random / stake_carrier), `bond_seal_dice`, `bond_seal_share`, `bond_crystal_share`. Defaults and notes at the top of `golem_sim/mutations/heart_mutation.py`. Test stage: `first_smash_heart`.

A mutation (blood, wicker, mist, heart) is a small class with hooks: start of round, start of the golem's turn, the lair action, legendary actions, damage to a seal, and extra creatures with their own initiative (for the wicker poppets). Written so far: `blood_mutation`, `mist_mutation`, `heart_mutation`.

## Per-character strategy

| Key | Default | Options |
|---|---|---|
| `role` | `seals` | `climb`, `seals` (attack seals, then the crystal), `body` (hit the body to stagger it), `support` (Faerie Fire / Bane / Heroism once, then attack seals) |
| `position` | `far` | `near` (in sword reach; melee on the knee and body), `far` (outside 20 ft), `covered` (under a ceiling: can't be hit, can only shoot the knee and body) |
| `heal_downed` | `true` | spend heals (and potions) on allies at 0 HP |
| `cover_at` | none | a ground character with this many HP or fewer ducks under the ceiling, and comes back out once healed above it |
| `heal_at` | 0.4 | drink a potion, or get Lay on Hands from Blaze, at or below this share of max HP |
| `climber_attack` | `smash` | `smash` (2d4 + Str, no roll) or `weapon` (normal attack roll) |
| `seal_order` | `nearest_down` | `highest_first` (Nokka's default), or a list such as `["shoulder", "palm", "knee"]` |
| `booming_blade` | `false` | `true`: every melee attack is Booming Blade, on the ground or on the golem instead of smashing; `"smart"`: only on the crystal, palm or knee, else smash; `"smash"`: a climber smashes as normal and the smash also carries Booming Blade's thunder. It's a spell, so no Martial Arts strike or Flurry afterwards. The thunder (1d8) goes off when the part moves: the crystal when it swings its sword (attack or sweep), the palm when it swats, the knee and the body when it walks (thunder on the body counts toward a stagger) |
| `palm` | `hop` | after smashing the palm, climb back to the shoulders if there's movement left (`stay` = stay on the palm) |
| `stake` | `false` | starts the fight carrying the stake (otherwise the first climbers in party order get it) |
| `stake_backup` | `false` | on the ground: picks up a dropped stake and starts climbing |
| `belladonna` | `false` | carries belladonna (mist) |
| `hold_chain` | `true` | holds one of the mist's chains when there are some |
| `swat_jump` | `true` | try the swat jump onto the hand |
| `ki_dash` | `true` | Thun spends ki on Step of the Wind to climb faster |

## Golem tactics

| Key | Default | Meaning |
|---|---|---|
| `moves` | `false` | `true`: it walks up to 20 ft to reach `far` characters |
| `max_swats_per_round` | 3 | swats it may spend per round |
| `target` | `damage` | who its sword and bolt go after: `damage` (whoever hurts the seals most) or `casters` (concentrating casters first, then anyone who has cast a spell) |
| `swat_damage` | `true` | `false`: a swat does no damage, only the knock-off save |
| `no_sweep_while_climbing` | `false` | no sweeps while a climber is up (until the palm seal breaks) |
| `sweep_if_bunched` | `true` | sweep while climbers are up if the ground team is bunched |
| `sweep_if_palm` | `true` | sweep while a climber is on the palm |
| `sweep_every_turn_after_palm` | `true` | once the palm seal breaks, sweep whenever it can |
| `spread_cone_chance` | 0.5 | chance each spread-out ground character is inside the Sweep's cone (rolled at each chance to sweep) |
| `sweep_if_catches_more_than` | none | e.g. 3: sweep whenever the cone would catch 4 or more ground characters, even with a climber up |
| `swat_after_palm` | `false` | keeps swatting after it goes two-handed |
| `crush_after_palm` | `false` | the palm still crushes after the palm seal breaks |

## Rules switches

| Key | Default | Meaning |
|---|---|---|
| `max_rounds` | 12 | a fight still going after this is a loss (Joseph: longer is boring) |
| `allow_flurry_on_seals` | `false` | Thun may use Flurry of Blows on seals and the crystal |
| `stake` | `false` | the charged stake: only a climber smashing with it hurts the seals and crystal; everyone else aims at the body (wearing down has no mechanical effect) |
| `stakes` | 1 | how many stakes the party has |
| `stake_drops_when_down` | `true` | a carrier at 0 HP drops it to the floor, where a climber (or a `stake_backup` character) can pick it up with an action |
| `potions_each` | 1 | potions of healing per character (2d4+2, an action to drink or give) |
| `seals` | `["knee", "shoulder", "palm"]` | which seals exist: any of knee, shoulder, palm, forehead |
| `seal_hp`, `crystal_hp` | 18, 25 | hit points of each seal and the crystal |
| `smash_dice` | `2d4` | climber's smash dice (plus Str) |
| `ground_high_damage` | 1.0 | multiplier on ground damage to the shoulder, palm and crystal; 0 = only climbers can hurt them |
| `stagger_threshold` | 15 | body damage in one round (all characters together) to stagger it |
| `swat_carry_at_end` | `false` | a swat jumper reaches the palm at the end of the golem's turn (after the palm throw) instead of the start |
| `stagger_gives_both` | `false` | a stagger skips the next shake-off and also gives each climber advantage on their next climb check |
| `stagger_vulnerable` | `false` | while staggered (until the end of its next turn), seals and crystal take double damage |
| `stagger_loses_action` | `false` | a stagger costs it its next action (no sword or bolt) |
| `stagger_smash_bonus` | `false` | a stagger makes each climber's next smash roll double dice |
| `cover_shoots_high` | `false` | characters under cover may shoot the shoulder, palm and crystal at disadvantage |
| `faerie_fire_one_target` | `true` | Faerie Fire lights one target (the lowest open seal, else the crystal); `false` lights the whole golem |
| `regen_from_round`, `regen_per_round` | none, 0 | from that round on, damaged unbroken seals (and the crystal, once exposed) heal this much at the start of each golem turn |
| `rage_from_round` | none | from that round on, the golem sweeps whenever it can |
| `braced_at_seal` | `false` | a climber at an unbroken seal has advantage on shake-off saves |
| `shake_off_every` | 1 | 2 = shake-off only every other round |
| `retreat_when_down` | none | the party retreats once this many characters are down or dead (downed ones are carried out alive) |
| `attempts` | 1 | tries allowed; between tries the party is back to full HP and slots (spent potions stay spent), damaged seals and the crystal heal, broken seals stay broken |
| `climb_full_speed` | `false` | climbers move at full speed between zones (the armor's handholds) |
