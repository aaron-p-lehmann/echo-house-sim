"""Barovia's blood mutation (The Golem: Blood (Barovia)). Works on any stage that lists
"blood_mutation".

Lair action: blood spreads. The seals are heavily obscured (except one a climber found and is still
at, Joseph), and for characters the blood works like
web: a Dex save at the start of their turn or restrained (break free with a Strength check).
Legendary action (2): the golem draws the blood into itself, hurting everyone in it, healing the
crystal (up to a cap per draw; Joseph: only the crystal). The seals are uncovered until the
blood spreads again.

Every open question in Open Questions (Barovia) is a setting in DEFAULTS. Override them in a stage
or scenario: "mutation_settings": {"blood_mutation": {"web_dc": 14, ...}}.
"""

import typing

import golem.golem_sim.pc
import golem.golem_sim.mutations.mutation
import golem.golem_sim.dice
import golem.golem_sim.settings
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.fight
    import golem.golem_sim.fight_base


class BloodMutation(golem.golem_sim.mutations.mutation.Mutation):
    """Barovia's blood mutation; every setting is in DEFAULTS."""
    DEFAULTS = {
        # lair action rounds it spreads the blood: "even", "odd" or "every"
        "spread_rounds": "even",
        # (the Quake keeps the other rounds; a lair action can't repeat)
        "obscures_seals": True,  # spread blood hides the seals
        # ground attacks on hidden seals and the crystal at disadvantage
        "ground_disadvantage": True,
        # a climber finding a hidden seal: "action", "bonus", "check" (a bonus action
        "find_seal_cost": "action",
        # and a Perception check; on a failure the action finds it), or "none"
        "find_dc": None,  # that check's DC (None = the golem's DC)
        # a seal a spotter marked stays visible until "broken", or until the blood "spread"s
        "marks_last": "broken",
        # the seal Faerie Fire outlines is visible through the blood (option, Joseph to decide)
        "faerie_fire_reveals": False,
        "web": True,  # the blood works like web on characters
        "web_dc": None,  # its save and escape DC (None = the golem's DC)
        "web_hits_climbers": False,  # climbers on the golem are caught too
        "web_reaches_cover": True,  # the blood reaches characters under the ceiling
        # acidic blood: dice each character in it takes at the end of their turn (Joseph's idea)
        "acid": None,
        "acid_hits_downed": True,  # ...the downed too (a hit at 0 HP is a failed death save)
        # a character lying in the blood is stuck in it, no save (Joseph: it's a web)
        "prone_stuck": True,
        # the blood is deep enough to cover a prone character: no spells (Joseph's idea)
        "deep": False,
        # a submerged character: "no" spells, or "drown" (cast, but start drowning:
        "submerged_casting": "no",
        # still under after Con-mod rounds (at least 1) = 0 HP)
        # a character who can fly hovers over the blood on the ground (Joseph)
        "flyers_above": True,
        "draw": True,  # the blood-draw legendary action
        "draw_cost": 2,
        "draw_ground_dice": "1d6",  # to each conscious character in the blood
        "draw_climber_dice": "2d6",  # to each climber
        "draw_heal_cap": 0.5,  # max crystal healing per draw, as a share of its max HP
        # leftover healing goes to damaged seals too (Joseph: only the crystal)
        "draw_heals_seals": False,
        # new blood doesn't cover a seal a climber found and is still at (Joseph);
        "keeps_found_seal": True,
        # "always": found seals stay found; False: new blood covers them all
        # after a draw the seals are visible until the blood spreads again (the doc)
        "draw_uncovers": True,
        # ...or the drawn blood covers the seals again (Joseph: it doesn't)
        "draw_covers": False,
        "draw_clears_web": True,  # drawing the blood in frees anyone it restrained (Joseph)
        # the sweep throws blood: everyone it hits on the ground saves vs the web
        "sweep_splash": False,
        # "damaged": only if the crystal (or a seal, if draws heal them) is hurt; "always"
        "draw_when": "damaged",
        "draws_per_round": 1,
    }

    def __init__(
        self, fight: "golem.golem_sim.fight.Fight", settings: lib.settings.JsonObject | None = None
    ) -> None:
        super().__init__(fight, settings)
        self.blood_up = False
        self.draws = 0
        self.obscured = False  # the seals are hidden in the blood
        self.marked: set[str] = set()  # seals a spotter has found and marked for everyone
        self.hover: dict[str, int] = {}  # a spotter's height beside the golem, in feet

    def dc(self) -> int:
        dc: int = self.settings["web_dc"] or self.fight.st["dc"]
        return dc

    def in_blood(self, pc: golem.golem_sim.pc.PC) -> bool:
        if pc.zone is not None:
            hits_climbers: bool = self.settings["web_hits_climbers"]
            return hits_climbers
        if pc.data["fly"] and self.settings["flyers_above"]:
            return False
        return not pc.covered or self.settings["web_reaches_cover"]

    def round_start(self) -> None:
        self.draws = 0

    def lair_action(self) -> bool:
        fight = self.fight
        spread = self.settings["spread_rounds"]
        if spread == "every" or (spread == "even") == (fight.round % 2 == 0):
            if not self.blood_up:
                fight.log("Lair: blood pours from the ceiling, the walls and the seals")
            self.blood_up = True
            self.obscured = self.settings["obscures_seals"]
            if self.settings["marks_last"] == "spread":
                self.marked.clear()
            self.cover_found()
            return True
        return False

    def sword_hit(self, pc: golem.golem_sim.pc.PC, crit: bool, saved: bool) -> None:
        # the sweep (and the sword) sprays blood over whoever it hits on the ground
        fight = self.fight
        if (
            self.settings["sweep_splash"]
            and self.blood_up
            and self.settings["web"]
            and self.splashable(pc)
        ):
            if fight.save(pc, ["dex"], self.dc(), "Dex save vs the splashing blood") < 0:
                pc.restrained, pc.restrain_dc = True, self.dc()
                fight.log(f"  {pc.name} is splashed and stuck in the blood (restrained)")

    def splashable(self, pc: golem.golem_sim.pc.PC) -> bool:
        # standing in the blood on the ground, and not stuck in it already
        return pc.up and pc.zone is None and not pc.restrained and self.in_blood(pc)

    def turn_end(self, actor: "golem.golem_sim.fight_base.Actor") -> None:
        # acidic blood burns whoever ends their turn in it
        fight = self.fight
        if (
            not (self.settings["acid"] and self.blood_up)
            or not isinstance(actor, golem.golem_sim.pc.PC)
            or actor.dead
            or actor.zone is not None
        ):
            return
        if not self.in_blood(actor) or (not actor.up and not self.settings["acid_hits_downed"]):
            return
        fight.hurt(
            actor, golem.golem_sim.dice.roll(fight.rng, self.settings["acid"]), "acidic blood"
        )

    # ---------- the seals hidden in the blood ----------
    def hidden(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # is this seal hidden from pc? (not found by them, not marked by a spotter, not lit by
        # Faerie Fire)
        fight = self.fight
        return (
            self.obscured
            and target in fight.seals
            and target not in pc.found
            and target not in self.marked
            and not (
                self.settings["faerie_fire_reveals"]
                and fight.faerie_fire
                and fight.ff_target == target
            )
        )

    def obscures(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # ground attacks on a hidden seal or the crystal: disadvantage (Faerie Fire doesn't help)
        return (
            self.obscured
            and self.settings["ground_disadvantage"]
            and target != "body"
            and pc.zone is None
        )

    def before_smash(self, pc: golem.golem_sim.pc.PC, target: str) -> bool:
        # a climber at a hidden seal has to find it first (find_seal_cost) -> True if that took the
        # action
        fight = self.fight
        cost = self.settings["find_seal_cost"]
        if not self.hidden(pc, target) or cost == "none":
            return False
        pc.found.add(target)  # feeling around in the blood for it
        if cost == "check" and not fight.bonus_used:  # a bonus action and a Perception check
            fight.bonus_used = True
            bonus = pc.data.get("perception", pc.data["saves"]["wis"])
            if (
                fight.check(
                    pc,
                    bonus,
                    self.settings["find_dc"] or fight.st["dc"],
                    f"Perception to find the {target} seal",
                )
                < 0
            ):
                fight.log(f"  {pc.name} keeps feeling for it (action)")
                return True
            return False
        fight.log(f"  {pc.name} feels around in the blood for the {target} seal ({cost})")
        if cost != "bonus" or fight.bonus_used:
            return True
        fight.bonus_used = True
        return False

    def spot_turn(self, pc: golem.golem_sim.pc.PC) -> bool:
        # a flyer hovers by the golem, finds seals hidden in the blood and marks them for the
        # climbers -> True if they spent the turn on it (else they fight as usual)
        fight = self.fight
        hidden = [
            seal
            for seal in fight.seals
            if fight.seals[seal] > 0 and self.obscured and seal not in self.marked
        ]
        if not hidden or not pc.data["fly"] or pc.restrained:
            self.hover[pc.name] = 0
            return False
        up = self.hover.get(pc.name, 0)
        wanted = [fight.goal(climber)[1] for climber in fight.climbers()]
        target = next((seal for seal in wanted if seal in hidden), None) or min(
            hidden,
            key=lambda seal: abs(
                golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.SEAL_ZONE[seal]] - up
            ),
        )
        height = golem.golem_sim.settings.HEIGHT[golem.golem_sim.settings.SEAL_ZONE[target]]
        speed = pc.data["fly"]
        if abs(height - up) > speed:  # not there yet: fly up (or down) toward it
            self.hover[pc.name] = up + (speed if height > up else -speed)
            fight.log(f"  {pc.name} flies toward the {target} seal ({self.hover[pc.name]} ft up)")
            return True
        self.hover[pc.name] = height
        self.marked.add(target)
        fight.log(f"  {pc.name} flies to the {target} seal, finds it in the blood and marks it")
        return True

    def submerges(self, pc: golem.golem_sim.pc.PC) -> bool:
        return (
            self.settings["deep"]
            and self.blood_up
            and pc.up
            and pc.zone is None
            and pc.prone
            and self.in_blood(pc)
        )

    def cover_found(self) -> None:
        # fresh blood covers every found seal but one a climber is still at (keeps_found_seal)
        for pc in self.fight.pcs:
            pc.found = {
                seal
                for seal in pc.found
                if self.settings["keeps_found_seal"] == "always"
                or (
                    self.settings["keeps_found_seal"]
                    and pc.up
                    and pc.zone
                    == golem.golem_sim.settings.ZONES.index(
                        golem.golem_sim.settings.SEAL_ZONE[seal]
                    )
                )
            }

    def pc_turn_start(self, pc: golem.golem_sim.pc.PC) -> None:
        fight = self.fight
        if self.blood_up and self.settings["web"] and not pc.restrained and self.in_blood(pc):
            # lying in the web: stuck, no save (Joseph)
            if pc.prone and self.settings["prone_stuck"]:
                pc.restrained, pc.restrain_dc = True, self.dc()
                fight.log(f"  {pc.name} is lying in the blood: stuck (restrained)")
            elif fight.save(pc, ["dex"], self.dc(), "Dex save vs the blood") < 0:
                pc.restrained, pc.restrain_dc = True, self.dc()
                fight.log(f"  {pc.name} is stuck in the blood (restrained)")

    def damaged(self) -> bool:
        fight = self.fight
        return 0 < fight.crystal < fight.rules["crystal_hp"] or (
            self.settings["draw_heals_seals"]
            and any(0 < hp < fight.rules["seal_hp"] for hp in fight.seals.values())
        )

    def legendary(self) -> bool:
        fight = self.fight
        if not (
            self.settings["draw"]
            and self.blood_up
            and fight.pool >= self.settings["draw_cost"]
            and self.draws < self.settings["draws_per_round"]
        ):
            return False
        if self.settings["draw_when"] == "damaged" and not self.damaged():
            return False
        fight.pool -= self.settings["draw_cost"]
        self.draws += 1
        fight.log("  LEGENDARY: the golem draws the blood into itself")
        total = 0
        for pc in fight.pcs:
            if not pc.up:
                continue
            if pc.zone is not None:
                dice = self.settings["draw_climber_dice"]
            elif self.in_blood(pc):
                dice = self.settings["draw_ground_dice"]
            else:
                continue
            dmg = golem.golem_sim.dice.roll(fight.rng, dice)
            before = pc.hp
            fight.hurt(pc, dmg, "blood draw")
            total += before - pc.hp
        self.heal(total)
        # the blood soaks into the seals and covers them
        if self.settings["draw_covers"]:
            self.obscured = True
            self.cover_found()
        elif self.settings["draw_uncovers"]:
            self.obscured = False
        if self.settings["draw_clears_web"]:
            self.blood_up = False
            for pc in fight.pcs:
                pc.restrained = False
        return True

    def heal(self, amount: int) -> None:
        """Damage drawn (amount) heals the crystal (capped) and then damaged seals; broken seals
        stay broken."""
        fight = self.fight
        cap = int(self.settings["draw_heal_cap"] * fight.rules["crystal_hp"])
        if 0 < fight.crystal < fight.rules["crystal_hp"]:
            healed = min(amount, cap, fight.rules["crystal_hp"] - fight.crystal)
            fight.crystal += healed
            amount -= healed
            fight.log(f"  the crystal heals {healed}")
        if self.settings["draw_heals_seals"]:
            for seal, hp in fight.seals.items():
                if amount <= 0:
                    break
                if 0 < hp < fight.rules["seal_hp"]:
                    healed = min(amount, fight.rules["seal_hp"] - hp)
                    fight.seals[seal] += healed
                    amount -= healed
                    fight.log(f"  the {seal} seal heals {healed}")
