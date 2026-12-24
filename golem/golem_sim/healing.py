"""Healing: who needs it, who can reach them, and which heal to use (RULES.md sections 19-20).

heal_low is the move at the start of every role (moves.py). The heal spells themselves are in
spellcasting.py; this file decides who and when. Each heal source returns None if pc can't use it,
True if it took the action, False if it took the bonus action.
"""

from .dice import roll
from .settings import route

HEAL_SPELLS = (
    "healing_word",
    "cure_wounds",
    "mass_cure_wounds",
    "mass_healing_word",
    "aura_of_vitality",
)


def wounded(p):
    # at or below the HP that sends them under the ceiling (cover_at), else heal_at HP (Joseph: 9);
    # downed counts
    line = p.s["cover_at"] if p.s["cover_at"] is not None else p.s["heal_at"]
    return not p.dead and p.hp <= line


def distance(f, a, b):
    # how far b is from a, roughly: themselves, standing together, the same spot, elsewhere on the
    # floor; on the golem, by zones of climbing
    if a is b:
        return 0
    if a.zone is not None and b.zone is not None:
        return len(route(a.zone, b.zone))
    if f.together(a, b):
        return 1
    return 2 if f.spot(a) == f.spot(b) else 3


def reach(f, pc, who):
    # can pc touch who this turn? Stuck in the blood (restrained), only someone standing with them
    # (Joseph)
    return who is pc or not pc.restrained or f.together(pc, who)


def clump(f, ground):
    # the biggest set of wounded standing together (shares_area): what a 30-ft sphere can catch
    groups = [[p] + [q for q in ground if q is not p and f.together(p, q)] for p in ground]
    return max(groups, key=lambda g: (len(g), -sum(p.hp for p in g)), default=[])


# ---------- heal sources (heal_with) ----------
def by_potion(f, pc, who):
    """Heal who with a potion, using a downed ally's own potion first (Joseph), else the healer's ->
    True, or None if out of reach or out of potions."""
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


def by_healing_word(f, pc, who):
    return f.healing_word(pc, who)  # 60 ft: no reach needed


def by_cure_wounds(f, pc, who):
    return f.cure_wounds(pc, who) if reach(f, pc, who) else None


def by_lay_on_hands(f, pc, who):
    if "lay_on_hands" not in pc.d.get("spells", []) or not pc.loh or not reach(f, pc, who):
        return None
    amt = min(pc.loh, who.max_hp - who.hp)
    pc.loh -= amt
    f.heal(pc, who, amt, "Lay on Hands")
    if pc.d.get("lay_on_hands_action"):
        return True  # 2014: the action
    f.bonus_used = True
    return False


HEALS = {
    "potion": by_potion,
    "healing_word": by_healing_word,
    "cure_wounds": by_cure_wounds,
    "lay_on_hands": by_lay_on_hands,
}


def single_heal_left(f, pc, who):
    # could pc heal who without an area spell?
    spells = pc.d.get("spells", [])
    return (
        ((pc.potions or (not who.up and who.potions)) and reach(f, pc, who))
        or (
            pc.slots
            and ("healing_word" in spells or ("cure_wounds" in spells and reach(f, pc, who)))
        )
        or ("lay_on_hands" in spells and pc.loh and reach(f, pc, who))
    )


def mass_heal(f, pc, hurt, last_resort=False):
    """Area heals, used cleverly (Joseph): Mass Healing Word (bonus action, 60 ft) whenever two or
    more are wounded; Mass Cure Wounds (30-ft sphere) and Aura of Vitality only when two or more of
    the wounded stand together, or when nothing else can heal (last_resort)."""
    ground = [p for p in hurt if p.zone is None]
    if pc.zone is not None or not ground:
        return None
    if len(ground) >= 2 and f.has_spell(pc, "mass_healing_word") and not f.bonus_used:
        return f.mass_healing_word(pc, ground)
    group = clump(f, ground)
    if len(group) < 2 and not last_resort:
        return None
    targets = group if len(group) >= 2 else ground[:1]
    if f.has_spell(pc, "mass_cure_wounds"):
        return f.mass_cure_wounds(pc, targets)
    if (
        f.has_spell(pc, "aura_of_vitality")
        and pc.conc != "aura_of_vitality"
        and reach(f, pc, targets[0])
    ):
        return f.aura_of_vitality(pc, min(targets, key=lambda p: p.hp))
    return None


def heal_low(f, pc):
    """Heal the wounded character (see wounded) with the lowest HP, the nearest among equals
    (Joseph) -> True if it took the action. Area heals first when they fit (mass_heal), the Aura of
    Vitality's free bonus-action heal, Healing Word for someone dying (a bonus action: the action is
    still free), then heal_with in order (Joseph: potions before spells), and an area heal as a last
    resort. Touch heals need reach (a restrained healer only reaches those standing with them).
    Climbers reach only climbers, and the ground only the ground."""
    for _ in range(2):
        hurt = [p for p in f.pcs if wounded(p) and (p.zone is None) == (pc.zone is None)]
        if not hurt:
            return False
        took = mass_heal(f, pc, hurt)
        if took is None:
            # lowest HP first, then nearest
            for who in sorted(hurt, key=lambda p: (p.hp, distance(f, pc, p))):
                took = f.vitality_pulse(pc, who)
                if took is None and not who.up:
                    took = by_healing_word(f, pc, who)
                if took is None:
                    took = next(
                        (
                            t
                            for t in (HEALS[h](f, pc, who) for h in pc.s["heal_with"])
                            if t is not None
                        ),
                        None,
                    )
                if took is not None:
                    break
        if took is None and not any(single_heal_left(f, pc, p) for p in hurt):
            took = mass_heal(f, pc, hurt, last_resort=True)
        # the action (True), or nothing could heal (None)
        if took is not False:
            return bool(took)
    return False


# ---------- who can still be saved (the retreat rule, rescues) ----------
def can_heal(pc):
    # does pc carry a way to heal: a potion, a healing spell and a slot for it, Lay on Hands?
    spells = pc.d.get("spells", [])
    return pc.up and (
        pc.potions > 0
        or ("lay_on_hands" in spells and pc.loh > 0)
        or (pc.slots > 0 and any(s in spells for s in HEAL_SPELLS))
    )


def downed_on_ground(f):
    return [p for p in f.pcs if not p.dead and not p.up and p.zone is None]


def heals_left(f):
    # rough count of heals the party still has: potions (the downed's too), healers' slots, Lay on
    # Hands
    n = sum(p.potions for p in f.pcs if not p.dead)
    for p in f.pcs:
        if p.up and p.slots and any(s in p.d.get("spells", []) for s in HEAL_SPELLS):
            n += p.slots
        if p.up and "lay_on_hands" in p.d.get("spells", []) and p.loh > 0:
            n += 1
    return n


def rescue_possible(f):
    # can anyone still bring a downed ally back? (their own heals, or a downed ally's potion)
    return any(can_heal(p) for p in f.pcs) or (
        any(p.up for p in f.pcs) and any(p.potions for p in downed_on_ground(f))
    )


def rescue(f, pc):
    """A climber climbs down to save a downed friend when nobody on the ground can (Joseph) -> True
    if they went."""
    down = downed_on_ground(f)
    ground_healers = [p for p in f.ground() if can_heal(p)]
    if pc.zone is None or not down or ground_healers:
        return False
    if not (can_heal(pc) or any(p.potions for p in down)):
        return False
    f.log(f"  {pc.name} climbs down to help {down[0].name}")
    f.climber_turn(pc, descend=True)
    return True
