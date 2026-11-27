# PROGRESS.md — plan and log

To resume: read this file and RULES.md, then do the first unticked step. Commit after every step with "Step N: …".

Design notes:
- Plain Python 3, standard library only (no installs). Config files are JSON, since PyYAML isn't installed.
- RULES.md section 0 holds Joseph's approved answers; they override everything else.
- Same scenario + seed → same results. Big runs are split into batches of 100 fights, one file per batch, each with its own seed.

## Plan

- [x] 1. Read the docs and sheets; write RULES.md and questions; get answers.
- [x] 2. Write this plan.
- [ ] 3. Skeleton: `golem_sim/` package, `party.json` with the five characters' numbers from RULES.md section 3 and section 0.
- [ ] 4. Dice, d20 checks and saves (advantage, disadvantage) in `dice.py`.
- [ ] 5. Fight state: golem seals, crystal, legendary pool, round counter; characters' HP, position (ground near/far, or zone), conditions, resources.
- [ ] 6. Turn order: initiative, lair action on 20 (Quake on odd rounds), start-of-golem-turn effects (pool refill, shake-off, palm crush).
- [ ] 7. Climbing: getting on, zone moves, falls and catches, Nokka's flying, smashing, post-break shake-off, palm exit.
- [ ] 8. Ground team: attacks on seals, crystal and body; stagger tracking; healing and support spells; Flurry switch.
- [ ] 9. Golem turn and legendary actions: target choice, Broadsword, Crystal Bolt, Swat (and swat jump), Sweep.
- [ ] 10. Downed characters, death saves, end conditions (win, everyone down, 20 rounds).
- [ ] 11. Verbose log mode; run one fight and show Joseph the log. **Stop here until he's checked it.**
- [ ] 12. Config files: scenarios (who's in, who climbs), per-character strategy, golem tactics.
- [ ] 13. Batch runner: `run.py SCENARIO --fights N`, batches of 100 with fixed seeds, skips existing batches.
- [ ] 14. Saved results: one JSON-lines file per batch under `results/<scenario>/`.
- [ ] 15. Report: per-scenario summary (win rate, rounds, drops, deaths, damage per character, seal timing, stagger stats) as Markdown and CSV.
- [ ] 16. Optional: one SVG chart comparing scenarios.

## Log

- 2026-11-27 Step 1: RULES.md written; Joseph answered Q1–23 (section 0). Q 8 (can ranged characters stand outside the 20-ft reach?) still open; it only affects step 9. Docs updated to "off-hand shoulder" at Joseph's request.
- 2026-11-27 Step 2: plan written. Next: step 3.
