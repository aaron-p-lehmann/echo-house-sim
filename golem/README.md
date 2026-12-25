# golem

A Monte Carlo simulator for the Echo House crystal golem fights. It plays a fight out thousands of times, with each character following a strategy you set, and reports how often the party wins, how long it takes, who drops and who dies.

Plain Python 3, standard library only, so the simulator needs nothing installed. Only the tests use pytest.

## Quick start

Run these from the top folder of the repo (where `lineup.py` is): each script is a module of the `golem` package.

```bash
python3 -m golem.run_one golem/scenarios/first_smash_thun_duck9.json 7
```
One fight with a blow-by-blow log. The number is the seed, and the same seed always gives the same fight. The log is also saved in `golem/logs/`.

```bash
python3 -m golem.run golem/scenarios/first_smash_*.json --fights 2000
```
Many fights, saved in batches of 100 under `golem/results/`. Rerunning the command skips finished batches, so an interrupted run picks up where it stopped. Changing a scenario, its fight's settings, the party file or the engine starts a fresh results folder, and old results are never overwritten.

```bash
python3 -m golem.report
```
Summarises the newest results of the current-rules scenarios (the `golem_first_smash` fight) into `golem/reports/report.md`, `golem/reports/summary.csv` and `golem/reports/chart.svg`. Add `--all` to include the original-rules scenarios, or `--fight NAME` for another fight.

## The pieces

| Path | What it is |
|---|---|
| `scenarios/*.json` | One plan per file: which fight, the party's level, who's in the party, and each character's strategy (including where they stand and who with). `first_smash_*` files are plans for the first fight as it stands; `original_*` files use the first fight as originally written. |
| `../lib/configs/` | The fights' settings (Joseph, Dec 25, issue #30): `fights/golem.*` every setting a golem fight has, with the shared rules as defaults; `fights/golem_<smash>.defaults.json` one file per smash (the modular golem), its own numbers and mechanics; `monsters/crystal_golem.*` the golem itself; `strategies/golem.*` a character's strategy. A smash can inherit another and change only what it lists, like the `golem_first_smash_blood/mist/heart` test fights. See CONFIG.md. |
| `../party/` | The characters, build plans and built parties, shared with the other sims (see `../party/README.md`). `shared.py` names its folder; a scenario's `level` and `--plan` names are looked up there. |
| `golem_sim/settings.py` | The golem's body (zones, heights, seals), and reading and checking a fight's settings and a character's strategy. |
| `golem_sim/fight.py` | The fight loop (setup, turn order, rounds, results) and `campaign()`. |
| `golem_sim/characters.py` | Checks, saves, damage, healing, death saves, potions. |
| `golem_sim/climbing.py` | Falls, choosing the next seal, a climber's turn. |
| `golem_sim/attacks.py` | Hitting seals, the crystal and the body; choosing a ground target; Booming Blade; spells on the golem. |
| `golem_sim/moves.py` | What a character does on their turn: the moves and the roles (ready-made move lists). See CONFIG.md, Roles and moves. |
| `golem_sim/features/` | Class and subclass features as plugins, one file each (monk, sun_soul, paladin, vengeance, ...). Add a subclass by adding a file and one line in `features/feature_list.py`. |
| `golem_sim/spellbook.py`, `spellcasting.py` | The spell catalog and loadouts from tactics; every spell defined once with what it does in the fight (RULES.md section 19). |
| `golem_sim/healing.py` | heal_low and everything about who needs healing, who can reach them, area heals, rescues, and the heals the retreat rule counts. |
| `compare.py` | Compare variants of a scenario in one table (see Comparing variants). |
| `resources.py` | What a fight costs: start from given resources and a round limit; outcomes, deaths and what each character has left (see Resources). |
| `stats_sheet.py` | Writes STATS.md: every golem's numbers by level, with win rates. |
| `golem_sim/feature_hooks.py` | Where the fight asks the feature plugins for help (saves, falls, the golem's attacks). |
| `golem_sim/golem.py` | The golem's turn, targeting, swat, sweep, Quake, palm throw. |
| `golem_sim/pc.py` | A character's state in a fight. |
| `tests/` | Unit tests for key rules, and a regression test that pins every scenario's results. |
| `golem_sim/mutations/` | Stage mechanics (blood, mist, heart, wicker, poppets) as plugins that hook into the fight. |
| `golem_sim/dice.py` | Dice, checks and attack rolls. |
| `CONFIG.md` | How a scenario is set up, where every setting is, and how fights and mutations work. |
| `RULES.md` | Every rule the engine encodes, where it came from, and Joseph's rulings. |
| `PROGRESS.md` | The build plan and a log of what's been done. To resume work, read this and RULES.md. |

## Levels

```bash
python3 -m party.build_parties
```
Rebuilds `parties/party_l2.json` … `party_l10.json` from `characters/`. Each character file has the level-2 numbers from the sheet, plus what the class guarantees at each level: Hit Points by the house rule, proficiency bonus, features (true/false), pools with their size and what each use costs (ki, Lay on Hands, Bardic Inspiration, Flash of Genius), slots, and the class's golem-relevant spell options. A subclass file adds its own features by level. The choices file holds what players decide (subclass, ability score increases, spells, infusions); `null` means not chosen yet and changes nothing. Each feature's `about` note says whether the simulator models it. Every class feature to level 10 that matters against the golem is modeled, plus Thun's Sun Soul features (RULES.md section 15) and the useful features of the other subclasses once chosen (section 16); a party file is just numbers, so a scenario with `"level": 5` turns them on. Thun's checkless climbing at 9 is the rule `vertical_movement_checkless`, and the strategy `checkless_climb` gives it to anyone. A scenario names its party's level with `"level"`.

## Tests

The tests use pytest, installed in a local virtual environment (`.venv` at the top of the sim repo, not in git). Once, from the top folder:

```bash
python3 -m venv .venv && .venv/bin/pip install -r golem/requirements-dev.txt
```

Then, from the top folder:

```bash
.venv/bin/python -m pytest golem
```
Rule tests check what we decided (falls and catches for every zone, the palm throw, swat reach, staggering, half damage from the ground for every high seal, cover, Booming Blade, the blood), mostly as tables: adding a case is one line. The regression test reruns every scenario for 60 seeds and compares a hash with `tests/golden.json`, so it fails if anything about the fights changed. After an intended rule change, refresh it:

```bash
.venv/bin/python -m golem.tests.update_golden
```

## Comparing variants

```bash
python3 -m golem.compare barovia_thun_climbs --level 5 --sub blaze=vengeance "g'norma=valor" nokka=battle_smith \
    --item Blaze=weapon Thun=weapon "G'Norma=armor" \
    --vary "web DC 17" '{"changes": {"mutation_settings": {"blood_mutation": {"web_dc": 17}}}}' \
    --vary "Nokka under the ceiling" '{"strategies": {"Nokka": {"area": "ceiling"}}}'
```
Prints a table: wins, retreats, wipes, timeouts, deaths, rounds and staggers for the scenario as it is and each variant, on the same seeds. A variant is JSON merged into the scenario: its `changes` to the fight's settings (a group changes only what it names) and its strategies, a character at a time.

## Resources

```
python3 -m golem.resources tepest_thun_climbs --level 6 --plan tepest_typical --start starts/example.json --rounds 10
```
`--out FILE` writes the result in the same format (median left per character, plus `_result` with the outcomes), ready to be the next fight's `--start`. `--start` is a JSON file of what each character has going in, by name (anything left out is full): `hp`, `slots` by spell level, `ki`, `sorcery_points`, `lay_on_hands`, `bardic_inspiration`, `free_smite`, `potions`, and `buffs` already up (`{"aid": 5, "longstrider": true, "fire_resistance": true}`; those aren't cast again, and `hp` counts Aid's bonus). A scenario can also carry it as `"start"`. `--rounds` is the round limit before a timeout. Prints win / retreat / wipe / timeout, median and average deaths, and each character's median resources left (with the middle half of fights) out of what they started with. Pre-fight buffs count as spent.

## Common tasks

- **Try a new plan:** copy a file in `scenarios/`, give it a new `name`, and change the party or strategies. CONFIG.md lists the options.
- **Change the golem:** edit its smash's file in `lib/configs/fights/`, or change single values in a scenario's `changes`.
- **Add a later smash:** copy `lib/configs/fights/golem_first_smash.defaults.json`, change the numbers, and list any mutations it needs. Write each new mutation as a subclass of `Mutation` in `golem_sim/mutations/` and register it in `MUTATIONS` in `golem_sim/mutations/mutation_list.py`.
- **Leave someone out:** remove them from the scenario's `party`.

## What the numbers mean

- **Win** means the crystal is smashed within the round limit (12 by default; a longer fight counts as a loss).
- **Someone drops** means at least one character hit 0 HP.
- **Someone dies** means at least one character actually died (three failed death saves, or massive damage).

The campaign docs are the source of truth for the rules. If a doc changes, update the matching fight's settings file and RULES.md.
