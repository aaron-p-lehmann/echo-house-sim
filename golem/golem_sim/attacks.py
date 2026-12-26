"""Hitting the golem (seals, crystal, body) and the ground team's turns. Part of Fight
(fight.py)."""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.settings
import golem.golem_sim.moves
import golem.golem_sim.spellbook
import lib.events
import lib.settings


# abstract: one part of Fight, which the other parts complete
class AttackMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's attacks on the golem: damage to the seals, crystal and body, weapon attacks, and the
    ground characters' targets and turns."""

    def booming(self, part: str) -> None:
        # part of the golem moves willingly -> Booming Blade thunder on anyone's mark there
        for pc in self.pcs:
            if pc.bb_mark == part and (part == "body" or self.target_hp(part) > 0):
                pc.bb_mark = None
                dmg = golem.golem_sim.dice.roll(self.rng, "1d8")
                self.log(f"  Booming Blade thunder on the {part} ({pc.name}): {dmg}")
                self.damage_target(pc, part, 0, magic=dmg, types=("untyped", "thunder"))

    def palm_up(self) -> bool:
        # the off hand is free (one-handed sword) until a palm seal breaks
        return self.seals.get("palm", 1) > 0

    def target_hp(self, target: str) -> int:
        return self.crystal if target == "crystal" else self.seals.get(target, 99)

    # Accepted until Joseph's refactor (PR #14): a hit's facts, each its own keyword
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def damage_target(
        self,
        pc: golem.golem_sim.pc.PC,
        target: str,
        dmg: int,
        smashed: bool = False,
        magic: int = 0,
        types: tuple[str, str] = ("untyped", "magic"),
    ) -> None:
        """A hit from pc on a seal, the crystal or the body: dmg physical damage and magic
        non-physical damage (spells, smite, thunder), of the types in types. Each part is published
        as "hit" on the golem, whose subscribers can change it; then come the stake and mutation
        rules, then each part above 0 is published as "damage" (whose subscribers can change it
        too) and their total is dealt; this may stagger the golem or break a seal."""
        dmg, magic = publish_hit(self.monster, pc, target, (dmg, magic), types)
        golem_part = target == "crystal" or target in self.seals
        totem = False
        if self.rules["stake"] and golem_part and not (pc.has_stake and pc.zone is not None):
            if not (pc.has_stake and self.rules["stake_ground_dice"]):
                # only the stake hurts seals and the crystal
                return
            # the stake as a totem
            totem, dmg, magic = (
                True,
                golem.golem_sim.dice.roll(self.rng, self.rules["stake_ground_dice"]),
                0,
            )
        for mutation in self.mutations:
            dmg, magic = mutation.target_damage(pc, target, dmg, magic)
        dmg = sum(
            publish_damage(self.monster, pc, target, damage_type, amount)
            for damage_type, amount in zip(types, (dmg, magic))
        )
        # anything it hits, for the sword's fallback target
        pc.window_out += dmg
        if target != "body" and not golem_part:
            # a mutation's own target (e.g. the wicker cage)
            return
        if (
            pc.zone is None
            and target in golem.golem_sim.settings.HIGH
            and self.rules["ground_high_damage"] != 1
            and not totem
            and not (self.seal_steps and target != "crystal")
        ):  # a covering step is a step
            dmg = int(dmg * self.rules["ground_high_damage"])
        if target == "body":
            self.damage_body(pc, dmg)
            return
        if (
            self.sweep_block
            and self.rules["stagger_vulnerable"]
            and not (self.seal_steps and target != "crystal")
        ):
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
        self.damage_seal(pc, target, dmg, smashed)

    def damage_body(self, pc: golem.golem_sim.pc.PC, dmg: int) -> None:
        """Deal dmg (already counted by damage_target) to the golem's body: enough this round
        staggers it (no Sweep, no shake-off next turn)."""
        pc.window_body += dmg
        pc.total_body += dmg
        self.body_dmg += dmg
        self.log(f"  {dmg} to the body ({self.body_dmg} this round)")
        if self.body_dmg >= self.rules["stagger_threshold"] and not self.sweep_block:
            self.sweep_block = self.skip_shake = True
            self.result["staggers"] += 1
            self.log(
                "  THE GOLEM IS STAGGERED: no Sweep until the end of its next turn, skips next"
                " shake-off"
            )

    def damage_seal(self, pc: golem.golem_sim.pc.PC, target: str, dmg: int, smashed: bool) -> None:
        """Deal dmg from pc to the target seal; if it breaks, the crystal may flare, Faerie Fire on
        it ends, and climbers in its zone make the post-break shake-off save (smashed: pc's own
        save is at -2)."""
        self.seals[target] -= dmg
        self.log(f"  {dmg} to the {target} seal ({max(0, self.seals[target])} left)")
        if self.seals[target] <= 0:
            self.result["seal_broken"][target] = self.round
            self.log(f"  THE {target.upper()} SEAL BREAKS")
            floor = self.rules["crystal_after_seals"]
            if floor and not any(hp > 0 for hp in self.seals.values()) and self.crystal < floor:
                self.crystal = floor
                self.log(f"  the crystal flares: {floor} HP")
            # the lit target is gone: the caster can recast
            if self.faerie_fire and self.ff_target == target:
                self.drop_conc(
                    next(caster for caster in self.pcs if caster.name == self.faerie_fire)
                )
            # post-break shake-off (Q12)
            for climber in (self.climbers() if self.rules["post_break_shake"] else []):
                if climber.zone_name == golem.golem_sim.settings.SEAL_ZONE[target]:
                    penalty = 2 if smashed and climber is pc else 0
                    if (
                        self.check(
                            climber,
                            max(climber.data["saves"]["str"], climber.data["saves"]["dex"])
                            - penalty,
                            self.st["dc"],
                            "post-break shake-off save",
                        )
                        < 0
                    ):
                        self.fall(climber, "shaken off after the seal broke")

    def weapon_attack(
        self, pc: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, target: str, adv: int = 0
    ) -> bool:
        """Make one attack roll with weapon (a dict) at target and deal its damage on a hit -> True
        if it hit."""
        # body_ac, crystal_ac, a mutation's (cage_ac), else seal_ac
        seal_ac: int = self.st["seal_ac"]
        ac: int = self.st.get(f"{target}_ac", seal_ac)
        ac -= self.golem_slowed(target)  # Slow: -2 AC
        sub_hit, adv = self.attack_modifiers(pc, weapon, target, adv)
        to_hit = weapon["hit"] + sub_hit + self.bless_die(pc)
        hit, crit, nat = golem.golem_sim.dice.attack(self.rng, to_hit, ac, max(-1, min(1, adv)))
        self.log(
            f"  {pc.name} attacks the {target} with {weapon['name']}: {nat}+{to_hit} vs AC {ac} ->"
            f" {'CRIT' if crit else 'hit' if hit else 'miss'}"
        )
        if not hit:
            return False
        dmg, magic = self.hit_damage(pc, weapon, target, crit)
        self.damage_target(pc, target, dmg, magic=magic, types=weapon_types(weapon))
        for ft in pc.feats:  # e.g. Stunning Strike
            ft.after_hit(weapon, target)
        return True

    def attack_modifiers(
        self, pc: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, target: str, adv: int
    ) -> tuple[int, int]:
        """pc's attack with weapon at target -> (extra to hit, advantage: above 0 advantage, below
        0 disadvantage), starting from adv: Faerie Fire, a stunned golem, mutations that obscure,
        features, and conditions."""
        if self.faerie_fire and (self.ff_target is None or self.ff_target == target):
            adv += 1
        if self.golem_stunned and (target == "body" or target == "crystal" or target in self.seals):
            adv += 1  # attacks against a stunned creature
        if any(mutation.obscures(pc, target) for mutation in self.mutations):
            # heavily obscured: can't see it (Faerie Fire doesn't help)
            adv = -1
        sub_hit = 0
        for ft in pc.feats:  # e.g. Sacred Weapon, Vow of Enmity
            hit_bonus, adv_bonus = ft.attack_mod(weapon, target)
            sub_hit, adv = sub_hit + hit_bonus, adv + adv_bonus
        if pc.restrained or pc.frightened or self.hook("attack_disadvantage", pc):
            adv = min(adv, 0) - 1
        return sub_hit, adv

    def hit_damage(
        self, pc: golem.golem_sim.pc.PC, weapon: lib.settings.JsonObject, target: str, crit: bool
    ) -> tuple[int, int]:
        """Roll the damage of pc's hit with weapon on target -> (physical, magic): a spell attack's
        is all magic; features (e.g. Hunter's Mark, Arcane Jolt, Divine Smite) and Divine Favor add
        to it."""
        dmg = golem.golem_sim.dice.damage(self.rng, *self.split(weapon["dmg"]), crit)
        magic = 0
        if weapon.get("magic"):  # a spell attack: none of it is physical
            dmg, magic = 0, dmg
        # e.g. Hunter's Mark, Arcane Jolt, Divine Smite
        for ft in pc.feats:
            extra_physical, extra_magic = ft.on_hit(weapon, target, crit)
            dmg, magic = dmg + extra_physical, magic + extra_magic
        if pc.conc == "divine_favor" and not (weapon.get("magic") or weapon.get("cantrip")):
            magic += golem.golem_sim.dice.damage(self.rng, "1d4", 0, crit)
        return dmg, magic

    @staticmethod
    def split(dmg: str) -> tuple[str, int]:
        # "1d6+4" -> ("1d6", 4)
        if "+" in dmg:
            dice, bonus = dmg.split("+")
            return dice, int(bonus)
        return (dmg, 0) if "d" in dmg else ("0d1", int(dmg))

    def hit_target(self, pc: golem.golem_sim.pc.PC, target: str, climber: bool = False) -> None:
        """Character pc attacks target: a climber's two-handed smash, or their melee or ranged
        weapon (with Extra Attack or Booming Blade), then any bonus-action strike."""
        if (
            self.rules["stake"]
            and (target == "crystal" or target in self.seals)
            and not (pc.has_stake and (climber or self.rules["stake_ground_dice"]))
        ):
            # without the stake, only the body is worth hitting
            target = "body"
        if self.target_hp(target) <= 0:
            return
        if climber and self.hook("before_smash", pc, target):
            # e.g. feeling around in the blood for the seal
            return
        # Joseph's option: Booming Blade rides on the smash
        bb_smash = pc.strategy["booming_blade"] == "smash"
        bb = pc.strategy["booming_blade"] is True or (
            pc.strategy["booming_blade"] == "smart"
            and target in golem.golem_sim.settings.BB_TRIGGERS
        )
        if (
            climber
            and pc.strategy["climber_attack"] == "smash"
            and not bb
            and self.rules["climber_smash"]
        ):
            self.two_handed_smash(pc, target, bb_smash)
            return
        melee, weapon = self.choose_weapon(pc, target, climber)
        if (
            weapon.get("cantrip") or (weapon.get("magic") and "ki_dc" not in pc.data)
        ) and not self.can_cast(pc):
            self.log(f"  {pc.name} can't cast under the blood")
            return
        if weapon.get("cantrip"):
            self.spoke(pc)
        adv = -1 if not melee and not pc.near and weapon.get("range", 99) < 30 else 0
        # a partial view from under the ceiling
        if pc.covered and target in golem.golem_sim.settings.HIGH:
            adv = -1
        # e.g. Extra Attack
        attacks = 1 if bb else max(ft.attacks(weapon) or 1 for ft in pc.feats)
        shot = (
            self.rules["stake_fire"]
            and pc.has_stake
            and pc.zone is None
            and self.rules["stake_ground_dice"]
            and (target == "crystal" or target in self.seals)
        )
        if shot:
            # firing the stake: one attack roll, nothing after (Joseph)
            attacks = 1
        hit, weapon = self.make_attacks(pc, weapon, target, adv, attacks)
        if melee and bb:
            if hit:
                pc.bb_mark = target
            # cast as a spell, so no Martial Arts or Flurry after it
            if not pc.data.get("booming_blade_bonus_strike"):
                self.log(f"  ({pc.name} used Booming Blade: no bonus-action strike)")
                return
        # a bonus action after attacking (Sun Bolts, Martial Arts)
        if not self.bonus_used and not shot:
            self.first(pc, "after_attack", weapon, target, melee)

    def two_handed_smash(self, pc: golem.golem_sim.pc.PC, target: str, bb_smash: bool) -> None:
        """A climber smashes target two-handed (with Booming Blade riding on it if bb_smash)."""
        dmg = max(
            0, golem.golem_sim.dice.roll(self.rng, self.rules["smash_dice"]) + pc.data["str_mod"]
        )
        self.log(
            f"  {pc.name} smashes the {target} two-handed"
            + (" with Booming Blade" if bb_smash else "")
        )
        if bb_smash:
            pc.bb_mark = target
        self.damage_target(pc, target, dmg, smashed=True, types=("bludgeoning", "magic"))

    def choose_weapon(
        self, pc: golem.golem_sim.pc.PC, target: str, climber: bool
    ) -> tuple[bool, lib.settings.JsonObject]:
        """pc's weapon against target -> (melee?, weapon): melee for a climber, near the knee or
        body, or a mutation's melee target; else ranged while there's ammunition (using one), else
        the fallback ranged weapon."""
        melee = climber or (pc.near and target in ("knee", "body")) or target in self.melee_targets
        if melee:
            weapon = pc.data["melee"]
        elif pc.ammo > 0:
            weapon = pc.data["ranged"]
            pc.ammo -= 1
        else:
            weapon = pc.data.get("fallback_ranged", pc.data["ranged"])
        return melee, weapon

    def make_attacks(
        self,
        pc: golem.golem_sim.pc.PC,
        weapon: lib.settings.JsonObject,
        target: str,
        adv: int,
        attacks: int,
    ) -> tuple[bool, lib.settings.JsonObject]:
        """pc makes up to attacks attack rolls with weapon at target (stopping once it's broken; a
        ranged weapon uses ammunition, then the fallback) -> (any hit?, the weapon used last)."""
        hit = False
        ranged: lib.settings.JsonObject | None = pc.data.get("ranged")
        for index in range(attacks):
            if self.target_hp(target) <= 0:
                break
            if index and weapon is ranged and pc.ammo <= 0:
                weapon = pc.data.get("fallback_ranged", weapon)
            elif index and weapon is ranged:
                pc.ammo -= 1
            if self.weapon_attack(pc, weapon, target, adv):
                hit = True
        return hit, weapon

    def pick_target(self, pc: golem.golem_sim.pc.PC) -> str:
        """Pick what ground character pc attacks: a mutation's target, the body, or an open seal
        (the knee when near, else the seal with the fewest hit points left)."""
        totem = pc.has_stake and self.rules["stake"] and self.rules["stake_ground_dice"]
        override = [
            target
            for target in (mutation.ground_target(pc) for mutation in self.mutations)
            if target
        ]
        if override:
            # e.g. break a friend out of the wicker cage
            return override[0]
        if pc.strategy["role"] == "body" or (self.rules["stake"] and not totem):
            return "body"
        open_seals = [seal for seal in self.seals if self.seals[seal] > 0]
        if open_seals and self.seal_steps and not self.ground_steps:
            return "body"  # coverings are climbers' work
        return self.pick_open_seal(pc, open_seals)

    def pick_open_seal(self, pc: golem.golem_sim.pc.PC, open_seals: list[str]) -> str:
        """Pick what ground character pc attacks among open_seals (the unbroken seals): the knee
        when near, else the seal with the fewest hit points left; the body or crystal when they
        can't reach any."""
        if pc.covered and not self.rules["cover_shoots_high"]:
            return "knee" if "knee" in open_seals else "body"
        if not open_seals:
            return "body" if self.rules["ground_high_damage"] == 0 else "crystal"
        if pc.covered:
            open_seals = [
                seal
                for seal in open_seals
                if seal not in golem.golem_sim.settings.HIDDEN_FROM_COVER
            ]
            if not open_seals:
                return "body"
        if pc.near and "knee" in open_seals:
            return "knee"
        if self.rules["ground_high_damage"] == 0:  # high targets are climbers' work
            return "knee" if "knee" in open_seals else "body"
        return min(open_seals, key=lambda seal: self.seals[seal])

    def ground_turn(self, pc: golem.golem_sim.pc.PC) -> None:
        # a ground character's whole turn by their role's moves (tests and older callers)
        golem.golem_sim.moves.run_moves(
            self.as_fight(),
            pc,
            (
                golem.golem_sim.moves.tactic_moves(golem.golem_sim.spellbook.ROLE_TACTICS["attack"])
                if pc.strategy["role"] == "climb"
                else None
            ),
        )

    def avg_dmg(self, weapon: lib.settings.JsonObject) -> float:
        dice, bonus = self.split(weapon["dmg"])
        count, size = map(int, dice.split("d"))
        return count * (size + 1) / 2 + bonus

    def threat(self, pc: golem.golem_sim.pc.PC) -> float:
        # pc -> average damage of their best attack (used only to break ties in K)
        return max(self.avg_dmg(pc.data["melee"]), self.avg_dmg(pc.data["ranged"]))


def weapon_types(weapon: lib.settings.JsonObject) -> tuple[str, str]:
    """The types of a hit with weapon: (its physical part, its magic part). The magic part is the
    weapon's own type for a spell attack, and "magic" for what features add (it carries no type
    yet)."""
    return weapon["type"], weapon["type"] if weapon.get("magic") else "magic"


def publish_hit(
    monster: lib.events.Publisher,
    pc: golem.golem_sim.pc.PC,
    target: str,
    amounts: tuple[int, int],
    types: tuple[str, str],
) -> tuple[int, int]:
    """Publish pc's hit on the golem's target as "hit" on monster, one part per type: amounts are
    (physical, magic); the physical part goes out even at 0 when there's no magic part. Its
    subscribers can change each part -> (physical, magic) after them."""
    after = list(amounts)
    for index, (damage_type, amount) in enumerate(zip(types, amounts)):
        if not amount and (index or amounts[1]):
            continue
        hit_data: lib.events.Data = {
            "attacker": pc,
            "target": target,
            "type": damage_type,
            "damage": amount,
        }
        monster.publish("hit", hit_data)
        after[index] = hit_data["damage"]
    return after[0], after[1]


def publish_damage(
    monster: lib.events.Publisher,
    pc: golem.golem_sim.pc.PC,
    target: str,
    damage_type: str,
    amount: int,
) -> int:
    """Publish one part of pc's damage to the golem's target as "damage" on monster, if it's above
    0; its subscribers can change it -> the amount after them."""
    if amount <= 0:
        return amount
    damage_data: lib.events.Data = {
        "amount": amount,
        "source": pc.name,
        "target": target,
        "type": damage_type,
    }
    monster.publish("damage", damage_data)
    return int(damage_data["amount"])
