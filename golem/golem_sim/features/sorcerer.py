"""Sorcerer (2014 PHB, Tasha's options): Font of Magic and Metamagic (RULES.md section 22).

Sorcery points (pc.sp) come from the sorcery_points pool. Metamagic options are the choices file's
(or a plan's) "metamagic"; each one is spent at the moment it helps:
    twinned     a single-target buff (Haste, Spider Climb, Enhance Ability) on a second ally: spell
                level SP
    quickened   2 SP: the turn's buff or debuff as a bonus action, then the action for a cantrip
    heightened  3 SP: the golem saves at disadvantage against Slow, Faerie Fire or Bane
    empowered   1 SP: reroll up to Cha-mod low damage dice of a leveled damage spell (Shatter,
                Thunderwave)
    subtle      1 SP: a spell with no voice, so casting under the blood doesn't start drowning
    careful, distant, extended, seeking, transmuted: no effect against the golem (one fight, no
    allies in its areas, everything in range)
Font of Magic: out of slots, a bonus action turns SP into a slot (2 SP a 1st, 3 a 2nd, 5 a 3rd),
keeping what the chosen Metamagic needs only when there's no slot left at all.
"""

import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.features.feature

SLOT_COST = {1: 2, 2: 3, 3: 5}


def meta(
    fight: golem.golem_sim.fight_base.FightBase,
    pc: golem.golem_sim.pc.PC,
    option: str,
    cost: int = 1,
) -> bool:
    """Spend cost SP on a chosen Metamagic option; True if done."""
    if pc.data.get("class") != "sorcerer" or not pc.data.get("features", {}).get("metamagic"):
        return False
    if not (pc.data.get("metamagic") or {}).get(option) or pc.sp < cost:
        return False
    pc.sp -= cost
    fight.log(f"  {pc.name} uses {option.title()} Spell ({cost} SP, {pc.sp} left)")
    return True


def spell_dice(
    fight: golem.golem_sim.fight_base.FightBase, pc: golem.golem_sim.pc.PC, count: int, size: int
) -> int:
    """Damage dice of a leveled spell, with Empowered Spell rerolling the low ones."""
    dice = [fight.rng.randint(1, size) for _ in range(count)]
    low = (
        sorted(range(count), key=lambda index: dice[index])[: max(1, (pc.data.get("spell_mod", 0)))]
    )
    low = [index for index in low if dice[index] <= size // 2]
    if low and meta(fight, pc, "empowered"):
        for index in low:
            dice[index] = fight.rng.randint(1, size)
    return sum(dice)


class Sorcerer(golem.golem_sim.features.feature.Feature):
    """The sorcerer's Font of Magic and Metamagic, spending sorcery points when they help."""
    def turn_start(self) -> bool:
        fight, pc = self.fight, self.pc
        if fight.bonus_used or not pc.up:
            return False
        if pc.slots == 0 and fight.can_cast(pc):  # Font of Magic: make a slot
            for lvl in sorted(SLOT_COST, reverse=True):
                if pc.sp >= SLOT_COST[lvl] and str(lvl) in {
                    str(level) for level in pc.data.get("slot_levels", {})
                }:
                    pc.sp -= SLOT_COST[lvl]
                    pc.slot_levels[lvl] = pc.slot_levels.get(lvl, 0) + 1
                    pc.slots += 1
                    fight.bonus_used = True
                    self.log(
                        f"  {pc.name} turns {SLOT_COST[lvl]} sorcery points into a level-{lvl} slot"
                        f" ({pc.sp} left)"
                    )
                    return False
        if (
            pc.sp >= 2
            and (pc.data.get("metamagic") or {}).get("quickened")
            and pc.data.get("features", {}).get("metamagic")
        ):
            before = pc.casts
            # cast_buff / cast_debuff spend Quickened if they cast
            pc.quickening = True
            try:
                fight.cast_buff(pc) or fight.cast_debuff(pc)
            finally:
                pc.quickening = False
            if pc.casts > before:
                fight.bonus_used = True
                pc.bonus_spell = fight.turn_id  # no other leveled spell this turn
        return False
