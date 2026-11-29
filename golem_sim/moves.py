"""What a character does on their turn: an ordered list of moves (RULES.md section 18).

Each turn the character goes down their list. A move that doesn't apply right now is skipped; a bonus-action or
free move (ducking, Healing Word, Bardic Inspiration) happens and the list goes on; the first move that takes
the action ends the turn. A role is a ready-made list (ROLES); a scenario or stage can give anyone their own:

    "strategies": {"G'Norma": {"moves": ["stand", "quick_heal", "faerie_fire", "inspire", "attack"]}}

Each move's own numbers are strategy settings (heal_at, cover_at, heal_downed, ...; CONFIG.md).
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


def downed(f):
    return [p for p in f.pcs if not p.dead and not p.up]


def lay_on_hands(f, pc):
    # Lay on Hands on the lowest hurt ally on the ground while nobody is down (2014: the action)
    hurt = [p for p in f.ground() if f.low(p)]
    if not downed(f) and hurt and "lay_on_hands" in pc.d.get("spells", []) and pc.loh:
        target = min(hurt, key=lambda p: p.hp)
        amt = min(pc.loh, target.max_hp - target.hp)
        pc.loh -= amt
        f.heal(pc, target, amt, "Lay on Hands")
        if pc.d.get("lay_on_hands_action"):
            return True
        f.bonus_used = True
    return False


def quick_heal(f, pc):
    # bonus action (Healing Word) or Lay on Hands on a downed ally
    down, spells = downed(f), pc.d.get("spells", [])
    if not (down and pc.s["heal_downed"]):
        return False
    if "healing_word" in spells and pc.slots:
        pc.spend_slot()
        f.bonus_used = True
        f.heal(pc, down[0], roll(f.rng, "1d4") + pc.d["spell_mod"], "Healing Word")
    elif "lay_on_hands" in spells and pc.loh:
        amt = min(pc.loh, down[0].max_hp)
        pc.loh -= amt
        f.heal(pc, down[0], amt, "Lay on Hands")
        if pc.d.get("lay_on_hands_action"):
            return True
        f.bonus_used = True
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


def cure(f, pc):
    # action: Cure Wounds on a downed ally
    down = downed(f)
    if down and pc.s["heal_downed"] and "cure_wounds" in pc.d.get("spells", []) and pc.slots:
        pc.spend_slot()
        f.heal(pc, down[0], roll(f.rng, "1d8") + pc.d["spell_mod"], "Cure Wounds")
        return True
    return False


def give_potion(f, pc):
    # action: pour a potion of healing into a downed ally
    down = downed(f)
    if down and pc.s["heal_downed"] and pc.potions:
        f.drink(pc, down[0])
        return True
    return False


def drink(f, pc):
    # action: drink a potion at heal_at or below
    if f.low(pc) and pc.potions:
        f.drink(pc)
        return True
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
         and name not in ("roll", "downed", "moves_for", "run_moves", "check_moves")}

_START = ["duck", "stand", "class_action", "take_stake"]
_HEALS = ["lay_on_hands", "quick_heal", "inspire", "cure", "give_potion", "drink"]
ROLES = {
    "attack":  _START + _HEALS + ["attack"],
    "support": _START + _HEALS + ["faerie_fire", "bane", "heroism", "attack"],
    "debuff":  _START + _HEALS + ["faerie_fire", "bane", "attack"],
    "climb":   ["climb"],
    "spot":    ["spot"] + _START + _HEALS + ["attack"],
}
ROLES["seals"] = ROLES["attack"]          # older name: attack the seals (then the crystal) from the ground
ROLES["body"] = ROLES["attack"]           # attack, aiming at the body (pick_target)


def moves_for(pc):
    # pc's move list this turn: their own, else their role's (a climber always climbs)
    if pc.s["role"] == "climb":
        return ROLES["climb"]
    return pc.s.get("moves") or ROLES[pc.s["role"]]


def run_moves(f, pc, moves=None):
    # go down the list until a move takes the action
    for name in moves or moves_for(pc):
        if MOVES[name](f, pc):
            return


def check_moves(pc):
    names = pc.s.get("moves") or []
    bad = [m for m in names if m not in MOVES]
    if bad or (pc.s["role"] not in ROLES):
        raise ValueError(f"{pc.name}: unknown move(s) {bad} or role '{pc.s['role']}'. Moves: {sorted(MOVES)}")
