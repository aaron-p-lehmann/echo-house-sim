"""Spells from the loadouts (spellbook.py) and what they do in the fight. Part of Fight (fight.py).

Buffs are kept in pc.fx as {spell: caster}; losing concentration ends the caster's. RULES.md section 19.
"""
from .dice import roll
from .spellbook import CATALOG, TACTICS

CONC = {"bless", "haste", "spider_climb", "enhance_ability", "shield_of_faith", "slow", "divine_favor",
        "aura_of_vitality"}
SINGLE_TARGET_BUFFS = ("haste", "spider_climb", "enhance_ability", "shield_of_faith")
NAMES = {s: s.replace("_", " ").title() for s in CATALOG}


class SpellMixin:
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

    def submerged(self, pc):
        return any(m.submerges(pc) for m in self.mutations)

    def can_cast(self, pc):
        # spells need a voice: not under the blood, unless the caster accepts drowning (blood setting)
        if not self.submerged(pc):
            return True
        return any(m.s.get("submerged_casting") == "drown" for m in self.mutations if hasattr(m, "submerges"))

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
        if self.submerged(pc) and pc.drowning is None:
            pc.drowning = max(1, pc.d["saves"]["con"])
            self.log(f"  {pc.name} speaks under the blood and starts to drown")

    def has_spell(self, pc, spell, level=None):
        lvl = level or CATALOG[spell]["level"]
        heal = CATALOG[spell]["tactic"] == "heal"
        return (spell in pc.d.get("spells", []) and self.can_cast(pc) and (heal or self.spare_slot(pc))
                and any(v > 0 for k, v in pc.slot_levels.items() if k >= lvl))

    def cast(self, pc, spell, level=None):
        # spend a slot for spell (its own level or more) -> the slot's level
        pc.casts += 1
        self.spoke(pc)
        return pc.spend_slot(level or CATALOG[spell]["level"])

    def concentrate(self, pc, spell):
        if pc.conc:
            self.drop_conc(pc)
        pc.conc = NAMES[spell]

    # ---------- before the fight ----------
    def prebuff(self):
        # long spells cast before the party touches the crystal: Aid (8 hours), Longstrider (1 hour)
        if not self.rules["prebuff"]:
            return
        order = sorted(self.pcs, key=lambda p: (p.s["role"] != "climb", p.max_hp))   # climbers, then the frailest
        for caster in self.pcs:
            if caster.d.get("level", 2) <= 2:
                continue
            if self.has_spell(caster, "aid") and not any("aid" in p.fx for p in self.pcs):
                lvl = self.cast(caster, "aid")
                for p in order[:3]:
                    p.fx["aid"] = caster
                    p.max_hp += 5 * (lvl - 1)
                    p.hp += 5 * (lvl - 1)
                self.log(f"(before the fight) {caster.name} casts Aid: +{5 * (lvl - 1)} HP to "
                         + ", ".join(p.name for p in order[:3]))
            if self.has_spell(caster, "longstrider"):
                lvl = self.cast(caster, "longstrider")
                for p in [p for p in order if "longstrider" not in p.fx][:lvl]:
                    p.fx["longstrider"] = caster
                    self.log(f"(before the fight) {caster.name} casts Longstrider on {p.name}")

    # ---------- support: buff move ----------
    def buff_target(self, spell):
        climbers = [p for p in self.pcs if p.up and p.s["role"] == "climb" and spell not in p.fx]
        if spell in ("haste", "spider_climb", "enhance_ability"):
            return climbers[0] if climbers else None
        if spell == "shield_of_faith":
            return climbers[0] if climbers else None
        return None

    def cast_buff(self, pc):
        # the best support spell pc has that isn't up yet -> True if it took the action, False if a bonus action
        for spell in TACTICS["support"]:
            if not self.has_spell(pc, spell) or spell in ("aid", "longstrider", "feather_fall"):
                continue
            if spell == "heroism":
                climbers = [p for p in self.climbers() if not p.heroism]
                if pc.conc or not climbers or any(p.heroism for p in self.pcs):
                    continue
                self.cast(pc, spell)
                pc.conc = "Heroism"
                climbers[0].heroism = True
                self.log(f"  {pc.name} casts Heroism on {climbers[0].name}")
                return True
            if spell in CONC and pc.conc:
                continue
            if spell == "bless":
                targets = sorted([p for p in self.pcs if p.up and "bless" not in p.fx],
                                 key=lambda p: (p.s["role"] != "climb", -p.total_dmg))[:3]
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
            self.cast(pc, spell)
            self.concentrate(pc, spell)
            who.fx[spell] = pc
            self.log(f"  {pc.name} casts {NAMES[spell]} on {who.name}")
            if spell == "shield_of_faith":
                self.bonus_used = True
                return False                               # a bonus action
            return True
        return None

    # ---------- debuff move ----------
    def cast_debuff(self, pc):
        for spell in TACTICS["debuff"]:
            if not self.has_spell(pc, spell) or pc.conc:
                continue
            if spell == "faerie_fire" and not self.faerie_fire:
                self.cast_on_golem(pc, "Faerie Fire", -2)
                return True
            if spell == "bane" and not self.bane:
                self.cast_on_golem(pc, "Bane", -2)
                return True
            if spell == "slow" and not self.slowed:
                self.cast(pc, spell)
                total = roll(self.rng, "1d20") + self.st["wis_save"] - self.bane_d4()
                ok = total < pc.d["spell_dc"]
                self.log(f"  {pc.name} casts Slow on the golem: its Wis save {total} vs DC {pc.d['spell_dc']} -> {'slowed' if ok else 'resisted'}")
                if ok:
                    self.concentrate(pc, spell)
                    self.slowed = pc
                return True
        return None

    def slow_save(self):
        # at the end of each of its turns the golem repeats the Wis save against Slow
        if self.slowed:
            c = self.slowed
            total = roll(self.rng, "1d20") + self.st["wis_save"] - self.bane_d4()
            if total >= c.d["spell_dc"]:
                self.log(f"  the golem shakes off Slow (Wis {total})")
                self.drop_conc(c)

    # ---------- attack spells ----------
    def cast_attack_spell(self, pc):
        # Divine Favor as a bonus action; Shatter or Thunderwave as the action, keeping a slot for healing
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
                dmg = roll(self.rng, f"{dice + lvl - CATALOG[spell]['level']}d8")
                saved = roll(self.rng, "1d20") + self.st["con_save"] - self.bane_d4() >= pc.d["spell_dc"]
                dmg = dmg // 2 if saved else dmg
                self.log(f"  {pc.name} casts {NAMES[spell]} at the {target}: {dmg} thunder" + (" (saved)" if saved else ""))
                self.damage_target(pc, target, 0, magic=dmg)
                return True
        return None

    # ---------- healing ----------
    def feather_fall(self, pc):
        # a caster's reaction: no fall damage
        for c in self.pcs:
            if c.up and c.reaction_round != self.round and self.has_spell(c, "feather_fall"):
                c.reaction_round = self.round
                self.cast(c, "feather_fall")
                self.log(f"  {c.name} casts Feather Fall on {pc.name}: no damage")
                return True
        return False
