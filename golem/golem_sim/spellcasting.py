"""Every spell the sim plays, defined once: who it's for, what it costs, what it does (RULES.md
section 19). Part of Fight (fight.py). The moves (moves.py, healing.py) only decide which to cast.

Spells are named by their catalog key (spellbook.py), concentration too (pc.conc = "bless"). Buffs
are kept in pc.fx as {spell: caster}; losing concentration ends the caster's.
"""

from .dice import roll
from .spellbook import CATALOG, TACTICS
from .features.sorcerer import meta, spell_dice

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


def name(spell):
    # "aura_of_vitality" -> "Aura of Vitality" (for the log)
    special = {"hunters_mark": "Hunter's Mark"}
    if spell in special:
        return special[spell]
    words = spell.split("_")
    return " ".join(w if i and w in ("of", "the") else w.title() for i, w in enumerate(words))


class SpellMixin:
    """Fight's spells: the numbers buffs change, healing spells, spells on the golem, buffs and
    attack spells."""
    lr_left = 0  # Fight.__init__ (fight.py) sets the real value

    # ---------- numbers the buffs change ----------
    def ac(self, pc):
        return pc.d["ac"] + 2 * ("shield_of_faith" in pc.fx) + 2 * ("haste" in pc.fx)

    def speed(self, pc):
        s = pc.d["speed"] + 10 * ("longstrider" in pc.fx)
        return s * 2 if "haste" in pc.fx else s

    def bless_die(self, pc):
        return roll(self.rng, "1d4") if "bless" in pc.fx else 0

    def golem_slowed(self, target):
        # Slow: -2 AC on the golem's parts
        return 2 if self.slowed and self.golem_part(target) else 0

    def end_buffs(self, caster):
        for p in self.pcs:
            for s in [s for s, c in p.fx.items() if c is caster and s in CONC]:
                del p.fx[s]
        if self.slowed is caster:
            self.slowed = None

    # ---------- casting at all ----------
    def submerged(self, pc):
        return any(m.submerges(pc) for m in self.mutations)

    def can_cast(self, pc):
        # spells need a voice: not under the blood, unless the caster accepts drowning (blood
        # setting)
        if not self.submerged(pc):
            return True
        if pc.sp and (pc.d.get("metamagic") or {}).get("subtle") and pc.has("metamagic"):
            return True  # Subtle Spell: no voice needed
        return any(
            m.s.get("submerged_casting") == "drown"
            for m in self.mutations
            if hasattr(m, "submerges")
        )

    def breathe(self, pc):
        # start of pc's turn: back in the air, or one breath closer to drowning
        if not self.submerged(pc):
            pc.drowning = None
        elif pc.drowning is not None:
            pc.drowning -= 1
            self.log(f"  {pc.name} is drowning in the blood ({pc.drowning} rounds of breath left)")
            if pc.drowning <= 0:
                pc.drowning = None
                self.hurt(pc, pc.hp, "drowning in the blood")

    def spoke(self, pc):
        # pc cast a spell: under the blood that costs their breath
        if self.submerged(pc) and pc.drowning is None and not meta(self, pc, "subtle"):
            pc.drowning = max(1, pc.d["saves"]["con"])
            self.log(f"  {pc.name} speaks under the blood and starts to drown")

    def knows(self, pc, spell):
        return spell in pc.d.get("spells", []) or spell in pc.d.get("spells_always", [])

    def has_spell(self, pc, spell, level=None):
        # can pc cast spell now: known, a voice, a slot of its level or more (and, unless it heals,
        # not their last slot if keep_heal_slot)?
        lvl = level or CATALOG[spell]["level"]
        heal = CATALOG[spell]["tactic"] == "heal"
        if pc.bonus_spell == self.turn_id and not pc.quickening:
            # a leveled spell was cast as a bonus action
            return False
        return (
            spell in pc.d.get("spells", [])
            and self.can_cast(pc)
            and (heal or self.spare_slot(pc))
            and any(v > 0 for k, v in pc.slot_levels.items() if k >= lvl)
        )

    def cast(self, pc, spell, level=None):
        # spend a slot for spell (its own level or more) -> the slot's level
        pc.casts += 1
        if pc.quickening:
            meta(self, pc, "quickened", 2)
        self.spoke(pc)
        return pc.spend_slot(level or CATALOG.get(spell, {"level": 1})["level"])

    def concentrate(self, pc, spell):
        if pc.conc:
            self.drop_conc(pc)
        pc.conc = spell

    # ---------- healing spells (healing.py picks who and when) ----------
    # each -> None if pc can't, True if it took the action, False if the bonus action
    def healing_word(self, pc, who):
        """Healing Word on who, as a bonus action -> None if pc can't cast it, else False (the bonus
        action)."""
        if (
            "healing_word" not in pc.d.get("spells", [])
            or not pc.slots
            or self.bonus_used
            or not self.can_cast(pc)
        ):
            return None
        self.cast(pc, "healing_word")
        self.bonus_used = True
        self.heal(pc, who, roll(self.rng, "1d4") + pc.d["spell_mod"], "Healing Word")
        return False

    def cure_wounds(self, pc, who):
        """Cure Wounds on who, upcast to the lowest slot whose average heal covers what's missing
        (else the highest left) -> None if pc can't cast it, else True."""
        if "cure_wounds" not in pc.d.get("spells", []) or not pc.slots or not self.can_cast(pc):
            return None
        missing = who.max_hp - who.hp
        levels = sorted(k for k, v in pc.slot_levels.items() if v > 0)
        lvl = next((L for L in levels if 4.5 * L + pc.d["spell_mod"] >= missing), levels[-1])
        self.cast(pc, "cure_wounds", lvl)
        self.heal(
            pc,
            who,
            roll(self.rng, f"{lvl}d8") + pc.d["spell_mod"],
            "Cure Wounds" + (f" (level {lvl})" if lvl > 1 else ""),
        )
        return True

    def mass_healing_word(self, pc, targets):
        # bonus action, 60 ft: up to six
        self.cast(pc, "mass_healing_word")
        self.bonus_used = True
        for p in sorted(targets, key=lambda p: p.hp)[:6]:
            self.heal(pc, p, roll(self.rng, "1d4") + pc.d["spell_mod"], "Mass Healing Word")
        return False

    def mass_cure_wounds(self, pc, targets):
        # the action, a 30-ft sphere: up to six
        self.cast(pc, "mass_cure_wounds")
        for p in sorted(targets, key=lambda p: p.hp)[:6]:
            self.heal(pc, p, roll(self.rng, "3d8") + pc.d["spell_mod"], "Mass Cure Wounds")
        return True

    def aura_of_vitality(self, pc, first):
        # the action, concentration; then 2d6 as a bonus action each turn (vitality_pulse)
        self.cast(pc, "aura_of_vitality")
        self.concentrate(pc, "aura_of_vitality")
        self.log(f"  {pc.name} casts Aura of Vitality")
        self.vitality_pulse(pc, first)
        return True

    def vitality_pulse(self, pc, who):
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
        self.heal(pc, who, roll(self.rng, "2d6"), "Aura of Vitality")
        return False

    def feather_fall(self, pc):
        # a caster's reaction: no fall damage
        for c in self.pcs:
            if c.up and c.reaction_round != self.round and self.has_spell(c, "feather_fall"):
                c.reaction_round = self.round
                self.cast(c, "feather_fall")
                self.log(f"  {c.name} casts Feather Fall on {pc.name}: no damage")
                return True
        return False

    # ---------- spells on the golem ----------
    def cast_on_golem(self, pc, spell, save_bonus):
        """Cast Faerie Fire (Dex) or Bane (Cha) on the golem; both golem saves are -2. On a failed
        save pc concentrates on it, and Faerie Fire may light one target."""
        self.cast(pc, spell)
        total = self.golem_save_roll(pc) + save_bonus - self.bane_d4()
        ok = total < pc.d["spell_dc"]
        self.log(
            f"  {pc.name} casts {name(spell)} on the golem: its save {total} vs DC"
            f" {pc.d['spell_dc']} -> {'affected' if ok else 'resisted'}"
        )
        if ok:
            pc.conc = spell
            if spell == "faerie_fire":
                self.faerie_fire = pc.name
                # lights the lowest open seal, else the crystal
                if self.rules["faerie_fire_one_target"]:
                    open_seals = [s for s in self.seals if self.seals[s] > 0]
                    self.ff_target = (
                        min(open_seals, key=lambda s: self.seals[s]) if open_seals else "crystal"
                    )
                    self.log(f"  Faerie Fire outlines the {self.ff_target}")
            else:
                self.bane = pc.name

    def slow(self, pc):
        """Cast Slow on the golem: a Wis save, which Legendary Resistance can turn; on a failure pc
        concentrates on it -> True (the action)."""
        self.cast(pc, "slow")
        total = self.golem_save_roll(pc) + self.st["wis_save"] - self.bane_d4()
        ok = total < pc.d["spell_dc"] and not self.legendary_resist("Slow")
        self.log(
            f"  {pc.name} casts Slow on the golem: its Wis save {total} vs DC {pc.d['spell_dc']} ->"
            f" {'slowed' if ok else 'resisted'}"
        )
        if ok:
            self.concentrate(pc, "slow")
            self.slowed = pc
        return True

    def legendary_resist(self, what):
        # a failed save it can turn into a success -> True (spends a use)
        if self.lr_left <= 0:
            return False
        self.lr_left -= 1
        self.log(f"  LEGENDARY RESISTANCE vs {what} ({self.lr_left} left)")
        return True

    def golem_save_roll(self, pc):
        # the golem's d20 against pc's spell: at disadvantage with Heightened Spell
        d = roll(self.rng, "1d20")
        if meta(self, pc, "heightened", 3):
            d = min(d, roll(self.rng, "1d20"))
        return d

    def slow_save(self):
        # at the end of each of its turns the golem repeats the Wis save against Slow
        if self.slowed:
            c = self.slowed
            total = roll(self.rng, "1d20") + self.st["wis_save"] - self.bane_d4()
            if total >= c.d["spell_dc"]:
                self.log(f"  the golem shakes off Slow (Wis {total})")
                self.drop_conc(c)

    def golem_spell(self, pc, spell):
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

    def cast_debuff(self, pc):
        # debuff tactic: the first of Faerie Fire, Slow, Bane that pc can cast
        return any(self.golem_spell(pc, s) for s in TACTICS["debuff"]) or None

    # ---------- buffs ----------
    def heroism(self, pc):
        """Concentration: Heroism on the first climber who doesn't have it -> True if cast."""
        climbers = [p for p in self.climbers() if not p.heroism]
        if (
            pc.conc
            or not climbers
            or any(p.heroism for p in self.pcs)
            or not self.has_spell(pc, "heroism")
        ):
            return False
        self.cast(pc, "heroism")
        pc.conc = "heroism"
        climbers[0].heroism = True
        self.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
        return True

    def prebuff(self):
        """Long spells cast before the party touches the crystal: Aid (8 hours), Longstrider (1
        hour). A buff already up (scenario "start" buffs) isn't cast again."""
        # Draconic (red): 1 sorcery point for fire resistance (1 hour)
        for p in self.pcs:
            if p.has("elemental_affinity") and "fire_resistance" not in p.fx and p.sp > 0:
                p.sp -= 1
                p.fx["fire_resistance"] = p
        if not self.rules["prebuff"]:
            return
        # climbers, then the frailest
        order = sorted(self.pcs, key=lambda p: (p.s["role"] != "climb", p.max_hp))
        for caster in self.pcs:
            if caster.d.get("level", 2) <= 2:
                continue
            if self.has_spell(caster, "aid") and not any("aid" in p.fx for p in self.pcs):
                lvl = self.cast(caster, "aid")
                for p in order[:3]:
                    p.fx["aid"] = caster
                    p.aid = 5 * (lvl - 1)
                    p.max_hp += 5 * (lvl - 1)
                    p.hp += 5 * (lvl - 1)
                self.log(
                    f"(before the fight) {caster.name} casts Aid: +{5 * (lvl - 1)} HP to "
                    + ", ".join(p.name for p in order[:3])
                )
            if self.has_spell(caster, "longstrider") and any(
                "longstrider" not in p.fx for p in self.pcs
            ):
                lvl = self.cast(caster, "longstrider")
                for p in [p for p in order if "longstrider" not in p.fx][:lvl]:
                    p.fx["longstrider"] = caster
                    self.log(f"(before the fight) {caster.name} casts Longstrider on {p.name}")

    def buff_target(self, spell):
        climbers = [p for p in self.pcs if p.up and p.s["role"] == "climb" and spell not in p.fx]
        if spell in ("haste", "spider_climb", "enhance_ability", "shield_of_faith"):
            return climbers[0] if climbers else None
        return None

    def twin_target(self, spell, first, caster):
        """A second ally for a Twinned buff: another climber, the stake backup, then (Haste, Enhance
        Ability) whoever is doing the most to the golem; None if there's no one."""
        if spell not in ("haste", "spider_climb", "enhance_ability"):
            return None
        ok = [p for p in self.pcs if p.up and p is not first and spell not in p.fx]
        for p in [p for p in ok if p.s["role"] == "climb"] + [p for p in ok if p.s["stake_backup"]]:
            return p
        if spell == "spider_climb":
            return None
        return max(ok, key=lambda p: p.total_body + p.total_dmg, default=None)

    def cast_buff(self, pc):
        """Support tactic: the best support spell pc has that isn't up yet -> True if it took the
        action, False if a bonus action, None if nothing."""
        for spell in TACTICS["support"]:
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
                    [p for p in self.pcs if p.up and "bless" not in p.fx],
                    key=lambda p: (p.s["role"] != "climb", -p.total_dmg),
                )[:3]
                if not targets:
                    continue
                self.cast(pc, spell)
                self.concentrate(pc, spell)
                for p in targets:
                    p.fx["bless"] = pc
                self.log(f"  {pc.name} casts Bless on " + ", ".join(p.name for p in targets))
                return True
            who = self.buff_target(spell)
            if who is None:
                continue
            lvl = self.cast(pc, spell)
            self.concentrate(pc, spell)
            who.fx[spell] = pc
            self.log(f"  {pc.name} casts {name(spell)} on {who.name}")
            twin = self.twin_target(spell, who, pc)
            if twin and meta(self, pc, "twinned", max(1, lvl)):
                twin.fx[spell] = pc
                self.log(f"  ...and on {twin.name} (Twinned)")
            if spell == "shield_of_faith":
                self.bonus_used = True
                return False  # a bonus action
            return True
        return None

    # ---------- attack spells ----------
    def cast_attack_spell(self, pc):
        """Divine Favor as a bonus action; Shatter or Thunderwave as the action, keeping a slot for
        healing -> True if it took the action, else None."""
        heals = any(s in pc.d.get("spells", []) for s in TACTICS["heal"])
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
                dmg = spell_dice(self, pc, dice + lvl - CATALOG[spell]["level"], 8)
                saved = roll(self.rng, "1d20") + self.st["con_save"] - self.bane_d4() >= pc.d[
                    "spell_dc"
                ] or (target == "crystal" and self.legendary_resist(name(spell)))
                dmg = dmg // 2 if saved else dmg
                self.log(
                    f"  {pc.name} casts {name(spell)} at the {target}: {dmg} thunder"
                    + (" (saved)" if saved else "")
                )
                self.damage_target(pc, target, 0, magic=dmg)
                return True
        return None

    def hunters_mark(self, pc):
        """Vengeance: Hunter's Mark as a bonus action -> True if cast."""
        if (
            "hunters_mark" in pc.d.get("spells_always", [])
            and pc.s["hunters_mark"]
            and not pc.conc
            and pc.slots
            and not self.bonus_used
            and self.can_cast(pc)
            and self.spare_slot(pc)
        ):
            pc.spend_slot()
            pc.conc, self.bonus_used = "hunters_mark", True
            self.log(f"  {pc.name} casts Hunter's Mark on the golem (+1d6 on weapon hits)")
            return True
        return False
