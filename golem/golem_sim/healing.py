"""Healing: who needs it, who can reach them, and which heal to use (RULES.md sections 19-20).

heal_low is the move at the start of every role (moves.py). The heal spells themselves are in
spellcasting.py; this file decides who and when. Each heal source returns None if pc can't use it,
True if it took the action, False if it took the bonus action.
"""

import collections.abc
import typing

import golem.golem_sim.dice
import golem.golem_sim.pc
import golem.golem_sim.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight

HEAL_SPELLS = (
    "healing_word",
    "cure_wounds",
    "mass_cure_wounds",
    "mass_healing_word",
    "aura_of_vitality",
)


def wounded(pc: golem.golem_sim.pc.PC) -> bool:
    # at or below the HP that sends them under the ceiling (cover_at), else heal_at HP (Joseph: 9);
    # downed counts
    line = (
        pc.strategy["cover_at"] if pc.strategy["cover_at"] is not None else pc.strategy["heal_at"]
    )
    return not pc.dead and pc.hp <= line


def distance(
    fight: "golem.golem_sim.fight.Fight", one: golem.golem_sim.pc.PC, other: golem.golem_sim.pc.PC
) -> int:
    """How far other is from one, roughly: themselves, standing together, the same spot, elsewhere
    on the floor; on the golem, by zones of climbing."""
    if one is other:
        return 0
    if one.zone is not None and other.zone is not None:
        return len(golem.golem_sim.settings.route(one.zone, other.zone))
    if fight.together(one, other):
        return 1
    return 2 if fight.spot(one) == fight.spot(other) else 3


def reach(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool:
    # can pc touch who this turn? Stuck in the blood (restrained), only someone standing with them
    # (Joseph)
    return who is pc or not pc.restrained or fight.together(pc, who)


def clump(
    fight: "golem.golem_sim.fight.Fight", ground: list[golem.golem_sim.pc.PC]
) -> list[golem.golem_sim.pc.PC]:
    # the biggest set of wounded standing together (shares_area): what a 30-ft sphere can catch
    groups = [
        [pc] + [other for other in ground if other is not pc and fight.together(pc, other)]
        for pc in ground
    ]
    return max(groups, key=lambda group: (len(group), -sum(pc.hp for pc in group)), default=[])


# ---------- heal sources (heal_with) ----------
def by_potion(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool | None:
    """Heal who with a potion, using a downed ally's own potion first (Joseph), else the healer's ->
    True, or None if out of reach or out of potions."""
    if not reach(fight, pc, who):
        return None
    if who is not pc and not who.up and who.potions:
        who.potions -= 1
        fight.heal(
            pc,
            who,
            golem.golem_sim.dice.roll(fight.rng, "2d4+2"),
            f"{who.name}'s own potion of healing",
        )
        return True
    if not pc.potions:
        return None
    fight.drink(pc, None if who is pc else who)
    return True


def by_healing_word(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool | None:
    return fight.healing_word(pc, who)  # 60 ft: no reach needed


def by_cure_wounds(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool | None:
    return fight.cure_wounds(pc, who) if reach(fight, pc, who) else None


def by_lay_on_hands(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool | None:
    """Lay on Hands on who if pc has some left and can reach them: True if it took the action, False
    if the bonus action, None if not done."""
    if "lay_on_hands" not in pc.data.get("spells", []) or not pc.loh or not reach(fight, pc, who):
        return None
    amt = min(pc.loh, who.max_hp - who.hp)
    pc.loh -= amt
    fight.heal(pc, who, amt, "Lay on Hands")
    if pc.data.get("lay_on_hands_action"):
        return True  # 2014: the action
    fight.bonus_used = True
    return False


type HealSource = collections.abc.Callable[
    [golem.golem_sim.fight.Fight, golem.golem_sim.pc.PC, golem.golem_sim.pc.PC], bool | None
]

HEALS: dict[str, HealSource] = {
    "potion": by_potion,
    "healing_word": by_healing_word,
    "cure_wounds": by_cure_wounds,
    "lay_on_hands": by_lay_on_hands,
}


def single_heal_left(
    fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC
) -> bool:
    # could pc heal who without an area spell?
    spells = pc.data.get("spells", [])
    return bool(
        ((pc.potions or (not who.up and who.potions)) and reach(fight, pc, who))
        or (
            pc.slots
            and ("healing_word" in spells or ("cure_wounds" in spells and reach(fight, pc, who)))
        )
        or ("lay_on_hands" in spells and pc.loh and reach(fight, pc, who))
    )


def mass_heal(
    fight: "golem.golem_sim.fight.Fight",
    pc: golem.golem_sim.pc.PC,
    hurt: list[golem.golem_sim.pc.PC],
    last_resort: bool = False,
) -> bool | None:
    """Area heals, used cleverly (Joseph): Mass Healing Word (bonus action, 60 ft) whenever two or
    more are wounded; Mass Cure Wounds (30-ft sphere) and Aura of Vitality only when two or more of
    the wounded stand together, or when nothing else can heal (last_resort)."""
    ground = [ally for ally in hurt if ally.zone is None]
    if pc.zone is not None or not ground:
        return None
    if len(ground) >= 2 and fight.has_spell(pc, "mass_healing_word") and not fight.bonus_used:
        return fight.mass_healing_word(pc, ground)
    group = clump(fight, ground)
    if len(group) < 2 and not last_resort:
        return None
    targets = group if len(group) >= 2 else ground[:1]
    if fight.has_spell(pc, "mass_cure_wounds"):
        return fight.mass_cure_wounds(pc, targets)
    if (
        fight.has_spell(pc, "aura_of_vitality")
        and pc.conc != "aura_of_vitality"
        and reach(fight, pc, targets[0])
    ):
        return fight.aura_of_vitality(pc, min(targets, key=lambda ally: ally.hp))
    return None


def heal_low(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """Heal the wounded character (see wounded) with the lowest HP, the nearest among equals
    (Joseph) -> True if it took the action. Area heals first when they fit (mass_heal), the Aura of
    Vitality's free bonus-action heal, Healing Word for someone dying (a bonus action: the action is
    still free), then heal_with in order (Joseph: potions before spells), and an area heal as a last
    resort. Touch heals need reach (a restrained healer only reaches those standing with them).
    Climbers reach only climbers, and the ground only the ground."""
    for _ in range(2):
        hurt = [
            ally for ally in fight.pcs if wounded(ally) and (ally.zone is None) == (pc.zone is None)
        ]
        if not hurt:
            return False
        took = mass_heal(fight, pc, hurt)
        if took is None:
            # lowest HP first, then nearest
            for who in sorted(hurt, key=lambda ally: (ally.hp, distance(fight, pc, ally))):
                took = fight.vitality_pulse(pc, who)
                if took is None and not who.up:
                    took = by_healing_word(fight, pc, who)
                if took is None:
                    took = next(
                        (
                            result
                            for result in (
                                HEALS[source](fight, pc, who) for source in pc.strategy["heal_with"]
                            )
                            if result is not None
                        ),
                        None,
                    )
                if took is not None:
                    break
        if took is None and not any(single_heal_left(fight, pc, ally) for ally in hurt):
            took = mass_heal(fight, pc, hurt, last_resort=True)
        # the action (True), or nothing could heal (None)
        if took is not False:
            return bool(took)
    return False


# ---------- who can still be saved (the retreat rule, rescues) ----------
def can_heal(pc: golem.golem_sim.pc.PC) -> bool:
    # does pc carry a way to heal: a potion, a healing spell and a slot for it, Lay on Hands?
    spells = pc.data.get("spells", [])
    return pc.up and (
        pc.potions > 0
        or ("lay_on_hands" in spells and pc.loh > 0)
        or (pc.slots > 0 and any(spell in spells for spell in HEAL_SPELLS))
    )


def downed_on_ground(fight: "golem.golem_sim.fight.Fight") -> list[golem.golem_sim.pc.PC]:
    return [pc for pc in fight.pcs if not pc.dead and not pc.up and pc.zone is None]


def heals_left(fight: "golem.golem_sim.fight.Fight") -> int:
    # rough count of heals the party still has: potions (the downed's too), healers' slots, Lay on
    # Hands
    count = sum(pc.potions for pc in fight.pcs if not pc.dead)
    for pc in fight.pcs:
        if pc.up and pc.slots and any(spell in pc.data.get("spells", []) for spell in HEAL_SPELLS):
            count += pc.slots
        if pc.up and "lay_on_hands" in pc.data.get("spells", []) and pc.loh > 0:
            count += 1
    return count


def rescue_possible(fight: "golem.golem_sim.fight.Fight") -> bool:
    # can anyone still bring a downed ally back? (their own heals, or a downed ally's potion)
    return any(can_heal(pc) for pc in fight.pcs) or (
        any(pc.up for pc in fight.pcs) and any(pc.potions for pc in downed_on_ground(fight))
    )


def rescue(fight: "golem.golem_sim.fight.Fight", pc: golem.golem_sim.pc.PC) -> bool:
    """A climber climbs down to save a downed friend when nobody on the ground can (Joseph) -> True
    if they went."""
    down = downed_on_ground(fight)
    ground_healers = [ally for ally in fight.ground() if can_heal(ally)]
    if pc.zone is None or not down or ground_healers:
        return False
    if not (can_heal(pc) or any(ally.potions for ally in down)):
        return False
    fight.log(f"  {pc.name} climbs down to help {down[0].name}")
    fight.climber_turn(pc, descend=True)
    return True
