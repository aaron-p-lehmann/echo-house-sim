"""Hitting the golem (seals, crystal, body) and the ground team's turns. Part of Fight (fight.py)."""
from .dice import roll, test, attack, damage
from .settings import *  # noqa: F401,F403
from .settings import route


class AttackMixin:
    def booming(self, part):
        # part of the golem moves willingly -> Booming Blade thunder on anyone's mark there
        for p in self.pcs:
            if p.bb_mark == part and (part == "body" or self.target_hp(part) > 0):
                p.bb_mark = None
                dmg = roll(self.rng, "1d8")
                self.log(f"  Booming Blade thunder on the {part} ({p.name}): {dmg}")
                self.damage_target(p, part, 0, magic=dmg)   # thunder: not physical

    def palm_up(self):
        # the off hand is free (one-handed sword) until a palm seal breaks
        return self.seals.get("palm", 1) > 0

    def target_hp(self, target):
        return self.crystal if target == "crystal" else self.seals.get(target, 99)

    def damage_target(self, pc, target, dmg, smashed=False, magic=0):
        # dmg = physical damage, magic = non-physical (spells, smite, thunder) to a seal, the crystal or the body
        golem_part = target == "crystal" or target in self.seals
        if self.rules["stake"] and golem_part and not (pc.has_stake and pc.zone is not None):
            return                                         # only the stake hurts seals and the crystal
        for m in self.mutations:
            dmg, magic = m.target_damage(pc, target, dmg, magic)
        dmg += magic
        if target != "body" and not golem_part:
            return                                         # a mutation's own target (e.g. the wicker cage)
        if pc.zone is None and target in HIGH and self.rules["ground_high_damage"] != 1:
            dmg = int(dmg * self.rules["ground_high_damage"])
        if target == "body":
            pc.window_body += dmg
            pc.total_body += dmg
            self.body_dmg += dmg
            self.log(f"  {dmg} to the body ({self.body_dmg} this round)")
            if self.body_dmg >= self.rules["stagger_threshold"] and not self.sweep_block:
                self.sweep_block = self.skip_shake = True
                for c in self.climbers():
                    c.adv_next = self.rules["stagger_gives_both"] or c.adv_next  # next move has advantage
                    c.power_next = self.rules["stagger_smash_bonus"] or c.power_next  # next smash doubled
                self.result["staggers"] += 1
                self.log("  THE GOLEM IS STAGGERED: no Sweep until the end of its next turn, skips next shake-off")
            return
        if self.sweep_block and self.rules["stagger_vulnerable"] and not (self.seal_steps and target != "crystal"):
            # reeling: seals and crystal take double (not covering steps)
            dmg *= 2
        pc.window_dmg += dmg
        pc.total_dmg += dmg
        if target == "crystal":
            self.crystal -= dmg
            self.log(f"  {dmg} to the crystal ({max(0, self.crystal)} left)")
            if self.crystal <= 0:
                self.log("  THE CRYSTAL SHATTERS")
            return
        self.seals[target] -= dmg
        self.log(f"  {dmg} to the {target} seal ({max(0, self.seals[target])} left)")
        if self.seals[target] <= 0:
            self.result["seal_broken"][target] = self.round
            self.log(f"  THE {target.upper()} SEAL BREAKS")
            if self.faerie_fire and self.ff_target == target:  # the lit target is gone: the caster can recast
                self.drop_conc(next(p for p in self.pcs if p.name == self.faerie_fire))
            for c in self.climbers():                          # post-break shake-off (Q12)
                if ZONES[c.zone] == SEAL_ZONE[target]:
                    penalty = 2 if smashed and c is pc else 0
                    if self.check(c, max(c.d["saves"]["str"], c.d["saves"]["dex"]) - penalty, self.st["dc"],
                                  "post-break shake-off save") < 0:
                        self.fall(c, "shaken off after the seal broke")

    def weapon_attack(self, pc, weapon, target, adv=0):
        # one attack roll with weapon (dict) at target -> True if it hit
        ac = self.st.get(f"{target}_ac", self.st["seal_ac"])   # body_ac, crystal_ac, a mutation's (cage_ac), else seal_ac
        ac -= self.golem_slowed(target)                    # Slow: -2 AC
        if self.faerie_fire and (self.ff_target is None or self.ff_target == target):
            adv += 1
        if self.golem_stunned and (target == "body" or target == "crystal" or target in self.seals):
            adv += 1                                       # attacks against a stunned creature
        if self.seals_obscured and self.obscured_disadvantage and target != "body" and pc.zone is None:
            adv = -1                                       # heavily obscured: can't see it (Faerie Fire doesn't help)
        sub_hit = 0
        for ft in pc.feats:                                # e.g. Sacred Weapon, Vow of Enmity
            h, a = ft.attack_mod(weapon, target)
            sub_hit, adv = sub_hit + h, adv + a
        if pc.restrained or pc.frightened:
            adv = min(adv, 0) - 1
        to_hit = weapon["hit"] + sub_hit + self.bless_die(pc)
        hit, crit, nat = attack(self.rng, to_hit, ac, max(-1, min(1, adv)))
        self.log(f"  {pc.name} attacks the {target} with {weapon['name']}: {nat}+{to_hit} vs AC {ac} -> {'CRIT' if crit else 'hit' if hit else 'miss'}")
        if not hit:
            return False
        dmg = damage(self.rng, *self.split(weapon["dmg"]), crit)
        magic = 0
        if weapon.get("magic"):                            # a spell attack: none of it is physical
            dmg, magic = 0, dmg
        for ft in pc.feats:                                # e.g. Hunter's Mark, Arcane Jolt, Divine Smite
            p, m = ft.on_hit(weapon, target, crit)
            dmg, magic = dmg + p, magic + m
        if pc.conc == "Divine Favor" and not (weapon.get("magic") or weapon.get("cantrip")):
            magic += damage(self.rng, "1d4", 0, crit)
        self.damage_target(pc, target, dmg, magic=magic)
        for ft in pc.feats:                                # e.g. Stunning Strike
            ft.after_hit(weapon, target)
        return True

    @staticmethod
    def split(dmg):
        # "1d6+4" -> ("1d6", 4)
        if "+" in dmg:
            dice, bonus = dmg.split("+")
            return dice, int(bonus)
        return (dmg, 0) if "d" in dmg else ("0d1", int(dmg))

    def hit_target(self, pc, target, climber=False):
        if self.rules["stake"] and (target == "crystal" or target in self.seals) and not (climber and pc.has_stake):
            target = "body"                                # without the stake, only the body is worth hitting
        if self.target_hp(target) <= 0:
            return
        if climber and self.hidden(pc, target) and self.find_seal_cost != "none":
            pc.found.add(target)                           # feeling around in the blood for it
            cost = self.find_seal_cost
            if cost == "check" and not self.bonus_used:    # a bonus action and a Perception check
                self.bonus_used = True
                bonus = pc.d.get("perception", pc.d["saves"]["wis"])
                if self.check(pc, bonus, self.find_dc or self.st["dc"], f"Perception to find the {target} seal") < 0:
                    self.log(f"  {pc.name} keeps feeling for it (action)")
                    return
            else:
                self.log(f"  {pc.name} feels around in the blood for the {target} seal ({cost})")
                if cost != "bonus" or self.bonus_used:
                    return
                self.bonus_used = True
        bb_smash = pc.s["booming_blade"] == "smash"       # Joseph's option: Booming Blade rides on the smash
        bb = pc.s["booming_blade"] is True or (pc.s["booming_blade"] == "smart" and target in BB_TRIGGERS)
        if climber and pc.s["climber_attack"] == "smash" and not bb:
            dmg = max(0, roll(self.rng, self.rules["smash_dice"]) + pc.d["str_mod"])
            if pc.power_next:                                  # the golem is reeling: the smash drives deep
                pc.power_next = False
                dmg += roll(self.rng, self.rules["smash_dice"])
                self.log(f"  (staggered golem: {pc.name}'s smash rolls double dice)")
            self.log(f"  {pc.name} smashes the {target} two-handed" + (" with Booming Blade" if bb_smash else ""))
            if bb_smash:
                pc.bb_mark = target
            self.damage_target(pc, target, dmg, smashed=True)
            return
        melee = climber or (pc.near and target in ("knee", "body")) or target in self.melee_targets
        if melee:
            weapon = pc.d["melee"]
        elif pc.ammo > 0:
            weapon = pc.d["ranged"]
            pc.ammo -= 1
        else:
            weapon = pc.d.get("fallback_ranged", pc.d["ranged"])
        if (weapon.get("cantrip") or (weapon.get("magic") and "ki_dc" not in pc.d)) and not self.can_cast(pc):
            self.log(f"  {pc.name} can't cast under the blood")
            return
        if weapon.get("cantrip"):
            self.spoke(pc)
        adv = -1 if not melee and not pc.near and weapon.get("range", 99) < 30 else 0
        if pc.covered and target in HIGH:   # a partial view from under the ceiling
            adv = -1
        attacks = 1 if bb else max([ft.attacks(weapon) or 1 for ft in pc.feats])   # e.g. Extra Attack
        hit = False
        for i in range(attacks):
            if self.target_hp(target) <= 0:
                break
            if i and weapon is pc.d.get("ranged") and pc.ammo <= 0:
                weapon = pc.d.get("fallback_ranged", weapon)
            elif i and weapon is pc.d.get("ranged"):
                pc.ammo -= 1
            if self.weapon_attack(pc, weapon, target, adv):
                hit = True
        if melee and bb:                                 # cast as a spell, so no Martial Arts or Flurry after it
            self.log(f"  ({pc.name} used Booming Blade: no bonus-action strike)")
            if hit:
                pc.bb_mark = target
        elif not self.bonus_used:                        # a bonus action after attacking (Sun Bolts, Martial Arts)
            self.first(pc, "after_attack", weapon, target, melee)

    def hidden(self, pc, target):
        # is this seal hidden in the blood from pc? (not found by them, marked by a spotter, or lit by Faerie Fire)
        return (self.seals_obscured and target in self.seals and target not in pc.found
                and target not in self.marked
                and not (self.ff_reveals and self.faerie_fire and self.ff_target == target))

    def pick_target(self, pc):
        override = [t for t in (m.ground_target(pc) for m in self.mutations) if t]
        if override:
            return override[0]                             # e.g. break a friend out of the wicker cage
        if pc.s["role"] == "body" or self.rules["stake"]:
            return "body"
        open_seals = [s for s in self.seals if self.seals[s] > 0]
        if open_seals and self.seal_steps:
            return "body"                                  # coverings are climbers' work
        if pc.covered and not self.rules["cover_shoots_high"]:
            return "knee" if "knee" in open_seals else "body"
        if not open_seals:
            return "body" if self.rules["ground_high_damage"] == 0 else "crystal"
        if pc.covered:
            open_seals = [s for s in open_seals if s not in HIDDEN_FROM_COVER]
            if not open_seals:
                return "body"
        if pc.near and "knee" in open_seals:
            return "knee"
        if self.rules["ground_high_damage"] == 0:              # high targets are climbers' work
            return "knee" if "knee" in open_seals else "body"
        return min(open_seals, key=lambda s: self.seals[s])

    def ground_turn(self, pc):
        # a ground character's whole turn by their role's moves (tests and older callers)
        from .moves import ROLES, run_moves
        run_moves(self, pc, ROLES["attack"] if pc.s["role"] == "climb" else None)

    def cast_on_golem(self, pc, spell, save_bonus):
        # Faerie Fire (Dex) or Bane (Cha) on the golem; both golem saves are -2
        pc.spend_slot()
        pc.casts += 1
        self.spoke(pc)
        total = roll(self.rng, "1d20") + save_bonus - self.bane_d4()
        ok = total < pc.d["spell_dc"]
        self.log(f"  {pc.name} casts {spell} on the golem: its save {total} vs DC {pc.d['spell_dc']} -> {'affected' if ok else 'resisted'}")
        if ok:
            pc.conc = spell
            if spell == "Faerie Fire":
                self.faerie_fire = pc.name
                if self.rules["faerie_fire_one_target"]:      # lights the lowest open seal, else the crystal
                    open_seals = [s for s in self.seals if self.seals[s] > 0]
                    self.ff_target = min(open_seals, key=lambda s: self.seals[s]) if open_seals else "crystal"
                    self.log(f"  Faerie Fire outlines the {self.ff_target}")
            else:
                self.bane = pc.name

    def threat(self, pc):
        # pc -> average damage of their best attack (used only to break ties in K)
        def avg(w):
            dice, bonus = self.split(w["dmg"])
            n, size = map(int, dice.split("d"))
            return n * (size + 1) / 2 + bonus
        return max(avg(pc.d["melee"]), avg(pc.d["ranged"]))
