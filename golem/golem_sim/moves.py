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

import collections.abc
import typing

import golem.golem_sim.healing
import golem.golem_sim.pc
import golem.golem_sim.spellbook

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight


def duck(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """Free: duck under the ceiling at cover_at HP or below, and come back out once healed above
    it."""
    if pc.strategy["cover_at"] and pc.zone is None:  # cover_at 0: they don't duck
        hide = pc.hp <= pc.strategy["cover_at"]
        if hide != pc.covered:
            pc.covered = hide
            pc.near = not hide and pc.strategy["area"] == "sword"
            fight.log(
                f"  {pc.name} {'takes cover under the ceiling' if hide else 'comes out from cover'}"
            )
    return False


def stand(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # free: stand up from prone
    if pc.prone:
        pc.prone = False
        fight.log(f"  {pc.name} stands up")
    return False


def class_action(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # a class feature that takes the action when it's needed (Countercharm)
    return fight.first(pc, "ground_action")


def take_stake(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """Action: a stake_backup character picks up a dropped stake and becomes a climber (or stays
    below, stake_pickup) -> True if they did."""
    if fight.rules["stake"] and fight.stake_on_ground and pc.strategy["stake_backup"]:
        fight.stake_on_ground -= 1
        pc.has_stake = True
        if pc.strategy["stake_pickup"] == "ground" and fight.rules["stake_ground_dice"]:
            fight.log(f"  {pc.name} picks up the stake and holds it up against the seals")
            return True
        pc.strategy["role"], pc.near, pc.covered = "climb", True, False
        fight.log(f"  {pc.name} picks up the stake and heads for the golem")
        return True
    return False


def pull_up(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """Action: haul a stuck ally up out of the blood (Strength check vs the blood's DC); someone
    lying under deep blood can't cast and is easy prey (Joseph)."""
    if pc.restrained or pc.zone is not None:
        return False
    under = [
        ally
        for ally in fight.pcs
        if ally is not pc
        and ally.up
        and ally.zone is None
        and ally.restrained
        and fight.submerged(ally)
    ]
    if not under:
        return False
    who = under[0]
    dc = who.restrain_dc or fight.st["dc"]
    if (
        fight.check(
            pc,
            max(pc.data["athletics"], pc.data["str_mod"]),
            dc,
            f"Strength to pull {who.name} out of the blood",
        )
        >= 0
    ):
        who.restrained = who.prone = False
        fight.log(f"  {pc.name} hauls {who.name} up out of the blood")
    return True


def inspire(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """Bonus action: Bardic Inspiration, to a climber first. Never takes the action."""
    if "bardic_inspiration" in pc.data.get("spells", []) and pc.bi_uses and not fight.bonus_used:
        needy = [ally for ally in fight.climbers() if not ally.inspired] or [
            ally for ally in fight.pcs if ally.up and ally is not pc and not ally.inspired
        ]
        if needy:
            pc.bi_uses -= 1
            needy[0].inspired = pc.data.get("inspiration_die", "1d6")
            needy[0].inspired_valor = False
            for ft in pc.feats:  # e.g. Combat Inspiration
                ft.on_inspire(needy[0])
            fight.bonus_used = True
            fight.log(f"  {pc.name} gives {needy[0].name} Bardic Inspiration ({pc.bi_uses} left)")
    return False


def faerie_fire(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # action, concentration: Faerie Fire on the golem (lights one seal; see faerie_fire_one_target)
    return fight.golem_spell(pc, "faerie_fire")


def bane(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # action, concentration: Bane on the golem (-1d4 on its attacks and saves)
    return fight.golem_spell(pc, "bane")


def heroism(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # action, concentration: Heroism on the first climber
    return fight.heroism(pc)


def buff(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # support tactic: the best support spell not up yet (Bless, Haste, Spider Climb, Enhance
    # Ability, ...)
    return bool(fight.cast_buff(pc))


def debuff(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # debuff tactic: Faerie Fire, Slow, Bane on the golem
    return bool(fight.cast_debuff(pc))


def attack_spell(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # attack tactic: Divine Favor (bonus action), then Shatter or Thunderwave while slots last
    return bool(fight.cast_attack_spell(pc))


def attack(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # action: attack the best target from the ground (pick_target)
    fight.hit_target(pc, fight.pick_target(pc))
    return True


def climb(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # movement and action: climb toward the next seal, find it, smash it (climbing.py); a mutation
    # may take the action first (fighting off their poppet)
    if fight.hook("climber_action", pc):
        return True
    fight.climber_turn(pc)
    pc.on_hand = False
    return True


def spot(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    # a flyer: fly to a seal hidden in the blood, find it and mark it for everyone (climbing.py)
    return fight.hook("spot_turn", pc)


type Move = collections.abc.Callable[[golem.golem_sim.fight.Fight, golem.golem_sim.pc.PC], bool]

MOVES: dict[str, Move] = {
    "duck": duck,
    "stand": stand,
    "class_action": class_action,
    "take_stake": take_stake,
    "heal_low": golem.golem_sim.healing.heal_low,
    "rescue": golem.golem_sim.healing.rescue,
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


def tactic_moves(tactics: list[str]) -> list[str]:
    # a tactics list -> moves: heal_low and the usual start, then each tactic's spells in order,
    # then attack
    return _START + [move for tactic in tactics for move in TACTIC_MOVES[tactic]] + ["attack"]


def moves_for(pc: golem.golem_sim.pc.PC) -> list[str]:
    """The character's move list this turn: their own moves; a climber climbs; a spotter spots;
    everyone else plays their tactics (their own, else their role's)."""
    own: list[str] | None = pc.strategy.get("moves")
    if own:
        return own
    if (
        pc.has_stake
        and pc.strategy["stake_focus"]
        and pc.zone is None
        and pc.strategy["role"] != "climb"
    ):
        return ["stand", "attack"]  # holding the stake below: just keep firing it
    if pc.strategy["role"] in ROLES:
        return ROLES[pc.strategy["role"]]
    return tactic_moves(
        pc.strategy.get("tactics") or golem.golem_sim.spellbook.ROLE_TACTICS[pc.strategy["role"]]
    )


def run_moves(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, moves: list[str] | None = None
) -> None:
    # go down the list until a move takes the action
    for name in moves or moves_for(pc):
        if MOVES[name](fight, pc):
            return


def check_moves(pc: golem.golem_sim.pc.PC) -> None:
    """Raise ValueError if pc's strategy names a move, healing source, tactic or role the sim
    doesn't have."""
    names = pc.strategy.get("moves") or []
    bad = (
        [move for move in names if move not in MOVES]
        + [
            source
            for source in pc.strategy["heal_with"]
            if source not in golem.golem_sim.healing.HEALS
        ]
        + [tactic for tactic in (pc.strategy.get("tactics") or []) if tactic not in TACTIC_MOVES]
    )
    if bad or (
        pc.strategy["role"] not in ROLES
        and pc.strategy["role"] not in golem.golem_sim.spellbook.ROLE_TACTICS
    ):
        raise ValueError(
            f"{pc.name}: unknown move(s) {bad} or role '{pc.strategy['role']}'."
            f" Moves: {sorted(MOVES)}"
        )
