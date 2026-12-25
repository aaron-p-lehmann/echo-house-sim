# RULES.md — first crystal golem fight

Every rule the simulator encodes, with where it came from. Read from the live Claude Docs on 2026-11-27.

Sources:
- **FS** = Crystal Golem — First Smash (claude.ai/artifact/KoRJgURq3CXXZMcbVB2Kaa), rev 7
- **TG** = The Golem (claude.ai/artifact/PrYswqHiDiguxhma4aRz8n), rev 414
- **TR** = Table Reference (claude.ai/artifact/6DnPkbYV5NEQm31RuazEMt), House rules
- **R31** = Room Directory (Present Day), Room 31 and the Climber Echo (context only)
- **Sheet** = the character's PDF in Campaign Docs

Status tags: **[doc]** stated in a doc · **[Q n]** waiting on question n below · **[approved]** an assumption Joseph approved (Joseph, thread reply 2026-11-27).

## 0. Approved answers (Joseph, 2026-11-27)

These override anything below that says otherwise. Numbers are the question numbers in section 4.

- **Q 1, route.** Knee (sword side), shoulder (off-hand side), palm (off hand); the crystal is in the sword tip. Route: ground → Legs (knee) → Torso → Shoulders (off-hand shoulder) → Palm (palm seal) → Blade (crystal). The crystal is smashed from the Blade. FS and TG updated to "off-hand shoulder", and TG's palm row now says the blade is reached from the palm (Q 24).
- **Q 2.** Quake on odd rounds only.
- **Q 3.** Max HP for characters and monsters: Thun 20, Blaze 26, G'Norma 24, Nokka 22, Fauna 20.
- **Q 4.** Staggered: FS wins (no Sweep until the end of its next turn); it skips its next shake-off if anyone is climbing.
- **Q 5.** Sweep hits ground characters only; bunched = all, spread = 2 at random.
- **Q 6.** Fall heights: Legs 10 ft, Torso 20, Shoulders 30, Palm 25, Head 35, Blade 30. DC 12 Dex save lands you one zone lower, no damage.
- **Q 7.** One check per zone moved; zones per turn = climbing movement ÷ 15, rounded down; getting on = moving into Legs.
- **Q 8.** Simulate both ways: `golem.moves` false = it stays put and only Crystal Bolt and Sweep reach characters outside its 20-ft reach; true = it steps to reach anyone on the ground. FS updated 2026-11-27: Speed 20 ft, walks up to 20 ft to reach characters; a low ceiling blocks its sword and crystal.
- **Q 9.** The golem focuses attacks on whoever is doing the most damage to seals/crystal. It prefers swatting climbers to sweeping the ground team, unless the ground team is bunched.
- **Q 10.** Swat +6 to hit; knock-off save only on a hit.
- **Q 11.** A swat jump (reaction, DC 17) always puts the climber on the Palm at the start of the golem's next turn.
- **Q 12.** Smashing is the climber's action (2d4 + Str). A climber may make a normal weapon attack instead. Flurry of Blows on a seal is off by default, with a config switch to allow it. Post-break shake-off save is immediate, DC 13, with a 2-point penalty if they smashed two-handed.
- **Q 13.** No bonus action needed to open seals at the first smash.
- **Q 14.** Fauna is a level 2 druid (20 HP, 3 first-level slots). Any character can be left out of a scenario; Fauna is out by default.
- **Q 15.** Fauna's AC 16.
- **Q 16.** Nokka flies between zones but still makes the zone checks (the golem moves too much for a clean landing). He takes no fall damage; a fall puts him back on the ground to start over. Not assumed to be the seal-breaker; climbers are set per scenario.
- **Q 17.** Nokka's rifle +6, 1d10+4.
- **Q 18.** Spells: Fauna Healing Word, Cure Wounds, Faerie Fire; G'Norma Starry Wisp (her usual cantrip), Cure Wounds, Bane, Bardic Inspiration on failed saves; Nokka Cure Wounds, Faerie Fire; Blaze Divine Smite, Lay on Hands, Heroism.
- **Q 19.** Blaze: quarterstaff +1 with shield, AC 19.
- **Q 20.** Win = crystal smashed; loss = everyone down, or still going after 12 rounds (changed from 20 on 2026-11-27: a longer fight is boring, so it counts as a loss).
- **Q 21.** The golem never targets characters at 0 HP with Broadsword or Bolt; a Sweep that catches one is a failed death save. Normal death saves; dead = 3 failures or massive damage.
- **Q 22.** Prone ground characters: the golem's Broadsword (reach melee) gets advantage; standing costs half movement.
- **Q 23.** Normal initiative each fight; legendary actions at the end of the first eligible turn that fits its tactic.

## 1. The golem

| Rule | Value | Source |
|---|---|---|
| Body AC | 14. Its body can't be harmed. | FS, Armor Class |
| Seals | Knee, sword-arm shoulder, palm. AC 16, 18 hp each. | FS, Targets |
| Crystal | AC 14, 25 hp. Can't be targeted until all three seals are broken. | FS, Targets |
| Knee | In melee reach from the ground. | FS, Targets |
| Shoulder, palm | Ranged attacks from the ground, or a climber. | FS, Targets |
| Speed | 0; never leaves its 4×4 footprint. | FS |
| Abilities | STR 19 (+4), DEX 6 (−2), CON 20, INT 5, WIS 7, CHA 7. Initiative −2. | FS |
| Immunities | Poison, psychic damage; charmed, exhaustion, frightened, paralyzed, petrified, poisoned, prone. | FS |
| Actions | One per turn: Broadsword or Crystal Bolt. | FS, Actions |
| Broadsword | +6 to hit, reach 20 ft, one creature on the ground, 2d8+4 slashing. | FS |
| Crystal Bolt | +5 to hit, range 120 ft, one creature incl. a climber, 2d6 force. Fires at whoever is hurting it most. Also a legendary action (2) at a prone stake holder when nobody climbs. | FS ("hurting it most" → Q 9); Joseph 2026-12-06 |
| Shake-off | Start of each golem turn: each climber DC 13 Str or Dex save (their choice) or falls. | FS, Traits; TG, The climb |
| Palm crush | A climber still on the palm at the start of its turn takes 1d6. | FS, Traits; TG zone table |
| Staggered | 15+ damage to its body in one round → can't Sweep until the end of its next turn, and skips its next shake-off or a climber gets advantage on their next move. | FS, Traits (TG omits the Sweep part → Q 3) |
| Legendary pool | 3 a round, spent one at a time at the end of other creatures' turns, never its own; refills at the start of its turn. | FS; TG, Lair and legendary actions |
| Swat (1) | Free-hand attack on one climber, 1d4+4 bludgeoning, and DC 13 Str or Dex save or knocked off. Pass by 5+ → may jump onto the back of the hand. | FS; TG (attack bonus → Q 10) |
| Sweep (2) | 60-ft cone; each character in it DC 13 Dex save, 2d8 slashing, half on success; 2d10 once the palm seal is broken. | FS; TG ("first smash halved") |
| Lair action | Initiative 20, loses ties. Quake: each character DC 13 Dex save or prone; a climber who fails slips back one zone instead. | FS; TG (repeat rule → Q 2) |
| Tactics default | No climber → Sweep every round. Climber → Swat most rounds; Sweep when the ground team bunches up or a climber reaches the palm. | FS, Running it |

## 2. Climbing and smashing

| Rule | Value | Source |
|---|---|---|
| Zones | Legs (knee) ← ground; Torso and back ← Legs; Shoulders (sword-arm shoulder) ← Torso; Head ← Shoulders; Palm of the off hand (palm seal) ← Shoulders; Blade (crystal) ← Palm. About 15 ft of climbing apart. | TG, zone table (route → Q 1) |
| Getting on / moving a zone | Athletics or Acrobatics DC 12. Success moves at climbing speed (half speed; full with a climb speed). Fail by <5: movement spent. Fail by 5+: fall. | FS; TG |
| Falling | 1d6 bludgeoning per 10 ft and prone, or DC 12 Dex save to catch a lower zone. | FS; TG (heights → Q 6) |
| Blade | A climber on the blade is swung with every attack the golem makes; +1d10 if thrown from the blade. | TG (→ Q 1) |
| Smashing | Climber at a seal or the crystal: no attack roll, one hit a round, 1d4+Str, or 2d4+Str with both hands. The armor always lets them brace and free both hands. | FS; TG, Smashing (→ Q 12) |
| After a seal breaks | The golem tries to shake the climber free; a climber who swung two-handed takes a penalty. | TG (size → Q 12) |
| Opening a seal | Bonus action before a seal can be hit. | TG (first smash → Q 13) |
| Ground attacks on seals | First smash only: seals can be attacked normally from the ground. | TG, Smashing; FS |
| Jumps | Openings: spend movement, check at zone DC+5; fail by <5 stay, fail by 5+ fall from the higher point. Swat jump: reaction, "same DC"; next golem turn the hand carries them toward the shoulder or palm. | TG, Jumps (→ Q 11) |
| Climb speed | Covers two zones a turn. | TG |

## 3. The party

Level 2, maximum HP (TR: max per Hit Die plus Con). Values from the sheets unless marked.

| | Thun DaKleese | Blaze Yarrowmist | Fauna Griffon | G'Norma | Nokka Gearfeather |
|---|---|---|---|---|---|
| Class | Monk 2, High Elf | Paladin 2, Tiefling | **Druid 1** (Q 14), High Elf | Bard 2, Forest Gnome | Artificer 2, Owlin |
| Max HP (house rule) | 20 (sheet 17) | 26 (sheet 22) | Q 14 (sheet 14) | 24 (sheet 21) | 22 (sheet 19) |
| AC | 17 | 19 | **33** (Q 15) | 14 | 15 |
| Initiative | +4 | +4 (Alert) | +3 | +3 | +3 |
| Speed | 40 | 30 | 30 | 30 | **20 walk, 20 fly** (Q 16) |
| Athletics / Acrobatics | +0 / +6 | +3 / +2 | +0 / +3 | +0 / +5 | +1 / +3 |
| Str / Dex save | +2 / +6 | +3 / +2 | +0 / +3 | −1 / +5 | +1 / +3 |
| Str mod (smash) | +0 | +3 | +0 | −1 | +1 |
| Main attacks | Quarterstaff +6, 1d6+4; unarmed +6, 1d4+4 (BA); Flurry (1 ki, 2 unarmed); 2 ki; darts | Quarterstaff +1 +6, 1d6+4; javelin +5, 1d6+3; Fire Bolt +4, 1d10 | Produce Flame +6, 1d8 fire | Dagger +5, 1d4+3 (thrown 20/60); Starry Wisp +5, 1d8 | Antique rifle (+1, Repeating Shot) +4, 1d10+4 (Q 17); light crossbow +5, 1d8+3; Thorn Whip +5, 1d6 |
| Resources that matter | Ki 2: Flurry, Patient Defense, Step of the Wind | 2 first-level slots; Divine Smite (free 1/LR); Lay on Hands 10; Heroism; Searing Smite | 2 slots on sheet (3 at level 2); Healing Word, Cure Wounds, Faerie Fire, Ice Knife, Entangle… none marked prepared (Q 18) | 3 slots; Bardic Inspiration 3 (d6); Cure Wounds, Bane… | 2 slots; Cure Wounds, Faerie Fire, Catapult, Tasha's Caustic Brew… none marked prepared (Q 18) |

## 4. Questions for Joseph

All answered except Q 8; see section 0. Kept for the record.

### Contradictions between docs or sheets

1. **Where is the crystal smashed from?** TG's zone table says the crystal is smashed from the Palm, but also lists a Blade zone, reached from the palm, holding the crystal. And is the Torso a required stop between the knee and the shoulder (TG table), or are seals 15 ft apart (TG, The climb)? *Default: route is ground → Legs → Torso → Shoulders → Palm → Blade, one zone per 15 ft; crystal is smashed from the Blade.*
2. **Quake every round?** TG says a lair action can't be used two rounds in a row, and Quake is the first golem's only lair action. *Default: Quake on odd rounds only.*
3. **Staggered effect.** FS says it also can't Sweep until the end of its next turn; TG doesn't mention the Sweep. *Default: FS wins (it's the fight's own doc).* And who picks "skip shake-off" vs "climber's advantage"? *Default: skip its next shake-off if anyone is climbing; otherwise nothing extra.*
4. **Max HP.** The sheets show average HP; TR's house rule says maximum. *Default: use my computed maximums in the table.*

### Gaps in the rules

5. **Sweep cone.** How many characters does it catch? Does it hit climbers? *Default: ground characters only; "bunched" = all of them, "spread" = 2 at random.*
6. **Fall heights.** *Default: Legs 10 ft, Torso 20, Shoulders 30, Palm 25, Head 35, Blade 30. The DC 12 save lands you one zone lower with no damage.*
7. **Moves per turn.** *Default: one check per zone moved; zones per turn = climbing movement ÷ 15, rounded down (30 speed = 1 zone, 40 = 1, Dash or climb speed = 2). Getting on counts as moving into Legs.*
8. **Broadsword reach and ground positions.** *Default: ranged characters stand outside its 20-ft reach; melee characters (and anyone attacking the knee) are inside it. Broadsword picks a random character in reach.* **Clarified 2026-11-27:** the golem never moves (speed 0, FS). The question is whether ranged characters can stand more than 20 ft away, where only Crystal Bolt and Sweep reach them, while melee characters and anyone attacking the knee are inside reach. Waiting on Joseph.
9. **"Whoever is hurting it most."** *Default: whoever dealt the most damage to seals or crystal since its last turn. It uses Crystal Bolt when that character is out of sword reach or climbing; otherwise Broadsword.*
10. **Swat.** Attack bonus? Save only on a hit? *Default: +6 to hit; the knock-off save only on a hit.*
11. **Swat jump.** What DC, and where does the hand take them? *Default: DC 17 (zone DC + 5); success puts them on the Palm (or Shoulders if the palm seal is broken) at the start of the golem's next turn, no check.*
12. **Smashing.** Is it the climber's action? Always 2d4+Str (both hands always possible)? Can a climber choose a normal weapon attack on the seal instead (attack roll, Flurry, etc.)? What is the two-handed penalty on the post-break shake-off, and is that save immediate? *Default: action; always 2d4+Str; may attack normally instead; post-break save is immediate, DC 13, −2 if they smashed two-handed.*
13. **Opening seals at the first smash.** Nothing covers them, so no bonus action needed? *Default: none needed.*

### Character sheets

14. **Fauna is Druid 1 on the sheet** (party is level 2), and 14 HP doesn't match either level's max (10 at 1, 20 at 2). *Default: Druid 2, 20 HP, 3 first-level slots, Wild Shape 2/rest. Does butterfly form matter here (it flies)?*
15. **Fauna's AC 33** is clearly wrong. Leather + shield = 16; the warden's breastplate she carries + shield = 18. *Default: 16.*
16. **Nokka's speed** shows 20 walk / 20 fly (encumbrance; Owlin is 30). **Can Nokka fly to the seals?** That skips climbing checks entirely. *Default: Nokka flies 20 ft a turn to any zone without checks, but once on the golem takes shake-off, swat and palm like any climber; speed 20 stands.*
17. **Nokka's rifle** shows +4 to hit with +4 damage; a +1 rifle with Dex +3 and firearms proficiency would be +6 / 1d10+4. *Default: +6.*
18. **Prepared spells.** Fauna's and Nokka's sheets list their whole class lists, none prepared. Which spells and slots should I model for each caster? *Default, only spells that matter here: Fauna: Healing Word, Cure Wounds, Faerie Fire. G'Norma: Cure Wounds, Bane, Bardic Inspiration on a failed save. Nokka: Cure Wounds, Faerie Fire. Blaze: Divine Smite on hits, Lay on Hands, Heroism. No Vicious Mockery or Dissonant Whispers (psychic immune).*
19. **Blaze's weapon.** Quarterstaff +1 with shield, the longsword (Sap mastery), or the warden's sword (stats?) — and which Fighting Style? *Default: quarterstaff +1 with shield, Defense already in AC 19.*

### Fight setup

20. **When does it end?** *Default: win = crystal smashed; loss = everyone at 0 HP or dead; cutoff at 20 rounds counts as a loss.*
21. **Downed characters.** Does the golem keep attacking characters at 0 HP? *Default: Broadsword and Bolt never target them; a Sweep that catches them counts as a failed death save. Normal death saves; dead = 3 failures or massive damage.*
22. **Prone from the Quake.** Ground characters stand up with half their movement. The golem's sword is 20 ft away, so by RAW a prone target gives it disadvantage beyond 5 ft. *Default: ignore prone for the golem's attacks; it only costs movement.*
23. **Who acts when.** *Default: everyone rolls initiative each fight; the golem spends legendary actions at the end of the first eligible turn that fits its tactic.*
24. **Which shoulder?** Joseph's answer puts the shoulder seal on the off-sword side; FS (Targets) and TG (zone table, Targets by fight) both say "sword-arm shoulder". The sim uses the off-sword side (it only changes the route, not any numbers). Should the docs be updated?

## 5. Engine choices (reviewed by Joseph 2026-11-27)

| # | Rule | Setting |
|---|---|---|
| Q 8 | Positions: `near` (in sword reach), `far` (outside 20 ft; the golem walks up to 20 ft to reach them only if `golem.moves`), `covered` (under a ceiling: the golem can't hit them, they can't hit the shoulder, palm or crystal, so they shoot the knee, then the body). The Crystal Bolt can't reach covered characters either (confirmed), and Sweep never catches them. | `position`, `golem.moves` |
| A | Up to 3 swats a round. | `golem.max_swats_per_round` = 3 |
| B | After the palm seal breaks: no swats, no palm crush, and it sweeps every turn. | `golem.swat_after_palm`, `golem.crush_after_palm` = false; `golem.sweep_every_turn_after_palm` = true |
| C | A climber who drops to 0 HP lets go and falls with no catch save; the fall damage is a failed death save. | (RAW) |
| D | Heals use the 2014 versions: Healing Word 1d4 + mod, Cure Wounds 1d8 + mod. Healers reach any ally on the ground. | — |
| E | A climber who can't reach their target this turn Dashes with their action (Thun first spends ki on Step of the Wind). | `ki_dash` |
| F | Weapons whose normal range is under 30 ft attack at disadvantage from outside the sword's reach. | — |
| G | Melee characters on the ground switch to ranged once the knee is broken (Blaze: 6 javelins, then Fire Bolt). | — |
| H | Blaze smites on every melee hit on a seal or the crystal while slots last (free smite first). | — |
| I | Bardic Inspiration goes to a climber first; spent on the first failed d20 test it can fix. | — |
| J | Falls can't cross the body. Catch options (highest first): Shoulders → Torso or Legs; Palm → Legs; Torso → Legs; Legs → no catch, you hit the floor. Blade → Legs (confirmed). | `CATCH` in settings.py |
| K | Golem's action target: most seal/crystal damage since its last turn, then over the fight; if none, most damage to its body; if none, the character with the hardest-hitting attack. | — |
| L | Sweep cone: the biggest group standing together outside the ceiling (`shares_area`; biggest by conscious members), plus each other ground character outside the ceiling (downed ones too) with 50% chance, rolled at each chance to sweep. A conscious character in the sword's reach or the open with two or more conscious others standing with them always draws a Sweep when it has the points, climbers or not: another way for the ground team to distract it (Joseph, 2026-11-28; replaced "bunched"/"spread"). Changed from "2 at random" at Joseph's request, 2026-11-27. | `golem.spread_cone_chance`, `sweep_if_bunched`; strategy `area`, `shares_area` |
| P | Each character has one potion of healing (2014: 2d4+2, an action to drink or give). They drink at 40% HP or below, or give it to a downed ally if they have no healing spell for them. Blaze also uses Lay on Hands (bonus action) on an ally on the ground at 40% HP or below, lowest first. Joseph, 2026-11-27. | `rules.potions_each`, `heal_at` |
| S | Stagger damage is the total of everyone's hits on the body in one round. | `rules.stagger_threshold` |
| M | Faerie Fire lights one target: one seal, the crystal or the body (Joseph, 2026-11-28). The caster lights the lowest open seal, else the crystal, and recasts when it breaks. Concentration saves as normal. | `rules.faerie_fire_one_target` |
| N | A climber goes for the nearest unbroken seal at or below them, then the nearest above. A flying climber (Nokka) goes for the highest seal first. | `seal_order`: `nearest_down` / `highest_first` |

## 6. Climbing package (built with Joseph, 2026-11-27/28; written into First Smash and The Golem 2026-11-28; lives in `lib/configs/fights/golem_first_smash.defaults.json`)

Shared rules in `lib/configs/fights/golem.defaults.json`; the first fight's own numbers in `lib/configs/fights/golem_first_smash.defaults.json`; its plans are `scenarios/first_smash_*.json`. Goal: a tense fight that needs a climber, with wins mostly by round 12.

| Change from First Smash | Setting |
|---|---|
| Ground attacks do half damage to the shoulder seal, palm seal and crystal (knee and body unchanged) | `ground_high_damage` 0.5 |
| Characters under the ceiling may shoot the shoulder, palm and crystal at disadvantage | `cover_shoots_high` |
| A climber's smash is 4d4 + Str | `smash_dice` |
| Shake-off every other round | `shake_off_every` 2 |
| Climbers move at full speed between zones | `climb_full_speed` |
| Swats do no damage (knock-off save only); up to 3 a round | `swat_damage` false, `max_swats_per_round` 3 |
| No automatic sweep every turn after the palm seal breaks | `sweep_every_turn_after_palm` false |
| From round 13, damaged unbroken seals (and the exposed crystal) regain 8 HP at the start of each golem turn | `regen_from_round` 13, `regen_per_round` 8 |
| Faerie Fire lights one target | `faerie_fire_one_target` (default) |
| Two seals, palm and forehead, 18 HP each (no knee or shoulder seal). Route to the forehead: Shoulders → Head; the head branches off the shoulders like the palm (TG zone table). Joseph, 2026-11-28. | `seals` |
| Booming Blade: the golem's parts move willingly for the spell. Sword swing (attack or sweep) moves the crystal, a swat moves the palm, walking moves the knee. Booming Blade on the body thunders when the golem walks, and the thunder counts toward a stagger. Joseph, 2026-11-28. | `booming_blade` (strategy) |
| A climber may Booming Blade as part of a smash: the smash is unchanged and the target is sheathed in thunder (Joseph, 2026-11-28: fine if Jasper wants it). All `first_smash_*` scenarios play Thun this way. | `booming_blade: "smash"` |
| Thun's Booming Blade keeps his Martial Arts bonus strike and Flurry: his attack is the spell's somatic component (Joseph, 2026-12-13). Anyone else casting it gets no bonus-action strike. | sheet `booming_blade_bonus_strike` |
| Staggered at 12 body damage in a round (all characters together). Until the end of its next turn it loses its action, can't Sweep, skips its next shake-off, and its seals and crystal take double damage. Joseph, 2026-11-28: makes staggering a real strategy, critical for stake-only fights. | `stagger_threshold` 12, `stagger_loses_action`, `stagger_vulnerable` |
| The free hand can't reach a climber working the shoulder seal or the lower-back seal; anywhere else, including between seals, it can swat. Joseph, 2026-11-28. | `stats.swat_cant_reach` ["shoulder", "back"] |
| Palm: a climber still on the palm at the start of the golem's turn is crushed and thrown down in one go: 2d6 bludgeoning and prone, or DC 13 Dex for half and landing on their feet (changed from 1d6 + 2d6 the same day). Climbers smash the palm and climb back to the shoulders if they have movement left. Joseph, 2026-11-28. | `stats.palm_crush` null, `palm_throw` "2d6", `palm_throw_dc`; strategy `palm` "hop" |
| Swat jump: beating the knock-off save by 5 lets the climber jump onto the back of the hand as a reaction, no check. That puts them at the palm seal; the golem won't throw them (or swat them) before their next turn. Joseph, 2026-11-28. In First Smash and The Golem. | strategy `swat_jump` |
| The back seal can't be shot from under the ceiling (the golem's body is in the way): it takes a climber or shooters in the open. Joseph, 2026-11-28. Back and chest seals count as high (half damage from the ground), like the others. | `HIDDEN_FROM_COVER`, `HIGH` in settings.py |

## 7. Seal placement study (2026-11-28)

Every 2- and 3-seal combination of knee, back, chest, shoulder, palm and forehead, on the first-smash rules with the level-2 party (4 players), 1,500 fights each. "Effect" = average win/death change from including that seal, compared with combinations of the same size without it.

| Seal | Thun climbs, others duck at 9 | Nobody climbs | What it does |
|---|---|---|---|
| Knee | +7 win | +24 win | Easiest: in melee reach from the ground at full damage. Makes not climbing viable. |
| Chest | +1 | −4 | Middling; 20 ft up, half damage from the ground. |
| Back | +0.5 | −6 | Like the chest, but hidden from cover, so it forces a climber or shooters into the open. |
| Shoulder | −0.4 | −4 | Middling; neutral for the climber. |
| Palm | −3 win, +2 death | −6 | Hard and dangerous: the crush-and-throw, and a two-handed sweep once broken. |
| Forehead | −5 | −5 | Hardest for the climber: highest point, its own branch off the shoulders, 35-ft fall. |

Each extra seal costs the climbing plan roughly 10–15 points of win rate. Without a knee seal, not climbing almost never works (1–2% with three seals). Script: scratch `place.py` (not kept); rerun by looping `rules.seals` over combinations.

**With the blood's obscuring** (test stage `first_smash_blood`: from round 2 the seals are heavily obscured; ground attacks on seals and crystal at disadvantage; a climber spends an action finding each seal), same sweep: the climbing plan's average win falls from 81% to 41% (deaths 6% → 9%), and not climbing from 18% to 4%. The ranking holds and stretches: knee +18 for the climber, forehead −10, palm −5 with +3 deaths; back, chest and shoulder stay near neutral. The obscuring alone is a big difficulty jump; Barovia's numbers will need it in mind.

## 8. Blood mutation (Barovia), built 2026-11-28; Open Questions still open

From The Golem, Blood (Barovia). Every point below is a setting (CONFIG.md, Mutation settings).

| Rule | Source / status |
|---|---|
| Lair action spreads the blood (even rounds; the Quake keeps odd rounds, since a lair action can't repeat) | TG; round split is my default |
| Seals heavily obscured: ground attacks on seals and crystal at disadvantage, Faerie Fire no help; a climber spends an action finding each seal | TG ("opening a seal takes a full action in the blood") |
| The blood works like *web* on characters: Dex save at the start of their turn or restrained; an action and a Strength (Athletics) check to break free; restrained = disadvantage on attacks and Dex saves, attacks against them have advantage | TG + *web*. Default: climbers aren't caught, characters under cover are |
| Blood draw (legendary, 2): 1d6 to each conscious character in the blood, 2d6 to each climber; the damage heals the crystal (at most half its max per draw), then damaged seals; broken seals stay broken | TG. Default: crystal first, then seals in order |
| Joseph, 2026-11-28: the draw heals only the crystal. New blood doesn't cover a seal a climber has found while they're still at it; it covers every other found seal (they must feel for it again). A flyer hovers over the blood on the ground | `draw_heals_seals` false, `keeps_found_seal`, `flyers_above` |
| After a draw the seals are uncovered until the blood spreads again | TG. Default: the draw also clears the web |
| The golem draws when a seal or the crystal is damaged, at most once a round | my default tactic |

First check at level-2 numbers (first-smash rules + blood): Thun climbing wins 3% with someone dying 43% of the time, against 50% / 10% with the obscuring alone. Expected to be far too strong for level 2; Barovia is level 5/6 with 6-hp stake seals.

## 9. Mist mutation (Mordent), built 2026-11-28; Open Questions still open

From The Golem, Mist (Mordent) and Mordent smash. Every point is a setting (CONFIG.md).

| Rule | Source / status |
|---|---|
| Ghostly: resistance to physical damage on seals, crystal and stagger damage, unless belladonna keeps it corporeal. Spells, smites and Booming Blade thunder aren't physical. | TG. Default: no belladonna; belladonna = all fight |
| The wind (lair action, even rounds): Str save; a ground character who fails is blown out of cover, or between in and out of the sword's reach; a climber who fails falls | TG ("pull characters out of position"); the effects are my defaults |
| Chains form the first time the wind blows. Holding one (a bonus action each turn) keeps your place; one loose chain swings at a random ground character each wind (+5, 1d8) | TG; cost and attack numbers are my defaults |
| Incorporeal toss (legendary, 2): a climber at a seal holds on with DC 16 Acrobatics, anyone else falls with no catch. Through stone (50% default): hold on for 6d6 or let go and fall ("smart": let go if 6d6 could drop you) | TG; stone chance and choice are my defaults |
| With belladonna the toss doesn't dislodge climbers, so the golem doesn't bother | TG |
| A staggered golem can't use the toss | Joseph, 2026-11-28 (`stagger_blocks_toss`) |
| Only the stake hurts the seals at Mordent; the first check above used first-smash rules (ground fire allowed), so it overstates ghostly resistance's effect on the ground team | note |

First check at level-2 numbers: with default mist, the climbing plans win 0% (tosses every round strip climbers); with belladonna or without ghostly, about 64–66% / 11–17% deaths. Mordent is level 7/8 with stake seals.

## 10. The charged stake (all later stages), built 2026-11-28

| Rule | Source / status |
|---|---|
| Only a climber smashing with the stake hurts seals and the crystal. Everyone else hits the body (staggering). Wearing down has no mechanical effect until the crystal breaks; the DM describes it. | TG; Joseph, 2026-11-28 |
| One stake (Joseph's plan); more is a setting for testing | Joseph |
| A carrier who drops to 0 HP drops the stake (RAW: unconscious creatures drop what they hold). A climber on the ground, or a `stake_backup` character, picks it up with an action | my default (setting) |
| The stake as a totem (rule `stake_ground_dice`, on in Tepest at 1d6): its carrier can hit seals and the crystal from the ground, at range, for that roll instead of their damage (not halved). Meant for a party with no good climber; weaker than climbing | Joseph, 2026-12-05 |
| Belladonna (mist): a character carrying it keeps the golem solid if they're where it counts: on the golem, in the open or on the golem, or anywhere | Joseph, 2026-11-28 (`belladonna_where`) |

First check (level-2 party, first-smash numbers, 18-hp seals): Thun climbing with the stake wins 58% / 9% deaths (vs 84% / 8% without the stake rule); a second stake and climber 56%; one stake shared by two climbers 43%.

## 11. Heart mutation (Heart smash), built 2026-11-28; Open Questions still open

From The Golem, Heart (Barovia 2) and Heart smash. Every point is a setting (CONFIG.md).

| Rule | Source / status |
|---|---|
| Seals are coverings with no HP: one climber action rips one off, another sets a Heart piece in the hole. Only a climber's own smash works a covering (not ground fire, not Booming Blade thunder); staggering doesn't speed it up | TG; the exclusions are my defaults |
| Each piece placed: +1 to hit at the 2nd, 4th and 6th; the 3rd sets the sword alight (+1d6 fire), the 6th adds another 1d6; the fire also rides on the sweep; anyone on the blade takes the fire on each golem turn | TG; fire on the sweep is my default |
| The Heart's zap (legendary, 2): DC 17 Con. A bound character takes half of the next seal hit (coverings have no HP, so a 4d4 roll stands in) or all of a crystal hit; the bond then ends; one at a time. It zaps the lowest-HP character by default | TG; target and the 4d4 stand-in are my defaults |

## 12. Wicker mutation (Tepest), without the poppets, built 2026-11-28; Open Questions still open

From The Golem, Wicker (Tepest) and Tepest smash. Every point is a setting (CONFIG.md). The poppets will be a separate piece (Joseph).

| Rule | Source / status |
|---|---|
| Difficult terrain: climbers move at half speed (climbing is normally full speed). Flyers aren't slowed by default | Joseph, 2026-11-28; flyers are my default |
| Burning (lair action, even rounds; Quake keeps odd): alight for 1 round. While it burns, everyone climbing takes 1d4 fire after every turn in the initiative order, and its sword (and sweep) adds 2d6 fire | TG; round split and duration are my defaults |
| "The golem takes fire damage on its own turn": flavor by default (no effect); can be set to count toward a stagger | TG; my default |
| The cage (legendary, 2): grab attack (the sword's bonus) on a character in sword reach or climbing; restrained in its chest until 20 damage to the cage (AC 15; not stagger damage) or a DC 17 Strength check; caged characters burn while it does; out of reach of the sword and sweep while caged; one at a time; allies shoot the cage; a freed character drops 20 ft | TG; target choice, AC, capacity, the drop and the allies' tactic are my defaults |
| Not here, because they're stage numbers rather than the mutation: Tepest's swat (3d4 + Str, DC 15) and palm (2d6, restrained, thrown next turn for 2d6, DC 15 Dex for half) | TG; for the Tepest stage file |

First check at level 2 (first-smash numbers): with burning every other round, the climbing plans win 2% with about 50% deaths. The fire after every turn is the killer (fire only on the golem's turn: about 7% wins, 20% deaths); difficult terrain alone already drops wins to about 10%. Tepest is a level 6/7 fight.

## 13. The poppets (Tepest), built 2026-11-28; Open Questions still open

A separate mutation, `poppets`, listed alongside `wicker_mutation`. From The Golem, Tepest smash. Every point is a setting.

| Rule | Source / status |
|---|---|
| The first lair action brings out a poppet of each character. They act together on one initiative count (ghoul Dex +2) | TG |
| Each is a ghoul with max HP (40, AC 12): claws +4, 2d4+2. Instead of paralysis, its claws frighten its own double (DC 10 Wis, repeated at the end of each of their turns): disadvantage on attacks and ability checks, including climb checks. No one else is affected. Paralysis remains an option (`touch_effect`). It attacks its own double when it can reach them, otherwise another character it can reach | Joseph, 2026-11-28 (fear for paralysis; in TG); the fallback target is my default |
| Poppets can't climb (doc default). With `climb` on, a poppet climbs after a double who's on the golem (climb check +1) and fights them there | TG; `climb` is Joseph's idea to test |
| A poppet at the burning golem (climbing it, or waiting at its feet for a climbing double) catches fire; one under the ceiling can't catch fire, but one already burning keeps burning there (Joseph, 2026-11-28). The first time the golem burns, the DM lights one (a climber's) if none caught | TG; "at the golem" is my reading |
| While a character's poppet burns, that character is immune to fire: each time they'd take fire, the poppet takes 1d4 instead, until it burns away | TG |
| Ground characters attack their own poppet while it's attacking them | my default |
| Engine: fire is now its own kind of damage (`burn`): resistances apply (Blaze, tiefling) and a burning poppet can absorb it; the wicker's sword fire is dealt separately from the sword's damage | needed for the above |

First check at level 2: four 40-HP ghoul poppets overwhelm a level-2 party (0% wins, about 40% deaths, with or without climbing poppets). A burning poppet shields someone in about 80% of fights. With climbing poppets, Thun's poppet chases him up the golem in about 60% of fights, and is burning while it climbs in about 35%. Tepest is a level 6/7 fight.

Also added for this: Wisdom saves for every character, and G'Norma's advantage on Int, Wis and Cha saves (Gnomish Cunning).

## 14. 2014 rules for everyone (Joseph, 2026-11-28)

All five characters use 2014 rules. Blaze keeps Fire Bolt and G'Norma keeps Starry Wisp (they've been using them). Changes at level 2:

| Character | Change |
|---|---|
| Blaze | No Alert feat: initiative +2 (was +4). Divine Smite is the 2014 feature: a slot on any melee hit, no bonus action, no free daily smite. Lay on Hands takes his action. No Weapon Mastery. Speed 20 from the sheet (encumbered). |
| G'Norma | Gnome Cunning is advantage on Int, Wis and Cha saves against magic; the only such save in the sim is her poppet's touch, which counts as magic. Expertise arrives at level 3 (no effect in the sim). |

The first fight still lands on target with these: Thun climbing, 82–83% wins, someone dies 6–8%.

## 15. Class features from level 3 to 10 (2026-11-28)

Everything the classes guarantee by level 10, plus Thun's Sun Soul features, is in the level files (README, Levels) and modeled where it can matter against the golem. Subclass features other than Sun Soul, spells and feats wait for the players' choices. Each feature's `about` note in `characters/` says what's modeled. All 2014 rules (§14).

| Feature | How the sim plays it | Setting |
|---|---|---|
| Extra Attack (Thun 5, Blaze 5) | Two weapon attacks or Sun Bolts with the Attack action. Not with cantrips or Booming Blade. A climber's smash is its own action, so it stays one smash. | strategy `climber_attack: "weapon"` lets a climber attack instead of smashing |
| Divine Smite (Blaze) | 2014: on any melee hit, he spends his lowest slot, 2d8 + 1d8 per slot level above 1st (max 5d8). | |
| Aura of Protection (Blaze 6) | Blaze and allies within 10 ft add his Cha mod to every save. **Within 10 ft (Joseph, 2026-11-28):** climbers in the same zone as Blaze or the next one along the body; a climber at the Legs and someone on the ground in the sword's reach (my extension); and on the ground, characters standing together (strategy `shares_area`). He has to be conscious. | |
| Aura of Courage (Blaze 10) | No one within 10 ft (same reading) can be frightened. They skip the poppet's fear and shake it off when they come close. | |
| Slow Fall (Thun 4) | His reaction, once a round: a fall's damage drops by 5 × monk level. | |
| Stunning Strike (Thun 5) | After a melee weapon hit on the golem (body, knee, a seal or the crystal), 1 ki: the golem makes a Con save (+5, CON 20) against his ki DC (8 + prof + Wis). On a fail it's stunned until the end of Thun's next turn: no action, no legendary actions, no shake-off and no palm throw, and attacks on it have advantage. Only one stun at a time. A smash isn't a weapon attack, so a smashing climber can't stun. Lair actions and the crystal's Knitting go on. | strategy `stunning_strike`; stats `con_save`; rule `stun_stops_shake_off` |
| Evasion (Thun 7) | Dex saves for half (Sweep, palm throw): none on a save, half on a fail. | |
| Stillness of Mind (Thun 7) | If he's frightened at the start of his turn, he spends the turn ending it (the sim gives up his movement too, to keep it simple). | strategy `stillness_of_mind` |
| Unarmored Movement, vertical (Thun 9) | **My reading of RAW:** he moves along vertical surfaces, so he climbs the golem with no checks. Shake-off, swats, sweeps and the palm still apply. | rule `vertical_movement_checkless` (default on); strategy `checkless_climb` gives any character checkless climbing, for testing |
| Radiant Sun Bolt (Thun 3, Sun Soul) | His ranged attack (30 ft, martial arts die + Dex radiant, magic). After attacking with it, 1 ki for two more as a bonus action. | strategy `sun_bolt_bonus` |
| Searing Arc Strike (Thun 6, Sun Soul) | After an attack on the ground near the golem, 2 ki: Burning Hands, 3d6 fire to the body (counts toward a stagger), golem Dex save (−2) for half. Off by default: the ki is worth more on Sun Bolts and stuns. | strategy `searing_arc_strike`; stats `dex_save` |
| Bardic Inspiration die (G'Norma 5, 10) | d8 at 5, d10 at 10. She still gives it to whoever fails a check or save by no more than the die can make up. | |
| Countercharm (G'Norma 6) | If an ally is frightened, she spends her action on it: until the start of her next turn, allies have advantage on saves against fear. The sim doesn't check range. | strategy `countercharm` |
| Flash of Genius (Nokka 7) | His reaction, once a round, Int-mod times a day: adds Int to a failed check or save it would turn into a success (his own or an ally's). The sim doesn't check the 30 ft range. | |

Not modeled, and why: Deflect Missiles (the golem has no ranged weapon attacks), Ki-Empowered Strikes, Purity of Body, Divine Health, Font of Inspiration, Song of Rest, Expertise (G'Norma picks the skills), Magical Secrets, Tool Expertise, Magic Item Adept (no effect in one fight); infusions, Channel Divinity and other subclass features (choices still to come); Fauna's Wild Shape (Fauna is unlikely to fight; table ruling on the butterfly form is in her file); Blaze's Hellish Rebuke (racial; no damage the golem cares about).

At level 2 nothing changes (the regression test still matches).

**What it does to the first fight (2,000 fights each, Thun climbing in the open):** level 2 wins 83%, level 5 and 10 win 100% with no deaths, in about 5 and 4 rounds. The first fight is a level-2 tutorial, so this is only a check that the features work. If Thun punches instead of smashing (`climber_attack: "weapon"`), he tries Stunning Strike 2.4 times a fight at level 5 and stuns it about once; at level 10, 3.1 tries and 1.5 stuns.

## 16. Subclass features (2026-11-28)

Joseph asked for the useful subclass abilities. None of these subclasses is chosen yet (choices files say `null`), so a scenario only gets them from a party built with one (tests/test_subclasses.py shows how: `build(char, level, subclass="vengeance")`). Druid circles aren't written (Fauna is unlikely to fight, and Wild Shape isn't modeled).

| Subclass | Modeled | Not modeled (no effect here, or a later choice) |
|---|---|---|
| Devotion (Blaze) | Sacred Weapon: his first turn on the ground, the action, then +Cha to weapon attack rolls for the fight (not Fire Bolt) | Turn the Unholy (the golem is a construct), Aura of Devotion (the golem doesn't charm), oath spells |
| Vengeance (Blaze) | Vow of Enmity: his first turn, a bonus action, advantage on attacks against the golem for the fight. Hunter's Mark: next free bonus action, a slot, concentration, +1d6 on weapon hits | Abjure Enemy (the golem can't be frightened), Relentless Avenger, Haste and the other oath spells |
| Lore (G'Norma) | Cutting Words: her reaction and a Bardic Inspiration use, when a golem attack hits by less than her die could take off; it rolls the die | on checks or damage (the golem barely makes checks); Additional Magical Secrets (her pick) |
| Valor (G'Norma) | Combat Inspiration: an ally holding her die spends it on AC when a golem hit is within its reach (before using it on a check) | on damage; Extra Attack (she attacks with Starry Wisp, a cantrip); armor and shields (her pick) |
| Artillerist (Nokka) | Eldritch Cannon: built on his first ground turn (the action), then a bonus action each turn: Force Ballista (spell attack, 2d8 force, at his target) or Protector (1d8 + Int temp HP to him and whoever stands with him). Explosive Cannon (9): +1d8. Shield (reaction, a slot) | the golem never attacks the cannon; Flamethrower; Arcane Firearm (he casts no damage spells in the sim); Shatter, Fireball and the other spells |
| Battle Smith (Nokka) | Steel Defender: a bonus action each turn, Force-Empowered Rend (spell attack, 1d8 + proficiency force) at the knee seal if there is one, else the body (counts toward a stagger); its reaction gives disadvantage to one golem attack a round on someone in the sword's reach. Extra Attack (5). Arcane Jolt (9): +2d6 force once a turn on a rifle or defender hit, Int-mod times. Shield | the golem never attacks the defender; Battle Ready (his Int equals his Dex); Heroism, Warding Bond and the other spells |

Reactions share one per round with Slow Fall and Flash of Genius. Shield counts for the one attack only.

**First fight at level 3** (2,000 fights, Thun climbing in the open; no subclass 94% wins, 1% deaths, 7.4 rounds): Devotion 94%, Vengeance 98% (6.4 rounds), Lore 93%, Valor 94%, Artillerist 99% (6.2 rounds), Battle Smith 96%. The level-3 first fight is easy anyway; these mostly show the features work.

## 17. Barovia smash preview (2026-11-28; blood tuned 2026-11-29)

`lib/configs/fights/golem_barovia.defaults.json`, from The Golem doc: blood mutation, the charged stake, seals of 6 HP, crystal 12, stagger 25, swat 2d4 + Str at DC 14, full sweep (4d8, 4d10 two-handed), palm 2d6. **Contradiction in the doc:** the targets paragraph says Barovia adds the lower back (palm, forehead, back = 3 seals), but the size bullet ("four at Barovia") and the hit-point table (4 × 6) say 4. The stage uses 3; a 4th (the knee) is a test. **Not in the doc, so the first smash's:** broadsword +6 / 2d8+4, bolt, ACs, climb DC 12, golem Str +4.

Joseph's loadout (2026-11-28): each character's best subclass for this fight and one +1 item. Thun (Sun Soul) +1 weapon (monks can't use armor; it doesn't change a smash), Blaze Vengeance +1 weapon (beat +1 armor), G'Norma Valor +1 armor, Nokka Battle Smith (his rifle is already +1). Thun climbs with the stake, the rest stay in the open.

Seals: Joseph (2026-11-28) thinks the doc's "4" dates from when the first smash had a leg seal; the stage keeps 3. A flyer hovers over the blood on the ground (Joseph; blood setting `flyers_above`).

| Level | Wins | Past 12 rounds | Party wiped | Someone dies | Rounds |
|---|---|---|---|---|---|
| 5 | 45% | 51% | 4% | 11% | 10.8 |
| 6 | 58% | 42% | 1% | 4% | 10.3 |

(With the blood's later rules: only the crystal heals, and new blood re-covers found seals the climber has left. Before that fix a found seal stayed found all fight: 55% / 66%.) (Before Nokka could fly over the blood: 47% / 25% deaths at 5, 60% / 13% at 6. Subclass comparisons below were run then.) With 4 seals: 27% wins at 5, 40% at 6. Without subclasses at 5: 38%. Subclasses alone at level 5 (others none): Battle Smith 45%, Vengeance 39%, Artillerist 36%, Valor 35%, Devotion 34%, Lore 33%. Under the ceiling the ground team dies less but wins less (44% at 5, 2% deaths). Nokka carrying the stake never wins: at speed 20 he spends his action dashing, and his climb checks are +1.

**Ways to ease the blood (Joseph asked for options 1 and 3, 2026-11-28).** Level 5 / 6, best loadout, 2,000 fights each:

| Option | L5 wins | L5 dies | L6 wins | L6 dies | Setting |
|---|---|---|---|---|---|
| As written (finding a seal takes the action) | 45% | 11% | 58% | 4% | |
| 1: a bonus action and a Perception check (DC 14, the golem's); on a failure the action finds it | 73% | 7% | 83% | 2% | blood `find_seal_cost: "check"`, `find_dc` |
| 3: Nokka spots: flies beside the golem (no checks, his fly speed up or down a turn), spends his action finding a hidden seal and marks it for everyone until it breaks; he picks the climber's next seal | 62% | 11% | 76% | 4% | strategy `role: "spot"`, blood `marks_last: "broken"` |
| 3, but new blood wipes the marks | 52% | 28% | 67% | 14% | `marks_last: "spread"` |
| 3: Nokka casts Faerie Fire on the lowest seal, and the outlined seal shows through the blood | 75% | 7% | 85% | 3% | strategy `role: "support"`, blood `faerie_fire_reveals` |
| 1 and Nokka spots | 76% | 8% | 84% | 3% | |

Thun's Perception is +5 (sheet); other characters without a Perception number use their Wisdom save (approximate). Nokka casting Faerie Fire without the reveal: 41%. With marks wiped by new blood, Nokka keeps hovering in sword reach, so deaths rise.

## 18. Roles as move lists; features as plugins (2026-11-29)

Joseph asked for configurable strategies (attack, climb, support, debuff) and for class features as plugins. A character's turn is now a list of moves (CONFIG.md, Roles and moves); roles are ready-made lists, a scenario or stage can give anyone their own list, and a stage file's `strategies` are that fight's defaults. Class and subclass features live in `golem_sim/features/`. Same results as before on every scenario (the regression test passes unchanged). New: the `debuff` role (Faerie Fire and Bane, no Heroism).

**heal_low (Joseph, 2026-11-29)** replaces the separate heal, potion and drink moves and starts every role: heal the nearest wounded character (at or below their `cover_at`, else 40% of max; downed characters count), potions before spells (`heal_with`). Ground characters heal only ground characters, climbers only climbers (my reading of "doesn't affect people in the golem area unless the character is in the golem area"). After Healing Word (a bonus action) the action can heal the next one. First fight, 2,000 fights each:

| Scenario | Before | heal_low as asked | Downed first (`heal_first: "downed"`) | Downed first, climber doesn't stop to drink |
|---|---|---|---|---|
| Thun climbs, others in the open | 83% win / 9% dies | 80% / 15% | 82% / 11% | 83% / 11% |
| Thun climbs, others duck at 9 HP | 82% / 7% | 79% / 18% | 80% / 14% | 81% / 10% |

Barovia as written (level 5 / 6, best loadout): 49% / 19% dies and 62% / 6% (before: 45% / 11%, 58% / 4%).

Joseph, 2026-11-29: a character without a duck line counts as wounded at 9 HP (`heal_at`), not 40%. First fight: in the open 80% win / 16% dies (as asked), 81% / 11% dying first; ducking at 9: 79% / 17%, 81% / 13% dying first, 81% / 10% dying first and Thun not stopping to drink. Barovia as written: 54% / 12% at 5, 66% / 5% at 6.

Joseph, 2026-11-29: heal_low heals the lowest HP first (the dying are at 0), the nearest among equals; no separate setting.

## 19. Tactics and guessed spell loadouts (2026-11-29)

Joseph asked me to guess the best loadouts for attack, support, debuff and heal, and to fill a character's spells from a tactics list (CONFIG.md, Tactics and spell loadouts; `golem_sim/spellbook.py`, `spellcasting.py`). Spells modeled (2014 PHB, Tasha's artificer), ranked within each tactic:

| Tactic | Spells, best first | What they do in the sim |
|---|---|---|
| heal | Healing Word, Cure Wounds, Aura of Vitality, Mass Cure Wounds | see heal_low (CONFIG) |
| support | Haste, Spider Climb, Aid, Bless, Enhance Ability, Heroism, Longstrider, Shield of Faith, Feather Fall | Haste: speed x2, +2 AC, advantage on Dex saves. Spider Climb: **my ruling, no climb checks** (like Thun's vertical movement). Aid: +5 max HP to three, cast before the fight. Bless: +1d4 on attacks and saves for three. Enhance Ability: advantage on climb checks. Longstrider: +10 speed, cast before the fight. Shield of Faith: +2 AC. Feather Fall: a reaction, no fall damage |
| debuff | Faerie Fire, Slow, Bane | Slow: golem Wis save (-2), its parts -2 AC; it repeats the save after each of its turns |
| attack | Shatter, Divine Favor, Thunderwave | Shatter 3d8 thunder (Con save half) at their target; Thunderwave 2d8 at the body from sword reach; Divine Favor +1d4 radiant on weapon hits |

Left out as useless against the golem (it's immune to charm, psychic and paralysis; Hold Person needs a humanoid) or as rulings still to make (Heat Metal on its armor, Tasha's Hideous Laughter on a creature immune to prone, Web on a Gargantuan golem).

Guessed loadouts for the Barovia scenario (Blaze Vengeance, G'Norma Valor, Nokka Battle Smith; their roles' tactics):

| Character | Level 5 | Level 6 adds |
|---|---|---|
| Blaze (attack) | Heroism (his sheet), Divine Favor, Aid, Bless; oath: Bane, Hunter's Mark, Hold Person, Misty Step | Shield of Faith |
| G'Norma (support) | Cure Wounds and Bane (her sheet), Enhance Ability, Heroism, Longstrider, Feather Fall, Healing Word, Faerie Fire | Slow |
| Nokka (attack, no artificer attack spells) | Cure Wounds and Faerie Fire (his sheet), Spider Climb, Aid, Enhance Ability; Battle Smith: Heroism, Shield, Branding Smite, Warding Bond | Longstrider |

**Barovia with these loadouts (best subclasses, 2,000 fights): 94% wins and 1% deaths at level 5, 97% / 0% at 6** (old spells: 49% / 11% and 62% / 3%). Most of it is the climbing help (Spider Climb, Enhance Ability, Longstrider: without all three, 72%); without Bless, Aid and Heroism, 86%; without any support spells, 52%. Without casting Aid and Longstrider before the fight: 89% at 5.

## 20. How a fight is lost (Joseph, 2026-11-29)

A fight is lost by a retreat, a wipe (everyone down) or a timeout (past 12 rounds: the GM lost). Joseph wants the tuning to lose through retreats and wipes, not timeouts. New retreat rule: the party retreats once 2 characters are down or dead (my default; `retreat_when_down`). 1,500 fights each:

| Fight | Never retreat | Retreat at 2 down | Retreat at 3 down |
|---|---|---|---|
| First fight, others in the open | 81% win; 13% wipe, 5% timeout; 12% dies | 75%; 22% retreat, 3% timeout; 3% dies | 80%; 14% retreat, 4% timeout, 1% wipe; 7% dies |
| First fight, others duck at 9 | 80%; 19% timeout, 1% wipe; 13% dies | 76%; 17% retreat, 7% timeout; 5% dies | 80%; 15% timeout, 5% retreat; 10% dies |
| Barovia, typical loadout, level 5 | 88%; 10% timeout, 2% wipe; 2% dies | 88%; 7% retreat, 6% timeout; 0% dies | 88%; 8% timeout, 3% retreat; 1% dies |
| Barovia, typical, harder golem (sword +8 3d8+4, swat +8 3d4+4, DC 15) | 71%; 21% timeout, 8% wipe; 8% dies | 71%; 21% retreat, 8% timeout; 1% dies | 71%; 15% timeout, 12% retreat, 1% wipe; 4% dies |

Joseph, same day: retreat only when **no** character can heal any more; a climber climbs down to save a downed friend when nobody on the ground can heal (`rescue`); a healer uses a downed character's own potion before their own. With that, retreats are rare: first fight (open) at 2 down 79% win, 18% retreat, 3% timeout, 1% wipe, 4% dies; Barovia typical 88% win, 10% timeout, 2% wipe, 0% retreat; Barovia harder golem 72% win, 19% timeout, 6% wipe, 3% retreat, 8% dies.

**Smarter healing and the blood (Joseph, 2026-11-29).** Area heals: none of the party has one at level 5/6 (Mass Cure Wounds and Aura of Vitality come at 9; Mass Healing Word is a cleric spell a Lore G'Norma could take with Magical Secrets at 6). They're now used when two or more of the wounded stand together, or as a last resort; Mass Healing Word (60 ft, bonus) whenever two or more are wounded. A restrained healer (stuck in the blood) heals only someone they stand with by touch (Healing Word reaches anyone), and tries that before breaking free. How the blood hurts the ground team (level 5, typical loadout, 1,000 fights): the blood draw does about 4 damage a fight to the ground team (it only fires once the crystal is damaged), and taking it away changes almost nothing (89% to 90%). The web is what matters: characters get stuck about 3 times a fight, and without the web wins go 89% to 95% (harder golem: 73% to 83%, deaths 7% to 1%). With restrained healers healing in reach: typical 90% / 1% dies; harder golem 73% / 3% dies (72% win, 6% retreat, 19% timeout, 3% wipe at retreat 2).

**Blood draw more often (Joseph asked, 2026-11-29).** Level 5, typical loadout, 1,000 fights (harder golem in brackets): as written 90% win, 1% dies, 0.6 draws a fight, about 4 damage to the ground team (73%, 3%). Drawing whenever it can (`draw_when: "always"`): 97% (92%), 2.4 draws, 17 damage; easier, because a draw uncovers the seals, frees the stuck, and spends the points that would have swatted or swept. The drawn blood covering the seals again (`draw_covers`) alone changes nothing (it rarely fires). Both: 78% (66%), deaths 1% (3%), 3.7 draws, 26 damage to the ground team; harder mostly by slowing the climber.

**Deep blood and a harder draw (Joseph asked, 2026-11-29).** `deep`: a prone character in the blood is under it and can't cast (or, with `submerged_casting: "drown"`, casts and starts drowning: still under after Con-mod rounds, at least 1, = 0 HP). Also fixed: everyone stands up before healing (standing is free), and a character who breaks out of the blood stands up the same turn. Level 5, typical loadout, 1,000 fights (harder golem in brackets):

| Blood | Wins | Someone dies | Draw damage to ground team / Thun per fight |
|---|---|---|---|
| As written | 90% (73%) | 1% (4%) | 4 / 4 |
| Deep blood | 89% (73%) | 1% (6%) | 4 / 4 |
| Draw 2d6 ground, 4d6 climber | 85% (68%) | 1% (4%) | 10 / 9 |
| Draw 3d6 / 6d6 | 80% (60%) | 2% (4%) | 15 / 15 |
| Draws whenever it can and covers the seals, 1d6 / 2d6 | 78% (66%) | 1% (3%) | 26 / 24 |
| ...with 2d6 / 4d6 | 50% (39%) | 4% (7%) | 63 / 56 |
| ...with 3d6 / 6d6 | 20% (14%) | 16% (18%) | 108 / 94 |

Deep blood barely matters: characters are rarely prone in the blood for long, since they stand up first thing (only a prone character who's also stuck stays under). Bigger draws slow the fight more than they kill: the damage is spread over everyone and healing keeps up.

Joseph: a character lying in the blood is stuck in it (it's a web), no save (`prone_stuck`, on). Level 5 typical (harder golem): as written now 85% wins, 1% dies (68%, 5%); before 90% (73%). Deep blood on top: 84%, 3% dies (68%, 10% dies); with "drown to cast": 85%, 2% (68%, 5%).

Joseph: someone stuck under deep blood is out of circulation (no spells) and easy prey. Added the `pull_up` move (an ally's action and a Strength check frees them) and a golem tactic `target: "helpless"` (its sword goes for a stuck or prone character in reach first). Level 5 typical, deep blood (harder golem): 84% / 2% dies (68% / 9%); golem picks the helpless 84% / 2% (66% / 9%); without pulling up 84% / 3% (68% / 10%). Both barely matter: few characters end up stuck under, and the golem's sword is usually busy with the climber.

Joseph, 2026-11-29: the blood never catches climbers (as before); the draw heals the crystal (only), frees the stuck, hurts those in the blood, and doesn't cover the seals (it uncovers them until the blood spreads again, per the doc); I briefly misread this and the table below was run with the draw not freeing or uncovering. New option `sweep_splash`. Level 5, typical loadout, deep blood, retreat at 2 down, 1,500 fights (win / retreat / wipe / timeout, deaths):

| Golem | Web DC | Splash | Finding a seal | Result |
|---|---|---|---|---|
| current | 14 | no | action | 74 / 1 / 2 / 23, 4% die |
| current | 16 | yes | action | 65 / 1 / 6 / 27, 8% |
| current | 17 | yes | action | 61 / 2 / 7 / 30, 11% |
| harder | 15 | yes | action | 53 / 3 / 10 / 34, 13% |
| current | 14 | yes | bonus + Perception | 85 / 1 / 3 / 11, 3% |
| current | 16 | yes | bonus + Perception | 78 / 1 / 6 / 16, 6% |
| current | 17 | yes | bonus + Perception | 73 / 1 / 7 / 18, 8% |
| current | 18 | yes | bonus + Perception | 69 / 1 / 10 / 20, 11% |
| harder | 16 | yes | bonus + Perception | 65 / 3 / 12 / 20, 11% |

Losses are still mostly timeouts: the blood slows the climb more than it kills. Retreats stay rare because the party only retreats when nobody can heal.

Rerun with the draw as Joseph means it (heals the crystal, frees the stuck, hurts those in the blood, uncovers the seals): level 5, typical loadout, deep blood, retreat at 2 down, current golem, 1,500 fights (win / retreat / wipe / timeout, deaths). Finding a seal takes the action: web 14 84/1/1/14, 3%; web 16 + splash 75/1/6/18, 8%; web 17 + splash 71/2/7/21, 10%; web 18 + splash 68/1/10/21, 11%. Finding is a bonus action + Perception: web 14 92/1/1/6, 1%; web 16 + splash 85/1/4/10, 5%; web 17 + splash 83/1/6/10, 7%; web 18 + splash 79/1/8/12, 9%.

**Barovia stage now uses my pick (Joseph: "try your pick", 2026-11-29):** finding a seal is a bonus action and a Perception check, web DC 17, deep blood, the sweep splashes blood; the draw heals the crystal, frees the stuck, uncovers the seals. Scenario `barovia_thun_climbs`. 2,000 fights, best subclasses, retreat at 2 down (win / retreat / wipe / timeout, deaths): typical loadout level 5: 83 / 1 / 6 / 10, 6%; level 6: 90 / 0 / 2 / 8, 2%. Guessed loadout level 5: 90 / 2 / 3 / 5, 3%; level 6: 94 / 0 / 1 / 5, 2%.

Retreats as the main way to lose (Joseph wants retreats > timeouts > wipes): with his rule (retreat only when nobody can heal) retreats are 1%. Option `retreat_heals_left` (level 5 typical, Barovia, 2,000 fights; win / retreat / wipe / timeout, deaths): none left 83/1/6/10, 6%; at most 2 left 83/3/5/9, 6%; at most 3: 83/4/5/8, 5%; **at most 5: 83/8/4/6, 5%** (the order Joseph wants); level 6 at most 2: 90/1/2/8.

**Acidic blood (Joseph's idea, 2026-11-29):** the blood kills through mobility, not damage healing can answer. Option `acid`: each character in the blood takes the dice at the end of their turn (downed ones too: a failed death save). Level 5 typical, Barovia with my pick otherwise, 1,500 fights (win / retreat / wipe / timeout, deaths):

| Acid | Web DC 12 | Web DC 14 (golem's) | Web DC 17 |
|---|---|---|---|
| none | 95/0/1/4, 1% | 92/0/2/6, 3% | 83/1/6/10, 7% |
| 1d4 | 91/1/3/4, 5% | 86/3/6/5, 8% | 77/3/12/7, 16% |
| 1d6 | 91/2/3/4, 5% | 85/3/7/5, 10% | 76/4/13/6, 17% |
| 2d6 | 88/4/6/2, 8% | 83/7/8/3, 12% | 75/7/16/2, 20% |

Acid 1d6 with web DC 14, downed safe from acid: 85/3/7/5, 5% dies. With the retreat option at 2 down and 5 or fewer heals left: acid 1d6, web 14: **85 / 11 / 2 / 2, 6% dies** (level 6: 92/5/1/2, 4%); acid 2d6: 83/15/2/1, 5%.

Joseph: retreat when the heals left can't bring back everyone who's down (`retreat_heals_left: "fewer_than_down"`; downed characters' spells and Lay on Hands don't count, their potions do). Level 5 typical, acid 1d6, web 14 (win / retreat / wipe / timeout, deaths): no heals left 85/3/7/5, 10%; **fewer heals than downed 85/6/5/4, 8%**; 5 or fewer 85/11/2/2, 6%. Level 6, fewer than downed: 92/3/2/3, 4%. At a retreat under the "5 or fewer" rule the party still holds about three heals, mostly Nokka's, Blaze's and G'Norma's spell slots.

**Adopted (Joseph, 2026-11-29):** retreat at 2 down when fewer heals are left than characters down (`retreat_heals_left: "fewer_than_down"`, now the default everywhere); Barovia blood: acid 1d6, web at the golem's DC 14, deep, splashing sweep, bonus-action Perception finding. Written into The Golem (Blood, Opening a seal, Sweep). Deaths (level 5 typical, 1,500 fights, 164 deaths): acid on the downed 94, the sweep hitting the downed 44, failed death saves 26; Thun 76, Blaze 64, G'Norma 16, Nokka 8; nearly all in lost fights (wipe 75, retreat 60, timeout 27, win 2). A downed climber falls into the acid and fails two death saves a round.

Joseph, 2026-11-29: "no one should die while Nokka has a heal, unless two go down at once." Traced (level 5 typical, Nokka under the ceiling, 183 deaths in 1,500 fights): 107 another character dropped too, 55 died before Nokka's next turn (a downed climber can take three failed saves inside a round: the fall, his own save, the acid), 16 Nokka healed a lower-HP character first, 5 Nokka had no heal left. Options added: `inspiration` (2014) and `keep_heal_slot`. 2,000 fights (win / retreat / wipe / timeout, deaths): as now 87/9/0/4, 9.4%; keep a heal slot: no change; Inspiration on death saves 87/10/0/4, 8.7%; on climb saves 88/9/0/3, 7.5%; level 6 with both 95/2/0/3, 2.8% (as now 93/3/0/4, 4.2%).

Joseph, 2026-11-29: every character always has 2014 Inspiration (default `inspiration: "climb"`, every fight). First fight now (with the retreat rule too): Thun climbs, others in the open 80% win, 3% dies; others duck at 9 81%, 4%. Barovia level 5 typical, Nokka under the ceiling: 88 / 9 / 0 / 3, 7.5% dies.

Joseph, 2026-11-29: Barovia stagger threshold 20 (was 25), so the ground team staggers it about every other round (2.8 a fight at level 5; 89% wins, 7% die). In The Golem doc.

**One turn system (2026-11-29).** Every role now plays its tactics list at every level (before, level 2 used fixed role lists). At level 2 that means Nokka (attack role) casts Faerie Fire and Blaze casts Heroism on the climber when nothing better is up. First fight, 3,000 fights (win / retreat / wipe / timeout, deaths): Thun climbs, others in the open 81/18/0/1, 2% (was 81/16/0/3, 3%); others duck at 9 81/13/0/6, 4% (was 82/12/0/6, 4%); nobody climbs 12/37/0/50, 18% (was 8/39/0/53). Found on the way: from level 3 a `spot` role had been playing the attack list and never spotted; fixed.

Joseph, 2026-11-29: retreat whenever the heals left can't cover everyone down, however many that is (`retreat_when_down` 1). Potions: one each in every fight (already so). First fight (3,000): Thun climbs, others in the open 76 / 24 / 0 / 0, 1% dies; ducking at 9 76 / 23 / 0 / 1, 1%; with two potions each 79 / 18 / 0 / 3, 1%. Barovia level 5, guessed loadout, best subclasses: 96 / 2 / 1 / 1, 2%.

## 21. Leveling up for the Tepest smash (level 6/7), 2026-11-29

Joseph asked me to work out the builds for the golem after the blood golem. **Ability score increases** now work: each character file has its scores (from the sheets: Thun Str 10 Dex 18 Con 14 Int 9 Wis 16 Cha 11; Blaze 16/15/16/10/10/14; G'Norma 8/16/18/14/11/16; Nokka 12/16/16/16/14/13) and which numbers each modifier feeds; an increase in the choices file or a plan moves them. Battle Ready (Battle Smith) uses Int for weapons when it's higher. **My plan** (`plans/tepest.json`): Thun Dex 20, +1 weapon; Blaze Vengeance, Cha 16 (his quarterstaff is already +1); G'Norma Valor, Cha 18, +1 armor; Nokka Battle Smith, Int 18 (his rifle is already +1). Spells from the roles' tactics. (Earlier Barovia runs gave Blaze an extra +1 on top of his +1 quarterstaff.)

**Tepest stage** (`lib/configs/fights/golem_tepest.defaults.json`, scenario `tepest_thun_climbs`): wicker mutation and poppets as built (RULES §12-13), four seals of 6 HP, crystal 18, stagger 35, swat 3d4 + 4 at DC 15, full sweep, and the palm rule: it crushes (2d6) and holds a climber (restrained), throwing them next turn (2d6, DC 15 Dex for half) unless they break free; a held climber with the stake can smash the palm seal from inside the hand, which opens it. Climb DC 14 (doc: rising 1-2 a stage; my pick; Barovia still uses 12). Numbers the doc doesn't give are the first smash's.

Results, 1,500 fights (win / retreat / wipe / timeout, deaths): level 6 30/6/0/65, 0%; level 7 43/1/0/56. **The cage is why:** the golem grabs about 9 times a fight and keeps catching the climber, who rarely breaks out (DC 17 Strength, 20 HP). Level 6 without the cage 93/4/0/3; cage only for the ground team 92/1/0/6; cage DC 15 and 10 HP 39/1/0/59; without difficult terrain 67/5/0/28; climb DC 12 instead of 14: no change. G'Norma as Lore instead of Valor: 67% (level 7: 86%), because Magical Secrets brings Haste and Spider Climb for Thun. Blaze Str instead of Cha, Devotion, or Nokka Artillerist: no better.

**The cage, per Joseph (2026-11-29):** it grabs people on the ground in its reach, not climbers (`cage_targets: "near"`); a climber it swats off onto the floor it picks up for the cage at once if it has the points (`swat_then_cage`; advantage on the prone); a prisoner smashes their way out as if the cage were a seal (smash dice + Str against its 20 HP; `prisoner_smashes`), or makes the Strength check when that's the better bet. Climb DCs stay as they are (Joseph). Tepest, 1,500-2,000 fights (win / retreat / wipe / timeout, deaths): my guessed loadout level 6 93/0/0/6, 0%; level 7 98/0/0/2. Typical loadout level 6 72/1/0/26, 1%; level 7 88/0/0/12, 0%. The cage now catches Blaze most (about 2 a fight); a swatted-off climber is rare (0.05 a fight), since Thun's saves are strong by level 6.

**Tepest tuning (Joseph, 2026-11-29):** the swat and the caging are separate legendary windows: a swat (1) knocks a climber to the floor, and at its next chance the golem spends 2 to cage that character. Breaking out of the cage (smashing, the Strength check, or allies breaking it) leaves the character on the golem's chest, climbing-wise; a groundling there climbs down. Swat and shake-off have their own DCs (`swat_dc`, `shake_dc`). Hotter fire and stronger swats, level 6, typical spells (`plans/tepest_typical.json`), 1,500 fights (win / retreat / wipe / timeout; Thun dies; Thun caged, anyone caged and Thun's falls per fight): as written 84/1/0/15, 0.6%, 0.56, 2.7, 1.9; fire 1d6 76/2/1/21; **fire 1d6, swat +8 4d4+4, swat and shake-off DC 17: 67/4/1/29, 2.2%, 0.77, 3.0, 2.9 (level 7: 87/0/0/12; my loadout 85/2/0/13)**; fire 2d4 and DC 16: 60/6/2/31, 4.5%; fire 2d4 and DC 17: 56/7/2/35. The Tepest stage now uses the bold row.

**Wicker difficult terrain = harder climb checks (Joseph, 2026-11-29):** +2 to climb DCs instead of half speed (`terrain_effect: "dc"`, `terrain_dc`), so a slow climber can still move and smash in one turn. Tepest with other climbers (Thun on the ground; 1,500 fights, typical spells; win / timeout): level 7: Thun 91/8, G'Norma 59/39, Blaze 8/91, Nokka 0/100, no Thun at all (Blaze) 4/94; level 6: Thun 71/25, G'Norma 29/62, Blaze 2/90. With my golem-tuned spells (Nokka's Spider Climb on the climber), level 7: Blaze climbs 76%, G'Norma 64%. If Thun drops mid-fight, the party still wins 7% of those fights at level 6 and 13-20% at level 7. Blaze is slow (20 ft in armor, Athletics +3); Nokka climbs at +1 even though he flies (Joseph's earlier ruling: flyers still check).

**Flyers (Joseph, 2026-11-29, all golems):** a flyer crosses zones with no climb checks and makes one check to land on the seal (or the crystal), because the golem dodges about; shake-offs and swats still apply. Option `flyer_miss_falls` (on: missing the landing by 5+ drops him to the floor; off: he just hovers). Nokka as the climber, Thun on the ground, 1,500 fights: first fight 15% (17% nearest seal first); Tepest level 7, typical spells 2% (nearest first 4%; a missed landing just hovers 3%, with nearest first 10%). He's still a poor climber: one zone a turn at 20 ft, the landing check at DC 16 (Acrobatics +3), and DC 17 shake-offs and swats against Str +1 / Dex +3 that put him back on the floor.

Joseph, 2026-11-29: flyers go for the nearest seal like anyone (no more highest-first), and the wicker's +2 doesn't apply to them. Nokka climbing, Thun on the ground: first fight 17%; Tepest typical spells, level 6 3%, level 7 8%. What's left holding him back is the shake-off and swat (DC 17 against Str +1 / Dex +3) and his 20-ft flight.

**Vines instead of the post-break shake-off (Joseph's idea, tested 2026-11-29, left off):** when a seal breaks, wicker vines hold the climber in place (no fall, no shake-off or knock-off while held), and they slip free with Athletics or Acrobatics (`vines_catch`, `vine_dc`, `vine_escape`). Tepest, typical spells (win %): Thun climbs, level 6: no vines 71, vines with a bonus-action escape 68, with an action escape 53; level 7: 91 / 90 / 83. No Thun, G'Norma climbs: level 6 13 / 16; level 7 39 / 40. The escape DC (10-14) barely matters. Being held on a burning golem in front of the swat costs about what the fall did; the fall after a seal breaks is only about 1.5 of G'Norma's 6 falls a fight.

No shake-offs (Joseph asked, 2026-11-29; rule `post_break_shake` added; the regular one is `shake_off_every`). Tepest, typical spells (win %): Thun climbs, level 6 71 -> 84 with no shake-offs at all, level 7 91 -> 96. No Thun, G'Norma climbs: level 6 13 -> 30 (no regular shake-off) -> 38 (none at all); level 7 39 -> 60 -> 66.

**No-Thun night at Tepest** (Joseph, 2026-11-29): drop the forehead seal and all shake-offs, party of Blaze, G'Norma, Nokka. 1,500 fights (win %, deaths); full party with Thun as written in brackets. Typical spells: level 6 G'Norma climbs 58 (11% die), Blaze 41 [Thun 71]; level 7 G'Norma 84, Blaze 61 [91]; level 8 G'Norma 91, Blaze 65 [94]. My golem-tuned spells (Spider Climb on the climber): level 6 G'Norma 77, Blaze 86 [89]; level 7 93 / 97 [96]; level 8 96 / 99 [98].

**No-Thun night on the other golems** (G'Norma climbs; drop the forehead seal and all shake-offs). First fight (level 2, 2,000 fights; palm seal only): with Thun 76%; no Thun 17%; no-Thun night 48% (48% retreat). Barovia (1,500; plans with level-4 increases): typical spells level 5: with Thun 95%, no Thun 48% (24% die), no-Thun night 73% (12% die); level 6: 99 / 62 / 80. Golem-tuned spells level 5: 98 / 49 / 75; level 6: 99 / 68 / 80. (Barovia with Thun is now 95% at level 5 with typical spells, up from 85%, because of the level-4 ability score increases and the later rule changes.)

**Barovia retuned (Joseph, 2026-11-30)** after the level-4 increases made it easy (95% at level 5): finding a seal takes the full action again (the doc's rule) and the web's DC is 16. Level 5, typical spells, 3,000 fights: 84 / 5 / 6 / 6 (win / retreat / wipe / timeout), 10% dies; level 6: 95 / 1 / 1 / 3, 3%. In The Golem doc.

**Poppets at Tepest (2026-11-30).** They help the party: a burning poppet makes its double immune to fire, and Thun's poppet catches fire either way, waiting at the golem's feet (close enough to catch its fire) or lit by the DM's early demonstration (it picks a climber's poppet). Tepest, typical spells, 1,500 fights (win %, level 6 / 7): as set up 71 / 91; no poppets 45 / 72; poppets never burn 27 / 57; ground team ignores its poppets 74 / 93. New options: `dm_lights` (climber / ground), `proxy_fire: "full"` (the poppet takes the double's full fire), `waits_at_feet`. DM lights a ground poppet alone: no change (Thun's catches at the feet); the climber's poppet doesn't wait at the feet alone: no change (the DM lights it); both: 35 / 65; plus full fire: 33 / 64. Poppets that climb after their doubles: 70 / 92.

**Poppets grapple the climber (Joseph, 2026-11-30):** a poppet that reaches its double on the golem grapples them (its Athletics against their Athletics or Acrobatics), drags them off (they fall, no catch) and holds them down (restrained, prone; escape with Athletics or Acrobatics against 10 + its bonus), clawing with advantage; it lets go when destroyed. It still takes only 1d4 when it absorbs its double's fire. Options `grapple`, `grapple_bonus` (3), `climb_checks` (False: wicker poppets scramble up the wicker golem freely). Tepest, typical spells (win %, level 6 / 7): as set up 71 / 91; climb and grapple (with climb checks) 70 / 90 (Thun's poppet reaches him only 0.4 times a fight and drags him off 0.07 times); climbing freely 68 / 88; freely and grapple +5: 64 / 86. Deaths stay 0-2%: Thun's poppet still burns next to him and keeps him fireproof.

Joseph, 2026-11-30: a character can be burnt by their own burning poppet (on its hit, its grapple, and each turn it holds them; its fire gets past the shield it gives; `own_fire`, on); the poppet has advantage grappling a climber (`grapple_adv_climbing`, on); option: a poppet clinging to its climbing double gives them disadvantage on swat knock-off saves (`cling_swat_disadvantage`). Tepest, typical spells (win %, level 6 / 7; deaths 0-3% throughout): as set up 71 / 91; poppets climb freely and grapple with advantage 59 / 84; clinging disadvantage only 66 / 88; both 58 / 83; both without own-poppet fire 62 / 86. The losses it adds are timeouts.

Joseph, 2026-11-30: claws harder, poppets more fragile. Tepest, typical spells, poppets climbing and grappling with clinging on (win %, deaths; level 6 / 7): claws 2d4+2 at 40 HP 58 / 83; **claws 3d4+2 at 22 HP 53 (4%) / 81 (2%)**; 4d4+2 at 22 HP 47 / 77; 4d4+2 at 15 HP 46 / 76; 3d6+2 at 22 HP 46 / 77. More fragile poppets also stop shielding their doubles from fire sooner. The Tepest stage now uses the bold row with the grapple and clinging rules.


## 22. Iver, sorcerer (2026-12-05)

Iver Egilsson (Paul), Human Sorcerer. The sheet is 2024 level 2; `characters/iver.json` is on 2014 rules like the party (open question to Joseph: 2014 or 2024, and Paul's origin). HP 12 at level 2, +6 a level (house rule). Sorcery points equal his level.

Modeled in `golem_sim/features/sorcerer.py`:

- **Font of Magic:** out of slots, a bonus action turns sorcery points into the highest slot he can afford (2 SP a 1st, 3 a 2nd, 5 a 3rd).
- **Twinned** (spell level in SP): Haste, Spider Climb or Enhance Ability on a second ally: another climber, then the stake backup, then (not Spider Climb) whoever is doing the most to the golem.
- **Quickened** (2 SP): at the start of his turn, his buff or debuff as a bonus action; the action then goes to a cantrip or anything but a leveled spell.
- **Heightened** (3 SP): the golem's save against his Slow, Faerie Fire or Bane is at disadvantage.
- **Empowered** (1 SP): reroll his low damage dice (up to Cha mod) on Shatter or Thunderwave.
- **Subtle** (1 SP): casting under the blood doesn't start him drowning.
- Careful, Distant, Extended, Seeking and Transmuted do nothing against the golem.

Options come from the choices file's `metamagic` (the sheet's Empowered and Subtle) or a plan's. Sorcerer spells in the catalog: Haste, Spider Climb, Enhance Ability, Feather Fall, Slow, Shatter, Thunderwave. Origins aren't built yet.

## 23. Escalation: long fights get deadly, not just long (2026-12-05)

Joseph wants harder settings to show up as danger (retreats, deaths) rather than 12-round timeouts. The wicker's `spread_round` setting: from that round, once lit, the fire never goes out and spreads to the floor; every character on the ground and not under the ceiling takes `floor_fire` (1d6) at the end of their own turn. The lair action then goes to the poppets or the Quake. With no +2 and fire 1d4, spreading at round 6 moves Tepest from 82% win / 13% timeout to 74% / 8% at level 6 (retreats 4% to 13%, wipes 1% to 5%), and from 89% / 10% to 81% / 12% at level 7. On in tepest.json since 2026-12-05 (Joseph), with no +2 and fire 1d4.

Poppet options added 2026-12-05 (all in `poppets.py` DEFAULTS): `cling_burn` (on in Tepest: a burning poppet beside its climbing double burns them at the end of every turn), `hinder_smash` (it grapples them where they are; speed 0, so they spend their action breaking free to climb on, and a smash needs an attack roll while it holds on), `hinder_disadvantage` (on in Tepest with hinder_smash: the smash roll is at disadvantage), `hinder_contest`, `guard_seal` (it heads for the double's next seal and clings there: smashing it needs an attack roll), `seal_temp_hp`. In the escalation setup (no +2, fire 1d4, spread at round 6), cling_burn costs about 5 points of wins at each level; hinder_smash and guard_seal make the fight slightly easier, because Thun hits seal AC 16 most of the time and the poppet stops clawing to hold on.

**Faster poppets and the stake as a totem (Joseph, 2026-12-05).** Tepest now uses the escalation setup (no +2, climber fire 1d4, fire spreads from round 6) and faster poppets (`climb_zones` 2, `guard_seal`). Thun climbs, typical spells, 1,500 fights (win / retreat / wipe / timeout): level 6 59 / 20 / 8 / 14, level 7 58 / 7 / 5 / 30. Faster poppets on the old Tepest (+2, fire 1d6, no spread) were 33% at both levels with 45-61% timeouts.

The stake totem barely matters with Thun climbing (the stake drops in about two-thirds of fights, usually round 6 or later, and Thun mostly picks it back up). Without Thun (Blaze, G'Norma, Nokka; 1,000 fights; win %, level 6 / level 7): G'Norma climbs 8 / 12; a stake holder below who goes after poppets and the cage as usual 0-2 / 0; one who only shoots seals and the crystal (strategy `stake_focus`): Nokka 1d6 12 / 9, Nokka 2d6 41 / 36, Blaze 1d6 1 / 0, Blaze 2d6 15 / 10 (Blaze stands in sword reach and keeps getting caged). Strategy `stake_pickup: "ground"` makes a stake backup keep the dropped stake below instead of climbing.

**Passing the stake round robin (Joseph, 2026-12-05: the fight should be possible with no one climbing if the characters are smarter).** Rule `stake_pass`: after a ground holder's turn they hand the stake to the next ground ally in initiative (a free toss for now; Joseph to confirm); holders shoot seals and the crystal, not poppets or the cage. `"once_a_round"`: one pass a round. Rule `stake_ground_once`: only the first stake hit of a turn counts. Tepest, typical spells, 800 fights (win %, level 6 / level 7): 

| Rules | Thun climbs | Full party, nobody climbs | No Thun |
|---|---|---|---|
| 1d6, every hit, pass every turn (1,000 fights) | — | 94 / 96 | 54 / 53 |
| 1d6, one hit a turn, pass every turn | 58 / 60 | 68 / 75 | 27 / 25 |
| 1d6, every hit, one pass a round | 58 / 60 | 72 / 75 | 28 / 24 |
| 1d6, one hit a turn, one pass a round | 58 / 60 | 27 / 28 | 6 / 6 |
| 1d4, one hit a turn, pass every turn | 59 / 60 | 41 / 42 | 9 / 6 |

Any setting strong enough to make a no-Thun night winnable lets the full party skip climbing and do better than Thun climbing. Off in tepest.json until Joseph picks.

**Firing the stake (Joseph, 2026-12-05):** rule `stake_fire`: holding the stake lets a ground character fire at a seal or the crystal with one attack roll a turn (their ranged attack bonus, for now), 1d6 on a hit; no Extra Attack or bonus-action attacks after it. Package tested (seal AC 12, crystal 8, stagger 25, cage 10 HP, fire spreads at round 5), 600 fights, win % level 6 / level 7: one pass a round: Thun climbs 76 / 80, full party nobody climbs 59 / 54, no Thun 34 / 30 (losses mostly timeouts). Pass every turn: nobody climbs 85 / 88, no Thun 64 / 64. No passing: nobody climbs 16 / 12, no Thun 0 / 0.

**Tepest retune (Joseph, 2026-12-05: 80-85% wins, poppets matter, winnable without Thun, no passing the stake around).** In tepest.json: seal AC 12, crystal 8, stagger 25, cage breaks at 10, fire spreads from round 5, `stake_fire` with `stake_ground_dice` 2d6, poppet `ground_grab` (a poppet beside its double on the ground tries to grab them, a contest, instead of clawing; while it hangs on their attacks are at disadvantage and its claws at advantage; they don't spend turns breaking free). Strategy `stake_focus` now means the holder on the ground only stands and fires. A lone holder's pace (Nokka, no Thun, win % / average rounds, 600 fights): 1d6 30 / 11.8, 1d8 56 / 10.1, 1d10 71 / 9.0, 2d6 87 / 7.2, 3d6 97 / 5.4 at level 6 (Thun climbing: 78 / 7.2). 2d6 matches Thun's pace; because the shooter is safer on the floor it wins more often. 1,500 fights: scenario tepest_thun_climbs L6 77 / 11 / 3 / 9 (win / retreat / wipe / timeout), L7 78 / 4 / 2 / 16; tepest_no_thun L6 89 / 1 / 1 / 9, L7 87 / 0 / 1 / 13.

**Holders fight their poppets (Joseph, 2026-12-05: nobody ignores a poppet that's attacking them).** `stake_focus` now only drops spells and healing; the holder still turns on their own poppet (and the cage) when the usual targeting says so. No Thun, 600 fights, win % L6 / L7: Nokka fires 2d6 25 / 16, 3d6 44 / 34, 4d6 47 / 40; Blaze fires 2d6 7 / 2; G'Norma fires 2d6 24 / 15; G'Norma climbs 19 / 28. New poppets every other round are the time sink: with no respawns Nokka's 2d6 wins 73 / 59. Poppet option `respawn_every` (default 2): every 4 rounds, Nokka 2d6 39 / 29, 3d6 59 / 54; Thun climbing 79 / 79 either way. Thun's poppet strategy (L6 / L7): strike 78 / 78, shove 64 / 66, shove_first 74 / 75 (the contest fails often, and a thrown poppet climbs back).

**Nokka flies and fires (Joseph, 2026-12-05).** Strategy `area: "air"`: a flyer hovers off the floor, out of the sword's reach (the bolt can still hit him), out of Sweeps and the cage, above the burning floor; his poppet flies after him and still grabs. No Thun, 600 fights, win % L6 / L7: on the floor 25 / 16; flying 35 / 18; flying with poppets every 4 rounds 48 / 35; flying with 3d6 54 / 40; both 69 / 56. Losses are still almost all timeouts. Flying up to smash instead (landing checks at +1, weak smashes): 2 / 2.

**Tepest with Iver, 2026-12-06 (Joseph).** Subclasses: the most common for each class not chosen by its player (my picks: Blaze Devotion, G'Norma Lore, Nokka Battle Smith, Iver Draconic red; Thun keeps Sun Soul), in plans/tepest_typical.json. Draconic Bloodline: +1 HP a level, AC 14 (elemental affinity not modeled). Tepest: stake 3d6 from the ground, new poppets every 4th round (`respawn_every` 4), poppet option `help_shooter` (on): a ground character with no poppet of their own to fight attacks the stake holder's. Iver joins both Tepest scenarios (shoots from the open, stake backup). 800 fights, win / retreat / wipe / timeout: Thun climbs, five: L6 80 / 12 / 4 / 4, L7 78 / 5 / 2 / 15 (without Iver 72 / 74). No Thun, Nokka flies and fires: L6 80 / 0 / 1 / 19, L7 68 / 0 / 0 / 31 (without Iver 71 / 57). Other shooters (L6 / L7 wins): G'Norma 55 / 48, Iver 31 / 20, Blaze 30 / 16.

**Cantrips scale, and Draconic fire affinity (2026-12-06).** Fixed: cantrip damage dice now grow at levels 5, 11 and 17 (Fire Bolt, Starry Wisp, Sorcerous Burst, Produce Flame were stuck at one die). Iver's elemental affinity (red): Sorcerous Burst as fire adds his Cha (+4), and he spends 1 sorcery point before the fight on fire resistance. Tepest, 800 fights: Thun climbs L6 81 / 11 / 3 / 6, L7 79 / 5 / 2 / 15; no Thun (Nokka flies) L6 81 / 0 / 1 / 18, L7 72 / 0 / 0 / 28. Level 7 wins less because of its 4th seal: with level 6's three seals, level 7 wins 94% (Thun) and 87% (no Thun).

**Removed options (Joseph, 2026-12-06: rejected options slow down maintenance).** Taken out of the code; their test results above stay as history: poppets dragging the climber off (`grapple`, `claw_grapples`, `drag_spikes`), passing the stake around (`stake_pass`, `stake_ground_once`), wicker vines (`vines_catch`, `vine_dc`, `vine_escape`), seal temporary HP (`seal_temp_hp`), retreat and come back (`attempts`), `stagger_gives_both`, `stagger_smash_bonus`, `braced_at_seal`, `swat_carry_at_end`, `rage_from_round`, half-speed wicker (`terrain_effect`, `terrain_slows_flyers`), poppet `opportunity_attacks`, the golem's `self_burn`. Every scenario's results were checked identical before the result format lost its `attempts` field.

**Firing the stake is a general rule; every golem (Joseph, 2026-12-06).** `stake_fire` on and `stake_ground_dice` 3d6 by default (every fight with the stake). Seal added where a level passed 90%: Barovia level 6 gets the off-hand shoulder (rule `seals` by level). 1,000 fights, typical spells, win / retreat / wipe / timeout (deaths):
First smash family, level 2, Thun climbs, others duck at 9 (no stake in these): first smash 84 / 15 / 0 / 1 (1%); blood 16 / 66 / 0 / 19 (8%); mist 0 / 96 / 0 / 4; Heart 66 / 11 / 0 / 22; wicker 14 / 61 / 0 / 24 (19%); wicker + poppets 1 / 84 / 14 / 1 (14%). (These are test stages: each mutation on the level-2 first fight, not tuned.)
Barovia, Thun climbs: L5 79 / 7 / 8 / 6 (11%); L6 92 before the 4th seal, 79 / 1 / 2 / 19 (6%) with it. With Iver: L5 77, L6 78. No Thun (Nokka flies and fires, Iver along): L5 87 / 0 / 0 / 13 but someone dies in 64% of fights (acidic blood on the downed, failed death saves); L6 with 4 seals 74 (70% deaths).
Tepest: Thun climbs L6 81 / 10 / 2 / 6, L7 78 / 4 / 1 / 16; no Thun L6 82 / 0 / 1 / 18, L7 72 / 0 / 0 / 28.

**Iver in every fight (Joseph, 2026-12-06).** Iver joins the first-smash and Barovia scenarios, placed like Nokka (the original_* scenarios stay as history). 1,000 fights, win / retreat / wipe / timeout (deaths): first smash 88 / 12 / 0 / 0 (1%); blood 16 / 68 / 0 / 16; mist 3 / 90 / 0 / 7; Heart 81 / 7 / 0 / 12; wicker 27 / 53 / 0 / 20; wicker + poppets 0 / 96 / 4 / 0. Barovia L5 77 / 14 / 5 / 4 (15%), L6 78 / 4 / 1 / 17 (10%); no Thun 87 (64% deaths) / 74 (70%). Tepest unchanged (Iver already in). Nothing passes 90%.

**Barovia acid spares the downed (Joseph, 2026-12-06).** `acid_hits_downed` off in barovia.json. Deaths drop (L5 / L6): Thun climbs 15 / 10% -> 7 / 4%, no Thun 64 / 70% -> 37 / 45%; wins unchanged. Why no Thun is still deadlier: with nobody on the golem its legendary actions can't swat, so they all become Sweeps (6.3 a fight instead of 3.4) that hit several ground characters at once; damage to the party is about the same (219 vs 210) but it lands on lower-HP characters (3.5 drops to 0 a fight vs 2.2).


**No climber: the golem goes after the stake holder (Joseph, 2026-12-06).** With nobody on the golem, its legendary actions swat the stake holder prone (swat attack and damage; the hand needs the palm seal, as for climbers), and once the holder is already prone it fires a Crystal Bolt at them (any stage, 1 point; at disadvantage, since a prone target is hard to hit at range). It still Sweeps a group of three (row L). With no holder on the floor, the old rule applies (Sweep). A flyer knocked prone just stands up on his turn (no fall damage modeled). 1,000 fights, win / retreat / wipe / timeout (deaths): first smash 88 / 12 / 0 / 0; first smash, nobody climbs 16 / 79 / 0 / 5 (before 16 / 79 / 0 / 5); Barovia Thun climbs L5 78 / 7 / 1 / 13, L6 75 / 2 / 0 / 22; no Thun L5 60 / 7 / 9 / 24 (10%), L6 58 / 3 / 4 / 36; Tepest Thun climbs L6 78 / 11 / 4 / 7, L7 76 / 4 / 2 / 18; no Thun L6 71 / 3 / 2 / 24, L7 64 / 0 / 0 / 36. All three points on one character take the holder down and the stake drops. Tried (500 fights, no-Thun wins, Barovia L5 / L6, Tepest L6 / L7): swat without damage 65 / 59, 80 / 69; one holder action a round 88 / 80, (Tepest with swat damage not run); one a round, no swat damage 87 / 81, 81 / 69; two a round 81 / 75.

**Legendary costs: Sweep 2, Crystal Bolt 2 (Joseph, 2026-12-06).** Before this, the Sweep spent all 3 points (as the First Smash doc says) and the holder's bolt cost 1. Now the golem can Sweep and Swat in one round, or Swat then Bolt the holder. 1,000 fights, win / retreat / wipe / timeout (deaths): first smash 84 / 15 / 0 / 0; blood 17 / 73 / 0 / 11; mist 7 / 88 / 0 / 5; Heart 80 / 8 / 0 / 12; wicker 26 / 55 / 0 / 20; wicker + poppets 0 / 94 / 6 / 0; first smash, nobody climbs 17 / 79 / 0 / 4. Barovia Thun climbs L5 80 / 7 / 1 / 12 (5%), L6 75 / 1 / 0 / 24; no Thun L5 87 / 0 / 1 / 12 (1%), L6 78 / 0 / 0 / 22. Tepest Thun climbs L6 81 / 11 / 2 / 7, L7 76 / 4 / 2 / 19; no Thun L6 78 / 2 / 1 / 19, L7 70 / 0 / 0 / 30. Nothing passes 90%.

**Barovia level 5 about 5% harder, Tepest level 7 about 10% easier (Joseph, 2026-12-06).** New stage key `by_level` changes a golem at one party level only. Barovia level 5: crystal 16 HP (12 at level 6). Tepest level 7: fire spreads to the floor from round 7 (5 at level 6) and poppets have 14 HP (22 at level 6). Result, 1,000 fights, wins before -> after: Barovia L5 Thun climbs 80 -> 77, no Thun 87 -> 81; Tepest L7 Thun climbs 76 -> 87, no Thun 70 -> 82; Barovia L6 and Tepest L6 unchanged. Tuning runs, with each change applied at both levels: Seal and crystal HP barely move Tepest (the 3d6 stake overkills 6-HP seals); a later fire helps Thun climbing, weaker poppets help the no-Thun party. 1,000 fights, wins before -> after: Barovia Thun climbs L5 80 -> 78, L6 75 -> 70; no Thun L5 87 -> 83, L6 78 -> 72. Tepest Thun climbs L6 81 -> 88, L7 76 -> 87; no Thun L6 78 -> 90, L7 70 -> 82. Tried: Barovia crystal 16 (L5 / L6, Thun 77 / 68, no Thun 81 / 69), 18, seal 7-8; Tepest seal 4-5, crystal 4-6, seal AC 8-10 (each +1-3), fire from round 7 alone (Thun +8, no Thun -4), poppets 16 HP or new every 6th round (no Thun up, Thun down), fire from round 7 with poppets 16 (+4 to +9) or 12 (+8 to +16).


**Test: the cage goes for the stake holder once the crystal is exposed (Joseph's idea, 2026-12-06; not adopted, option removed).** 1,000 fights, wins L6 / L7: Thun climbs as now 81 / 87, no cage 70 / 80, grabbing the holder anywhere once every seal is broken (usual cage before) 66 / 76, and no cage before then 55 / 68; no Thun as now 78 / 82, no cage 86 / 98, holder grabs 45 / 51 or 44 / 53 (losses mostly timeouts). The cage helps Thun: a freed prisoner comes out on the golem's chest, a free climb. Joseph: the golem already uses its cage, so leave it as it is.

**Stats sheet and doc sync (Joseph, 2026-12-06).** `stats_sheet.py` writes STATS.md (every golem by level, numbers from the golem files, win rates from fresh runs); new scenario barovia_no_thun (Nokka flies and fires, like tepest_no_thun). The Golem and First Smash docs were updated to the sim's adopted numbers the same day.

**Mordent smash, first build (Joseph asked for the mist fight, 2026-12-06).** `lib/configs/fights/golem_mordent.defaults.json` from The Golem doc (five seals, crystal 24, stagger 45, swat DC 16, palm throw DC 16, the mist mutation) plus my picks (climb DC 15, swat +8 4d4 + 4, seal AC 12); scenarios mordent_thun_climbs and mordent_no_thun, G'Norma carrying belladonna. 400-500 fights, wins L7 / L8: no belladonna, Thun climbs 0 / 2, no Thun 19 / 19 (all timeouts: ghostly halves every hit); belladonna anywhere 94 / 96, no Thun 100 / 100; belladonna only on a climber (Thun) 92 / 94, no Thun 21 / 20; no wind or no toss changes little (belladonna makes the toss pointless). Six seals (knee) 88 / 93, no Thun 99 / 100; with seal and crystal AC 16 87 / 93, no Thun 91 / 94. No retreats, wipes or deaths in any belladonna run: the golem's attacks (still the first smash's broadsword and bolt) don't threaten a level-7 party; a 4d8 + 6 broadsword at +9 barely changes it. Awaiting Joseph: belladonna's rules and the golem's offense at Mordent.

**Mordent offense tests (2026-12-06; Joseph: belladonna may be required to win; something should make flying dangerous once the golem is solid; size multiplier after the first golem).** The sim already scales the swat (2d4 Barovia, 4d4 Tepest and Mordent) and the Sweep (2d8 first smash, 4d8 later); the broadsword (2d8 + 4) and bolt (2d6) were never scaled. Broadsword 4d8 + 4 on every golem (500 fights): every win rate within 2 points, because the sword rarely has its target (the top seal damage dealer: a climber or the flying shooter) in reach. Mordent, 400 fights, wins L7 / L8 (Thun climbs; no Thun): the golem walks 96 / 97; 100 / 100. Walks + sword +9 4d8 + 4: 92 / 95; 96 / 96. Walks + sword + solid gusts 5d6 (new test option `solid_gusts`: while belladonna keeps it solid, flyers save at disadvantage each round or are slammed and knocked prone): 92 / 95; 72 / 78. Sweep 6d8 / 6d10: 94 / 96; 100 / 100. Wind 3d6 + chains 3 × 2d8 + gusts 5d6: 86 / 90; 88 / 94. No run produces retreats or deaths above 2%: the losses are timeouts. Flyers hold chains (a bonus action) and so ignore the wind.

**Sword targeting and flyers (Joseph, 2026-12-06).** The sword goes for whoever is hurting the seals and crystal most; if it can't reach them (and has no bolt), whoever did the most damage (to anything) plus healing since its last turn. A flyer is always in reach (no flying under the ceiling). 1,000 fights, wins before -> after: Thun climbs unchanged (Barovia 77 / 75, Tepest 81 / 87); no Thun (Nokka flies and fires) Barovia L5 81 -> 60, L6 78 -> 62, Tepest L6 78 -> 54, L7 82 -> 66 (losses mostly timeouts, some wipes); Mordent no Thun 99 / 100 (its sword is too weak to matter). Mordent, 500 fights, L7 / L8: sword +9 4d8 + 4: Thun 92 / 93, no Thun 97 / 98; +10 6d8 + 6: 86 / 89, 89 / 93; with solid gusts 5d6: 86 / 89, 65 / 67.

**Two-handed sword, drifters in the storm, and size (Joseph, 2026-12-06).** New stat `broadsword_two_handed` (dice once the palm seal is broken; Joseph: it strikes two-handed unless the palm seal holds it). New mist option `wind_blows_drifters` (dice): anyone drifting through the storm (flying down, Feather Fall, Slow Fall) is slammed across the cavern instead (that damage, prone, out of reach); flyers can't hold chains and save against the wind at disadvantage. Both off in the golem files until Joseph confirms. 500 fights, wins (as now -> broadsword 4d8, 4d10 two-handed -> + stake 4d6 -> + drifters 2d6): Barovia Thun L5 77 / 76 / 76, L6 78 / 76 / 76; no Thun L5 59 / 36 / 42 (wipes 13 -> 30%), L6 64 / 40 / 42; Tepest Thun L6 80 / 80 / 80, L7 87 / 86 / 86; no Thun L6 56 / 45 / 50, L7 64 / 52 / 59; Mordent Thun L7 94 / 94 / 93 / 94, L8 96 / 94 / 95 / 95; no Thun L7 99 / 97 / 100 / 99, L8 100 / 98 / 100 / 99.

- 2026-12-06 (Joseph): the ×4 broadsword is on at Barovia, Tepest and Mordent: 4d8 + 4, 4d10 two-handed once the palm seal is gone (stats `broadsword_two_handed`). Two-handed dice barely matter (3d10 or no bump: ±3 points), so it stays the 5e versatile 4d10. No-Thun fights fell to Barovia 36/40, Tepest 45/52; retuned with the shooter-only levers: Barovia seal AC 16 → 10 (no Thun 69/74, wipes 17/12%; Thun 76/76 unchanged), Tepest seal AC 10 and stake 4d6 (no Thun 58/63, mostly timeouts; Thun 82/87). Stake dice and AC plateau there.
- Mist (Joseph): `cold` (dice at round start to every conscious character, Con half, cold resistance halves) and `obscure_seals` (ground attacks on seals/crystal at disadvantage; `true` also makes climbers find each seal with Perception as a bonus action, failure costs the action, the wind hides them again; `"ground"` = ground only). `damp_healing` (fraction) and `damp_save` (healer's save for full healing): "reverse turning" test. Mordent now cold 2d6 + obscured from the ground: Thun 45/56, no Thun 49/56 (mostly timeouts). Cold breaks concentration (Haste), hurting Thun's climb more than the ground. Heal half alone does nothing (no damage to heal); with cold 2d6 it turns timeouts into retreats. Best found (not adopted): heal half + 4 seals (no chest) + crystal 8 + stagger 35: Thun 69/81, no Thun 75/87, losses mostly retreats, about 8 rounds. Full obscuring (climbers too) with cold 1d6: Thun 29/31.
- 2026-12-06 (Joseph): ×4 sword only from Mordent; Barovia and Tepest get ×3 (3d8 + 4, 3d10 two-handed). Barovia seal AC 12 (no Thun 70/78, Thun 77/77; AC 10 gave 76/82, 16 gave 44/51). Tepest keeps seal AC 10 + stake 4d6 (no Thun 58/69, Thun 80/88). Mist `climber_chains` (Joseph): chains hang from the golem, climbers have advantage on the wind's save and the toss hold check; on at Mordent: Thun 51/62 (from 45/55), no Thun unchanged 48/55. With heal half + 4 seals + crystal 8 + stagger 35 (not adopted): Thun 74/84, no Thun 75/87.
- Why Mordent climbing is weak (2026-12-06): the 2d6 cold. Per fight Thun drops 2.0 times (0.3 without it) and falls 6.2 times (3.1); concentration on Enhance Ability and Heroism breaks far more. Removing toss, wind or obscuring changes little; removing cold gives 93%. Test option `cold_spares_climbers` (climbers on the golem sheltered from the mist): Thun 73/80, no Thun 48/55; + crystal 16: Thun 78/84, no Thun 63/72 (losses mostly timeouts, deaths ~1%); + seal AC 10 and stake 4d6 as well: Thun 78/84, no Thun 84/90 (ground catches up). Not adopted.
- 2026-12-06 adopted (Joseph): the storm blows out from the crystal on the sword's tip, so the cold and the wind miss climbers until they're at the crystal (Blade zone) (`from_crystal`; replaces the test option cold_spares_climbers). Mordent: Thun 73/80, no Thun 48/55. With crystal 16: Thun 78/85, no Thun 63/72; adding heal half: Thun 72/82, no Thun 43/55 (more retreats).
- Mordent visibility tests (2026-12-06): seals and crystal visible: Thun 75/81, no Thun 81/89 (+crystal 16: 79/86, 90/95). Weaker cold (1d10 / 2d4): ground +5 only, Thun +6. New option `obscure_crystal` (default true): crystal visible, seals hidden: Thun 74/81, no Thun 64/74; with crystal 20: 77/84, 70/79; crystal 16: 79/86, 75/84.
- 2026-12-06 adopted (Joseph): Mordent crystal visible from the ground (seals still hidden), crystal 20: Thun 77/84, no Thun 70/79.
- 2026-12-06 (Joseph): Barovia and Tepest back to the first smash's sword (2d8 + 4), seal AC (16 / 12) and stake (3d6); ×4 sword only at Mordent. Mist `from_crystal: "cold"` shelters climbers from the cold only: Thun -2 to -4. Falling climbers are still caught by `wind_blows_drifters` (a faller has left the golem); at Mordent (off) drifters 2d6: Thun 79/85, no Thun 56/64 (from 70/79; Nokka flies).
- 2026-12-06 adopted (Joseph: no-Thun fix back, tuned): Barovia seal AC 15 (14 at L5): Thun 77/75, no Thun 76/74 (1,000 fights); Tepest seal AC 10 + stake 4d6: Thun 83/88, no Thun 66/74 (stake and AC plateau; poppet respawn every 5 overshoots to 90). Mordent: drifters on (2d6) with seal AC 10 to hold difficulty: Thun 79/86, no Thun 70/75 (was 77/84, 70/79).
- 2026-12-06 (Joseph): Barovia and Tepest back as they were (seal AC 16 / 12, stake 3d6); the sword's targeting rule is now rule `sword_hunts` (flyers always in reach, fallback by damage plus healing), on only at Mordent. Barovia Thun 77/75, no Thun 81/78; Tepest Thun 81/87, no Thun 78/82 (1,000 fights). Mordent drifters 1d6 instead of 2d6: within 2 points (the slam, prone and out of reach matter, not the damage); with seal AC 12 back it costs no-Thun 10-12.

**Heart smash (2026-12-06, Joseph: make the Heart golem).** `lib/configs/fights/golem_heart.defaults.json` from The Golem doc (six coverings, two climber turns each, crystal 30, stagger 55, DC 17, zap DC 17, escalation and burning blade) plus my picks: climb DC 16, swat +10 for 4d4 + 10 (the doc's 4d4 + Strength), the ×4 sword twice a turn (new stat `broadsword_attacks`; the doc: "several attacks a turn"), no stake (the doc's Heart row has no stake ritual), sword_hunts off. Fix: the Heart's fire now rides on the two-handed sword too. New heart option `insert_bonus` (set the piece as a bonus action right after ripping the covering). Scenarios heart_thun_climbs, heart_no_thun (Nokka works the coverings, flying; he fails the landing checks). Results (300-400 fights, L8/L9): as written Thun 1/13% (98/87% timeouts: twelve climber turns of covering work plus the climb); no Thun 0/0 (coverings need hands; Blaze climbing 3/5%). One turn a covering: 95/99. Bonus-action insert: 95/99, 7-8 rounds. Two turns with 4 coverings: 78/96; 3: 89/99. 5 coverings at L9: 91. Sword +10 for 4d8 + 10: 4 coverings 68/94, 5 coverings 35/88. Retreats and deaths stay under 5% in every version: the Heart golem's offense doesn't threaten a level-8/9 party with Thun climbing.
- Heart options (Joseph 2026-12-06): `insert_bonus` adopted (heart.json; Thun 95/99, 7-8 rounds, no danger). New tests: `climber_only: false` (from the ground any hit rips a covering or sends a piece up, one step a character a turn; ground_high_damage doesn't apply to steps), `ground_steps_per_round` (team cap), `backlash` (nth piece deals n dice to `backlash_to` "setter" or "party"), `legendary_per_piece` (pool + int(n × it)). Results 500 fights, Thun L8/L9 | no Thun L8/L9: Joseph's package (ground sockets, 1d8 setter backlash, +1 legendary per piece) 84/96 | 1/12 (no Thun retreats 97/74%); backlash to the party 3/11 | 0/1 (wipes 64-73%); +1 legendary per 2 pieces 93/99 | 31/60; plus team cap 2 steps 94/99 | 23/49. Thun fights end in 4-5 rounds once the ground team works sockets; stagger never happens (nobody hits the body).
- Heart (Joseph 2026-12-06): +1 legendary per 2 pieces; coverings have HP against ground fire only (`covering_hp`; a climber still rips one in a turn), the crystal soaks part of ground damage to a covering (`crystal_absorbs` 0.5, crystal kept at 1+ until the pieces are in), backlash (1d8 a piece, setter only) heals the crystal by half (`backlash_heals`). 400-500 fights, Thun L8/L9 | no Thun L8/L9: covering 10 HP 93/100 | 52/76; 15 HP 91/— | 39/—; 20 HP 86/98 | 19/55; 30 HP 84/98 | 2/14. Thun fights last 5-7 rounds. Crystal HP stops mattering when the ground team works coverings: the soak drains it to 1 (crystal 40 or 50 at L9: no Thun 70 either way).
- Heart flat backlash (Joseph: 4d8 every piece, `backlash_grows: false`), +1 legendary per 2 pieces, ground sockets, 400 fights, Thun L8/L9 | no Thun L8/L9: covering 10 HP 86/99 | 55/83; 15 HP 84/98 | 42/79; 20 HP 86/98 | 24/57. Thun fights 5-7 rounds; Thun at L9 always 98-99%.
- Heart energy climbing (Joseph test 2026-12-06): rule `climb_save` ("con": climb checks are Con saves) with vertical_movement_checkless off. With 4d8 backlash and 10-HP coverings, 400 fights L8/L9: Thun climbs 86/99 → 76/90; Iver climbs (new scenario heart_iver_climbs, Thun on the ground) 86/97 → 89/98; no Thun, nobody climbs 55/83 (unchanged); no Thun, Iver climbs 20/45 (worse than nobody: one shooter fewer, and the climber eats every backlash).
- Joseph 2026-12-06 (D&D Beyond reading): Unarmored Movement (9) doesn't skip climb checks; the monk still rolls, and a miss by 5+ only spends the movement (feature hook no_climb_fall; rule vertical_movement_checkless removed). Heart L9, 400 fights, 4d8/10 HP package: Thun climbs 99 (normal climbing) / 96 (Con saves); Iver 98; no Thun 83. L9 levers with Con-save climbing (Thun | Iver | no Thun): crystal 45 92|93|65; climb DC 18 95|97|83; backlash 6d8 88|93|51; DC 18 + 6d8 84|90|51.
- Heart L9 climber levers (Joseph 2026-12-06: find a lever that hits only climbers, on top of climb DC 18 + crystal 45; Con-save climbing, 4d8 setter backlash, 10-HP coverings, ground sockets, +1 legendary per 2 pieces). 400 fights, wins Thun climbs | Iver climbs | no Thun | Thun and Iver both climb: DC 18 + crystal 45 91 | 92 | 65 | 72; + piece set next turn 92 | 92 | 65 | 70; + swat/shake DC 19 91 | 92 | 65 | 69; + swat 6d4 + 10 90 | 92 | 65 | 72; + shake-off every round 90 | 90 | 65 | 63. Nothing aimed at climbers moves it more than 2 points: the ground team finishes whatever the climber starts, so the climber's worth is ripping coverings fast, and falls only delay that. Two climbers lose 20 points (one shooter fewer, two setters taking backlash; retreats 20%). Iver has no Spider Climb (his spells are Magic Missile, Burning Hands, Feather Fall; as climber his loadout has none to self-cast). Test (scratch only): Iver casts Spider Climb on himself before the fight (concentration): Iver climbs 91 -> 95; he loses it in 70% of fights (once), and rolls half his climbs; both climb 72 -> 77, loses it every fight. Without it Iver falls 3.7 times a fight.
- Heart ground channeling (Joseph test 2026-12-06, heart option `ground_channel`): a ground hit on an open hole starts channeling the piece up (concentration, replaces any other); it lands at the start of the channeler's next turn if held. The backlash comes in two ticks: half the dice as it starts, half when it would land, held or not (each tick can itself break concentration). A hole being channeled into is taken (the channeler and the rest shoot other coverings); a piece whose hole is filled meanwhile goes to another open hole. L9, 400 fights, with Con-save climbing, climb DC 18, crystal 45 (win / retreat / timeout), Thun | Iver | no Thun | both climb: off 91 | 92 | 65 | 72; on 61 | 46 | 18 | 44 (no Thun 63% timeouts); on with DC 16 and crystal 30: 74 | 68 | 24 | 68. Per fight (200, channel on): Thun climbs: 5.0 channels started, 3.0 land, 1.6 fall back, 0.8 drops to 0 from the backlash, Thun sets 2.9; no Thun: 8.9 started, 5.2 land, 3.2 fall back, 1.6 backlash drops.
- Heart pieces carried and gentler backlash (Joseph 2026-12-06: pieces are divided among the party any way; a piece on the ground is one the climber isn't holding). New heart options `climber_pieces` (pieces the climbers carry; the ground team holds the rest; a climber with none left leaves open holes to the ground team, and nobody goes for a hole someone is channeling into) and `backlash_save` (DC of a Con save for half, each tick). All with channeling, Con-save climbing, climb DC 16, crystal 30, L9, 400 fights. Climbers carry 3 (no Thun: ground carries all), Thun | Iver | no Thun | both climb: any piece, 4d8 82 | 68 | 24 | 71; 4d8 75 | 27 | 24 | 63; 4d6 78 | 22 | 36 | 71; 3d8 78 | 22 | 38 | 70; 4d8 Con half (DC 17) 84 | 21 | 30 | 69; 3d8 Con half 78 | 24 | 42 | 73. Split, Thun | Iver | both climb (4d8 / 3d8 Con half): carry 1 74 / 82 | 60 / 69 | 40 / 44; carry 2 77 / 89 | 65 / 78 | 52 / 57; carry 4 67 / 82 | 28 / 41 | 66 / 76. Too many pieces on a climber who keeps falling (Iver) stalls the fight: the ground team runs out and shoots the body while the last piece waits on him (timeouts, 4-5 staggers a fight).
- Heart piece hand-off (Joseph 2026-12-06: pieces can be handed off; from now on only Thun and no Thun). A climber starting a turn on the floor with pieces hands them all to the ground team if it has none; with nobody climbing, the ground team carries every piece. Channeling, Con-save climbing, climb DC 16, crystal 30, 1,000 fights, L9 Thun | no Thun: 4d8, Thun carries 2: 78 | 24; 3d8 Con half (DC 17), carries 1: 80 | 42; carries 2: 88 | 42; carries 3: 87 | 42. L8, 3d8 Con half, carries 2: 57 | 17 (retreats 37 / 65%); with climb DC 15 and crystal 24: 65 | 17.
- Heart without Con-save climbing (Joseph 2026-12-06): channeling, climb DC 16, crystal 30, 3d8 Con half, Thun carries 2, 1,000 fights, Thun | no Thun: L8 Con climbing 57 | 17, Athletics 74 | 17 (retreats 37 -> 22%); L9 88 | 42, Athletics 92 | 42. No Thun doesn't change (nobody climbs). L8 Con climbing: Thun falls 3.6 a fight (L9 1.5: Unarmored Movement), 4.6 turns on the floor, takes 70 sword damage (L9 32), drops 1.9 times (0.7); the party drops 5.9 times (2.8).
- Heart channeled backlash all at once (Joseph 2026-12-06, heart option `channel_split: false`: the whole backlash as the channel starts, one concentration check). Channeling, DC 16, crystal 30, 3d8 Con half, Thun carries 2, 1,000 fights, Thun | no Thun, split -> at once: L8 Con climbing 57 -> 70 | 17 -> 26; Athletics 74 -> 86 | 17 -> 26; L9 Con 88 -> 94 | 42 -> 54; Athletics 92 -> 97 | 42 -> 54.
- Heart: pieces make climbing harder (Joseph 2026-12-06, heart option `dc_per_piece`: +climb DC per piece the climbers carry), with no channeling, 4d8 setter backlash, climb DC 16, crystal 30, 1,000 fights, Thun | no Thun, L8 / L9. Athletics, Thun carries 2: no per-piece DC 93 | 52, 99 | 83; +1/piece carry 1 / 2 / 3: 95 / 93 / 91 at L8, 99 at L9; +2/piece 93, 99; +3/piece 92, 99. Con climbing, carry 2: +1/piece 74, 96; +2/piece 72, 95. With the backlash Con save for half (DC 17), Con climbing: +1/piece 85 | 69, 99 | 90; +2/piece 83 | 69, 98 | 90. The climb DC barely matters to Thun: the ground team sets most pieces, and with Thun on the golem the legendary actions swat him instead of Sweeping the ground team.
- Heart climber pressure (Joseph 2026-12-06). Base: no channeling, 4d8 setter backlash with a DC 17 Con save for half, Con-save climbing DC 16, +1 climb DC per piece carried, Thun carries 2, crystal 30. New heart option `climber_rips` (false: climbers only set pieces; the ground shoots coverings off). 1,000 fights, Thun | no Thun, L8 / L9: base 85 | 69, 99 | 90; swat 6d4 + 10 or 8d4 + 10: no change (±1); climbers only set 75, 96; Sweep whenever it catches 2+ (golem `sweep_if_catches_more_than: 1`) 63, 87; all three 66, 86. No Thun is unchanged by all of them.
- Heart adopted package (Joseph 2026-12-06, `lib/configs/fights/golem_heart.defaults.json`): Con-save climbing DC 16, +1 climb DC per piece carried, Thun carries 2 (handed off as needed), the ground team shoots coverings off (10 HP vs ground fire, crystal soaks half) and channels pieces up: it lands at the start of the sender's next turn and falls back if they're knocked prone (Joseph: no concentration check; the golem swats channelers prone first; the Quake on odd rounds also ruins it); 4d8 setter backlash all as the channel starts, DC 17 Con for half, half heals the crystal; +1 legendary per 2 pieces; it Sweeps whenever it would catch 2+. Concentration channeling and the split backlash removed (Joseph: no concentration check). 1,000 fights, Thun | no Thun: L8 28 | 40 (retreats 66 / 49%), L9 60 | 68. Without channeling: L8 63 | 69, L9 87 | 90. Legendary growth is the big lever: +1 at 4 pieces (0.25) L8 57 | 58, L9 82 | 80; +1 per 3 pieces 48 | 52, 79 | 74; none 87 | 82, 95 | 91. Also tried with +1 per 2: no Sweep rule 52 | 40, 79 | 68; crystal 24 36 | 43, 69 | 70; crystal 36 20 | 36, 52 | 65; 3d8 backlash + crystal 24 50 | 55, 74 | 79.
- Heart final for level 9 (Joseph 2026-12-06: +1 legendary per 3 pieces; find a small lever for 80-90% at L9; the party will be level 9). L9, 1,000 fights, Thun | no Thun with +1 per 3: 79 | 74; crystal 24 83 | 77; backlash 3d8 85 | 81 (adopted); backlash save DC 15 80 | 78; coverings 8 HP 82 | 76; zap DC 16 81 | 76; swat/shake/sweep DC 16 83 | 80. Heart added to stats_sheet.py (STATS.md).
- Brawl after the last seal (Joseph 2026-12-06: a couple more turns of straight fighting once every seal is broken, on every golem; no stake at the Heart, so the climber can't smash; melee fighters must climb to the sword's tip to hit the crystal). New rules `climber_smash` (false at the Heart: climbers attack with their weapons), `melee_climb_to_crystal` (default on; without a stake rule, once every seal is broken a ground character whose melee beats their ranged attack climbs for the crystal), `crystal_after_seals` (the crystal flares to at least this HP when the last seal breaks). Rounds from the last seal to the win (median, 300 fights): first smash 2-3, Barovia 2-3, Mordent 2-3, Tepest 1, Heart 0. First smash with melee climbing: Thun 83 (85), nobody climbs 27 (14). Heart without the smash: Thun 91 -> 98, because Thun's punches carry Stunning Strike (3.4 stuns a fight; the golem then can't take legendary actions: 1.3 Sweeps a fight instead of 3.9). Heart flare 30: Thun 97, no Thun 59 (2 rounds); 40: 96, 45 (3 rounds). Tepest crystal 12 / 16 / 20 (now 8): L6 Thun 72 / 68 / 64, no Thun 75 / 68 / 60; L7 Thun 83 / 80 / 77, no Thun 77 / 68 / 60; median rounds after 2 from crystal 12 (Thun L7 at 12: 1).
- Stunning Strike and the blade (Joseph 2026-12-06): Stunning Strike works only on a hit on the golem's body once every seal is broken (punching a seal, covering or the crystal never stuns); the save to hold on to the swinging blade is at disadvantage (all golems). Every golem's win rates unchanged (±2) except the Heart: Thun 97 -> 89, no Thun 81 (300 fights). Heart brawl: crystal flare 20 / 25 / 30: Thun 88 / 86 / 84, no Thun 73 / 65 / 59; flare 30 + backlash 2d8 83 | 65; flare 25 + 2d8 84 | 72; flare 30 + coverings 6 HP 87 | 74; flare 25 + coverings 6 HP 87 | 77 (adopted: no Thun 2 rounds after the last piece, Thun 1); + backlash 2d8 93 | 81. STATS (1,000 fights): Thun 88, no Thun 77. Tepest crystal 10: L6 78 | 79, L7 87 | 80 (still ~1 round after); 12 + poppets 18 at L6 71 | 74; 12 + fire from round 6 at L6 80 | 70. Tepest left at crystal 8 pending Joseph.
- Tepest crystal 8 -> 12 (Joseph 2026-12-07: a couple of rounds of brawl after the last seal; he accepts the lower win rates). STATS (1,000 fights): L6 Thun 72, no Thun 70; L7 81, 76. The Golem doc's table updated (crystal 12, total 30 or 36).
- Heart Legendary Resistance (Joseph test 2026-12-12; new stat `legendary_resistance`: uses a fight, spent on a failed save against Stunning Strike, Slow, or a damage spell aimed at the crystal). 1,000 fights, Thun | no Thun, median rounds after the last piece: none 88 | 77 (1 | 2); LR 1 85 | 71 (2 | 2); LR 2 83 | 68; LR 3 82 | 67 (2 | 3); LR 1 + flare 20 85 | 75; LR 3 + flare 20 83 | 73; LR 3 + flare 15 83 | 76 (2 | 2). Not adopted yet.
- Heart adopted (Joseph 2026-12-12): Legendary Resistance 3/day and crystal flare 15. STATS (1,000 fights): Thun 84, no Thun 76. The Golem doc updated.
