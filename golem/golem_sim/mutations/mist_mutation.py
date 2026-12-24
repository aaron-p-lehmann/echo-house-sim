"""Mordent's mist mutation (The Golem: Mist (Mordent), Mordent smash). Works on any stage that lists
"mist_mutation".

Ghostly: the golem resists physical damage to its seals, its crystal and toward a stagger, unless
belladonna keeps it corporeal.
Lair action: the wind, silver fog like the Apparatus's tornado, blows characters out of position.
Chains form the first time it blows; a character holding one keeps their place, and loose chains
swing into people.
Legendary action (2): it turns incorporeal and is tossed up to 60 ft. Climbers at a seal hold on
with an Acrobatics check (DC 16); anyone else falls. If it passes through stone, a climber holding
on chooses: be dragged through (6d6) or let go and fall. Belladonna doesn't stop the toss, but while
it keeps the golem corporeal, climbers aren't dislodged.

Every open question in Open Questions (Mordent) is a setting in DEFAULTS. Override them in a stage
or scenario: "mutation_settings": {"mist_mutation": {"belladonna": true, ...}}.
"""

from . import Mutation
from ..dice import roll, attack, damage
from ..settings import ZONES, SEAL_ZONE


class MistMutation(Mutation):
    """Mordent's mist mutation: ghostly, the wind and its chains, and the toss; every setting is in
    DEFAULTS."""
    DEFAULTS = {
        # ghostly
        "ghostly": True,  # resists physical damage to seals, crystal and stagger
        "belladonna": False,  # True: corporeal all fight, whoever has it (a quick switch)
        # where a belladonna carrier (strategy "belladonna") must be:
        "belladonna_where": "anywhere",
        # "climber" (on the golem), "open_or_climber" (not under the
        # ceiling), or "anywhere"
        # the wind (lair action)
        "wind": True,
        "wind_rounds": "even",  # "even", "odd" or "every" (the Quake keeps the other rounds)
        "wind_dc": None,  # Str save to keep your place (None = the golem's DC)
        "wind_moves_ground": True,  # a ground character who fails is blown out of position:
        # out of cover, or between in and out of sword reach
        "wind_hits_climbers": True,  # a climber who fails is blown off (falls)
        "wind_damage": None,  # dice for anyone who fails, e.g. "1d6" (None = no damage)
        # dice (Joseph): anyone drifting through the storm (flying, Feather Fall,
        "wind_blows_drifters": None,
        # Slow Fall) is blown across the cavern: this damage, prone, out of reach;
        # flyers can't hold the chains and save against the wind at disadvantage
        # dice: while belladonna keeps the golem solid, the storm's gusts turn solid too;
        "solid_gusts": None,
        # at each round's start every flyer in the air makes a Str save at disadvantage
        # or is slammed (this damage) and knocked prone (test, 2026-12-06)
        # the ghost-mist itself (Joseph 2026-12-06, tests)
        "cold": None,  # dice: at each round's start the mist chills every conscious character
        "cold_save": True,  # Con save (golem's DC) for half
        # the storm blows out from the crystal on the sword's tip (Joseph): the cold and
        "from_crystal": False,
        # the wind miss climbers until they're at the crystal itself ("cold": only the cold)
        # the seals and crystal are hidden in the mist: ground attacks at disadvantage,
        "obscure_seals": False,
        # a climber finds a seal with a Perception check (bonus action; on a failure
        # the action finds it); the wind swirls the mist and hides them again
        "obscure_crystal": True,  # the crystal hides in the mist too
        "damp_healing": None,  # fraction healing is cut to, e.g. 0.5 ("reverse turning")
        "damp_save": None,  # e.g. "wis": the healer saves (golem's DC) to heal in full
        # the chains
        "chains": True,  # appear the first time the wind blows, and stay
        # chains hang from the golem too (Joseph, test): climbers have advantage on
        "climber_chains": False,
        # the wind's save and on holding on through the toss
        "hold_chain_cost": "bonus",  # what holding one takes each turn: "bonus", "action" or "free"
        "holders_auto_save": True,  # holding a chain means the wind can't move you
        "loose_chain_attacks": 1,  # loose chains swinging into ground characters each wind
        "chain_attack": {"hit": 5, "dice": "1d8", "bonus": 0},
        # the incorporeal toss (legendary)
        "toss": True,
        "toss_cost": 2,
        "tosses_per_round": 1,
        "toss_when": "climbers",  # "climbers": only with a climber on it; "always"
        "stagger_blocks_toss": True,  # a staggered golem can't turn incorporeal (Joseph)
        "toss_hold_dc": 16,  # Acrobatics to hold on at a seal
        "toss_others_catch": False,  # climbers not at a seal get the usual catch save as they fall
        "stone_chance": 0.5,  # chance the toss passes through stone
        "stone_dice": "6d6",  # being dragged through it
        "stone_choice": "smart",  # "hold", "let_go", or "smart" (let go if the drag could drop you)
    }

    def __init__(self, fight, settings=None):
        super().__init__(fight, settings)
        self.chains_out = False
        self.tosses = 0

    def corporeal(self):
        """Is the golem solid right now? True with no ghostly, or with belladonna where it
        counts."""
        if self.s["belladonna"] or not self.s["ghostly"]:
            return True
        where = self.s["belladonna_where"]
        for p in self.fight.pcs:
            if p.dead or not p.s["belladonna"]:
                continue
            on_golem = p.zone is not None
            if where == "anywhere" or on_golem or (where == "open_or_climber" and not p.covered):
                return True
        return False

    # ---------- ghostly ----------
    def target_damage(self, pc, target, physical, magic):
        if self.corporeal() or physical <= 0:
            return physical, magic
        return physical // 2, magic  # resistance to physical damage

    # ---------- the wind and chains ----------
    def round_start(self):
        self.tosses = 0
        f = self.fight
        if self.s["solid_gusts"] and self.corporeal():
            for p in [p for p in f.pcs if p.airborne]:
                if (
                    f.save(
                        p, ["str"], self.s["wind_dc"] or f.st["dc"], "Str save vs a solid gust", -1
                    )
                    < 0
                ):
                    f.hurt(p, roll(f.rng, self.s["solid_gusts"]), "a solid gust")
                    if p.up:
                        p.prone = True
                        f.log(f"  {p.name} is slammed out of the air, prone")

        if self.s["cold"]:
            for p in [p for p in f.pcs if p.up and not self.sheltered(p)]:
                amount = roll(f.rng, self.s["cold"])
                if (
                    self.s["cold_save"]
                    and f.save(p, ["con"], f.st["dc"], "Con save vs the ghost-mist") >= 0
                ):
                    amount //= 2
                if "cold" in p.d.get("resist", []):
                    amount //= 2
                f.hurt(p, amount, "the ghost-mist")

    # ---------- the ghost-mist ----------
    def sheltered(self, p):
        return self.s["from_crystal"] and p.zone is not None and ZONES[p.zone] != "Blade"

    def obscures(self, pc, target):
        return (
            self.s["obscure_seals"]
            and target != "body"
            and pc.zone is None
            and (target != "crystal" or self.s["obscure_crystal"])
        )

    def before_smash(self, pc, target):
        # a climber feels for the seal in the mist: Perception as a bonus action, else the action
        f = self.fight
        if self.s["obscure_seals"] is not True or target not in f.seals or target in pc.found:
            return False
        pc.found.add(target)
        if not f.bonus_used:
            f.bonus_used = True
            bonus = pc.d.get("perception", pc.d["saves"]["wis"])
            if (
                f.check(pc, bonus, f.st["dc"], f"Perception to find the {target} seal in the mist")
                >= 0
            ):
                return False
        f.log(f"  {pc.name} feels around in the mist for the {target} seal (action)")
        return True

    def heal_amount(self, healer, pc, amount):
        f = self.fight
        if not self.s["damp_healing"]:
            return amount
        if (
            self.s["damp_save"]
            and f.save(
                healer, [self.s["damp_save"]], f.st["dc"], "save vs the golem's reverse turning"
            )
            >= 0
        ):
            return amount
        return max(1, int(amount * self.s["damp_healing"]))

    def lair_action(self):
        f = self.fight
        r = self.s["wind_rounds"]
        if not self.s["wind"] or not (r == "every" or (r == "even") == (f.round % 2 == 0)):
            return False
        if self.s["obscure_seals"]:
            for p in f.pcs:
                p.found = set()  # the wind swirls the mist over the seals again
        f.log(
            "Lair: the wind howls through the cavern"
            + ("" if self.chains_out or not self.s["chains"] else "; chains form out of the mist")
        )
        self.chains_out = self.chains_out or self.s["chains"]
        dc = self.s["wind_dc"] or f.st["dc"]
        for p in f.pcs:
            if not p.up or (self.sheltered(p) and self.s["from_crystal"] != "cold"):
                continue
            drifter = self.s["wind_blows_drifters"] and p.airborne
            if p.holding_chain and self.s["holders_auto_save"] and not drifter:
                f.log(f"  {p.name} holds on to a chain")
                continue
            adv = -1 if drifter else int(bool(self.s["climber_chains"] and p.zone is not None))
            if f.save(p, ["str"], dc, "Str save vs the wind", adv) >= 0:
                continue
            if drifter:
                self.blown(p, "flying")
                continue
            if self.s["wind_damage"]:
                f.hurt(p, roll(f.rng, self.s["wind_damage"]), "the wind")
            if p.zone is not None and p.up and self.s["wind_hits_climbers"]:
                f.fall(p, "blown off by the wind")
            elif p.zone is None and self.s["wind_moves_ground"]:
                if p.covered:
                    p.covered = False
                    f.log(f"  {p.name} is blown out from under the ceiling")
                else:
                    p.near = not p.near
                    f.log(f"  {p.name} is blown {'into' if p.near else 'out of'} the sword's reach")
        if self.chains_out:
            loose = [p for p in f.ground() if p.up and not p.holding_chain]
            for _ in range(self.s["loose_chain_attacks"]):
                if not loose:
                    break
                target = f.rng.choice(loose)
                w = self.s["chain_attack"]
                hit, crit, nat = attack(f.rng, w["hit"], f.ac(target))
                f.log(
                    f"  a loose chain swings at {target.name}: {nat}+{w['hit']} ->"
                    f" {'hit' if hit else 'miss'}"
                )
                if hit:
                    f.hurt(target, damage(f.rng, w["dice"], w["bonus"], crit), "a loose chain")
        return True

    def pc_turn_start(self, pc):
        # ground characters grab a chain once they're out (their strategy "hold_chain", default yes)
        f = self.fight
        pc.holding_chain = False
        if not (self.chains_out and pc.zone is None and pc.s.get("hold_chain", True)) or (
            self.s["wind_blows_drifters"] and pc.airborne
        ):  # nothing to brace against in the air
            return
        cost = self.s["hold_chain_cost"]
        if cost == "bonus" and not f.bonus_used:
            f.bonus_used = True
            pc.holding_chain = True
        elif cost == "free":
            pc.holding_chain = True
        elif cost == "action":
            pc.holding_chain = pc.s.get("hold_chain_with_action", False)

    # ---------- the incorporeal toss ----------
    def at_a_seal(self, c):
        return (
            any(ZONES[c.zone] == SEAL_ZONE[s] for s, hp in self.fight.seals.items() if hp > 0)
            or ZONES[c.zone] == "Blade"
        )

    def legendary(self):
        f = self.fight
        climbers = f.climbers()
        if not (
            self.s["toss"]
            and f.pool >= self.s["toss_cost"]
            and self.tosses < self.s["tosses_per_round"]
        ):
            return False
        if self.s["toss_when"] == "climbers" and not climbers:
            return False
        if self.s["stagger_blocks_toss"] and f.sweep_block:
            return False  # reeling from a stagger
        if self.corporeal() and self.s["toss_when"] == "climbers":
            return False  # pointless: climbers aren't dislodged
        f.pool -= self.s["toss_cost"]
        self.tosses += 1
        stone = f.rng.random() < self.s["stone_chance"]
        f.log(
            "  LEGENDARY: the golem turns to mist and is tossed across the cavern"
            + (", through the stone wall" if stone else "")
        )
        if self.corporeal():
            return True
        for c in climbers:
            if not self.at_a_seal(c):
                if self.s["toss_others_catch"]:
                    f.fall(c, "the golem blew away beneath them")
                else:
                    self.drop(c)
                continue
            if (
                f.skill(
                    c,
                    self.s["toss_hold_dc"],
                    "Acrobatics to hold on to the seal",
                    int(bool(self.s["climber_chains"])),
                )
                < 0
            ):
                self.drop(c)
                continue
            if stone:
                choice = self.s["stone_choice"]
                if choice == "smart":
                    worst = 6 * int(self.s["stone_dice"].split("d")[0])
                    choice = "let_go" if c.hp <= worst * 0.6 else "hold"
                if choice == "hold":
                    f.hurt(c, roll(f.rng, self.s["stone_dice"]), "dragged through the stone")
                else:
                    f.fall(c, "let go before the stone")
        return True

    def blown(self, pc, how):
        if not self.s["wind_blows_drifters"]:
            return False
        f = self.fight
        pc.zone, pc.near, pc.covered, pc.prone = None, False, False, True
        f.log(f"  the storm catches {pc.name} {how} and slams them across the cavern")
        f.hurt(pc, roll(f.rng, self.s["wind_blows_drifters"]), "the storm")
        return True

    def drop(self, c):
        # a climber left hanging in the air: falls with no catch (the body has moved away)
        self.fight.fall(c, "the golem vanished from under them", catch=False)
