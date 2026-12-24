"""What a character does on their turn: an ordered list of moves (RULES.md section 18).

Each turn the character goes down their list. A move that doesn't apply right now is skipped; a
bonus-action or free move (ducking, Healing Word, Bardic Inspiration) happens and the list goes on;
the first move that takes the action ends the turn. A role is a tactics list
(spellbook.ROLE_TACTICS), except climb and spot (ROLES); anyone can have their own:

    "strategies": {"G'Norma": {"moves": ["stand", "heal_low", "faerie_fire", "inspire", "attack"]}}

Each move's own numbers are strategy settings (cover_at, heal_at, heal_with, ...; CONFIG.md).
Every move is a function (fight, pc) -> True if it took the action. Healing is in healing.py, spells
in spellcasting.py.
"""

from .healing import HEALS, heal_low, rescue
from .spellbook import ROLE_TACTICS


def duck(f, pc):
    """Free: duck under the ceiling at cover_at HP or below, and come back out once healed above
    it."""
    if pc.s["cover_at"] is not None and pc.zone is None:
        hide = pc.hp <= pc.s["cover_at"]
        if hide != pc.covered:
            pc.covered = hide
            pc.near = not hide and pc.s["area"] == "sword"
            f.log(
                f"  {pc.name} {'takes cover under the ceiling' if hide else 'comes out from cover'}"
            )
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
    """Action: a stake_backup character picks up a dropped stake and becomes a climber (or stays
    below, stake_pickup) -> True if they did."""
    if f.rules["stake"] and f.stake_on_ground and pc.s["stake_backup"]:
        f.stake_on_ground -= 1
        pc.has_stake = True
        if pc.s["stake_pickup"] == "ground" and f.rules["stake_ground_dice"]:
            f.log(f"  {pc.name} picks up the stake and holds it up against the seals")
            return True
        pc.s["role"], pc.near, pc.covered = "climb", True, False
        f.log(f"  {pc.name} picks up the stake and heads for the golem")
        return True
    return False


def pull_up(f, pc):
    """Action: haul a stuck ally up out of the blood (Strength check vs the blood's DC); someone
    lying under deep blood can't cast and is easy prey (Joseph)."""
    if pc.restrained or pc.zone is not None:
        return False
    under = [
        p
        for p in f.pcs
        if p is not pc and p.up and p.zone is None and p.restrained and f.submerged(p)
    ]
    if not under:
        return False
    who = under[0]
    dc = who.restrain_dc or f.st["dc"]
    if (
        f.check(
            pc,
            max(pc.d["athletics"], pc.d["str_mod"]),
            dc,
            f"Strength to pull {who.name} out of the blood",
        )
        >= 0
    ):
        who.restrained = who.prone = False
        f.log(f"  {pc.name} hauls {who.name} up out of the blood")
    return True


def inspire(f, pc):
    """Bonus action: Bardic Inspiration, to a climber first. Never takes the action."""
    if "bardic_inspiration" in pc.d.get("spells", []) and pc.bi_uses and not f.bonus_used:
        needy = [p for p in f.climbers() if not p.inspired] or [
            p for p in f.pcs if p.up and p is not pc and not p.inspired
        ]
        if needy:
            pc.bi_uses -= 1
            needy[0].inspired = pc.d.get("inspiration_die", "1d6")
            needy[0].inspired_valor = False
            for ft in pc.feats:  # e.g. Combat Inspiration
                ft.on_inspire(needy[0])
            f.bonus_used = True
            f.log(f"  {pc.name} gives {needy[0].name} Bardic Inspiration ({pc.bi_uses} left)")
    return False


def faerie_fire(f, pc):
    # action, concentration: Faerie Fire on the golem (lights one seal; see faerie_fire_one_target)
    return f.golem_spell(pc, "faerie_fire")


def bane(f, pc):
    # action, concentration: Bane on the golem (-1d4 on its attacks and saves)
    return f.golem_spell(pc, "bane")


def heroism(f, pc):
    # action, concentration: Heroism on the first climber
    return f.heroism(pc)


def buff(f, pc):
    # support tactic: the best support spell not up yet (Bless, Haste, Spider Climb, Enhance
    # Ability, ...)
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
    # movement and action: climb toward the next seal, find it, smash it (climbing.py); a mutation
    # may take the action first (fighting off their poppet)
    if f.hook("climber_action", pc):
        return True
    f.climber_turn(pc)
    pc.on_hand = False
    return True


def spot(f, pc):
    # a flyer: fly to a seal hidden in the blood, find it and mark it for everyone (climbing.py)
    return f.hook("spot_turn", pc)


MOVES = {
    "duck": duck,
    "stand": stand,
    "class_action": class_action,
    "take_stake": take_stake,
    "heal_low": heal_low,
    "rescue": rescue,
    "pull_up": pull_up,
    "inspire": inspire,
    "faerie_fire": faerie_fire,
    "bane": bane,
    "heroism": heroism,
    "buff": buff,
    "debuff": debuff,
    "attack_spell": attack_spell,
    "attack": attack,
    "climb": climb,
    "spot": spot,
}

_START = ["stand", "heal_low", "pull_up", "duck", "class_action", "take_stake", "inspire"]
TACTIC_MOVES = {"heal": [], "support": ["buff"], "debuff": ["debuff"], "attack": ["attack_spell"]}

# roles with their own list; every other role is a tactics list (spellbook.ROLE_TACTICS)
ROLES = {
    "climb": ["heal_low", "rescue", "climb"],
    "spot": ["stand", "heal_low", "spot"] + _START[2:] + ["attack"],
}


def tactic_moves(tactics):
    # a tactics list -> moves: heal_low and the usual start, then each tactic's spells in order,
    # then attack
    return _START + [m for t in tactics for m in TACTIC_MOVES[t]] + ["attack"]


def moves_for(pc):
    # pc's move list this turn: their own moves; a climber climbs; a spotter spots; everyone else
    # plays their tactics (their own, else their role's)
    if pc.s.get("moves"):
        return pc.s["moves"]
    if pc.has_stake and pc.s["stake_focus"] and pc.zone is None and pc.s["role"] != "climb":
        return ["stand", "attack"]  # holding the stake below: just keep firing it
    if pc.s["role"] in ROLES:
        return ROLES[pc.s["role"]]
    return tactic_moves(pc.s.get("tactics") or ROLE_TACTICS[pc.s["role"]])


def run_moves(f, pc, moves=None):
    # go down the list until a move takes the action
    for name in moves or moves_for(pc):
        if MOVES[name](f, pc):
            return


def check_moves(pc):
    names = pc.s.get("moves") or []
    bad = (
        [m for m in names if m not in MOVES]
        + [h for h in pc.s["heal_with"] if h not in HEALS]
        + [t for t in (pc.s.get("tactics") or []) if t not in TACTIC_MOVES]
    )
    if bad or (pc.s["role"] not in ROLES and pc.s["role"] not in ROLE_TACTICS):
        raise ValueError(
            f"{pc.name}: unknown move(s) {bad} or role '{pc.s['role']}'. Moves: {sorted(MOVES)}"
        )
