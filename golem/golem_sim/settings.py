"""Constants and defaults. The DEFAULT_* dicts are the golem's shared rules, the same in every fight
(Joseph: fights stay as similar as possible). Each stage file (golems/*.json) adds its own numbers and
mechanics; a scenario can override anything.
Rules and their sources: RULES.md. What each setting means: CONFIG.md."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
import statblock
SB = statblock.load(Path(__file__).resolve().parents[2] / "lib" / "monsters" / "crystal_golem_first_smash.json")

# ---------- the golem's body ----------
ZONES = ["Legs", "Torso", "Shoulders", "Palm", "Blade", "Head"]  # climbing zones (RULES §0 Q1, TG zone table)
PARENT = {"Legs": None, "Torso": "Legs", "Shoulders": "Torso", "Head": "Shoulders", "Palm": "Shoulders", "Blade": "Palm"}
HEIGHT = {"Head": 35, "Legs": 10, "Torso": 20, "Shoulders": 30, "Palm": 25, "Blade": 30}  # feet (Q6)
CATCH = {"Head": ["Shoulders", "Torso", "Legs"], "Blade": ["Legs"], "Palm": ["Legs"],   # J: no falling across the body
         "Shoulders": ["Torso", "Legs"], "Torso": ["Legs"], "Legs": []}
SEAL_ZONE = {"knee": "Legs", "shoulder": "Shoulders", "palm": "Palm", "forehead": "Head",
             "back": "Torso", "chest": "Torso"}   # lower back and chest share the torso zone
HIGH = ("shoulder", "palm", "forehead", "back", "chest", "crystal")   # out of melee reach from the ground
HIDDEN_FROM_COVER = ("back",)     # the golem's body blocks the shot from under the ceiling (Joseph)
BB_TRIGGERS = ("crystal", "palm", "knee", "body")   # parts that move willingly: swing, swat, walking (Joseph)
STAGGER = 15

# ---------- the golem's numbers (stage "stats"); the first smash's come from its stat block in lib/ ----------
DEFAULT_STATS = {
    "dc": SB["save_dc"],                    # shake-off, swat, sweep, quake
    "shake_dc": None,             # the shake-off's own DC (None = dc)
    "swat_dc": None,              # the swat's knock-off DC (None = dc)
    "climb_dc": 12,               # getting on, moving zones, catching a lower zone
    "body_ac": SB["ac"], "seal_ac": 16, "crystal_ac": 14,
    "initiative": statblock.save(SB, "dex"), "legendary_pool": SB["legendary"]["count"],
    "broadsword": statblock.weapon(SB, "Broadsword"),
    "broadsword_attacks": 1,      # sword attacks a turn (the Heart golem makes several: the doc)
    "broadsword_two_handed": None,  # dice once the palm seal is broken (None = the same)
    "bolt": statblock.weapon(SB, "Crystal Bolt"),   # null = no Crystal Bolt
    "bolt_after_seals": True,     # the bolt only fires once every seal is broken (all but the first fight)
    "swat": {"hit": 6, "dice": "1d4", "bonus": 4},
    "sweep_dice": "2d8", "sweep_dice_two_handed": "2d10",
    "palm_crush": "1d6",
    "palm_throw": None,           # dice when it throws a climber off the palm (Dex save for half, lands on feet)
    "palm_grabs": False,          # Tepest on: the palm crushes and holds a climber (restrained), and throws them
                                  # on its next turn unless they break free (The Golem doc)
    "palm_throw_dc": None,        # that save's DC (None = the golem's usual DC)
    "swat_cant_reach": ["shoulder", "back"],   # seal spots the free hand can't reach (Joseph)
    "con_save": statblock.save(SB, "con"),               # vs Stunning Strike (CON 20)
    "legendary_resistance": 0,    # Joseph (test): failed saves it turns into successes a fight (stuns, Slow, spells at the crystal)
    "dex_save": statblock.save(SB, "dex"),              # vs Searing Arc Strike (DEX 6)
    "wis_save": statblock.save(SB, "wis"),              # vs Slow (WIS 7)
}

# ---------- per-character strategy (scenario "strategies") ----------
DEFAULT_STRATEGY = {
    "role": "seals",              # climb / seals / body / support / spot (a flyer marks seals in the blood)
    "area": "open",               # where they are ("air": a flyer hovering, out of sword reach, sweeps and floor fire): "golem" (climbing it; same as role "climb"), "sword" (on the ground
                                  # in its reach), "open" (on the ground out of reach), "ceiling" (under cover)
    "shares_area": [],            # up to four other characters standing with them (in the same area)
    "tactics": None,              # e.g. ["heal", "support", "debuff", "attack"]: spell loadout and turn order
    "heal_with": ["potion", "healing_word", "cure_wounds", "lay_on_hands"],   # heal_low's sources, first usable wins
    "climber_attack": "smash",    # smash / weapon
    "poppet": "ignore",           # a climber's own poppet beside them: ignore / strike / strike_first (only the first
                                  # time it reaches them) / shove / shove_first (throw it off the golem: Athletics contest)
    "palm": "hop",                # hop: climb back off the palm after smashing it; stay
    "swat_jump": True,
    "ki_dash": True,
    "seal_order": "nearest_down", # nearest_down / highest_first / a list of seal names
    "heal_at": 9,                 # HP at or below which they count as wounded when they have no cover_at (Joseph)
    "cover_at": None,             # HP at or below which a ground character ducks under the ceiling
    "booming_blade": False,       # True / "smart" / "smash" (Thun)
    "stake": False,               # starts with the stake (else the first climbers in party order do)
    "stake_backup": False,        # a ground character who picks up a dropped stake and starts climbing
    "stake_pickup": "climb",      # ...or "ground": keeps fighting from below with it (needs rule stake_ground_dice)
    "stake_focus": False,         # a stake holder on the ground only stands and attacks (no spells): its poppet or the cage when they call, else fires
    "belladonna": False,          # carries belladonna (mist)
    "hold_chain": True,           # holds a mist chain when there are some
    "checkless_climb": False,     # this character climbs between zones with no checks (testing)
    "stunning_strike": True,      # monk: spend ki to stun the golem after a melee hit on it
    "sun_bolt_bonus": True,       # Sun Soul: 1 ki for two more Sun Bolts after attacking with one
    "searing_arc_strike": False,  # Sun Soul (6): 2 ki, Burning Hands at the golem's body after a ground attack
    "stillness_of_mind": True,    # monk: use the action to end being frightened
    "countercharm": True,         # bard: use the action to steady frightened allies
    "sacred_weapon": True,        # Devotion: Channel Divinity (the action) for +Cha to weapon attacks
    "vow_of_enmity": True,        # Vengeance: Channel Divinity (bonus action) for advantage on the golem
    "hunters_mark": True,         # Vengeance: Hunter's Mark (bonus action, a slot, concentration)
    "cutting_words": True,        # Lore: spend Bardic Inspiration to turn aside the golem's hits
    "cannon": "ballista",         # Artillerist: "ballista", "protector", or null (don't build one)
    "steel_defender": True,       # Battle Smith: command the defender (bonus action) and let it deflect
    "arcane_jolt": True,          # Battle Smith (9): +2d6 force on a hit, Int-mod times a day
    "shield": True,               # cast Shield (reaction) when it would turn a hit
}

# ---------- golem tactics (stage or scenario "golem") ----------
DEFAULT_GOLEM = {
    "max_swats_per_round": 3,
    "sweep_if_bunched": True,
    "sweep_if_palm": True,
    "swat_after_palm": False,
    "crush_after_palm": False,
    "moves": False,               # walks up to 20 ft to reach "far" characters (Q8)
    "sweep_every_turn_after_palm": False,
    "sweep_if_catches_more_than": None,  # e.g. 3: sweep whenever it would catch 4+
    "spread_cone_chance": 0.5,    # chance each spread-out ground character is in the cone
    "no_sweep_while_climbing": False,
    "swat_damage": True,          # False: a swat only risks knocking the climber off
    "target": "damage",           # "casters": concentrating casters first, then anyone casting;
                                  # "helpless": a stuck or prone character in reach first (advantage)
}

# ---------- rules switches (stage or scenario "rules") ----------
DEFAULT_RULES = {
    "max_rounds": 12,             # past this, a loss: a "timeout" (Joseph: a fight this long means the GM lost)
    "allow_flurry_on_seals": False,
    "potions_each": 1,            # potions of healing, 2d4+2, an action to drink or give
    "ground_high_damage": 0.5,    # multiplier on ground damage to high seals and the crystal
    "smash_dice": "4d4",
    "melee_climb_to_crystal": True,  # Joseph: once every seal is broken, melee fighters climb to the sword's tip for the
                                  # crystal (without a stake rule; with one, only the stake hurts it)
    "crystal_after_seals": None,  # Joseph: once every seal is broken the crystal has at least this many HP (a brawl to end)
    "climber_smash": True,        # climbers smash two-handed (Joseph: not at the Heart, which has no stake to smash with)
    "seal_hp": 18, "crystal_hp": 25,
    "seals": ["knee", "shoulder", "palm"],   # any of SEAL_ZONE's keys; or by party level {"6": [...], "7": [...]}
    "stagger_threshold": STAGGER,
    "stagger_vulnerable": True,   # while staggered, seals and crystal take double damage
    "stagger_loses_action": True, # a stagger costs it its next action
    "post_break_shake": True,     # a broken seal tries to shake the climber off
    "shake_off_every": 2,         # 2 = shake-off only on even rounds
    "climb_full_speed": True,     # the armor's handholds: climb at full speed
    "cover_shoots_high": True,    # covered characters may shoot high targets at disadvantage
    "faerie_fire_one_target": True,  # lights one seal, the crystal or the body (Joseph)
    "retreat_heals_left": "fewer_than_down",   # ...and the party has this many heals left or fewer (None: none at all, Joseph;
                                  # "fewer_than_down": fewer heals than characters down). Downed characters' spells
                                  # and Lay on Hands don't count; potions do (an ally can pour them)
    "retreat_when_down": 1,       # the party retreats (a loss) once this many are down or dead (Joseph: any number,
                                  # as long as the heals left can't cover them; see retreat_heals_left). None: never
    "regen_from_round": 13,       # from this round, damaged unbroken seals (and the crystal) heal
    "regen_per_round": 8,         # ...this much at the start of each golem turn
    # the charged stake (every fight after the first): only a climber's smash with it hurts seals and crystal
    "stake": True,
    "flyers_fly_to_seals": True,  # a flyer crosses zones with no climb checks and makes one to land on the seal (the
                                  # golem dodges); still shaken or swatted off (Joseph)
    "flyer_miss_falls": True,     # a flyer who misses a landing by 5+ falls (flutters to the floor); False: just hovers
    "climb_save": None,           # e.g. "con": climb checks are saves of this kind (the Heart golem's energy, Joseph)
    "stun_stops_shake_off": True, # a stunned golem doesn't shake off climbers either
    "auto_loadout": True,         # from level 3, casters' spells come from their tactics (spellbook.py)
    "prebuff": True,              # Aid and Longstrider are cast before the fight (from level 3)
    "inspiration": "climb",       # (Joseph: they always have it) 2014 Inspiration, one each: spent on the first "death" save, or by a climber on
                                  # the first "climb" save (shake-off, knock-off; else a death save). None: no one has it
    "keep_heal_slot": False,      # healers keep their last spell slot for healing
    "stakes": 1,                  # how many stakes the party has (Joseph: 1; more for testing)
    "stake_drops_when_down": True,  # a carrier who drops to 0 HP lets it fall to the ground
    "stake_fire": True,           # (Joseph, every golem with the stake) a holder off the golem fires it at a seal or the
                                  # crystal: one attack roll a turn (no Extra Attack), for stake_ground_dice
    "sword_hunts": False,         # Joseph (Mordent): a flyer is always in the sword's reach; if it can't reach the
                                  # top threat, it swings at whoever did the most damage plus healing since its last turn
    "stake_ground_dice": "3d6",   # what a fired stake does instead of their damage (a totem, Joseph); not halved
}


def lineage(z):
    # zone name (or None = ground) -> [None, "Legs", ..., z]
    return [None] if z is None else lineage(PARENT[z]) + [z]


def route(a, b):
    # zone indices (None = ground) -> list of zone indices to step through, ending at b
    la = lineage(None if a is None else ZONES[a])
    lb = lineage(None if b is None else ZONES[b])
    i = 0
    while i < min(len(la), len(lb)) and la[i] == lb[i]:
        i += 1
    steps = la[i - 1:-1][::-1] + lb[i:]                 # up to the common zone, then down to b
    return [None if z is None else ZONES.index(z) for z in steps]


def load_stage(name):
    # stage name -> its settings from golems/<name>.json ({} for none). A stage can say
    # "extends": "<other stage>" to start from that one and change only what it lists.
    if not name:
        return {}
    stage = json.loads((Path(__file__).parent.parent / "golems" / f"{name}.json").read_text())
    if "extends" not in stage:
        return stage
    parent = load_stage(stage["extends"])
    merged = {**parent, **{k: v for k, v in stage.items()
                           if k not in ("stats", "golem", "rules", "mutation_settings", "strategies")}}
    for k in ("stats", "golem", "rules", "mutation_settings"):
        merged[k] = {**parent.get(k, {}), **stage.get(k, {})}
    ps, cs = parent.get("strategies", {}), stage.get("strategies", {})   # per character
    merged["strategies"] = {n: {**ps.get(n, {}), **cs.get(n, {})} for n in {*ps, *cs}}
    return merged


def at_level(stage, level):
    # a stage's "by_level": {"5": {"rules": {...}, "mutation_settings": {...}}} changes it at that party level only
    over = stage.get("by_level", {}).get(str(level), {})
    stage = {**stage}
    for k in ("stats", "golem", "rules"):
        stage[k] = {**stage.get(k, {}), **over.get(k, {})}
    ms, mo = stage.get("mutation_settings", {}), over.get("mutation_settings", {})
    stage["mutation_settings"] = {m: {**ms.get(m, {}), **mo.get(m, {})} for m in {*ms, *mo}}
    return stage
