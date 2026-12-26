"""Checks, damage, healing and death for characters. Part of Fight (fight.py)."""

import abc

import golem.golem_sim.dice
import golem.golem_sim.fight_base
import golem.golem_sim.pc
import golem.golem_sim.settings
import golem.golem_sim.healing
import golem.golem_sim.spellcasting
import lib.events


# abstract: one part of Fight, which the other parts complete
class CharacterMixin(golem.golem_sim.fight_base.FightBase, metaclass=abc.ABCMeta):
    """Fight's checks, saves, damage, healing and death for characters."""

    def check(self, pc: golem.golem_sim.pc.PC, bonus: int, dc: int, what: str, adv: int = 0) -> int:
        """Roll d20 + bonus against dc, spending a held Bardic Inspiration or an ally's Flash of
        Genius if it turns a failure -> the margin (below 0 is a failure)."""
        total, margin = golem.golem_sim.dice.test(self.rng, bonus, dc, adv)
        note = f"{what} {total} vs DC {dc}"
        if margin < 0 and pc.inspired and margin >= -int(pc.inspired.split("d")[1]):
            die = golem.golem_sim.dice.roll(self.rng, pc.inspired)
            pc.inspired = None
            margin += die
            note += f" +BI {die}"
        if margin < 0:  # an ally's reaction (Flash of Genius)
            for ft in self.everyone():
                add = ft.help_check(pc, margin)
                if add:
                    margin += add
                    note += f" +Flash of Genius ({ft.pc.name}) {add}"
                    break
        self.log(f"  {pc.name}: {note} -> {'pass' if margin >= 0 else 'FAIL'} ({margin:+d})")
        return margin

    def save(
        self, pc: golem.golem_sim.pc.PC, kinds: list[str], dc: int, what: str, adv: int = 0
    ) -> int:
        """Roll the best of the listed saves (e.g. ["str", "dex"]) against dc -> the margin.
        Restrained means disadvantage on Dex saves, and paralyzed fails Str and Dex saves."""
        bonus = (
            max(pc.data["saves"][kind] for kind in kinds) + self.aura_bonus(pc) + self.bless_die(pc)
        )
        if pc.paralyzed and set(kinds) <= {"str", "dex"}:
            self.log(f"  {pc.name}: {what} fails automatically (paralyzed)")
            return -99
        adv += -1 if pc.restrained and kinds == ["dex"] else 0
        adv += 1 if "haste" in pc.fx and kinds == ["dex"] else 0
        if len(kinds) == 1 and kinds[0] in pc.data.get("save_adv", []):
            adv += 1  # e.g. Gnomish Cunning on Wis saves
        return self.check(
            pc,
            bonus,
            dc,
            what + (" (restrained)" if pc.restrained and kinds == ["dex"] else ""),
            max(-1, min(1, adv)),
        )

    def close(self, one: golem.golem_sim.pc.PC, other: golem.golem_sim.pc.PC) -> bool:
        """Are one and other within 10 ft (a paladin's aura)? True in the same or the next climbing
        zone, at the Legs and the golem's feet, or standing together on the ground (shares_area,
        Joseph)."""
        if one is other:
            return True
        # both climbing: the same zone or the next one (Joseph)
        if one.zone is not None and other.zone is not None:
            za, zb = (
                golem.golem_sim.settings.ZONES[one.zone],
                golem.golem_sim.settings.ZONES[other.zone],
            )
            return (
                za == zb
                or golem.golem_sim.settings.PARENT[za] == zb
                or golem.golem_sim.settings.PARENT[zb] == za
            )
        # one at the Legs, the other at the golem's feet
        if one.zone is not None or other.zone is not None:
            climber, walker = (one, other) if one.zone is not None else (other, one)
            return climber.zone_name == "Legs" and self.spot(walker) == "sword"
        return self.together(one, other)

    def skill(self, pc: golem.golem_sim.pc.PC, dc: int, what: str, adv: int = 0) -> int:
        """An Athletics or Acrobatics check (whichever is better) against dc -> the margin, with
        advantage from Enhance Ability and disadvantage when frightened."""
        if "enhance_ability" in pc.fx:
            # Bull's Strength / Cat's Grace on the climb
            adv += 1
        if pc.frightened:
            # frightened: disadvantage on ability checks
            adv = min(adv, 0) - 1
        return self.check(
            pc, max(pc.data["athletics"], pc.data["acrobatics"]), dc, what, max(-1, adv)
        )

    def hurt(self, pc: golem.golem_sim.pc.PC, amount: int, source: str) -> None:
        """Deal amount damage from source to pc, temp HP first. A hit while down is a failed death
        save; dropping to 0 can kill (massive damage), drop the stake and make a climber fall."""
        if pc.dead or amount <= 0:
            return
        damage_data: lib.events.Data = {"amount": amount, "source": source}
        pc.publish("damage", damage_data)
        amount = damage_data["amount"]
        if not pc.up:  # already at 0 HP: a hit is a failed death save
            pc.ds_fail += 1
            pc.stable = False
            self.log(f"  {pc.name} is hit while down ({source}): death save failure {pc.ds_fail}/3")
            if pc.ds_fail >= 3:
                self.die(pc, source)
            return
        absorbed = min(pc.temp, amount)
        pc.temp -= absorbed
        amount -= absorbed
        pc.taken += amount
        before = pc.hp
        pc.hp = max(0, pc.hp - amount)
        self.log(
            f"  {pc.name} takes {amount + absorbed}"
            f" ({source}){f', {absorbed} to temp HP' if absorbed else ''}: {before} -> {pc.hp} HP"
        )
        if pc.conc and amount > 0:
            if (
                pc.hp == 0
                or self.save(
                    pc,
                    ["con"],
                    max(10, amount // 2),
                    f"concentration on {golem.golem_sim.spellcasting.name(pc.conc)}",
                )
                < 0
            ):
                self.drop_conc(pc)
        if pc.hp == 0:
            pc.dropped = True
            if amount - before >= pc.max_hp:
                self.die(pc, "massive damage")
                return
            pc.ds_ok = pc.ds_fail = 0
            pc.stable = False
            self.log(f"  {pc.name} DROPS to 0 HP")
            if pc.has_stake and self.rules["stake_drops_when_down"]:
                pc.has_stake = False
                self.stake_on_ground += 1
                self.log(f"  the stake falls from {pc.name}'s hand to the cavern floor")
            if pc.zone is not None:  # unconscious climbers let go
                self.fall(pc, "unconscious")

    def burn(self, pc: golem.golem_sim.pc.PC, amount: int | str, source: str) -> None:
        """Deal fire damage to pc: a mutation may absorb it (a burning poppet); fire resistance
        halves it. amount is a number or a dice string."""
        if isinstance(amount, str):
            amount = golem.golem_sim.dice.roll(self.rng, amount)
        # every mutation sees the fire
        absorbed = [mutation.absorb_fire(pc, amount) for mutation in self.mutations]
        if any(absorbed):
            return
        if "fire" in pc.data.get("resist", []) or "fire_resistance" in pc.fx:
            amount //= 2
        self.hurt(pc, amount, source)

    def die(self, pc: golem.golem_sim.pc.PC, why: str) -> None:
        pc.dead = True
        pc.hp = 0
        self.log(f"  {pc.name} DIES ({why})")

    def drop_conc(self, pc: golem.golem_sim.pc.PC) -> None:
        """Character pc loses concentration: their buffs end, along with Faerie Fire, Bane or
        Heroism."""
        assert pc.conc is not None
        self.log(f"  {pc.name} loses concentration on {golem.golem_sim.spellcasting.name(pc.conc)}")
        self.end_buffs(pc)
        if pc.conc == "faerie_fire":
            self.faerie_fire = self.ff_target = None
        elif pc.conc == "bane":
            self.bane = None
        elif pc.conc == "heroism":
            for ally in self.pcs:
                ally.heroism = False
        pc.conc = None

    def heal(
        self, healer: golem.golem_sim.pc.PC, pc: golem.golem_sim.pc.PC, amount: int, how: str
    ) -> None:
        """healer heals pc by amount (after any mutation changes it) using how; a downed pc is back
        up with death saves reset."""
        was_down = not pc.up
        for mutation in self.mutations:
            amount = mutation.heal_amount(healer, pc, amount)
        # healing counts like damage for the sword's fallback
        healer.window_out += amount
        pc.hp = min(pc.max_hp, pc.hp + amount)
        if was_down:
            pc.ds_ok = pc.ds_fail = 0
            pc.stable = False
        self.log(f"  {healer.name} heals {pc.name} with {how} for {amount}: now {pc.hp} HP")

    def inspired_roll(self, pc: golem.golem_sim.pc.PC, kind: str) -> int:
        """Spend pc's 2014 Inspiration on this roll, if rules.inspiration says to use it for this
        kind -> 1 for advantage, else 0."""
        use = self.rules["inspiration"]
        if pc.inspiration and (use == kind or (use == "climb" and kind == "death")):
            pc.inspiration = False
            self.log(f"  {pc.name} spends Inspiration (advantage)")
            return 1
        return 0

    def spare_slot(self, pc: golem.golem_sim.pc.PC) -> bool:
        # may pc spend a slot on something other than healing? (rules.keep_heal_slot)
        heals = any(
            spell in pc.data.get("spells", []) for spell in golem.golem_sim.healing.HEAL_SPELLS
        )
        return not (self.rules["keep_heal_slot"] and heals and pc.slots <= 1)

    def death_save(self, pc: golem.golem_sim.pc.PC) -> None:
        """Roll pc's death save: a 20 brings them back at 1 HP, a 1 counts as two failures; three
        failures kill and three successes make them stable."""
        nat = self.rng.randint(1, 20)
        if self.inspired_roll(pc, "death"):
            nat = max(nat, self.rng.randint(1, 20))
        if nat == 20:
            pc.hp = 1
            self.log(f"{pc.name}: death save natural 20, back up at 1 HP")
            return
        if nat == 1:
            pc.ds_fail += 2
        elif nat < 10:
            pc.ds_fail += 1
        else:
            pc.ds_ok += 1
        self.log(f"{pc.name}: death save {nat} ({pc.ds_ok} ok / {pc.ds_fail} failed)")
        if pc.ds_fail >= 3:
            self.die(pc, "failed death saves")
        elif pc.ds_ok >= 3:
            pc.stable = True
            self.log(f"  {pc.name} is stable")

    def low(self, pc: golem.golem_sim.pc.PC) -> bool:
        return pc.up and pc.hp <= (
            pc.strategy["cover_at"] or pc.strategy["heal_at"]
        )

    def drink(self, pc: golem.golem_sim.pc.PC, who: golem.golem_sim.pc.PC | None = None) -> None:
        # pc uses their action to drink a potion of healing, or give it to who
        pc.potions -= 1
        self.heal(
            pc, who or pc, golem.golem_sim.dice.roll(self.rng, "2d4+2"), "a potion of healing"
        )
