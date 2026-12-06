# CONFIG.md — how to set up a scenario

Commands (run from the golem-sim folder):

- `python3 run_one.py scenarios/first_smash_thun_duck9.json 7`: one fight with a blow-by-blow log, saved to logs/
- `python3 run.py scenarios/*.json --fights 2000`: many fights, saved under results/; rerunning skips finished batches
- `python3 report.py`: writes reports/report.md, summary.csv and chart.svg

A scenario is one JSON file in `scenarios/`. Copy one and edit it. Every field except `name` and `party` is optional; anything left out uses the default shown here. Character numbers live in `parties/party_lN.json`, built from `characters/` (see README).

```
{
  "name": "first_smash_thun_duck9",   results go to results/<name>/
  "stage": "first_smash",            which golem: golems/<stage>.json (numbers, package rules, mutations)
  "note": "free text for the report",
  "party": ["Thun", "Blaze", "G'Norma", "Nokka"],   leave a character out to simulate their absence
  "strategies": { "<character>": {...} },
  "golem": {...},
  "rules": {...}
}
```

## Stages (the modular golem)

The defaults in `golem_sim/settings.py` are the golem's **shared rules**, the same in every fight: the climbing package, staggering, the charged stake, the swat's reach, the bolt firing only once the crystal is uncovered, Knitting from round 13, and so on. Each fight is a stage file in `golems/` holding only what's its own:

- `first_smash.json`: the first fight. Its numbers (DCs, ACs, attacks, sweep dice), two seals at 18 HP, a 25-HP crystal, stagger at 12, the palm's 2d6 throw, and its exceptions to the shared rules: no stake, the bolt from the start, swats that do no damage.
- `first_smash_original.json`: the first fight as originally written, for comparison. It `extends` first_smash and switches the package back off.
- `first_smash_blood.json`, `_mist.json`, `_heart.json`: test stages, the first fight plus one mutation.

A stage file can have `stats` (the golem's numbers; see `DEFAULT_STATS`), `golem` (tactics), `rules` (the Rules switches below), `party_file`, `mutations` (stage mechanics in `golem_sim/mutations/`), `mutation_settings`, `strategies` (default plans for this fight, per character, e.g. `{"Nokka": {"role": "debuff"}}`), and `extends` (start from another stage and change only what's listed). A scenario can override any of `stats`, `golem`, `rules`, `mutation_settings` and `strategies`; the scenario wins, setting by setting.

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

Each mutation's settings can be overridden in a stage or a scenario:

```
"mutation_settings": {"blood_mutation": {"web_dc": 14, "web_hits_climbers": true}}
```

**blood_mutation** (Barovia): `spread_rounds` (even / odd / every), `obscures_seals`, `ground_disadvantage`, `find_seal_cost` (action / bonus / check / none), `find_dc`, `marks_last` (broken / spread), `faerie_fire_reveals`, `web`, `web_dc` (null = golem DC), `web_hits_climbers`, `web_reaches_cover`, `flyers_above`, `keeps_found_seal`, `draw_covers`, `acid` (dice each character in the blood takes at the end of their turn), `acid_hits_downed`, `prone_stuck` (a character lying in the blood is stuck, no save), `sweep_splash` (the sweep throws blood: those it hits on the ground save vs the web), `deep` (prone characters in the blood are under it: no spells), `submerged_casting` (no / drown), `draw`, `draw_cost`, `draw_ground_dice`, `draw_climber_dice`, `draw_heal_cap` (share of crystal max per draw), `draw_heals_seals`, `draw_uncovers`, `draw_clears_web`, `draw_when` (damaged / always), `draws_per_round`. Defaults and notes are at the top of `golem_sim/mutations/blood_mutation.py`. Test stage: `first_smash_blood`.

**mist_mutation** (Mordent): ghostly — `ghostly`, `belladonna`; the wind — `wind`, `wind_rounds`, `wind_dc`, `wind_moves_ground`, `wind_hits_climbers`, `wind_damage`; the chains — `chains`, `hold_chain_cost` (bonus / action / free), `holders_auto_save`, `loose_chain_attacks`, `chain_attack`; the toss — `toss`, `toss_cost`, `tosses_per_round`, `toss_when` (climbers / always), `toss_hold_dc`, `toss_others_catch`, `stone_chance`, `stone_dice`, `stone_choice` (hold / let_go / smart), `stagger_blocks_toss`. Belladonna: `belladonna` (true = solid all fight) or `belladonna_where` (climber / open_or_climber / anywhere) for characters with the `belladonna` strategy key. Characters' strategy key `hold_chain` (default true). Defaults and notes at the top of `golem_sim/mutations/mist_mutation.py`. Test stage: `first_smash_mist`.

**heart_mutation** (Heart smash): the coverings — `coverings`, `steps_per_covering`, `climber_only`; escalation per piece — `hit_bonus_at`, `fire_at`, `fire_on_sweep`, `burning_blade`; the zap — `zap`, `zap_cost`, `zaps_per_round`, `zap_dc`, `zap_target` (lowest_hp / random / stake_carrier), `bond_seal_dice`, `bond_seal_share`, `bond_crystal_share`. Defaults and notes at the top of `golem_sim/mutations/heart_mutation.py`. Test stage: `first_smash_heart`.

**wicker_mutation** (difficult terrain: `terrain_effect` dc / half_speed, `terrain_dc`; cage: `cage_targets` now `near`, `swat_then_cage`, `prisoner_smashes`) (Tepest, no poppets yet): terrain — `difficult_terrain`, `terrain_slows_flyers`; burning — `burn`, `burn_rounds`, `burn_duration`, `climber_fire`, `fire_tick` (every_turn / golem_turn), `sword_fire`, `fire_on_sweep`, `fire_on_bolt`, `self_burn`, `self_burn_staggers`; the cage — `cage`, `cage_cost`, `cages_per_round`, `cage_capacity`, `cage_hit`, `cage_targets` (near_or_climber / climber / near), `cage_hp`, `cage_ac`, `cage_break_dc`, `cage_fire`, `free_caged`, `freed_drop`. Defaults and notes at the top of `golem_sim/mutations/wicker_mutation.py`. Test stage: `first_smash_wicker`.

**poppets** (Tepest; list it with `wicker_mutation`): `spawn_round`, `initiative`, `hp`, `ac`, `claws`, `bite`, `attack` (claws / bite), `touch_effect` (frightened / paralyzed / none), `touch_save` (wis / con), `paralysis_dc` (the touch's DC), `elves_immune` (paralysis only), `unreachable_double` (other / wait), `climb` (poppets climb after a climbing double), `climb_bonus`, `catch_fire` (at_golem / all / none), `dm_lights_first`, `proxy_fire`, `fight_poppets`. Defaults and notes at the top of `golem_sim/mutations/poppets.py`. Test stage: `first_smash_wicker_poppets`.

A mutation (blood, wicker, mist, heart) is a small class with hooks: start of round, start of a character's turn, start of the golem's turn, end of any turn, the lair action, legendary actions, damage to a target, a ground character's target, and extra creatures with their own initiative (for the wicker poppets). Written so far: `blood_mutation`, `mist_mutation`, `heart_mutation`, `wicker_mutation`, `poppets`.

## Per-character strategy

| Key | Default | Options |
|---|---|---|
| `role` | `seals` | a ready-made move list (Roles and moves above): `attack` / `seals` (attack seals, then the crystal), `body` (hit the body to stagger it), `climb`, `support` (heals, then Faerie Fire / Bane / Heroism, then attack), `debuff` (Faerie Fire / Bane, then attack), `spot` (a flyer in the blood marks hidden seals) |
| `moves` | none | the character's own move list instead of the role's |
| `tactics` | none | e.g. `["heal", "support", "debuff", "attack"]`: spell loadout and turn order (Tactics and spell loadouts) |
| `area` | `open` | where they are on the battlefield: `golem` (climbing it; the same as `role: "climb"`), `sword` (on the ground in its 20-ft reach; melee on the knee and body), `open` (on the ground outside its reach), `ceiling` (under a ceiling: can't be hit, can only shoot the knee and body) |
| `shares_area` | `[]` | up to four other characters standing with them, e.g. `["Blaze", "Nokka"]`. Either one listing the other is enough. The sword's reach and the open count as one stretch of floor, so those two mix; the ceiling only goes with the ceiling (the sim stops with an error otherwise). They count as together only while both are on the ground, so ducking under the ceiling splits them from those outside it. Together = within 10 ft for Blaze's auras. A conscious character not under the ceiling with two or more conscious others standing with them always draws a Sweep, aimed at the biggest group (unconscious characters don't count toward it but are still in the cone) |
| `heal_with` | `["potion", "healing_word", "cure_wounds", "lay_on_hands"]` | heal_low's sources in order; the first one the character can use wins (Joseph: potions before spells) |
| `cover_at` | none | a ground character with this many HP or fewer ducks under the ceiling, and comes back out once healed above it |
| `heal_at` | 9 | HP at or below which a character without `cover_at` counts as wounded (heal_low; a climber's drink) (Joseph) |
| `climber_attack` | `smash` | `smash` (2d4 + Str, no roll) or `weapon` (normal attack roll) |
| `seal_order` | `nearest_down` | `highest_first` (Nokka's default), or a list such as `["shoulder", "palm", "knee"]` |
| `booming_blade` | `false` | `true`: every melee attack is Booming Blade, on the ground or on the golem instead of smashing; `"smart"`: only on the crystal, palm or knee, else smash; `"smash"`: a climber smashes as normal and the smash also carries Booming Blade's thunder. It's a spell, so no Martial Arts strike or Flurry afterwards. The thunder (1d8) goes off when the part moves: the crystal when it swings its sword (attack or sweep), the palm when it swats, the knee and the body when it walks (thunder on the body counts toward a stagger) |
| `palm` | `hop` | after smashing the palm, climb back to the shoulders if there's movement left (`stay` = stay on the palm) |
| `stake` | `false` | starts the fight carrying the stake (otherwise the first climbers in party order get it) |
| `area` `"air"` | | a flyer hovering off the floor: out of the sword's reach, Sweeps, the cage and the burning floor (the bolt still reaches) |
| `stake_backup` | `false` | on the ground: picks up a dropped stake and starts climbing |
| `stake_pickup` | `climb` | `ground`: a stake backup keeps the dropped stake and fights from below (needs rule `stake_ground_dice`) |
| `stake_focus` | `false` | a stake holder on the ground only stands and fires at seals and the crystal (no spells, poppet or cage) |
| `belladonna` | `false` | carries belladonna (mist) |
| `hold_chain` | `true` | holds one of the mist's chains when there are some |
| `swat_jump` | `true` | try the swat jump onto the hand |
| `ki_dash` | `true` | Thun spends ki on Step of the Wind to climb faster |
| `checkless_climb` | `false` | this character climbs between zones with no checks (for testing; Thun gets it at 9 from the rule `vertical_movement_checkless`) |
| `stunning_strike` | `true` | monk (5): 1 ki after a melee weapon hit on the golem to try to stun it |
| `sun_bolt_bonus` | `true` | Sun Soul: 1 ki for two more Sun Bolts after attacking with one |
| `searing_arc_strike` | `false` | Sun Soul (6): 2 ki for Burning Hands at the body after an attack near the golem |
| `stillness_of_mind` | `true` | monk (7): spend the turn ending being frightened |
| `countercharm` | `true` | bard (6): spend the action on Countercharm while an ally is frightened |
| `sacred_weapon` | `true` | Devotion (3): first turn on the ground, Channel Divinity (the action) for +Cha to weapon attacks all fight |
| `vow_of_enmity` | `true` | Vengeance (3): first turn, Channel Divinity (bonus action) for advantage on attacks against the golem all fight |
| `hunters_mark` | `true` | Vengeance (3): Hunter's Mark (bonus action, a slot, concentration): +1d6 on weapon hits |
| `cutting_words` | `true` | Lore (3): spend Bardic Inspiration (reaction) on a golem hit the die could turn into a miss |
| `cannon` | `"ballista"` | Artillerist (3): build an Eldritch Cannon on the first ground turn (the action), then fire it each turn (bonus action): `"ballista"` (2d8 force at his target), `"protector"` (1d8 + Int temp HP to him and whoever stands with him), or `null` |
| `steel_defender` | `true` | Battle Smith (3): the defender rends the golem's legs each turn (bonus action) and deflects one attack a round on someone in the sword's reach |
| `arcane_jolt` | `true` | Battle Smith (9): +2d6 force on a hit with the rifle or the defender, once a turn, Int-mod times a fight |
| `shield` | `true` | Artillerist or Battle Smith: cast Shield (reaction, a slot) on a golem hit that +5 AC would turn |

## Build plans

`plans/<name>.json` tries builds the players haven't chosen yet: per character file name, `subclass`, `asi` (e.g. `{"4": {"cha": 2}}`) and `item` (`weapon`: +1 to the melee weapon; `armor`: +1 AC) and, for a sorcerer, `metamagic` (e.g. `{"twinned": true, "quickened": true}`; the choices file holds the real picks). `compare.py --plan tepest` uses one; a variant can change it with `"_plan"`. The choices files stay the players' real decisions (their `asi` works the same way).

## Golem tactics

| Key | Default | Meaning |
|---|---|---|
| `moves` | `false` | `true`: it walks up to 20 ft to reach `far` characters |
| `max_swats_per_round` | 3 | swats it may spend per round |
| `target` | `damage` | who its sword and bolt go after: `damage` (whoever hurts the seals most) or `casters` (concentrating casters first, then anyone who has cast a spell) |
| `swat_damage` | `true` (first fight: `false`) | `false`: a swat does no damage, only the knock-off save |
| `no_sweep_while_climbing` | `false` | no sweeps while a climber is up (until the palm seal breaks) |
| `sweep_if_bunched` | `true` | whenever a conscious character not under the ceiling has two or more conscious others standing with them (`shares_area`) and it has its full legendary pool, it sweeps the biggest group, climbers or not (Joseph) |
| `sweep_if_palm` | `true` | sweep while a climber is on the palm |
| `sweep_every_turn_after_palm` | `false` | once the palm seal breaks, sweep whenever it can |
| `spread_cone_chance` | 0.5 | chance each ground character outside the cone's group (see `shares_area`) is inside the Sweep's cone too (rolled at each chance to sweep) |
| `sweep_if_catches_more_than` | none | e.g. 3: sweep whenever the cone would catch 4 or more ground characters, even with a climber up |
| `swat_after_palm` | `false` | keeps swatting after it goes two-handed |
| `crush_after_palm` | `false` | the palm still crushes after the palm seal breaks |

## Rules switches

| Key | Default | Meaning |
|---|---|---|
| `max_rounds` | 12 | a fight still going after this is a loss, a timeout (Joseph: then the GM lost). A fight's outcome is `win`, `retreat`, `wipe` (everyone down) or `timeout`; the report shows each |
| `allow_flurry_on_seals` | `false` | Thun may use Flurry of Blows on seals and the crystal |
| `stake` | `true` (first fight: `false`) | the charged stake: only a climber smashing with it hurts the seals and crystal; everyone else aims at the body (wearing down has no mechanical effect) |
| `stakes` | 1 | how many stakes the party has |
| `stake_pass` | `false` | `true`: a ground holder hands the stake to the next ground ally in initiative after their turn; `once_a_round`: one pass a round. Holders shoot seals and the crystal |
| `stake_fire` | `false` | a ground holder fires the stake at a seal or the crystal: one attack roll a turn (with their ranged attack), no Extra Attack or bonus-action attacks after |
| `stake_ground_once` | `false` | only the first stake hit of a holder's turn counts |
| `stake_ground_dice` | `null` (Tepest: `2d6`) | the stake as a totem (Joseph): its carrier on the ground hits seals and the crystal at range for this roll instead of their damage, not halved |
| `stake_drops_when_down` | `true` | a carrier at 0 HP drops it to the floor, where a climber (or a `stake_backup` character) can pick it up with an action |
| `potions_each` | 1 | potions of healing per character (2d4+2, an action to drink or give) |
| `seals` | `["knee", "shoulder", "palm"]` (first fight: palm, forehead) | which seals exist: any of knee, shoulder, palm, forehead, back, chest |
| `seal_hp`, `crystal_hp` | 18, 25 | hit points of each seal and the crystal |
| `smash_dice` | `4d4` | climber's smash dice (plus Str) |
| `ground_high_damage` | 0.5 | multiplier on ground damage to high seals (all but the knee) and the crystal; 0 = only climbers can hurt them |
| `stagger_threshold` | 15 (first fight: 12) | body damage in one round (all characters together) to stagger it |
| `swat_carry_at_end` | `false` | a swat jumper reaches the palm at the end of the golem's turn (after the palm throw) instead of the start |
| `stagger_gives_both` | `false` | a stagger skips the next shake-off and also gives each climber advantage on their next climb check |
| `stagger_vulnerable` | `true` | while staggered (until the end of its next turn), seals and crystal take double damage |
| `stagger_loses_action` | `true` | a stagger costs it its next action (no sword or bolt) |
| `stagger_smash_bonus` | `false` | a stagger makes each climber's next smash roll double dice |
| `vertical_movement_checkless` | `true` | a monk with level-9 Unarmored Movement climbs the golem with no checks (my reading of RAW; turn it off to make him roll) |
| `stun_stops_shake_off` | `true` | a golem stunned by Stunning Strike doesn't shake off climbers either |
| `cover_shoots_high` | `true` | characters under cover may shoot the shoulder, palm and crystal at disadvantage |
| `faerie_fire_one_target` | `true` | Faerie Fire lights one target (the lowest open seal, else the crystal); `false` lights the whole golem |
| `regen_from_round`, `regen_per_round` | 13, 8 | from that round on, damaged unbroken seals (and the crystal, once exposed) heal this much at the start of each golem turn |
| `rage_from_round` | none | from that round on, the golem sweeps whenever it can |
| `braced_at_seal` | `false` | a climber at an unbroken seal has advantage on shake-off saves |
| `shake_off_every` | 2 | 2 = shake-off only every other round |
| `retreat_when_down` | 1 (Joseph: any number down) | the party retreats (a loss, unless `attempts` allows another try) once this many characters are down or dead and nobody can heal any more (no potions, including the downed's own, no healing spells with slots, no Lay on Hands; Joseph); the downed are carried out alive. `null` = never |
| `retreat_heals_left` | none | with it set, the party retreats at `retreat_when_down` once it has this many heals left or fewer (potions, healers' slots, Lay on Hands), instead of only when none are left |
| `inspiration` | `"climb"` (Joseph: they always have it) | 2014 Inspiration, one per character: `"death"` spends it on the first death save, `"climb"` on a climber's first shake-off or knock-off save (anyone else: the first death save) |
| `keep_heal_slot` | `false` | healers don't spend their last spell slot on anything but healing |
| `attempts` | 1 | tries allowed; between tries the party is back to full HP and slots (spent potions stay spent), damaged seals and the crystal heal, broken seals stay broken |
| `climb_full_speed` | `true` | climbers move at full speed between zones (the armor's handholds) |
