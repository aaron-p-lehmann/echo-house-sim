"""The first warden and the gnashing death's heads in the Gallery (Room 4) vs the party, on the
general engine (../lib/engine.py through ../lib/haunts.py). Its settings:
../lib/configs/fights/gallery.defaults.json (where the party starts, the warden at the tower door,
the heads in the corners, and the tower ward's harp, a rule of this fight), inheriting
fight.defaults.json and checked against gallery.schema.json. The monsters' own settings are in
../lib/configs/monsters/first_warden.* and gnashing_deaths_head.*. The party and its level aren't in
its settings: they're given when it's run. On the command line they default to Joseph's party
(party/load.py PARTY) at level 2. From the repo's top folder:
    python3 -m gallery.gallery --log --seed 7             one fight, blow by blow
    python3 -m gallery.gallery --fights 2000 --level 3    counts over many fights, at level 3
    python3 -m gallery.gallery --party Thun,Nokka,Iver    another party, in marching order
    python3 -m gallery.gallery '{"caster_first": true}'   any of the fight's settings changed
A monster in the fight's groups is its kind and what this fight changes, such as
{"inherits": "monsters/gnashing_deaths_head", "name": "Death's head 4"}; a fourth head is a fourth
entry in the heads group."""

import random
import typing

import lib.command_line
import lib.engine
import lib.events
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# its settings: ../lib/configs/fights/gallery.*. lineup.py gives it the party when it runs it
FIGHT = "gallery"
WARDEN = "monsters/first_warden"
HEAD = "monsters/gnashing_deaths_head"


# The Gallery's south wall, between it and the hallway (Joseph's map): the line y = 6, from x = 3 to
# x = 6, with the door in it from x = 4.5 to 5.5 (the 5 ft around x = 5)*
SOUTH_WALL_Y = 6
SOUTH_WALL_ENDS = (3, 6)  # its west and east ends
DOOR_ENDS = (4.5, 5.5)  # the door's west and east edges
WALL_HALF_THICKNESS = 0.01  # a wall is a thin box around its line, in squares


def wall_piece(name: str, west_x: float, east_x: float) -> lib.settings.JsonObject:
    """A stretch of the south wall from west_x to east_x, as a piece of furniture: a thin box given
    by its lower-left ("lo") and upper-right ("hi") corners. It blocks sight and movement across
    it."""
    return {
        "name": name,
        "lo": (west_x, SOUTH_WALL_Y - WALL_HALF_THICKNESS),
        "hi": (east_x, SOUTH_WALL_Y + WALL_HALF_THICKNESS),
    }


def room(number: str) -> lib.grid.Grid:
    """The Gallery and the hallway, with the south wall between them on both sides of the door, so
    from the hallway you see into the room only through the door."""
    layout = lib.grid.Grid(lib.house.room(number))
    layout.cells |= lib.grid.Grid(lib.house.room("hallway")).cells
    wall_west, wall_east = SOUTH_WALL_ENDS
    door_west, door_east = DOOR_ENDS
    for piece in (
        wall_piece("wall west of the door", wall_west, door_west - WALL_HALF_THICKNESS),
        wall_piece("wall east of the door", door_east + WALL_HALF_THICKNESS, wall_east),
    ):
        layout.furniture[piece["name"]] = piece
    return layout


def is_warden(unit: lib.engine.Unit) -> bool:
    """Whether unit is the warden: its life is in its seals and crystal."""
    return bool(unit.data.get("parts"))


def warden_unit(block: lib.settings.JsonObject, body_first: bool) -> lib.engine.Unit:
    """The warden from its settings with this fight's changes (block): its seals and crystal, its
    sword one- and two-handed, its Crystal Ray, and, with body_first, the party swinging at its
    body until the first hit lands. Raises ValueError if its settings have no ranged attack for the
    ray."""
    warden = lib.engine.monster(block, brain=lib.haunts.warden)
    data = warden.data
    data["parts_left"] = [dict(part) for part in data["parts"]]  # palm, forehead, crystal
    warden.hp = warden.max = sum(part["hp"] for part in data["parts_left"])
    warden.ac = data["parts_left"][0]["ac"]
    attacks = [action for action in data["actions"] if action["kind"]]
    data["two_handed"] = next(
        action["damage"] for action in attacks if "two-handed" in action["name"]
    )
    if "Psychic" in data["immune"]:
        data["immune_words"] = ("Vicious Mockery",)
    # Joseph, Dec 22: its crystal fires, scaled from the first golem's bolt against its sword
    ray = next((action for action in attacks if action["kind"].startswith("Ranged")), None)
    if ray is None:
        raise ValueError(
            f"the warden {data['name']!r} needs a ranged attack in its actions for its Crystal Ray"
        )
    data["ray"] = {
        "name": ray["name"],
        "hit": ray["to_hit"],
        "dmg": ray["damage"],
        "type": ray["type"],
        "melee": False,
        "magic": ray["magic"],
        "reach": 5,
    }
    # AC 11 until the first hit shows them it's no use
    if body_first:
        warden.ac = data["ac"]
        data["aiming_body"] = True
    return warden


def head_unit(block: lib.settings.JsonObject) -> lib.engine.Unit:
    """A gnashing death's head from its settings with this fight's changes (block): its bite with
    its necrotic dice in one damage expression."""
    head = lib.engine.monster(block, brain=lib.haunts.head)
    bite = next(action for action in head.data["actions"] if action["kind"])
    head.data["weapon"] = dict(head.data["weapon"], dmg=f"{bite['damage']}+{bite['extra']}")
    return head


def foe_unit(entry: lib.settings.JsonObject, body_first: bool) -> lib.engine.Unit:
    """A monster from a group entry of the fight: a warden or a death's head, by its kind."""
    settings, kinds = lib.settings.monster_of(entry["monster"])
    if WARDEN in kinds:
        return warden_unit(settings.as_dict(), body_first)
    if HEAD in kinds:
        return head_unit(settings.as_dict())
    raise ValueError(f"the Gallery fight has no brain for {settings.name!r} ({kinds[0]})")


def harper_of(pcs: list[lib.engine.Unit], harp: lib.settings.JsonObject) -> lib.engine.Unit | None:
    """Who plays the harp: the character at the harp's harper place in marching order (1 is the
    first), or None for 0 or a party shorter than that."""
    place = harp["harper"]
    return pcs[place - 1] if 0 < place <= len(pcs) else None


def units(
    cfg: lib.settings.JsonObject, pcs: list[lib.engine.Unit]
) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg: settings.fight("gallery")
    .as_dict()). pcs: the party's units, in marching order, given when the fight is run. The harper
    starts at the harp; the rest stand in the party's formation, in order. The monsters start on
    their squares even if someone stands there (False Object: they're the room's statue and
    busts)."""
    ground = room(cfg["room"])
    harp = cfg["harp"]
    harper = harper_of(pcs, harp)
    harp_at = tuple(harp["at"])
    rest = [unit for unit in pcs if unit is not harper]
    pf = cfg["party_formation"]
    squares = lib.grid.formation(ground, pf["front"], pf["width"], pf["row"], pf["back"], len(rest))
    if harper is not None:
        harper.data = dict(harper.data, harper=True)
        harper.pos = harp_at
        if harp_at in squares:  # the harp's square is the harper's
            index = squares.index(harp_at)
            squares[index] = lib.grid.nearest_open(ground, harp_at, squares + [harp_at])
    for unit, at in zip(rest, squares):
        unit.pos = at
    foes = []
    for group in cfg["groups"]:
        for entry in group["monsters"]:
            unit = foe_unit(entry, cfg["body_first"])
            unit.pos = lib.grid.start_square(entry["position"], pf, len(pcs))
            foes.append(unit)
    return pcs + foes, ground


class GalleryFight(lib.haunts.HauntFight):
    """The Gallery fight: the harp's pull on its harper, False Object initiative for whatever still
    sits still, and the warden's body, which takes no harm but can be staggered."""
    # Accepted until Joseph's refactor (PR #14): the fight takes its fighters, grid and settings one
    # by one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        fighters: list[lib.engine.Unit],
        grid: lib.grid.Grid,
        tactics: lib.settings.JsonObject | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__(fighters, grid, tactics, seed, log, rng)
        self.harp_checked = False  # the harp's Performance check, once, in round 1
        self.staggers = 0  # how many times the warden was staggered

    # False Object: a head or the warden still sitting still has advantage on initiative
    def run(self) -> typing.Self:
        sur = self.tactics.get("surprise")

        def adv(unit: lib.engine.Unit) -> int:
            return 1 if unit.data.get("hidden") else (-1 if sur == "2024" and unit.pc else 0)
        order = {
            id(unit): -(self.d20(adv(unit)) + unit.init + unit.init / 100) for unit in self.units
        }
        self.units.sort(key=lambda unit: order[id(unit)])
        return self.run_sorted()

    def harper(self) -> lib.engine.Unit | None:
        """Who the fight put at the harp, or None."""
        return next((unit for unit in self.units if unit.data.get("harper")), None)

    def harp_start(self) -> None:
        """The harp's pull on the harper (Joseph, Dec 22): it's magic, so a Wis save (with advantage
        for whoever has it on Wis saves against magic: Gnome Cunning). On a failure they're stuck
        playing it for the next minute (10 of their turns) and make a Performance check, with
        advantage if they've played it before (Joseph, Dec 25). If they fail that too, the strings
        cut them: 1d2 slashing on each of those turns. Playing isn't casting a spell. Dropping to 0
        HP ends it*."""
        harper = self.harper()
        if harper is None:
            return
        harp = self.tactics["harp"]
        adv = 1 if "wis" in harper.data.get("save_adv", []) else 0
        if self.save(harper, "wis", harp["save_dc"], adv):
            self.log(f"   the harp tugs at {harper.name}, who shakes it off")
            return
        harper.data["harping"] = 10
        practised = 1 if harp["played_before"] else 0
        harper.data["cut"] = self.d20(practised) + harp["perform_bonus"] < harp["perform_dc"]
        self.log(
            f"   {harper.name} fails and starts to play the harp: "
            + (
                "the song is fumbled and the strings bite"
                if harper.data["cut"]
                else f"{harper.name} has the song"
            )
        )

    def harp_turn(self, unit: lib.engine.Unit) -> bool:
        """True if unit's turn went to the harp: the harper playing, or a friend beside them pulling
        them away."""
        harper = self.harper()
        if harper is None or not harper.data.get("harping"):
            return False
        if unit is harper:
            if not unit.up:
                unit.data["harping"] = 0
                return False  # knocked out, they're no longer playing
            unit.reacted = True
            unit.data["harping"] -= 1
            self.log(f"   {unit.name} plays the harp")
            if unit.data["cut"]:
                self.hurt(unit, self.roll("1d2"), "the harp strings", damage_type="slashing")
            if unit.data["harping"] == 0:
                self.log(f"   the minute is up: {unit.name} lets go of the harp")
            return True
        harp = self.tactics["harp"]
        pull = harp["pull_harper"]
        if not (
            (pull == "always" or (pull == "if_cut" and harper.data["cut"]))
            and unit.up
            and harper.up
            and self.within(unit, harper, 1)
        ):
            return False
        helpers = [
            friend
            for friend in self.friends_of(unit)
            if friend is not harper and self.within(friend, harper, 1)
        ]
        if unit is not max(helpers, key=lambda friend: friend.data["abilities"]["str"]):
            return False
        mod = (unit.data["abilities"]["str"] - 10) // 2
        if self.d20() + mod >= harp["pull_dc"]:
            harper.data["harping"] = 0
            self.log(f"   {unit.name} pulls {harper.name} away from the harp")
        else:
            self.log(f"   {unit.name} tries to pull {harper.name} away from the harp and fails")
        return True

    def turn(self, actor: lib.engine.Unit) -> None:
        # a smite rides only on the hit that just landed
        for unit in self.units:
            unit.data.pop("body_hit_by", None)
        if self.round == 1 and not self.harp_checked:
            self.harp_checked = True
            self.harp_start()
        # a surprised character can't move, act or react
        if self.tactics.get("surprise") == "2014" and self.round == 1 and actor.pc:
            actor.reacted = True
            self.log(f"   {actor.name} is surprised")
            return None
        if actor.pc and self.harp_turn(actor):
            return None
        if self.round == 2 and actor.pc and self.tactics.get("surprise") == "2014":
            actor.reacted = False
        # Joseph, Dec 22: nobody sees hit points over their heads
        if actor.pc and self.tactics.get("party_targets") == "threat":
            base = self.tactics
            self.tactics = dict(base, focus=self.threat(actor))
            try:
                return super().turn(actor)
            finally:
                self.tactics = base
        # it loses this turn's attack; the double damage ends with it
        if is_warden(actor) and actor.up and actor.data.pop("staggered", False):
            actor.data["hidden"] = False
            actor.data["hurt_by"] = {}
            self.log(f"   {actor.name} is staggered and doesn't attack")
            return None
        if not actor.pc and actor.data.get("hidden") and actor.up:  # False Object ends when it acts
            actor.data["hidden"] = False
            self.log(f"   {actor.name} was no {'statue' if is_warden(actor) else 'bust'}")
        return super().turn(actor)

    def threat(self, unit: lib.engine.Unit) -> str | None:
        """Who unit goes after: the warden if unit stands next to it, else whatever last attacked
        unit, else the nearest foe."""
        foes = self.foes_of(unit)
        if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
        warden = next(
            (foe for foe in foes if is_warden(foe) and self.within(unit, foe, 1)), None
        )
        if warden: return warden.name  # noqa: E701  # pylint: disable=multiple-statements
        last = next((foe for foe in foes if foe.name == unit.data.get("attacked_by")), None)
        if last: return last.name  # noqa: E701  # pylint: disable=multiple-statements
        return min(foes, key=lambda foe: (self.dist(unit, foe), foe.name)).name

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if target.pc and not attacker.pc:
            target.data["attacked_by"] = attacker.name  # what's trying to kill the target
        return super().attack(attacker, target, weapon, adv, extra)

    def file_rules(self, unit: lib.engine.Unit) -> None:
        super().file_rules(unit)
        unit.subscribe(lib.events.Subscription(self, {"dropped": song_stops}))

    def take(self, target: lib.engine.Unit, amount: int, src: str) -> int:
        """The warden: its first hit lands on its body and does nothing (and the smite riding on
        it), and it takes double while staggered."""
        if is_warden(target) and target.up:
            data = target.data
            acting = getattr(self, "acting", None)
            # part of the hit on the body
            smite = (
                src.endswith("'s smite")
                and acting is not None
                and data.get("body_hit_by") == acting.name
            )
            if data.get("aiming_body") or smite:
                # the first hit: it does nothing to it, so they turn to the seals
                if data.pop("aiming_body", False):
                    target.ac = data["parts_left"][0]["ac"]
                    data["body_hit_by"] = acting.name if acting is not None else None
                    self.log(
                        f"   {src} lands on the warden's body and does nothing: the party turns to"
                        " the seals"
                    )
                self.body(target, amount, src)
                return amount
            if data.get("staggered"):
                amount *= 2
                self.log("   (staggered: double damage)")
        return super().take(target, amount, src)

    def body(self, target: lib.engine.Unit, amount: int, src: str) -> None:
        """Damage to the warden's body: no harm, but 10 in a round staggers it (The Golem,
        Staggering)."""
        data = target.data
        rnd, done = data.get("body", (self.round, 0))
        done = (done if rnd == self.round else 0) + amount
        data["body"] = (self.round, done)
        self.log(f"   {src} deals {amount} to the warden's body ({done} this round)")
        if data["stagger"] and done >= data["stagger"] and not data.get("staggered"):
            data["staggered"] = True
            data["body"] = (self.round, 0)
            self.staggers += 1
            self.log("   the warden reels: staggered until the end of its next turn")

    # False Object: the party takes them for busts and a statue until they move
    def foes_of(self, who: lib.engine.Unit) -> list[lib.engine.Unit]:
        foes = super().foes_of(who)
        return [foe for foe in foes if not foe.data.get("hidden")] if who.pc else foes


def song_stops(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """The Gallery's rule: a harper who drops stops playing (finishing the song isn't simulated)."""
    assert isinstance(subscriber, GalleryFight) and isinstance(publisher, lib.engine.Unit)
    if not subscriber.current(subscriber, data):
        return False, {}
    if publisher.pc and publisher.data.get("harping"):
        publisher.data["harping"] = 0
        subscriber.log(f"   {publisher.name} drops and the harp falls silent")
    return True, {}


def setup(
    changes: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = lib.settings.fight(FIGHT, changes).as_dict()
    tactics: lib.settings.JsonObject = {
        "surprise": cfg["surprise"],
        "caster_first": cfg["caster_first"],
        "party_targets": cfg["party_targets"],
        "harp": cfg["harp"],
    }
    return cfg, tactics


def batch(
    party_names: list[str],
    level: int,
    over: lib.settings.JsonObject | None = None,
    runs: int = 2000,
    seed: int = 1,
) -> lib.settings.JsonObject:
    """Counts over runs fights. party_names: the characters (party/), in marching order, at
    level."""
    return lib.engine.party_batch(setup, units, GalleryFight, party_names, level, over, runs, seed)


def one_fight(
    pcs: list[lib.engine.Unit], over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    """One fight with its log. pcs: the party's units, in marching order (engine.party_units(level,
    names), or test characters)."""
    cfg, tactics = setup(over)
    fight = GalleryFight(*units(cfg, pcs), tactics, seed=seed, log=True).run()
    return {"result": fight.result, "rounds": fight.round, "log": ["In the Gallery"] + fight.lines}


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run_with_party(one_fight, batch)


if __name__ == "__main__":
    main()
