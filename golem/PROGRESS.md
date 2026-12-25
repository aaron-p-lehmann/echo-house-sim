# PROGRESS.md — plan and log

To resume: read this file and RULES.md, then do the first unticked step. Commit after every step with "Step N: …".

Design notes:
- Plain Python 3, standard library only (no installs). Config files are JSON, since PyYAML isn't installed.
- RULES.md section 0 holds Joseph's approved answers; they override everything else.
- Same scenario + seed → same results. Big runs are split into batches of 100 fights, one file per batch, each with its own seed.

## Plan

- [x] 1. Read the docs and sheets; write RULES.md and questions; get answers.
- [x] 2. Write this plan.
- [x] 3. Skeleton: `golem_sim/` package, `party.json` with the five characters' numbers from RULES.md section 3 and section 0.
- [x] 4. Dice, d20 checks and saves (advantage, disadvantage) in `dice.py`.
- [x] 5. Fight state: golem seals, crystal, legendary pool, round counter; characters' HP, position (ground near/far, or zone), conditions, resources.
- [x] 6. Turn order: initiative, lair action on 20 (Quake on odd rounds), start-of-golem-turn effects (pool refill, shake-off, palm crush).
- [x] 7. Climbing: getting on, zone moves, falls and catches, Nokka's flying, smashing, post-break shake-off, palm exit.
- [x] 8. Ground team: attacks on seals, crystal and body; stagger tracking; healing and support spells; Flurry switch.
- [x] 9. Golem turn and legendary actions: target choice, Broadsword, Crystal Bolt, Swat (and swat jump), Sweep.
- [x] 10. Downed characters, death saves, end conditions (win, everyone down, 20 rounds).
- [x] 11. Verbose log mode; run one fight and show Joseph the log. **Stop here until he's checked it.**
- [x] 12. Config files: scenarios (who's in, who climbs), per-character strategy, golem tactics.
- [x] 13. Batch runner: `run.py SCENARIO --fights N`, batches of 100 with fixed seeds, skips existing batches.
- [x] 14. Saved results: one JSON-lines file per batch under `results/<scenario>/`.
- [x] 15. Report: per-scenario summary (win rate, rounds, drops, deaths, damage per character, seal timing, stagger stats) as Markdown and CSV.
- [x] 16. Optional: one SVG chart comparing scenarios.

## Log

- 2026-11-27 Step 1: RULES.md written; Joseph answered Q1–23 (section 0). Q 8 (can ranged characters stand outside the 20-ft reach?) still open; it only affects step 9. Docs updated to "off-hand shoulder" at Joseph's request.
- 2026-11-27 Step 2: plan written.
- 2026-11-27 Steps 3–10: engine in golem_sim/fight.py (one class, verbose log). Test scenario scenarios/thun_climbs.json; 500-fight smoke test: 81% win, 92% someone drops, 23% someone dies. New engine choices listed in RULES.md section 5.
- 2026-11-27 Step 11: log of one fight in logs/thun_climbs_seed7.txt sent to Joseph with run_one.py. Waiting on his review of the log, Q 8 and RULES.md section 5. Next: fix what he finds, then step 12.
- 2026-11-27 Step 11 review: Joseph's answers applied (RULES.md section 5). 500-fight test, Thun climbing: win 49%, someone dies 47% (62% / 33% with sweep_every_turn_after_palm off). Next: step 12.
- 2026-11-27 Steps 12–16: 9 scenarios in scenarios/, CONFIG.md, run.py (batches of 100, seeded, versioned folders, resumable), report.py (reports/report.md, summary.csv, chart.svg). Ran 2,000 fights each (about 30 s total). results/ and reports/ are not in git. Plan complete; next is whatever Joseph asks for.
- 2026-11-27 Climbing-balance search (scratch scripts, not kept): best package "P3" = ground_high_damage 0.5, braced_at_seal, shake_off_every 2, smash 4d4, seal_hp 12, crystal_hp 18, max_swats 1, sweep_every_turn_after_palm false, climb_full_speed. Thun climbs 88% win / 11% death; no climber 40% / 36%. Waiting on Joseph to pick before any doc change.
- 2026-11-28 Modular golem: golem numbers moved to DEFAULT_STATS + golems/<stage>.json (first_smash = current doc with package; first_smash_original = old rules). Scenarios name a stage. Mutation hooks in golem_sim/mutations/ (none written; Joseph wants to wait on later stages and on level-3+ sheets; Thun's player has planned to level 10). Refactor checked: identical results for every scenario on 150 seeds each.
- 2026-11-28 Refactor: fight.py split into settings, pc, characters, climbing, attacks, golem, fight (mixins). Results identical seed for seed on every scenario. Added tests/ (unittest): 15 rule tests + a regression test against tests/golden.json. Blood mutation complete (RULES.md §8). Seal placement study (§7).
- 2026-11-28 Stages reorganised: DEFAULT_* in settings.py are now the shared golem rules (package, stake, staggering, swat reach, bolt after seals, Knitting); golems/first_smash.json holds only the first fight's numbers and exceptions; stages can "extend" another. Scenarios renamed first_smash_* (current) and original_* (old rules). Results identical (golden keys renamed only). Mutations: blood, mist, heart done; wicker next.
- 2026-11-28 Levels: characters/ (class files with features by level, subclass files, choices files) and build_parties.py writing parties/party_l2..l10.json; party.json retired (party_l2 is identical, regression test passes). All characters on 2014 rules. Subclasses written: sun_soul (Thun), devotion, vengeance, lore, valor, artillerist, battle_smith; others named as options only.
- 2026-11-28 Class features to level 10 modeled (RULES.md §15): Extra Attack, smite by slot, Auras of Protection and Courage, Slow Fall, Stunning Strike (golem stun), Evasion, Stillness of Mind, checkless climbing (rule vertical_movement_checkless + strategy checkless_climb), Sun Bolt bonus, Searing Arc Strike, Bardic Inspiration die, Countercharm, Flash of Genius. Level 2 unchanged (golden matches). tests/test_features.py.
- 2026-11-28 Where characters stand: strategy `position` renamed `area` (golem / open / ceiling); new `shares_area` lists who stands together (auras; Sweep cone; three or more together in the open always draws a Sweep). Scenario `formation` retired; original_thun_climbs_bunched now uses shares_area (its golden result changed).
- 2026-11-28 Areas are now golem (climbing) / sword (in reach) / open / ceiling. Unconscious characters don't count toward drawing the Sweep. Aura reaches climbers one zone away. Golden refreshed (only original_thun_climbs_bunched changed).
- 2026-11-28 Subclass features (RULES.md §16, golem_sim/subclasses.py, tests/test_subclasses.py): Sacred Weapon, Vow of Enmity, Hunter's Mark, Cutting Words, Combat Inspiration, Eldritch Cannon, Steel Defender, Arcane Jolt, Shield. The golem's attacks go through golem_attack() for reactions. shares_area: sword and open mix. Level 2 unchanged.
- 2026-11-28 Barovia preview stage golems/barovia.json and study (RULES.md §17). Doc contradiction: 3 vs 4 Barovia seals.
- 2026-11-28 Blood easing options: find check (find_seal_cost check), spotter role (Nokka marks seals), Faerie Fire reveal. Results RULES.md §17.
- 2026-11-29 Refactor: features as plugins (golem_sim/features/), turns as move lists (golem_sim/moves.py, roles = presets, `moves` per character, stage `strategies` defaults). Results unchanged (golden). RULES.md §18.
- 2026-11-29 heal_low (lowest HP first, then nearest; potions first; heal_at 9). Tactics + guessed spell loadouts from level 3 (spellbook.py, spellcasting.py): new spells, smarter healing. Barovia L5 94% with loadouts (RULES §19). Level 2 unchanged.
- 2026-11-29 Blood tuning with Joseph: acidic blood, deep blood, splashing sweep, Perception find, pull_up, retreat when heals can't cover the downed. Barovia stage set (RULES §17, §20). The Golem doc updated.
- 2026-11-29 Refactor (results identical; new tests/golden_levels.json pins higher levels): spells in one module, healing.py, blood rules inside the blood mutation, compare.py. Fixed an Explosive Cannon crash found on the way.
- 2026-11-29 Tepest prep: ability score increases in the builder, plans/tepest.json, palm_grabs rule, golems/tepest.json + scenario. Tepest at level 6 is a timeout fight because of the cage (RULES §21).

- 2026-11-30: Tepest seals by party level (Joseph): 3 at level 6 (no off-hand shoulder), 4 at level 7. Rule `seals` may be {"6": [...], "7": [...]}. L6 typical 73%, L7 81%. The Golem doc updated.
- 2026-11-30: Tepest poppets no longer grapple the climber off (Joseph): they climb after their double, claw and burn. Options built but off: claw_grapples, climb_zones, drag_spikes. L6 77% / L7 82%.
- 2026-11-30: Tepest poppets respawn on later odd lair rounds; party fights its poppets until the lesson (Thun strikes). Baseline L6 64% / L7 75%, mostly timeouts. Speed-ups tested: no +2 & fire 1d4 → 82/89; + crystal 12 → 85/92.
- 2026-12-05: Tepest adopts the escalation setup (no +2, fire 1d4, spread from round 6) and faster seal-guarding poppets (Joseph): L6 59% / L7 58%. Stake as a totem: rule `stake_ground_dice` (1d6 in Tepest), strategies `stake_pickup`, `stake_focus` (RULES §23).
- 2026-12-05: stake round robin (rules `stake_pass`, `stake_ground_once`), off; numbers in RULES §23, awaiting Joseph.
- 2026-12-05: Tepest retune adopted (RULES §23 end): seal AC 12, crystal 8, stagger 25, cage 10, spread 5, stake fired from the ground for 2d6, poppet ground_grab; new scenario tepest_no_thun. Thun climbs L6 77% / L7 78%; no Thun 89% / 87%.
- 2026-12-05: stake holders fight their poppets (stake_focus only drops spells); poppet option respawn_every. No-Thun wins fall to 25% / 16%; respawn every 4 + 3d6 → 59 / 54 (asked Joseph).
- 2026-12-06: Iver in Tepest (Draconic), most common subclasses in tepest_typical, stake 3d6, poppets every 4th round, help_shooter. Thun climbs 80% / 78%; no Thun (Nokka flies) 80% / 68%.
- 2026-12-06: cantrip dice scale with level (bug fix); Draconic elemental affinity modeled. L7 < L6 is the 4th seal.
- 2026-12-06: removed rejected options (RULES §23 end); results unchanged; about 200 lines lighter.
- 2026-12-06: stake firing (3d6) general; Barovia L6 gets a 4th seal (shoulder). All-golem table in RULES §23 end.
- 2026-12-25: settings files (Joseph, issue #30: on the golem's own engine): the golem in lib/configs/monsters/crystal_golem.*, each smash in lib/configs/fights/golem_*.defaults.json on fights/golem.*, strategies in lib/configs/strategies/golem.*; scenarios name a fight and the party's level; golems/ and the DEFAULT_* dicts are gone. Results identical (golden).
