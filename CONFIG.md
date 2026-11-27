# CONFIG.md — how to set up a scenario

Commands (run from the golem-sim folder):

- `python3 run_one.py scenarios/thun_climbs.json 7`: one fight with a blow-by-blow log, saved to logs/
- `python3 run.py scenarios/*.json --fights 2000`: many fights, saved under results/; rerunning skips finished batches
- `python3 report.py`: writes reports/report.md, summary.csv and chart.svg

A scenario is one JSON file in `scenarios/`. Copy one and edit it. Every field except `name` and `party` is optional; anything left out uses the default shown here. Character numbers live in `party.json`.

```
{
  "name": "thun_climbs",              results go to results/<name>/
  "note": "free text for the report",
  "party": ["Thun", "Blaze", "G'Norma", "Nokka"],   leave a character out to simulate their absence
  "formation": "spread",             "spread" (Sweep catches 2 at random) or "bunched" (catches everyone on the ground)
  "strategies": { "<character>": {...} },
  "golem": {...},
  "rules": {...}
}
```

## Per-character strategy

| Key | Default | Options |
|---|---|---|
| `role` | `seals` | `climb`, `seals` (attack seals, then the crystal), `body` (hit the body to stagger it), `support` (Faerie Fire / Bane / Heroism once, then attack seals) |
| `position` | `far` | `near` (in sword reach; melee on the knee and body), `far` (outside 20 ft), `covered` (under a ceiling: can't be hit, can only shoot the knee and body) |
| `heal_downed` | `true` | spend heals on allies at 0 HP |
| `climber_attack` | `smash` | `smash` (2d4 + Str, no roll) or `weapon` (normal attack roll) |
| `seal_order` | `nearest_down` | `highest_first` (Nokka's default) |
| `swat_jump` | `true` | try the swat jump onto the hand |
| `ki_dash` | `true` | Thun spends ki on Step of the Wind to climb faster |

## Golem tactics

| Key | Default | Meaning |
|---|---|---|
| `moves` | `false` | `true`: it walks up to 20 ft to reach `far` characters |
| `max_swats_per_round` | 3 | swats it may spend per round |
| `sweep_if_bunched` | `true` | sweep while climbers are up if the ground team is bunched |
| `sweep_if_palm` | `true` | sweep while a climber is on the palm |
| `sweep_every_turn_after_palm` | `true` | once the palm seal breaks, sweep whenever it can |
| `sweep_if_catches_more_than` | none | e.g. 3: sweep whenever the cone would catch 4 or more ground characters, even with a climber up |
| `swat_after_palm` | `false` | keeps swatting after it goes two-handed |
| `crush_after_palm` | `false` | the palm still crushes after the palm seal breaks |

## Rules switches

| Key | Default | Meaning |
|---|---|---|
| `max_rounds` | 20 | a fight still going after this is a loss |
| `allow_flurry_on_seals` | `false` | Thun may use Flurry of Blows on seals and the crystal |
