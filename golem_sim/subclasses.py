"""Subclass features that matter against the golem (RULES.md section 16). Part of Fight (fight.py).

Paladin: Sacred Weapon (Devotion), Vow of Enmity and Hunter's Mark (Vengeance).
Bard: Cutting Words (Lore), Combat Inspiration (Valor).
Artificer: Eldritch Cannon and Explosive Cannon (Artillerist); Steel Defender and Arcane Jolt (Battle
Smith); Shield (both). Each is a per-character strategy switch.
"""
from .dice import roll, attack, damage
from .settings import ZONES


class SubclassMixin:
    def golem_part(self, target):
        return target in ("body", "crystal", "knee") or target in self.seals

    # ---------- the start of a character's turn ----------
    def subclass_turn(self, pc):
        # bonus actions and actions used before the character's normal turn -> True if it took the action
        self.jolted = False
        if pc.has("vow_of_enmity") and pc.s["vow_of_enmity"] and not pc.vow and not self.bonus_used:
            pc.vow = self.bonus_used = True                # 1 minute: longer than any fight here
            self.log(f"  {pc.name} swears a Vow of Enmity against the golem (advantage on attacks)")
        elif ("hunters_mark" in pc.d.get("spells_always", []) and pc.s["hunters_mark"] and not pc.conc
              and pc.slots and not self.bonus_used):
            pc.spend_slot()
            pc.conc, self.bonus_used = "Hunter's Mark", True
            self.log(f"  {pc.name} casts Hunter's Mark on the golem (+1d6 on weapon hits)")
        if pc.has("sacred_weapon") and pc.s["sacred_weapon"] and not pc.sacred and pc.zone is None:
            pc.sacred = True                               # Channel Divinity, the action, 1 minute
            self.log(f"  {pc.name} channels Sacred Weapon (+{pc.d['spell_mod']} to weapon attacks)")
            return True
        if pc.has("eldritch_cannon") and pc.s["cannon"] and pc.cannon is None and pc.zone is None:
            pc.cannon = pc.s["cannon"]                     # the action, free once a day
            self.log(f"  {pc.name} builds an Eldritch Cannon ({pc.cannon})")
            return True
        return False

    def subclass_after(self, pc):
        # bonus actions after the character's normal turn: the cannon or the steel defender
        if self.bonus_used or not pc.up or self.over:
            return
        if pc.cannon:
            self.bonus_used = True
            self.fire_cannon(pc)
        elif pc.has("steel_defender") and pc.s["steel_defender"] and pc.defender_hp > 0:
            self.bonus_used = True
            self.defender_rend(pc)

    # ---------- the artillerist's cannon ----------
    def fire_cannon(self, pc):
        boom = "+1d8" if pc.has("explosive_cannon") else ""
        if pc.cannon == "protector":                       # temp HP to the artificer and whoever stands with him
            amt = roll(self.rng, "1d8") + pc.d["spell_mod"]
            for p in [q for q in self.pcs if q.up and (q is pc or self.together(q, pc))]:
                p.temp = max(p.temp, amt)
            self.log(f"  {pc.name}'s cannon (Protector) gives {amt} temp HP to those near it")
            return
        target = self.pick_target(pc)
        if self.target_hp(target) <= 0:
            return
        hit_bonus = pc.d["spell_dc"] - 8                   # spell attack: proficiency + Int
        weapon = {"name": "Force Ballista", "hit": hit_bonus, "dmg": "2d8" + boom, "magic": True}
        self.weapon_attack(pc, weapon, target)

    # ---------- the battle smith's steel defender ----------
    def defender_rend(self, pc):
        # Force-Empowered Rend at the golem's legs: the knee seal if there is one, else the body
        target = "knee" if self.seals.get("knee", 0) > 0 and not self.rules["stake"] else "body"
        hit_bonus = pc.d["spell_dc"] - 8
        weapon = {"name": "Steel Defender's Rend", "hit": hit_bonus,
                  "dmg": f"1d8+{pc.d['proficiency_bonus']}", "magic": True, "defender": True}
        self.weapon_attack(pc, weapon, target)

    # ---------- damage riders on a character's own hits ----------
    def subclass_attack_bonus(self, pc, weapon, target):
        # -> (extra to hit, advantage) for this attack
        spell = weapon.get("magic") or weapon.get("cantrip")
        bonus = pc.d["spell_mod"] if pc.sacred and not spell else 0
        adv = 1 if pc.vow and self.golem_part(target) else 0
        return bonus, adv

    def subclass_damage(self, pc, weapon, crit):
        # -> (physical, magic) extra damage on a hit
        phys = magic = 0
        spell = weapon.get("magic") or weapon.get("cantrip")
        if pc.conc == "Hunter's Mark" and not spell:
            phys += damage(self.rng, "1d6", 0, crit)
        if (pc.has("arcane_jolt") and pc.s["arcane_jolt"] and pc.jolts and not self.jolted
                and (weapon.get("magic_weapon") or weapon.get("defender"))):
            pc.jolts -= 1
            self.jolted = True                             # once a turn
            magic += damage(self.rng, "2d6", 0, crit)
            self.log(f"  {pc.name} adds an Arcane Jolt ({pc.jolts} left)")
        return phys, magic

    # ---------- reactions against the golem's attacks ----------
    def before_golem_attack(self, target):
        # -> disadvantage (-1) from a steel defender standing at the golem's feet next to the target
        if target.zone is not None or not target.near or target.covered:
            return 0
        for p in self.pcs:
            if (p.has("steel_defender") and p.s["steel_defender"] and p.defender_hp > 0 and p.up
                    and p.defender_round != self.round):
                p.defender_round = self.round
                self.log(f"  {p.name}'s steel defender deflects the attack on {target.name} (disadvantage)")
                return -1
        return 0

    def golem_attack(self, target, w, adv, label):
        # the golem's attack roll at target, with everyone's reactions -> (hit, crit)
        b = self.bane_d4()
        adv = max(-1, min(1, adv + self.before_golem_attack(target)))
        hit, crit, nat = attack(self.rng, w["hit"] - b, target.d["ac"], adv)
        total = nat + w["hit"] - b
        self.log(f"  {label} at {target.name}: {nat}+{w['hit']}{f'-{b} bane' if b else ''} vs AC {target.d['ac']} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
        if hit and not crit:
            hit = self.turn_aside(target, total - target.d["ac"])
        return hit, crit

    def turn_aside(self, target, margin):
        # a hit by `margin` (0 = exactly the AC): reactions that can make it miss -> still a hit?
        die_max = lambda die: int(die.split("d")[1])
        if target.inspired and target.inspired_valor and margin < die_max(target.inspired):
            die = roll(self.rng, target.inspired)           # Combat Inspiration: the die on AC
            target.inspired = None
            self.log(f"  {target.name} spends Combat Inspiration: +{die} AC")
            if die > margin:
                return False
            margin -= die
        for p in self.pcs:                                  # Cutting Words: a Lore bard's reaction
            if (p.has("cutting_words") and p.s["cutting_words"] and p.up and p.bi_uses
                    and p.reaction_round != self.round and margin < die_max(p.d["inspiration_die"])):
                p.bi_uses -= 1
                p.reaction_round = self.round
                die = roll(self.rng, p.d["inspiration_die"])
                self.log(f"  {p.name} uses Cutting Words: -{die} ({p.bi_uses} left)")
                if die > margin:
                    return False
                margin -= die
                break
        if ("shield" in target.d.get("spells_always", []) and target.s["shield"] and target.slots
                and target.reaction_round != self.round and margin < 5 and target.up):
            target.spend_slot()                             # +5 AC; the sim counts it for this attack only
            target.reaction_round = self.round
            self.log(f"  {target.name} casts Shield (+5 AC)")
            return False
        return True
