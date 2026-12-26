"""What the house's haunts need on top of engine.py. Plain Python 3, stdlib only.

HauntFight is an engine.Fight that also knows about
- resistances (incorporeal haunts halve nonmagical damage; Booming Blade's thunder is halved where
  thunder is resisted) and immunities (by the name of what hurt it: the warden shrugs off Vicious
  Mockery),
- monsters whose life is in their parts (the warden: palm seal, forehead seal, then the crystal),
- spells cast nearby (the gremlins' Magic Allergy reacts to them), via on_cast(),
- frightened characters (disadvantage on attacks; a Wisdom save at the end of each of their turns),
- deaf or ear-stopped characters ("deaf"), whom a wail can't touch,
- lair actions on initiative count 20, via lair(), and units that join mid-fight (a gremlin swarm),
  via join().

The brains here: biter (a monster whose bite adds extra dice), warden, banshee, gremlin, warlord
(Mara's physical form with her lair), and blackguard (Iago, fighting for either side)."""


import random
import re
import typing

import lib.dice
import lib.engine
import lib.events
import lib.grid
import lib.settings

SPELL_WORDS = (
    "Magic Missile",
    "Vicious Mockery",
    "Faerie Fire",
    "Cure Wounds",
    "Laughter",
    "Bane",
    "Starry Wisp",
    "Sorcerous Burst",
    "Produce Flame",
    "Booming Blade",
)


class HauntFight(lib.engine.Fight):
    """An engine.Fight with what the house's haunts need (see the top of this file)."""
    # Accepted until Joseph's refactor (PR #14): the fight takes its units, grid and settings one by
    # one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        units: list[lib.engine.Unit],
        grid: lib.grid.Grid,
        tactics: lib.engine.Tactics | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__(units, grid, tactics, seed, log, rng)
        self.cast_by: bool | None = None
        # the initiative order, set when the fight runs
        self.order: list[lib.engine.Unit] = []
        self.acting: lib.engine.Unit | None = None  # whose turn it is
        self.casters: set[str] = set()  # who has cast a spell this fight

    # ---------- spells, fear ----------
    def log(self, *a: object) -> None:
        text = " ".join(str(part) for part in a)
        if self.cast_by is None and (
            any(word in text for word in SPELL_WORDS)
            or ("Thun's quarterstaff" in text and self.tactics.get("booming_blade"))
        ):
            self.cast_by = True  # Thun's quarterstaff swings are Booming Blade at the table
        super().log(*a)

    def on_cast(self, caster: lib.engine.Unit) -> None:
        pass

    def lair(self) -> None:
        pass

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if "frightened" in attacker.fx:
            adv -= 1
        return super().attack(attacker, target, weapon, adv, extra)

    def turn(self, actor: lib.engine.Unit) -> None:
        # a broken part only soaks the rest of the hit that broke it
        for unit in self.units:
            unit.data.pop("just_broke", None)
        # whose turn it is, so a part's damage can be credited (the warden's "hurting it most")
        self.cast_by = None
        self.acting = actor
        super().turn(actor)
        # who has cast a spell this fight
        if actor.pc and self.cast_by:
            self.on_cast(actor)
            self.casters = self.casters | {actor.name}
        self.cast_by = None
        fear_dc = actor.data.get("fear_dc", 13)
        if "frightened" in actor.fx and actor.up and self.save(actor, "wis", fear_dc):
            actor.fx.discard("frightened")
            self.log(f"  {actor.name} shakes off the fear")

    # ---------- damage ----------
    def file_rules(self, unit: lib.engine.Unit) -> None:
        super().file_rules(unit)
        unit.subscribe(lib.events.Subscription(self, {"hit": immunity_and_resistance}))

    def take(self, target: lib.engine.Unit, amount: int, src: str) -> int:
        """A creature whose life is in its parts (the warden) takes damage one part at a time, and
        extra damage on a part is wasted; anyone else takes it as usual."""
        data = target.data
        parts = data.get("parts_left")
        if not (parts and target.up):
            return super().take(target, amount, src)
        actor = self.acting
        # part of the same hit
        if (
            src.endswith("'s smite")
            and actor is not None
            and data.pop("just_broke", None) == actor.name
        ):
            self.log(f"   {src}: wasted, the {data['last_broken']} already broke")
            return 0
        data.pop("just_broke", None)
        part = parts[0]
        part["hp"] -= amount
        if actor is not None and actor.pc:
            data.setdefault("hurt_by", {})[actor.name] = data.get("hurt_by", {}).get(
                actor.name, 0
            ) + min(amount, max(part["hp"] + amount, 0))
        self.log(
            f"   {src} deals {amount} to {target.name}'s {part['name']}"
            f" -> {max(part['hp'], 0)}"
        )
        if part["hp"] <= 0:
            parts.pop(0)
            self.log(f"   {target.name}'s {part['name']} breaks")
            if actor is not None:
                data["just_broke"], data["last_broken"] = actor.name, part["name"]
            if parts:
                target.ac = parts[0]["ac"]
        target.hp = sum(max(piece["hp"], 0) for piece in parts)
        if not parts:
            target.hp = 0
            self.log(f"   {target.name} crumbles")
        return amount

    # ---------- the loop, with a lair and late arrivals ----------
    def join(self, unit: lib.engine.Unit, after: lib.engine.Unit) -> None:
        """unit acts right after `after` from now on, under this fight's rules (file_rules)."""
        self.units.append(unit)
        self.file_rules(unit)
        self.order.insert(self.order.index(after) + 1, unit)

    def run(self) -> typing.Self:
        self.order = sorted(
            self.units, key=lambda unit: -(self.d20() + unit.init + unit.init / 100)
        )
        return self.loop()

    def run_sorted(self) -> typing.Self:
        """run() with the initiative order already in s.units (a fight that rolls initiative its own
        way)."""
        self.order = list(self.units)
        return self.loop()

    def loop(self) -> typing.Self:
        """Plays rounds in the order already set, with lair actions at the start of each round,
        until there's a result or the round limit runs out; returns the fight."""
        while self.result is None and lib.dice.next_round(self):
            self.lair()
            self.check()
            index = 0
            while index < len(self.order) and not self.result:
                unit = self.order[index]
                self.log(f" {unit.name}")
                self.turn(unit)
                unit.publish("turn_end", {})
                self.check()
                index += 1
        self.log(f"== {self.result} after {self.round} rounds")
        return self


class EdgeFight(HauntFight):
    """A boss beside a drop (the face-stairs, the tower top), with Joseph's ideas from Dec 20 as
    tactics: legendary (actions a round): Quake (costs 2: everyone the boss can shake, DC quake_dc
    Dex save or prone; failing by 5 or more goes over the edge) when three or more foes still stand
    on their feet, else Kick (costs 1: the foe beside the boss, DC kick_dc Str save or over the
    edge). fortitude: Undead Fortitude, as a zombie's (Con save DC 5 + the damage to drop to 1
    instead of 0; radiant stops it). Going over the edge: a Dex save against catch_dc (None =
    nothing to catch) leaves them prone where they were; else they fall (fall_dice) to one of
    `landing` squares, prone and out of reach. feather_fall: Iver's reaction spell saves a faller
    the damage (if he's up, unreacted, with a slot or 2 sorcery points).
    """

    boss_name: str | None = None

    def boss(self) -> lib.engine.Unit | None:
        return next((unit for unit in self.units if unit.name == self.boss_name and unit.up), None)

    def turn(self, actor: lib.engine.Unit) -> None:
        boss = self.boss()
        # the pool refills at the start of the boss's turn
        if actor is boss:
            boss.data["la_left"] = self.tactics.get("legendary", 0)
        super().turn(actor)
        if boss and actor is not boss and boss.up and not self.result:
            self.legendary(boss)

    def over_edge(self, unit: lib.engine.Unit, why: str) -> None:
        """unit is knocked off its footing (why says how): with no catch DC and no landing it just
        falls prone; with a catch DC, a Dex save catches a hand in the wall (prone); else it falls
        over the edge."""
        if self.tactics.get("catch_dc") is None and not self.tactics.get("landing"):
            unit.fx.add("prone")
            self.log(f"   {unit.name} is knocked prone ({why})")
            return
        if (
            self.tactics.get("catch_dc") is not None
            and self.save(unit, "dex", self.tactics["catch_dc"])
        ):
            unit.fx.add("prone")
            self.log(f"   {unit.name} goes over the edge ({why}) but catches a hand in the wall")
            return
        self.fall(unit, why)

    def fall(self, faller: lib.engine.Unit, why: str) -> None:
        """faller goes over the edge and lands prone on the first free landing square, taking the
        fall's damage unless Iver casts Feather Fall."""
        landing = [tuple(square) for square in self.tactics["landing"]]
        free = [
            square
            for square in landing
            if square not in {unit.pos for unit in self.units if unit is not faller}
        ]
        self.log(f"   {faller.name} goes over the edge ({why}) and falls")
        faller.publish("fall", {"why": why})
        faller.pos = free[0] if free else landing[0]
        faller.fx.add("prone")
        faller.data = dict(faller.data, fallen=True)
        iver = next(
            (
                unit
                for unit in self.units
                if unit.name == "Iver" and unit.side == faller.side and unit.up and not unit.reacted
            ),
            None,
        )
        if self.tactics.get("feather_fall") and iver and (iver.res["slots"] or iver.res["sp"] >= 2):
            iver.reacted = True
            if iver.res["slots"]:
                iver.res["slots"] -= 1
            else:
                iver.res["sp"] -= 2
            self.log(f"   Iver: Feather Fall, {faller.name} floats down unhurt")
            return
        self.hurt(
            faller,
            self.roll(self.tactics.get("fall_dice", "2d6")),
            "the fall",
            damage_type="bludgeoning",
        )

    def legendary(self, boss: lib.engine.Unit) -> None:
        """The boss's legendary actions: Quake when three or more foes still stand (a bad miss sends
        one over the edge), else a kick at a foe beside the boss that can send them over."""
        if not boss.data.get("la_left"): return  # noqa: E701  # pylint: disable=multiple-statements
        foes = [foe for foe in self.foes_of(boss) if foe.up and not foe.data.get("fallen")]
        standing = [foe for foe in foes if "prone" not in foe.fx]
        if boss.data["la_left"] >= 2 and len(standing) >= 3:
            boss.data["la_left"] -= 2
            self.log("  (legendary) Quake")
            for foe in foes:
                total = self.d20() + foe.saves.get("dex", 0)
                dc = self.tactics.get("quake_dc", 13)
                if total >= dc: continue  # noqa: E701  # pylint: disable=multiple-statements
                if dc - total >= 5:
                    self.over_edge(foe, "the quake")
                else:
                    foe.fx.add("prone")
                    self.log(f"   {foe.name} is knocked prone (the quake)")
            return
        near = [foe for foe in foes if self.dist(boss, foe) <= 1]
        if near:
            boss.data["la_left"] -= 1
            foe = near[0]
            self.log(f"  (legendary) Kick at {foe.name}")
            if not self.save(foe, "str", self.tactics.get("kick_dc", 13)):
                self.over_edge(foe, "a kick")

    def file_rules(self, unit: lib.engine.Unit) -> None:
        super().file_rules(unit)
        unit.subscribe(lib.events.Subscription(self, {"damage": undead_fortitude}))


def immunity_and_resistance(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """A haunt fight's rule on a hit: the creature is unaffected by a source its immune_words name;
    a monster still up takes half from a nonmagical source when it resists nonmagical damage, or
    from a source its resist_words name."""
    assert isinstance(subscriber, HauntFight) and isinstance(publisher, lib.engine.Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    unit, src = publisher, data["source"]
    if any(word in src for word in unit.data.get("immune_words", ())):
        subscriber.log(f"   {src}: {unit.name} is unaffected")
        data["damage"] = 0
    elif unit.up and not unit.pc:
        if unit.data.get("resist_nonmagical") and not data["magic"]:
            data["damage"] //= 2
        elif any(word in src for word in unit.data.get("resist_words", ())):
            data["damage"] //= 2
    return True, {}


def undead_fortitude(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """An edge fight's boss with fortitude (Undead Fortitude): damage that would drop it calls for
    a Con save (DC 5 + the damage), and on a success it's left at 1 HP. Radiant damage (a smite,
    Starry Wisp) stops it; crits aren't seen here, so they don't."""
    assert isinstance(subscriber, EdgeFight) and isinstance(publisher, lib.engine.Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    boss, amount, src = publisher, data["amount"], data["source"]
    if not (boss.name == subscriber.boss_name and boss.up and subscriber.tactics.get("fortitude")):
        return True, {}
    if (
        amount >= boss.hp
        and not any(word in src for word in ("smite", "Starry Wisp"))
        and subscriber.save(boss, "con", 5 + amount)
    ):
        subscriber.log(f"   {src} would finish {boss.name}, but she clings on (Undead Fortitude)")
        data["amount"] = boss.hp - 1
    return True, {}


def critical_extra(
    fight: lib.engine.Fight,
    attacker: lib.engine.Unit,
    target: lib.engine.Unit,
    weapon: lib.engine.Weapon,
    why: str,
) -> None:
    """A hit that's a critical (a melee hit on a paralyzed creature from within 5 ft): the weapon's
    damage dice again on target. why says what made it one ("paralyzed")."""
    dice = "+".join(re.findall(r"\d*d\d+", weapon["dmg"]))
    if dice:
        fight.hurt(
            target,
            fight.roll(dice),
            f"{attacker.name}'s critical on the {why} {target.name}",
            magic=weapon.get("magic", False),
            damage_type=weapon.get("type", "untyped"),
        )


def in_range(
    fight: lib.engine.Fight, unit: lib.engine.Unit, target: lib.engine.Unit, sq: int
) -> bool:
    return fight.dist(unit, target) <= sq


# ---------- brains ----------
def biter(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """A monster with one attack whose damage expression already includes any extra dice (the
    death's heads)."""
    lib.engine.brute(fight, me)


def head(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """A gnashing death's head (Joseph, Dec 22): it bites whoever is closest, and whoever shares its
    square is closest. Among equals, a character who has cast a spell this fight comes first, then
    its last target, then the lowest AC. Tactic caster_first: a caster anywhere in reach comes
    before a non-caster in its own square."""
    casters: set[str] = getattr(fight, "casters", set())
    near = [foe for foe in fight.foes_of(me) if fight.within(me, foe, 1)]
    if not near: return biter(fight, me)  # noqa: E701  # pylint: disable=multiple-statements
    # any caster in reach beats a non-caster in its own square
    if fight.tactics.get("caster_first"):
        def rank(foe: lib.engine.Unit) -> tuple[int, int, int, int, int]:
            return (
                foe.name not in casters, fight.dist(me, foe), foe is not me.target, foe.ac, foe.hp
            )
    # whoever shares its square first, a caster among them first; then a caster beside it; then the
    # rest
    else:
        def rank(foe: lib.engine.Unit) -> tuple[int, int, int, int, int]:
            return (
                fight.dist(me, foe), foe.name not in casters, foe is not me.target, foe.ac, foe.hp
            )
    me.target = min(near, key=rank)
    fight.attack(me, me.target, me.data["weapon"])
    return None


def warden(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool | None:
    """The first warden (The Golem): one action a turn, like the first golem (golem/RULES.md Q 9).
    It goes for whoever hurt its seals and crystal most since its last turn: a slam if they're in
    reach (+3, 1d8+3, or 1d10+3 once the palm seal is broken and it holds its sword two-handed),
    otherwise the Crystal Ray at them, if it has one. With nobody hurting it, it slams a random
    standing character in reach, or walks to the nearest."""
    foes = fight.foes_of(me)
    hurt, me.data["hurt_by"] = me.data.get("hurt_by", {}), {}
    if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
    palm_gone = not any(part["name"] == "palm" for part in me.data["parts_left"])
    slam = dict(
        me.data["weapon"], dmg=me.data["two_handed"] if palm_gone else me.data["weapon"]["dmg"]
    )
    worst = max(
        (foe for foe in foes if hurt.get(foe.name)), key=lambda foe: hurt[foe.name], default=None
    )
    if worst:
        if fight.within(me, worst, 1):
            return fight.attack(me, worst, slam)
        ray = me.data.get("ray")
        if ray and fight.sees(me, worst):
            return fight.attack(me, worst, ray)
    close = [foe for foe in foes if fight.within(me, foe, 1)]
    target = fight.rng.choice(close) if close else min(foes, key=lambda foe: fight.dist(me, foe))
    if not fight.approach(me, target, 1):
        return None
    fight.attack(me, target, slam)
    return None


def banshee(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Mara's banshee (Monster Manual): she wails once, when at least `wail_at` characters who can
    hear her are within 30 ft; Horrifying Visage once, if the tactic `visage` is on; otherwise
    Corrupting Touch on the nearest character. Solid (belladonna out), she walks at 30 ft, or not at
    all if the tactic `banshee_immobile` is on (Joseph's "forcing her to the ground, where she is
    immobile")."""
    tactics = fight.tactics
    pcs = [foe for foe in fight.foes_of(me) if foe.pc]
    hearing = [
        listener for listener in pcs if "deaf" not in listener.fx and fight.dist(me, listener) <= 6
    ]
    if me.data.get("wailed") and tactics.get("wail_recharge") and fight.rng.randint(1, 6) >= 5:
        me.data["wailed"] = False
        fight.log("   her Wail recharges")
    if not me.data.get("wailed") and len(hearing) >= tactics.get("wail_at", 2):
        banshee_wail(fight, me, hearing)
        return
    if tactics.get("scream") and agonized_scream(fight, me, hearing):
        return
    if tactics.get("visage") and not me.data.get("visaged"):
        horrifying_visage(fight, me, pcs)
        return
    lib.engine.brute(fight, me)


def banshee_wail(
    fight: lib.engine.Fight, me: lib.engine.Unit, hearing: list[lib.engine.Unit]
) -> None:
    """The banshee's Wail: everyone who can hear her makes a Con save (advantage with wax); a
    failure drops them to 0, a success takes 3d6. On the face-stairs, those it drops also fall."""
    tactics = fight.tactics
    me.data["wailed"] = True
    fight.log("   she WAILS")
    dropped: list[lib.engine.Unit] = []
    for victim in hearing:  # everyone saves at once; the falls come after
        # wax in the ears: advantage, not immunity
        if fight.save(
            victim, "con", tactics.get("wail_dc", 13), 1 if "muffled" in victim.fx else 0
        ):
            fight.hurt(victim, fight.roll("3d6"), "the Wail", True, "psychic")
        else:
            fight.log(f"   {victim.name} fails and drops")
            fight.hurt(victim, victim.hp, "the Wail", magic=True)
            dropped.append(victim)
    # Puzzles & Secrets: a creature that drops to 0 on the face-stairs also falls
    if tactics.get("on_stairs"):
        for victim in dropped:
            if hasattr(fight, "fall"):
                fight.fall(victim, "the Wail")
            else:
                fight.hurt(
                    victim, fight.roll("2d6"), "the fall down the face-stairs", False, "bludgeoning"
                )


def horrifying_visage(
    fight: lib.engine.Fight, me: lib.engine.Unit, pcs: list[lib.engine.Unit]
) -> None:
    """The banshee's Horrifying Visage, once: each character who sees her makes a DC 13 Wis save or
    is frightened."""
    me.data["visaged"] = True
    fight.log("   Horrifying Visage")
    for victim in pcs:
        if fight.sees(me, victim) and not fight.save(victim, "wis", 13):
            victim.fx.add("frightened")
            fight.log(f"   {victim.name} is frightened")


def agonized_scream(
    fight: lib.engine.Fight, me: lib.engine.Unit, hearing: list[lib.engine.Unit]
) -> bool:
    """The banshee's Agonized Scream (Joseph, Dec 21): recharge 6. Everyone within 30 ft who can
    hear her makes a DC 13 Wis save (advantage with wax), taking 1d10 psychic per 20 HP she has lost
    (up to 5d10), half on a save. She uses it once she has lost at least 40 HP. Returns True if she
    screamed this turn."""
    if (
        not me.data.get("scream_ready", True)
        and not fight.tactics.get("scream_once")
        and fight.rng.randint(1, 6) == 6
    ):
        me.data["scream_ready"] = True
        fight.log("   her Agonized Scream recharges")
    scream_dice = min(5, (me.max - me.hp) // 20)
    if (
        not me.data.get("scream_ready", True)
        or scream_dice < fight.tactics.get("scream_min_dice", 2)
        or not hearing
    ):
        return False
    me.data["scream_ready"] = False
    fight.log(f"   AGONIZED SCREAM ({scream_dice}d10)")
    dropped: list[lib.engine.Unit] = []
    for victim in [listener for listener in hearing if listener.up]:
        made = fight.save(victim, "wis", 13, 1 if "muffled" in victim.fx else 0)
        damage = fight.roll(f"{scream_dice}d10")
        damp = dampener(fight, victim)
        damage = (
            int(damage * (damp[1] if made else damp[0]))
            if damp
            else (damage // 2 if made else damage)
        )
        fight.hurt(victim, damage, "Agonized Scream", True, "psychic")
        if not victim.up:
            dropped.append(victim)
    if fight.tactics.get("on_stairs"):  # everyone takes it at once; the falls come after
        for victim in dropped:
            if hasattr(fight, "fall"):
                fight.fall(victim, "Agonized Scream")
    return True


def gremlin(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """A gremlin or a swarm: bites the nearest character (lowest AC first if several are in reach).
    A swarm at half HP or less bites for less (its half_damage)."""
    if me.data.get("half_damage") and me.hp <= me.max // 2:
        me.data["weapon"] = dict(me.data["weapon"], dmg=me.data["half_damage"])
    lib.engine.brute(fight, me)


def warlord(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Mara's physical form: the engine's Battle Master (engine.fighter). If she's held in the
    pentagram (d["held_to"], a set of squares), she can't step out of it: she swings at whoever is
    in reach, else shoots her light crossbow."""
    held = me.data.get("held_to")
    if not held:
        return lib.engine.fighter(fight, me)
    foes = fight.foes_of(me)
    close = [foe for foe in foes if fight.within(me, foe, 1)]
    if close:
        me.move = 0
        return lib.engine.fighter(fight, me)
    seen = [foe for foe in foes if fight.sees(me, foe)]
    if seen:
        target = min(seen, key=lambda foe: (foe.ac, foe.hp))
        xb = me.data["crossbow"]
        fight.attack(me, target, xb)
        fight.attack(me, target, xb)  # Extra Attack
    return None


ASPECT_RANGE = 6  # squares: Dreadful Aspect reaches 30 ft, and its fear lets go beyond 30 ft
FEAR_ROUNDS = 10  # a minute


def paladin(iago: lib.engine.Unit) -> lib.engine.Unit:
    """Iago's class resources, from his settings (lib/configs/monsters/iago_drastrom.*), ready to
    spend: his smite slots, his Lay on Hands pool and his Channel Divinity."""
    iago.res["slots"] = iago.data["slots"]
    iago.res["second_level_slots"] = iago.data["second_level_slots"]
    iago.res["lay"] = iago.data["lay_on_hands"]
    iago.res["aspect"] = 1 if iago.data["aspect_dc"] else 0
    return iago


def dreadful_aspect(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool:
    """His Channel Divinity, on his first turn with two or more foes within 30 ft: each makes a
    Wisdom save or is frightened of him for a minute (the fight's rules say how it lets go). True
    if he used it (his action)."""
    if not me.res.get("aspect", 0):
        return False
    near = [foe for foe in fight.foes_of(me) if fight.within(me, foe, ASPECT_RANGE)]
    if len(near) < 2:
        return False
    me.res["aspect"] = 0
    fight.log(f"   Iago's Dreadful Aspect (DC {me.data['aspect_dc']})")
    for foe in near:
        if not fight.save(foe, "wis", me.data["aspect_dc"]):
            foe.fx.add("frightened")
            foe.data["fear_dc"] = 99  # the every-turn save doesn't apply to this fear
            foe.data["iago_fear"] = {"dc": me.data["aspect_dc"], "until": fight.round + FEAR_ROUNDS}
            fight.log(f"   {foe.name} is frightened of Iago")
    return True


def lay_on_hands(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool:
    """Lay on Hands on himself, his action (2014 rules), once he's at 40% HP or less. True if he
    used it."""
    if not me.res.get("lay", 0) or me.hp > 0.4 * me.max:
        return False
    amount = min(me.res["lay"], me.max - me.hp)
    me.res["lay"] -= amount
    fight.heal(me, amount, "Iago's Lay on Hands")
    return True


def smite(fight: lib.engine.Fight, me: lib.engine.Unit, target: lib.engine.Unit) -> None:
    """A smite on a hit while he has slots, second-level ones (3d8) first."""
    if me.res.get("second_level_slots", 0):
        me.res["second_level_slots"] -= 1
        fight.hurt(target, fight.roll("3d8"), "Iago's smite", True, "radiant")
    elif me.res.get("slots", 0):
        me.res["slots"] -= 1
        fight.hurt(target, fight.roll("2d8"), "Iago's smite", True, "radiant")


def blackguard(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Iago (NPCs & Entities), on either side: Dreadful Aspect if he has it, then Lay on Hands when
    he needs it, otherwise his greataxe, as many swings as he has (at his goes_for, else whoever's
    in reach), a smite on every hit while he has slots."""
    if dreadful_aspect(fight, me) or lay_on_hands(fight, me):
        return
    for _ in range(me.data["attacks"]):
        me.target = lib.engine.goes_for(fight, me) or lib.engine.pick_target(fight, me)
        if not me.target or not fight.approach(me, me.target, 1):
            return
        if fight.attack(me, me.target, me.data["weapon"]) and me.target.up:
            smite(fight, me, me.target)


def iago_ally(at: lib.settings.JsonValue) -> lib.engine.Unit:
    """Iago fighting beside the party at square at, with his class resources and his Scream
    Dampener ready."""
    iago = paladin(lib.engine.monster("iago_drastrom", side="party", brain=blackguard))
    iago.data["dampener_ready"] = True
    iago.pos = tuple(at)
    return iago


def box(width: int, height: int, name: str = "open ground") -> lib.settings.JsonObject:
    """A plain rectangular room of width x height squares, for places the map doesn't cover (the
    Amethyst Cavity, the lawn)."""
    return {
        "id": name,
        "name": name,
        "corners": [[0, 0], [width, 0], [width, height], [0, height]],
        "exits": [],
    }


def dampener(fight: lib.engine.Fight, target: lib.engine.Unit) -> tuple[float, float] | None:
    """Iago's Scream Dampener (NPCs & Entities): if Iago is up, has his reaction and is within 30 ft
    of the target, the scream does half, or none on a save. Returns the multiplier for (failed save,
    made save)."""
    iago = next(
        (
            unit
            for unit in fight.units
            if unit.name == "Iago Drastrom" and unit.up and unit.side == target.side
        ),
        None,
    )
    if not iago or not iago.data.get("dampener_ready") or fight.dist(iago, target) > 6:
        return None
    iago.data["dampener_ready"] = False
    fight.log(f"   Iago's dark aura soaks up the scream around {target.name}")
    return (0.5, 0)
