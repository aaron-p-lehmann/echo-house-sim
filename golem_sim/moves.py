"""What a character does on their turn: an ordered list of moves (RULES.md section 18).

Each turn the character goes down their list. A move that doesn't apply right now is skipped; a bonus-action or
free move (ducking, Healing Word, Bardic Inspiration) happens and the list goes on; the first move that takes
the action ends the turn. A role is a ready-made list (ROLES); a scenario or stage can give anyone their own:

    "strategies": {"G'Norma": {"moves": ["stand", "quick_heal", "faerie_fire", "inspire", "attack"]}}

Each move's own numbers are strategy settings (cover_at, heal_at, heal_with, ...; CONFIG.md).
Every move is a function (fight, pc) -> True if it took the action.
"""
from .dice import roll
from .spellbook import ROLE_TACTICS


def duck(f, pc):
    # free: duck under the ceiling at cover_at HP or below, come back out once healed above it
    if pc.s["cover_at"] is not None and pc.zone is None:
        hide = pc.hp <= pc.s["cover_at"]
        if hide != pc.covered:
            pc.covered = hide
            pc.near = not hide and pc.s["area"] == "sword"
            f.log(f"  {pc.name} {'takes cover under the ceiling' if hide else 'comes out from cover'}")
    return False


def stand(f, pc):
    # free: stand up from prone
    if pc.prone:
        pc.prone = False
        f.log(f"  {pc.name} stands up")
    return False


def class_action(f, pc):
    # a class feature that takes the action when it's needed (Countercharm)
    return f.first(pc, "ground_action")


def take_stake(f, pc):
    # action: a stake_backup character picks up a dropped stake and becomes a climber
    if f.rules["stake"] and f.stake_on_ground and pc.s["stake_backup"]:
        f.stake_on_ground -= 1
        pc.has_stake, pc.s["role"], pc.near, pc.covered = True, "climb", True, False
        f.log(f"  {pc.name} picks up the stake and heads for the golem")
        return True
    return False


def wounded(p):
    # at or below the HP that sends them under the ceiling (cover_at), else heal_at HP (Joseph: 9); downed counts
    line = p.s["cover_at"] if p.s["cover_at"] is not None else p.s["heal_at"]
    return not p.dead and p.hp <= line


def distance(f, a, b):
    # how far b is from a, roughly: themselves, standing together, the same spot, elsewhere on the floor;
    # on the golem, by zones of climbing
    if a is b:
        return 0
    if a.zone is not None and b.zone is not None:
        from .settings import route
        return len(route(a.zone, b.zone))
    if f.together(a, b):
        return 1
    return 2 if f.spot(a) == f.spot(b) else 3


# heal sources -> None if pc can't use it; True if it took the action; False if it took the bonus action
def by_potion(f, pc, who):
    # a downed ally's own potion first (Joseph), else the healer's
    if not reach(f, pc, who):
        return None
    if who is not pc and not who.up and who.potions:
        who.potions -= 1
        f.heal(pc, who, roll(f.rng, "2d4+2"), f"{who.name}'s own potion of healing")
        return True
    if not pc.potions:
        return None
    f.drink(pc, None if who is pc else who)
    return True


HEAL_SPELLS = ("healing_word", "cure_wounds", "mass_cure_wounds", "mass_healing_word", "aura_of_vitality")


def can_heal(pc):
    # does pc carry a way to heal: a potion, a healing spell and a slot for it, Lay on Hands?
    spells = pc.d.get("spells", [])
    return pc.up and (pc.potions > 0 or ("lay_on_hands" in spells and pc.loh > 0)
                      or (pc.slots > 0 and any(s in spells for s in HEAL_SPELLS)))


def downed_on_ground(f):
    return [p for p in f.pcs if not p.dead and not p.up and p.zone is None]


def heals_left(f):
    # rough count of heals the party still has: potions (the downed's too), healers' slots, Lay on Hands
    n = sum(p.potions for p in f.pcs if not p.dead)
    for p in f.pcs:
        if p.up and p.slots and any(s in p.d.get("spells", []) for s in HEAL_SPELLS):
            n += p.slots
        if p.up and "lay_on_hands" in p.d.get("spells", []) and p.loh > 0:
            n += 1
    return n


def rescue_possible(f):
    # can anyone still bring a downed ally back? (their own heals, or a downed ally's potion)
    return any(can_heal(p) for p in f.pcs) or (any(p.up for p in f.pcs)
                                              and any(p.potions for p in downed_on_ground(f)))


def rescue(f, pc):
    # a climber climbs down to save a downed friend when nobody on the ground can (Joseph)
    down = downed_on_ground(f)
    ground_healers = [p for p in f.ground() if can_heal(p)]
    if pc.zone is None or not down or ground_healers:
        return False
    if not (can_heal(pc) or any(p.potions for p in down)):
        return False
    f.log(f"  {pc.name} climbs down to help {down[0].name}")
    f.climber_turn(pc, descend=True)
    return True


def by_healing_word(f, pc, who):
    if "healing_word" not in pc.d.get("spells", []) or not pc.slots or f.bonus_used or not f.can_cast(pc):
        return None
    pc.spend_slot()
    f.spoke(pc)
    f.bonus_used = True
    f.heal(pc, who, roll(f.rng, "1d4") + pc.d["spell_mod"], "Healing Word")
    return False


def by_cure_wounds(f, pc, who):
    # upcast to the lowest slot whose average heal covers what's missing (else the highest left)
    if "cure_wounds" not in pc.d.get("spells", []) or not pc.slots or not reach(f, pc, who) or not f.can_cast(pc):
        return None
    f.spoke(pc)
    missing = who.max_hp - who.hp
    levels = sorted(k for k, v in pc.slot_levels.items() if v > 0)
    lvl = next((L for L in levels if 4.5 * L + pc.d["spell_mod"] >= missing), levels[-1])
    pc.spend_slot(lvl)
    f.heal(pc, who, roll(f.rng, f"{lvl}d8") + pc.d["spell_mod"], "Cure Wounds" + (f" (level {lvl})" if lvl > 1 else ""))
    return True


def by_lay_on_hands(f, pc, who):
    if "lay_on_hands" not in pc.d.get("spells", []) or not pc.loh or not reach(f, pc, who):
        return None
    amt = min(pc.loh, who.max_hp - who.hp)
    pc.loh -= amt
    f.heal(pc, who, amt, "Lay on Hands")
    if pc.d.get("lay_on_hands_action"):
        return True                                        # 2014: the action
    f.bonus_used = True
    return False


HEALS = {"potion": by_potion, "healing_word": by_healing_word, "cure_wounds": by_cure_wounds,
         "lay_on_hands": by_lay_on_hands}


def reach(f, pc, who):
    # can pc touch who this turn? Stuck in the blood (restrained), only someone standing with them (Joseph)
    return who is pc or not pc.restrained or f.together(pc, who)


def clump(f, ground):
    # the biggest set of wounded standing together (shares_area): what a 30-ft sphere can catch
    groups = [[p] + [q for q in ground if q is not p and f.together(p, q)] for p in ground]
    return max(groups, key=lambda g: (len(g), -sum(p.hp for p in g)), default=[])


def single_heal_left(f, pc, who):
    # could pc heal who without an area spell?
    spells = pc.d.get("spells", [])
    return ((pc.potions or (not who.up and who.potions)) and reach(f, pc, who)) or \
        (pc.slots and ("healing_word" in spells or ("cure_wounds" in spells and reach(f, pc, who)))) or \
        ("lay_on_hands" in spells and pc.loh and reach(f, pc, who))


def mass_heal(f, pc, hurt, last_resort=False):
    # area heals, used cleverly (Joseph): Mass Healing Word (bonus action, 60 ft) whenever two or more are
    # wounded; Mass Cure Wounds (30-ft sphere) and Aura of Vitality only when two or more of the wounded
    # stand together, or when nothing else can heal (last_resort)
    ground = [p for p in hurt if p.zone is None]
    if pc.zone is not None or not ground:
        return None
    if len(ground) >= 2 and f.has_spell(pc, "mass_healing_word") and not f.bonus_used:
        f.cast(pc, "mass_healing_word")
        f.bonus_used = True
        for p in sorted(ground, key=lambda p: p.hp)[:6]:
            f.heal(pc, p, roll(f.rng, "1d4") + pc.d["spell_mod"], "Mass Healing Word")
        return False
    group = clump(f, ground)
    if len(group) < 2 and not last_resort:
        return None
    targets = group if len(group) >= 2 else ground[:1]
    if f.has_spell(pc, "mass_cure_wounds"):
        f.cast(pc, "mass_cure_wounds")
        for p in sorted(targets, key=lambda p: p.hp)[:6]:
            f.heal(pc, p, roll(f.rng, "3d8") + pc.d["spell_mod"], "Mass Cure Wounds")
        return True
    if f.has_spell(pc, "aura_of_vitality") and pc.conc != "Aura Of Vitality" and reach(f, pc, targets[0]):
        f.cast(pc, "aura_of_vitality")
        f.concentrate(pc, "aura_of_vitality")
        f.log(f"  {pc.name} casts Aura of Vitality")
        by_aura(f, pc, min(targets, key=lambda p: p.hp))
        return True
    return None


def by_aura(f, pc, who):
    # Aura of Vitality, once it's up: 2d6 as a bonus action to someone within its 30 feet
    if (pc.conc != "Aura Of Vitality" or f.bonus_used or who.zone is not None
            or not (who is pc or f.together(pc, who) or f.spot(pc) == f.spot(who))):
        return None
    f.bonus_used = True
    f.heal(pc, who, roll(f.rng, "2d6"), "Aura of Vitality")
    return False


def heal_low(f, pc):
    # heal the wounded character (see wounded) with the lowest HP, the nearest among equals (Joseph). Area
    # heals first when they fit (mass_heal), the Aura of Vitality's free bonus-action heal, Healing Word for
    # someone dying (a bonus action: the action is still free), then heal_with in order (Joseph: potions
    # before spells), and an area heal as a last resort. Touch heals need reach (a restrained healer only
    # reaches those standing with them). Climbers reach only climbers, and the ground only the ground.
    for _ in range(2):
        hurt = [p for p in f.pcs if wounded(p) and (p.zone is None) == (pc.zone is None)]
        if not hurt:
            return False
        took = mass_heal(f, pc, hurt)
        if took is None:
            for who in sorted(hurt, key=lambda p: (p.hp, distance(f, pc, p))):   # lowest HP first, then nearest
                took = by_aura(f, pc, who)
                if took is None and not who.up:
                    took = by_healing_word(f, pc, who)
                if took is None:
                    took = next((t for t in (HEALS[h](f, pc, who) for h in pc.s["heal_with"]) if t is not None), None)
                if took is not None:
                    break
        if took is None and not any(single_heal_left(f, pc, p) for p in hurt):
            took = mass_heal(f, pc, hurt, last_resort=True)
        if took is not False:                          # the action (True), or nothing could heal (None)
            return bool(took)
    return False


def pull_up(f, pc):
    # action: haul a stuck ally up out of the blood (Strength check vs the blood's DC); someone lying under deep
    # blood can't cast and is easy prey (Joseph)
    if pc.restrained or pc.zone is not None:
        return False
    under = [p for p in f.pcs if p is not pc and p.up and p.zone is None and p.restrained and f.submerged(p)]
    if not under:
        return False
    who = under[0]
    dc = who.restrain_dc or f.st["dc"]
    if f.check(pc, max(pc.d["athletics"], pc.d["str_mod"]), dc, f"Strength to pull {who.name} out of the blood") >= 0:
        who.restrained = who.prone = False
        f.log(f"  {pc.name} hauls {who.name} up out of the blood")
    return True


def inspire(f, pc):
    # bonus action: Bardic Inspiration, to a climber first
    if "bardic_inspiration" in pc.d.get("spells", []) and pc.bi_uses and not f.bonus_used:
        needy = [p for p in f.climbers() if not p.inspired] or \
            [p for p in f.pcs if p.up and p is not pc and not p.inspired]
        if needy:
            pc.bi_uses -= 1
            needy[0].inspired = pc.d.get("inspiration_die", "1d6")
            needy[0].inspired_valor = False
            for ft in pc.feats:                            # e.g. Combat Inspiration
                ft.on_inspire(needy[0])
            f.bonus_used = True
            f.log(f"  {pc.name} gives {needy[0].name} Bardic Inspiration ({pc.bi_uses} left)")
    return False


def faerie_fire(f, pc):
    # action, concentration: Faerie Fire on the golem (lights one seal; see faerie_fire_one_target)
    if "faerie_fire" in pc.d.get("spells", []) and not f.faerie_fire and not pc.conc and pc.slots and f.can_cast(pc) and f.spare_slot(pc):
        f.cast_on_golem(pc, "Faerie Fire", -2)
        return True
    return False


def bane(f, pc):
    # action, concentration: Bane on the golem (-1d4 on its attacks and saves)
    if "bane" in pc.d.get("spells", []) and not f.bane and not pc.conc and pc.slots and f.can_cast(pc) and f.spare_slot(pc):
        f.cast_on_golem(pc, "Bane", -2)
        return True
    return False


def heroism(f, pc):
    # action, concentration: Heroism on the first climber
    climbers = f.climbers()
    if ("heroism" in pc.d.get("spells", []) and climbers and not pc.conc and pc.slots and f.can_cast(pc)
            and f.spare_slot(pc)
            and not any(p.heroism for p in f.pcs)):
        pc.spend_slot()
        pc.conc = "Heroism"
        climbers[0].heroism = True
        f.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
        return True
    return False


def buff(f, pc):
    # support tactic: the best support spell not up yet (Bless, Haste, Spider Climb, Enhance Ability, ...)
    return bool(f.cast_buff(pc))


def debuff(f, pc):
    # debuff tactic: Faerie Fire, Slow, Bane on the golem
    return bool(f.cast_debuff(pc))


def attack_spell(f, pc):
    # attack tactic: Divine Favor (bonus action), then Shatter or Thunderwave while slots last
    return bool(f.cast_attack_spell(pc))


def attack(f, pc):
    # action: attack the best target from the ground (pick_target)
    f.hit_target(pc, f.pick_target(pc))
    return True


def climb(f, pc):
    # movement and action: climb toward the next seal, find it, smash it (climbing.py)
    f.climber_turn(pc)
    pc.on_hand = False
    return True


def spot(f, pc):
    # a flyer: fly to a seal hidden in the blood, find it and mark it for everyone (climbing.py)
    return f.spotter_turn(pc)


MOVES = {name: fn for name, fn in globals().items() if callable(fn) and fn.__module__ == __name__
         and not name.startswith("by_") and name not in ("roll", "wounded", "distance", "moves_for", "run_moves",
                                                          "check_moves", "mass_heal", "tactic_moves", "can_heal", "reach", "clump", "single_heal_left",
                                                          "downed_on_ground", "rescue_possible")}

_START = ["stand", "heal_low", "pull_up", "duck", "class_action", "take_stake", "inspire"]
ROLES = {
    "attack":  _START + ["attack"],
    "support": _START + ["faerie_fire", "bane", "heroism", "attack"],
    "debuff":  _START + ["faerie_fire", "bane", "attack"],
    "climb":   ["heal_low", "rescue", "climb"],
    "spot":    ["stand", "heal_low", "spot"] + _START[2:] + ["attack"],
}
ROLES["heal"] = _START + ["buff", "debuff", "attack"]   # heal_low leads every list; then support, debuff
ROLES["seals"] = ROLES["attack"]          # older name: attack the seals (then the crystal) from the ground
ROLES["body"] = ROLES["attack"]           # attack, aiming at the body (pick_target)


TACTIC_MOVES = {"heal": [], "support": ["buff"], "debuff": ["debuff"], "attack": ["attack_spell"]}


def tactic_moves(tactics):
    # a tactics list -> moves: heal_low and the usual start, then each tactic's spells in order, then attack
    return _START + [m for t in tactics for m in TACTIC_MOVES[t]] + ["attack"]


def moves_for(pc):
    # pc's move list this turn: their own moves, else their tactics, else their role's (a climber always climbs)
    if pc.s["role"] == "climb" and not pc.s.get("moves"):
        return ROLES["climb"]
    if pc.s.get("moves"):
        return pc.s["moves"]
    if pc.s.get("tactics"):
        return tactic_moves(pc.s["tactics"])
    if pc.d.get("level", 2) > 2 and pc.s["role"] in ROLE_TACTICS and pc.d.get("spell_mod") is not None:
        return tactic_moves(ROLE_TACTICS[pc.s["role"]])   # from level 3: the role's tactics (spellbook.py)
    return ROLES[pc.s["role"]]


def run_moves(f, pc, moves=None):
    # go down the list until a move takes the action
    for name in moves or moves_for(pc):
        if MOVES[name](f, pc):
            return


def check_moves(pc):
    names = pc.s.get("moves") or []
    bad = [m for m in names if m not in MOVES] + [h for h in pc.s["heal_with"] if h not in HEALS] + \
        [t for t in (pc.s.get("tactics") or []) if t not in TACTIC_MOVES]
    if bad or (pc.s["role"] not in ROLES):
        raise ValueError(f"{pc.name}: unknown move(s) {bad} or role '{pc.s['role']}'. Moves: {sorted(MOVES)}")
