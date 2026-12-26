"""Every spell the sim plays, defined once: who it's for, what it costs, what it does (RULES.md
section 19). Part of Fight (fight.py). The moves (moves.py, healing.py) only decide which to cast.

Spells are named by their catalog key (spellbook.py), concentration too (pc.conc = "bless"). Buffs
are kept in pc.fx as {spell: caster}; losing concentration ends the caster's.
"""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.spellbook
import golem.golem_sim.features.sorcerer

CONC = {
    "bless",
    "haste",
    "spider_climb",
    "enhance_ability",
    "shield_of_faith",
    "slow",
    "divine_favor",
    "aura_of_vitality",
    "faerie_fire",
    "bane",
    "heroism",
    "hunters_mark",
}


def name(spell: str) -> str:
    # "aura_of_vitality" -> "Aura of Vitality" (for the log)
    special = {"hunters_mark": "Hunter's Mark"}
    if spell in special:
        return special[spell]
    words = spell.split("_")
    return " ".join(
        word if index and word in ("of", "the") else word.title()
        for index, word in enumerate(words)
    )


# abstract: one part of Fight, which the other parts complete
# Accepted until Joseph's refactor (PR #14): one method per spell
# pylint: disable-next=too-many-public-methods
class SpellMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's spells: the numbers buffs change, healing spells, spells on the golem, buffs and
    attack spells."""

    # ---------- numbers the buffs change ----------
    def ac(self, pc: golem.golem_sim.pc.PC) -> int:
        armor: int = pc.data["ac"]
        return armor + 2 * ("shield_of_faith" in pc.fx) + 2 * ("haste" in pc.fx)

    def speed(self, pc: golem.golem_sim.pc.PC) -> int:
        feet: int = pc.data["speed"] + 10 * ("longstrider" in pc.fx)
        return feet * 2 if "haste" in pc.fx else feet

    def bless_die(self, pc: golem.golem_sim.pc.PC) -> int:
        return golem.golem_sim.dice.roll(self.rng, "1d4") if "bless" in pc.fx else 0

    def golem_slowed(self, target: str) -> int:
        # Slow: -2 AC on the golem's parts
        return 2 if self.slowed and self.golem_part(target) else 0

    def end_buffs(self, caster: golem.golem_sim.pc.PC) -> None:
        for pc in self.pcs:
            for spell in [
                spell for spell, cast_by in pc.fx.items() if cast_by is caster and spell in CONC
            ]:
                del pc.fx[spell]
        if self.slowed is caster:
            self.slowed = None

    # ---------- casting at all ----------
    def submerged(self, pc: golem.golem_sim.pc.PC) -> bool:
        return any(mutation.submerges(pc) for mutation in self.mutations)

    def can_cast(self, pc: golem.golem_sim.pc.PC) -> bool:
        # spells need a voice: not under the blood, unless the caster accepts drowning (blood
        # setting)
        if not self.submerged(pc):
            return True
        if pc.sp and (pc.data.get("metamagic") or {}).get("subtle") and pc.has("metamagic"):
            return True  # Subtle Spell: no voice needed
        return any(
            mutation.settings.get("submerged_casting") == "drown"
            for mutation in self.mutations
            if hasattr(mutation, "submerges")
        )

    def breathe(self, pc: golem.golem_sim.pc.PC) -> None:
        # start of pc's turn: back in the air, or one breath closer to drowning
        if not self.submerged(pc):
            pc.drowning = None
        elif pc.drowning is not None:
            pc.drowning -= 1
            self.log(f"  {pc.name} is drowning in the blood ({pc.drowning} rounds of breath left)")
            if pc.drowning <= 0:
                pc.drowning = None
                self.hurt(pc, pc.hp, "drowning in the blood")

    def spoke(self, pc: golem.golem_sim.pc.PC) -> None:
        # pc cast a spell: under the blood that costs their breath
        if (
            self.submerged(pc)
            and pc.drowning is None
            and not golem.golem_sim.features.sorcerer.meta(self, pc, "subtle")
        ):
            pc.drowning = max(1, pc.data["saves"]["con"])
            self.log(f"  {pc.name} speaks under the blood and starts to drown")

    def knows(self, pc: golem.golem_sim.pc.PC, spell: str) -> bool:
        return spell in pc.data.get("spells", []) or spell in pc.data.get("spells_always", [])

    def has_spell(self, pc: golem.golem_sim.pc.PC, spell: str, level: int | None = None) -> bool:
        # can pc cast spell now: known, a voice, a slot of its level or more (and, unless it heals,
        # not their last slot if keep_heal_slot)?
        lvl = level or golem.golem_sim.spellbook.CATALOG[spell]["level"]
        heal = golem.golem_sim.spellbook.CATALOG[spell]["tactic"] == "heal"
        if pc.bonus_spell == self.turn_id and not pc.quickening:
            # a leveled spell was cast as a bonus action
            return False
        return (
            spell in pc.data.get("spells", [])
            and self.can_cast(pc)
            and (heal or self.spare_slot(pc))
            and any(count > 0 for slot_level, count in pc.slot_levels.items() if slot_level >= lvl)
        )

    def cast(self, pc: golem.golem_sim.pc.PC, spell: str, level: int | None = None) -> int:
        # spend a slot for spell (its own level or more) -> the slot's level
        pc.casts += 1
        if pc.quickening:
            golem.golem_sim.features.sorcerer.meta(self, pc, "quickened", 2)
        self.spoke(pc)
        return pc.spend_slot(
            level or golem.golem_sim.spellbook.CATALOG.get(spell, {"level": 1})["level"]
        )

    def concentrate(self, pc: golem.golem_sim.pc.PC, spell: str) -> None:
        if pc.conc:
            self.drop_conc(pc)
        pc.conc = spell

    # ---------- healing spells (healing.py picks who and when) ----------
    # each -> None if pc can't, True if it took the action, False if the bonus action
    def healing_word(self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC) -> bool | None:
        """Healing Word on who, as a bonus action -> None if pc can't cast it, else False (the bonus
        action)."""
        if (
            "healing_word" not in pc.data.get("spells", [])
            or not pc.slots
            or self.bonus_used
            or not self.can_cast(pc)
        ):
            return None
        self.cast(pc, "healing_word")
        self.bonus_used = True
        self.heal(
            pc,
            who,
            golem.golem_sim.dice.roll(self.rng, "1d4") + pc.data["spell_mod"],
            "Healing Word",
        )
        return False

    def cure_wounds(self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC) -> bool | None:
        """Cure Wounds on who, upcast to the lowest slot whose average heal covers what's missing
        (else the highest left) -> None if pc can't cast it, else True."""
        if "cure_wounds" not in pc.data.get("spells", []) or not pc.slots or not self.can_cast(pc):
            return None
        missing = who.max_hp - who.hp
        levels = sorted(level for level, count in pc.slot_levels.items() if count > 0)
        lvl = next(
            (
                candidate
                for candidate in levels
                if 4.5 * candidate + pc.data["spell_mod"] >= missing
            ),
            levels[-1],
        )
        self.cast(pc, "cure_wounds", lvl)
        self.heal(
            pc,
            who,
            golem.golem_sim.dice.roll(self.rng, f"{lvl}d8") + pc.data["spell_mod"],
            "Cure Wounds" + (f" (level {lvl})" if lvl > 1 else ""),
        )
        return True

    def mass_healing_word(
        self, pc: golem.golem_sim.pc.PC, targets: list[golem.golem_sim.pc.PC]
    ) -> bool:
        """Mass Healing Word: a bonus action, 60 ft, up to six of targets (lowest HP first)."""
        self.cast(pc, "mass_healing_word")
        self.bonus_used = True
        for ally in sorted(targets, key=lambda ally: ally.hp)[:6]:
            self.heal(
                pc,
                ally,
                golem.golem_sim.dice.roll(self.rng, "1d4") + pc.data["spell_mod"],
                "Mass Healing Word",
            )
        return False

    def mass_cure_wounds(
        self, pc: golem.golem_sim.pc.PC, targets: list[golem.golem_sim.pc.PC]
    ) -> bool:
        """Mass Cure Wounds: the action, a 30-ft sphere, up to six of targets (lowest HP first)."""
        self.cast(pc, "mass_cure_wounds")
        for ally in sorted(targets, key=lambda ally: ally.hp)[:6]:
            self.heal(
                pc,
                ally,
                golem.golem_sim.dice.roll(self.rng, "3d8") + pc.data["spell_mod"],
                "Mass Cure Wounds",
            )
        return True

    def aura_of_vitality(self, pc: golem.golem_sim.pc.PC, first: golem.golem_sim.pc.PC) -> bool:
        # the action, concentration; then 2d6 as a bonus action each turn (vitality_pulse)
        self.cast(pc, "aura_of_vitality")
        self.concentrate(pc, "aura_of_vitality")
        self.log(f"  {pc.name} casts Aura of Vitality")
        self.vitality_pulse(pc, first)
        return True

    def vitality_pulse(self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC) -> bool | None:
        """Aura of Vitality, once it's up: 2d6 as a bonus action to someone within its 30 feet ->
        None if it can't, else False (the bonus action)."""
        if (
            pc.conc != "aura_of_vitality"
            or self.bonus_used
            or who.zone is not None
            or not (who is pc or self.together(pc, who) or self.spot(pc) == self.spot(who))
        ):
            return None
        self.bonus_used = True
        self.heal(pc, who, golem.golem_sim.dice.roll(self.rng, "2d6"), "Aura of Vitality")
        return False

    def feather_fall(self, pc: golem.golem_sim.pc.PC) -> bool:
        """A caster's reaction: no fall damage."""
        for caster in self.pcs:
            if (
                caster.up
                and caster.reaction_round != self.round
                and self.has_spell(caster, "feather_fall")
            ):
                caster.reaction_round = self.round
                self.cast(caster, "feather_fall")
                self.log(f"  {caster.name} casts Feather Fall on {pc.name}: no damage")
                return True
        return False

    # ---------- spells on the golem ----------
    def cast_on_golem(self, pc: golem.golem_sim.pc.PC, spell: str, save_bonus: int) -> None:
        """Cast Faerie Fire (Dex) or Bane (Cha) on the golem; both golem saves are -2. On a failed
        save pc concentrates on it, and Faerie Fire may light one target."""
        self.cast(pc, spell)
        total = self.golem_save_roll(pc) + save_bonus - self.bane_d4()
        ok = total < pc.data["spell_dc"]
        self.log(
            f"  {pc.name} casts {name(spell)} on the golem: its save {total} vs DC"
            f" {pc.data['spell_dc']} -> {'affected' if ok else 'resisted'}"
        )
        if ok:
            pc.conc = spell
            if spell == "faerie_fire":
                self.faerie_fire = pc.name
                # lights the lowest open seal, else the crystal
                if self.rules["faerie_fire_one_target"]:
                    open_seals = [seal for seal in self.seals if self.seals[seal] > 0]
                    self.ff_target = (
                        min(open_seals, key=lambda seal: self.seals[seal])
                        if open_seals
                        else "crystal"
                    )
                    self.log(f"  Faerie Fire outlines the {self.ff_target}")
            else:
                self.bane = pc.name

    def slow(self, pc: golem.golem_sim.pc.PC) -> bool:
        """Cast Slow on the golem: a Wis save, which Legendary Resistance can turn; on a failure pc
        concentrates on it -> True (the action)."""
        self.cast(pc, "slow")
        total = self.golem_save_roll(pc) + self.st["wis_save"] - self.bane_d4()
        ok = total < pc.data["spell_dc"] and not self.legendary_resist("Slow")
        self.log(
            f"  {pc.name} casts Slow on the golem: its Wis save {total}"
            f" vs DC {pc.data['spell_dc']} -> {'slowed' if ok else 'resisted'}"
        )
        if ok:
            self.concentrate(pc, "slow")
            self.slowed = pc
        return True

    def legendary_resist(self, what: str) -> bool:
        # a failed save it can turn into a success -> True (spends a use)
        if self.lr_left <= 0:
            return False
        self.lr_left -= 1
        self.log(f"  LEGENDARY RESISTANCE vs {what} ({self.lr_left} left)")
        return True

    def golem_save_roll(self, pc: golem.golem_sim.pc.PC) -> int:
        # the golem's d20 against pc's spell: at disadvantage with Heightened Spell
        nat = golem.golem_sim.dice.roll(self.rng, "1d20")
        if golem.golem_sim.features.sorcerer.meta(self, pc, "heightened", 3):
            nat = min(nat, golem.golem_sim.dice.roll(self.rng, "1d20"))
        return nat

    def slow_save(self) -> None:
        # at the end of each of its turns the golem repeats the Wis save against Slow
        if self.slowed:
            caster = self.slowed
            total = (
                golem.golem_sim.dice.roll(self.rng, "1d20") + self.st["wis_save"] - self.bane_d4()
            )
            if total >= caster.data["spell_dc"]:
                self.log(f"  the golem shakes off Slow (Wis {total})")
                self.drop_conc(caster)

    def golem_spell(self, pc: golem.golem_sim.pc.PC, spell: str) -> bool:
        """Faerie Fire, Bane or Slow on the golem if pc can and it isn't up yet -> True if cast."""
        if not self.has_spell(pc, spell) or pc.conc:
            return False
        if spell == "faerie_fire" and not self.faerie_fire:
            self.cast_on_golem(pc, "faerie_fire", -2)
            return True
        if spell == "bane" and not self.bane:
            self.cast_on_golem(pc, "bane", -2)
            return True
        if spell == "slow" and not self.slowed:
            return self.slow(pc)
        return False

    def cast_debuff(self, pc: golem.golem_sim.pc.PC) -> bool | None:
        # debuff tactic: the first of Faerie Fire, Slow, Bane that pc can cast
        return (
            any(
                self.golem_spell(pc, spell) for spell in golem.golem_sim.spellbook.TACTICS["debuff"]
            )
            or None
        )

    # ---------- buffs ----------
    def heroism(self, pc: golem.golem_sim.pc.PC) -> bool:
        """Concentration: Heroism on the first climber who doesn't have it -> True if cast."""
        climbers = [ally for ally in self.climbers() if not ally.heroism]
        if (
            pc.conc
            or not climbers
            or any(ally.heroism for ally in self.pcs)
            or not self.has_spell(pc, "heroism")
        ):
            return False
        self.cast(pc, "heroism")
        pc.conc = "heroism"
        climbers[0].heroism = True
        self.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
        return True

    def prebuff(self) -> None:
        """Long spells cast before the party touches the crystal: Aid (8 hours), Longstrider (1
        hour). A buff already up (scenario "start" buffs) isn't cast again."""
        # Draconic (red): 1 sorcery point for fire resistance (1 hour)
        for pc in self.pcs:
            if pc.has("elemental_affinity") and "fire_resistance" not in pc.fx and pc.sp > 0:
                pc.sp -= 1
                pc.fx["fire_resistance"] = pc
        if not self.rules["prebuff"]:
            return
        # climbers, then the frailest
        order = sorted(self.pcs, key=lambda pc: (pc.strategy["role"] != "climb", pc.max_hp))
        for caster in self.pcs:
            if caster.data.get("level", 2) <= 2:
                continue
            if self.has_spell(caster, "aid") and not any("aid" in pc.fx for pc in self.pcs):
                lvl = self.cast(caster, "aid")
                for pc in order[:3]:
                    pc.fx["aid"] = caster
                    pc.aid = 5 * (lvl - 1)
                    pc.max_hp += 5 * (lvl - 1)
                    pc.hp += 5 * (lvl - 1)
                self.log(
                    f"(before the fight) {caster.name} casts Aid: +{5 * (lvl - 1)} HP to "
                    + ", ".join(pc.name for pc in order[:3])
                )
            if self.has_spell(caster, "longstrider") and any(
                "longstrider" not in pc.fx for pc in self.pcs
            ):
                lvl = self.cast(caster, "longstrider")
                for pc in [pc for pc in order if "longstrider" not in pc.fx][:lvl]:
                    pc.fx["longstrider"] = caster
                    self.log(f"(before the fight) {caster.name} casts Longstrider on {pc.name}")

    def buff_target(self, spell: str) -> golem.golem_sim.pc.PC | None:
        climbers = [
            pc for pc in self.pcs if pc.up and pc.strategy["role"] == "climb" and spell not in pc.fx
        ]
        if spell in ("haste", "spider_climb", "enhance_ability", "shield_of_faith"):
            return climbers[0] if climbers else None
        return None

    def twin_target(self, spell: str, first: golem.golem_sim.pc.PC) -> golem.golem_sim.pc.PC | None:
        """A second ally for a Twinned buff: another climber, the stake backup, then (Haste, Enhance
        Ability) whoever is doing the most to the golem; None if there's no one."""
        if spell not in ("haste", "spider_climb", "enhance_ability"):
            return None
        ok = [pc for pc in self.pcs if pc.up and pc is not first and spell not in pc.fx]
        for pc in [pc for pc in ok if pc.strategy["role"] == "climb"] + [
            pc for pc in ok if pc.strategy["stake_backup"]
        ]:
            return pc
        if spell == "spider_climb":
            return None
        return max(ok, key=lambda pc: pc.total_body + pc.total_dmg, default=None)

    def cast_buff(self, pc: golem.golem_sim.pc.PC) -> bool | None:
        """Support tactic: the best support spell pc has that isn't up yet -> True if it took the
        action, False if a bonus action, None if nothing."""
        for spell in golem.golem_sim.spellbook.TACTICS["support"]:
            if not self.has_spell(pc, spell) or spell in ("aid", "longstrider", "feather_fall"):
                continue
            if spell == "heroism":
                if self.heroism(pc):
                    return True
                continue
            if spell in CONC and pc.conc:
                continue
            if spell == "bless":
                targets = sorted(
                    [ally for ally in self.pcs if ally.up and "bless" not in ally.fx],
                    key=lambda ally: (ally.strategy["role"] != "climb", -ally.total_dmg),
                )[:3]
                if not targets:
                    continue
                self.cast(pc, spell)
                self.concentrate(pc, spell)
                for ally in targets:
                    ally.fx["bless"] = pc
                self.log(f"  {pc.name} casts Bless on " + ", ".join(ally.name for ally in targets))
                return True
            who = self.buff_target(spell)
            if who is None:
                continue
            lvl = self.cast(pc, spell)
            self.concentrate(pc, spell)
            who.fx[spell] = pc
            self.log(f"  {pc.name} casts {name(spell)} on {who.name}")
            twin = self.twin_target(spell, who)
            if twin and golem.golem_sim.features.sorcerer.meta(self, pc, "twinned", max(1, lvl)):
                twin.fx[spell] = pc
                self.log(f"  ...and on {twin.name} (Twinned)")
            if spell == "shield_of_faith":
                self.bonus_used = True
                return False  # a bonus action
            return True
        return None

    # ---------- attack spells ----------
    def cast_attack_spell(self, pc: golem.golem_sim.pc.PC) -> bool | None:
        """Divine Favor as a bonus action; Shatter or Thunderwave as the action, keeping a slot for
        healing -> True if it took the action, else None."""
        heals = any(
            heal in pc.data.get("spells", []) for heal in golem.golem_sim.spellbook.TACTICS["heal"]
        )
        if self.has_spell(pc, "divine_favor") and not pc.conc and not self.bonus_used:
            self.cast(pc, "divine_favor")
            self.concentrate(pc, "divine_favor")
            self.bonus_used = True
            self.log(f"  {pc.name} casts Divine Favor (+1d4 radiant on weapon hits)")
        if pc.slots <= (1 if heals else 0):
            return None
        for spell, dice, near_only in (("shatter", 3, False), ("thunderwave", 2, True)):
            if self.has_spell(pc, spell) and (not near_only or (pc.near and not pc.covered)):
                lvl = self.cast(pc, spell)
                target = "body" if near_only else self.pick_target(pc)
                dmg = golem.golem_sim.features.sorcerer.spell_dice(
                    self, pc, dice + lvl - golem.golem_sim.spellbook.CATALOG[spell]["level"], 8
                )
                saved = golem.golem_sim.dice.roll(self.rng, "1d20") + self.st[
                    "con_save"
                ] - self.bane_d4() >= pc.data["spell_dc"] or (
                    target == "crystal" and self.legendary_resist(name(spell))
                )
                dmg = dmg // 2 if saved else dmg
                self.log(
                    f"  {pc.name} casts {name(spell)} at the {target}: {dmg} thunder"
                    + (" (saved)" if saved else "")
                )
                self.damage_target(pc, target, 0, magic=dmg, types=("untyped", "thunder"))
                return True
        return None

    def hunters_mark(self, pc: golem.golem_sim.pc.PC) -> bool:
        """Vengeance: Hunter's Mark as a bonus action -> True if cast."""
        wants_mark = (
            "hunters_mark" in pc.data.get("spells_always", [])
            and pc.strategy["hunters_mark"]
            and not pc.conc
            and pc.slots
        )
        if wants_mark and not self.bonus_used and self.can_cast(pc) and self.spare_slot(pc):
            pc.spend_slot()
            pc.conc, self.bonus_used = "hunters_mark", True
            self.log(f"  {pc.name} casts Hunter's Mark on the golem (+1d6 on weapon hits)")
            return True
        return False
