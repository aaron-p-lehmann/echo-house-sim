"""What a character does on their turn: an ordered list of moves (RULES.md section 18).

Each turn the character goes down their list. A move that doesn't apply right now is skipped; a bonus-action or
free move (ducking, Healing Word, Bardic Inspiration) happens and the list goes on; the first move that takes
the action ends the turn. A role is a ready-made list (ROLES); a scenario or stage can give anyone their own:

    "strategies": {"G'Norma": {"moves": ["stand", "quick_heal", "faerie_fire", "inspire", "attack"]}}

Each move's own numbers are strategy settings (cover_at, heal_at, heal_with, ...; CONFIG.md).
Every move is a function (fight, pc) -> True if it took the action.
"""
from .dice import roll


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
    # at or below the HP that sends them under the ceiling (cover_at), else heal_at of their max; downed counts
    line = p.s["cover_at"] if p.s["cover_at"] is not None else p.s["heal_at"] * p.max_hp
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
    if not pc.potions:
        return None
    f.drink(pc, None if who is pc else who)
    return True


def by_healing_word(f, pc, who):
    if "healing_word" not in pc.d.get("spells", []) or not pc.slots or f.bonus_used:
        return None
    pc.spend_slot()
    f.bonus_used = True
    f.heal(pc, who, roll(f.rng, "1d4") + pc.d["spell_mod"], "Healing Word")
    return False


def by_cure_wounds(f, pc, who):
    if "cure_wounds" not in pc.d.get("spells", []) or not pc.slots:
        return None
    pc.spend_slot()
    f.heal(pc, who, roll(f.rng, "1d8") + pc.d["spell_mod"], "Cure Wounds")
    return True


def by_lay_on_hands(f, pc, who):
    if "lay_on_hands" not in pc.d.get("spells", []) or not pc.loh:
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


def heal_low(f, pc):
    # heal the nearest character who's wounded (see wounded), with the first source in heal_with
    # (Joseph: potions before spells). Climbers are reached only by other climbers, and the other way round.
    # After a bonus-action heal (Healing Word) the action can still heal the next one.
    for _ in range(2):
        hurt = [p for p in f.pcs if wounded(p) and (p.zone is None) == (pc.zone is None)]
        if not hurt:
            return False
        if pc.s["heal_first"] == "downed":             # the dying before the nearest
            who = min(hurt, key=lambda p: (p.up, distance(f, pc, p), p.hp))
        else:
            who = min(hurt, key=lambda p: (distance(f, pc, p), p.up, p.hp))
        took = next((t for t in (HEALS[h](f, pc, who) for h in pc.s["heal_with"]) if t is not None), None)
        if took is not False:                          # the action (True), or nothing could heal (None)
            return bool(took)
    return False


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
    if "faerie_fire" in pc.d.get("spells", []) and not f.faerie_fire and not pc.conc and pc.slots:
        f.cast_on_golem(pc, "Faerie Fire", -2)
        return True
    return False


def bane(f, pc):
    # action, concentration: Bane on the golem (-1d4 on its attacks and saves)
    if "bane" in pc.d.get("spells", []) and not f.bane and not pc.conc and pc.slots:
        f.cast_on_golem(pc, "Bane", -2)
        return True
    return False


def heroism(f, pc):
    # action, concentration: Heroism on the first climber
    climbers = f.climbers()
    if ("heroism" in pc.d.get("spells", []) and climbers and not pc.conc and pc.slots
            and not any(p.heroism for p in f.pcs)):
        pc.spend_slot()
        pc.conc = "Heroism"
        climbers[0].heroism = True
        f.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
        return True
    return False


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
                                                          "check_moves")}

_START = ["heal_low", "duck", "stand", "class_action", "take_stake", "inspire"]
ROLES = {
    "attack":  _START + ["attack"],
    "support": _START + ["faerie_fire", "bane", "heroism", "attack"],
    "debuff":  _START + ["faerie_fire", "bane", "attack"],
    "climb":   ["heal_low", "climb"],
    "spot":    ["heal_low", "spot"] + _START[1:] + ["attack"],
}
ROLES["seals"] = ROLES["attack"]          # older name: attack the seals (then the crystal) from the ground
ROLES["body"] = ROLES["attack"]           # attack, aiming at the body (pick_target)


def moves_for(pc):
    # pc's move list this turn: their own, else their role's (a climber always climbs)
    if pc.s["role"] == "climb" and not pc.s.get("moves"):
        return ROLES["climb"]
    return pc.s.get("moves") or ROLES[pc.s["role"]]


def run_moves(f, pc, moves=None):
    # go down the list until a move takes the action
    for name in moves or moves_for(pc):
        if MOVES[name](f, pc):
            return


def check_moves(pc):
    names = pc.s.get("moves") or []
    bad = [m for m in names if m not in MOVES] + [h for h in pc.s["heal_with"] if h not in HEALS]
    if bad or (pc.s["role"] not in ROLES):
        raise ValueError(f"{pc.name}: unknown move(s) {bad} or role '{pc.s['role']}'. Moves: {sorted(MOVES)}")
