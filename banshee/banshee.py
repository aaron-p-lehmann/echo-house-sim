"""Mara's banshee vs the level-2 party on the face-stairs (Room 30). She haunts the Amethyst Cavity
(Room 31) but comes up to the tower to fight them (Joseph, Dec 23); the old fight in the cavity is
gone. Plain Python 3, stdlib only. Runs on ../lib/engine.py through ../lib/haunts.py. Her numbers:
../lib/monsters/mara_banshee.json. From the repo's top folder:
    python3 -m banshee.banshee --log --seed 7      one fight, blow by blow
    python3 -m banshee.banshee --fights 2000       counts over many fights
    python3 -m banshee.banshee '{"belladonna": false, "deaf": ["Thun"]}' --fights 2000"""

import collections.abc
import functools
import random

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.settings

# on the face-stairs (Room 30): anyone the Wail drops also falls, 2d6.
SCENE: lib.settings.JsonObject = {
    # The defaults are Joseph's Dec 22 version (lineup.py's "banshee stairs")
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    # True: G'Norma's flower is out from the start, so she's solid and loses her
    # resistances
    "belladonna": False,
    # Joseph, Dec 20: solid, she can't move at all (her legs are horribly broken); False =
    # the old 30 ft
    "immobile": True,
    # who has stopped their ears (Branz's clue in Room 28): the Wail can't touch them
    "deaf": [],
    # she also uses Horrifying Visage once (off: she wails, then touches)
    "visage": False,
    # she wails once this many characters who can hear her are within 30 ft
    "wail_at": 2,
    # Iago fights beside the party (if he climbed out of his grave and threw in with them)
    "iago": False,
    # his Scream Dampener works on her Wail too (the docs only give it for Agonized Scream)
    "dampen_wail": False,
    # who has wax in their ears: advantage on the Wail's save (a stricter ruling than deaf)
    "muffled": [],
    # her Wail recharges on a 5-6 at the start of her turn (Joseph, Dec 21: once a day, so
    # off)
    "wail_recharge": False,
    # Agonized Scream, recharge 6 (Joseph, Dec 21); 30 ft, 1d10 per 20 HP lost, up to 5d10
    "scream": True,
    # softer option: her Agonized Scream never recharges (once a fight)
    "scream_once": False,
    "wail_dc": 13,  # softer option: a lower DC for the Wail's Con save
    # Joseph, Dec 22: someone who can heal goes down the steps to a friend who fell into
    # the well
    "descend": True,
    # (their whole turn, with the descent check: DC 12, a failure falls the rest of the way, 2d6)
    # Joseph, Dec 22 (asked): this many places at the front of the line are on the last
    # flight;
    "last_flight": 2,
    # from there a jump or a fall into the well does no damage, and a healer jumps down in no time
    # she also goes after characters who fell into the well (off: Joseph, Dec 22)
    "chase_fallen": False,
    # she holds the Scream until it would roll this many d10 (3 = 60 HP lost; NPCs &
    # Entities, Dec 22)
    "scream_min_dice": 3,
    # her hit points (Joseph's Dec 22 pick, as in the stat block)
    "hp": 80,
    # Joseph, Dec 22: round 1 she touches the front character and Quakes; round 2 she
    # wails;
    "pattern": True,
    # after that she touches, screams when it's ready, and Quakes when three or more still stand
    "quake_dc": 13,  # the Quake's Dex save (NPCs & Entities, tower Mara's Quake)
    # Joseph, Dec 22: when someone falls, the characters above and below get an Athletics
    # check to catch them
    "catch": True,
    "catch_check_dc": 12,  # *my pick: the descent check's DC (Puzzles & Secrets)
    # Joseph, Dec 22: Nokka flies down first and hangs in the well, off the steps
    "flier": "Nokka",
    # she hangs in the middle of the well, out of reach, flies in to touch and back out
    "hover": True,
    # (her target gets an opportunity attack as she leaves)
    # Joseph, Dec 22: coming down, everyone beholds her Horrifying Visage (DC 13 Wis or
    "visage_start": True,
    # frightened for 10 rounds, a save at the end of each of their turns)
    # legendary actions a round (Kick, Quake): Joseph gave these to Mara in the tower, not
    # the banshee
    "legendary": 0,
    "fortitude": False,  # Undead Fortitude: likewise Mara in the tower's
    # Joseph, Dec 23: on the stairs, when G'Norma pulls out her belladonna: "first turn",
    "belladonna_when": "after drop",
    # "after wail", "after drop" (on her first turn after any character has dropped to 0)
    # or "never". It's a free object interaction on her turn, if the banshee is within its
    # 10 ft: she turns solid, falls to the base of the stairs, takes the fall and fights
    # there (still Room 30)
    # *the docs' fall into the well (Puzzles & Secrets, The descent check)
    "drop_fall": "2d6",
    # *the stairs still quake as her lair action once she lies at the base
    "quake_after_drop": True,
    # *after the drop, who goes down to fight her at the base: "melee" (Thun, Blaze),
    "go_down": "melee",
    # "all", or "none" (healers still go down to a fallen friend, as before)
    # Thun drank his potion in the peryton fight (Joseph, Dec 20)
    "no_potion": ["Thun"],
    # on the face-stairs, single file, front to back (Joseph: nobody can move around on the trapped
    # stairs)
    "file": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "iago_at": [3, 2],
}

# Puzzles & Secrets, Dec 22: the "catch yourself" save is gone; the hands are description only
CATCH_DC = None
# the bottom of the open well (Puzzles & Secrets, Dec 22), still in her 30 ft
LANDING = [(0, 3), (1, 3), (2, 3), (3, 3), (4, 3)]


def stairs_room(steps: int) -> list[list[int]]:
    """The face-stairs as a line of steps: her step at x=0, the party's from x=1 up, and the landing
    below, cut off. Beside the steps (y=1) is the open shaft, air only a flier can use."""
    cells = (
        [[column, 0] for column in range(1, steps + 1)]
        + [[0, 0]]
        + [list(cell) for cell in LANDING]
        + [[column, 1] for column in range(0, steps + 2)]
    )
    return cells


class BansheeFight(lib.haunts.EdgeFight):
    """Mara's banshee on the face-stairs: an EdgeFight with G'Norma's belladonna, Quake as a lair
    action, neighbours who can catch a faller, and a banshee who flies through people."""
    boss_name = "Mara's Banshee"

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
        self.someone_dropped = False  # for belladonna_when "after drop"
        self.going: set[str] = set()  # who is going over the edge this turn

    def turn(self, actor: lib.engine.Unit) -> None:
        when = self.tactics.get("belladonna_when") or "never"
        if actor.name == "G'Norma" and when != "never" and self.able(actor):
            banshee = self.boss()
            ready = {
                "first turn": True,
                "after wail": bool(banshee and banshee.data.get("wailed")),
                "after drop": self.someone_dropped,
            }[when]
            if (
                ready
                and banshee
                and banshee.data.get("incorporeal")
                and self.dist(actor, banshee) <= 2
            ):
                self.drop(banshee, actor)
        if (
            actor.name == "Iago Drastrom"
            and actor.up
            and not actor.data.get("dampener_ready")
            and self.rng.randint(1, 6) == 1
        ):
            actor.data["dampener_ready"] = True  # recharges on a 1 at the start of his turn
        super().turn(actor)

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        super().hurt(target, amount, src, magic)
        if target.pc and not target.up:
            self.someone_dropped = True  # for belladonna_when "after drop"

    def drop(self, banshee: lib.engine.Unit, by: lib.engine.Unit) -> None:
        """Joseph, Dec 23: G'Norma pulls out her belladonna on the stairs. The banshee turns solid
        and loses her resistances (Estate Metaphysics), falls to the base of the stairs and takes
        the fall; there she can't move at all, her legs horribly broken (NPCs & Entities), but she
        can still touch whoever is beside her, wail and scream.
        """
        self.log(f"  {by.name} pulls out her belladonna: Mara's Banshee turns solid and falls")
        banshee.data.update(
            incorporeal=False, resist_nonmagical=False, resist_words=(), speed_sq=0, solid=True
        )
        landing = [tuple(cell) for cell in self.tactics["landing"]]
        free = [cell for cell in landing if cell not in self.taken(banshee)] or landing
        banshee.pos = min(free, key=lambda cell: (abs(cell[0] - banshee.pos[0]), cell[0]))
        banshee.move = 0
        self.hurt(banshee, self.roll(self.tactics.get("drop_fall", "2d6")), "the fall")

    def lair(self) -> None:
        """Quake as a lair action at initiative 20 (Joseph, Dec 22): round 1, then from round 3
        whenever three or more still stand."""
        banshee = self.boss()
        if not banshee: return  # noqa: E701  # pylint: disable=multiple-statements
        if self.tactics.get("visage_start") and self.round == 1:
            self.visage_at_start(banshee)
        self.end_fear()
        if not self.tactics.get("pattern"):
            return
        if banshee.data.get("solid") and not self.tactics.get("quake_after_drop", True):
            return
        self.quake(banshee)

    def visage_at_start(self, banshee: lib.engine.Unit) -> None:
        """Round 1: the characters behold her Horrifying Visage (Wis save DC 13 or frightened for
        10 rounds)."""
        self.log("  they behold her Horrifying Visage")
        for foe in [foe for foe in self.foes_of(banshee) if foe.pc]:
            if not self.save(foe, "wis", 13):
                foe.fx.add("frightened")
                foe.data = dict(foe.data, fear_until=11)
                self.log(f"   {foe.name} is frightened")

    def end_fear(self) -> None:
        for unit in self.units:  # the fear lasts 10 rounds
            if "frightened" in unit.fx and self.round >= unit.data.get("fear_until", 99):
                unit.fx.discard("frightened")
                self.log(f"   {unit.name}'s fear wears off")

    def quake(self, banshee: lib.engine.Unit) -> None:
        """The lair's Quake, round 1, then from round 3 whenever three or more still stand: a Dex
        save for everyone on the steps; a failure knocks them prone, and a failure by 5 or more
        throws them over the edge (after everyone has saved)."""
        foes = [
            foe
            for foe in self.foes_of(banshee)
            if foe.up
            and not foe.data.get("fallen")
            and not foe.data.get("flying")
            and not foe.data.get("in_well")
        ]
        standing = [foe for foe in foes if "prone" not in foe.fx]
        if self.round == 1 or (self.round >= 3 and len(standing) >= 3):
            self.log("  (lair) Quake")
            over: list[lib.engine.Unit] = []  # everyone saves at once; the falls come after
            for foe in foes:
                roll = self.d20() + foe.saves.get("dex", 0)
                dc = self.tactics.get("quake_dc", 13)
                if roll >= dc: continue  # noqa: E701  # pylint: disable=multiple-statements
                foe.fx.add("prone")
                if dc - roll >= 5:
                    over.append(foe)
                else:
                    self.log(f"   {foe.name} is knocked prone (the quake)")
            for foe in over:
                self.going = {faller.name for faller in over}
                self.over_edge(foe, "the quake")
            self.going = set()

    def fall(self, faller: lib.engine.Unit, why: str) -> None:
        """Joseph, Dec 22: the characters on the steps above and below each get an Athletics check
        (their reaction) to catch the faller and lay them on their own step: no fall, no damage,
        still in reach."""
        if faller.data.get("fallen") or faller.data.get("in_well"):
            return  # already down the well
        if self.tactics.get("catch") and faller.pos and faller.pos[1] == 0:
            for dx in (1, -1):
                catcher = next(
                    (
                        unit
                        for unit in self.units
                        if unit.side == faller.side
                        and unit.up
                        and not unit.reacted
                        and not unit.data.get("fallen")
                        and unit.name not in self.going
                        and unit.pos == (faller.pos[0] + dx, 0)
                    ),
                    None,
                )
                if not catcher: continue  # noqa: E701  # pylint: disable=multiple-statements
                catcher.reacted = True
                # fear: disadvantage on checks
                if self.d20(-1 if "frightened" in catcher.fx else 0) + catcher.data.get(
                    "athletics", 0
                ) >= self.tactics.get("catch_check_dc", 12):
                    faller.fx.add("prone")
                    self.log(
                        f"   {catcher.name} catches {faller.name} ({why})"
                        " and lays them on their step"
                    )
                    return
                self.log(f"   {catcher.name} grabs for {faller.name} and misses")
        # off the last flight: no damage
        if (
            faller.pos
            and faller.pos[1] == 0
            and faller.pos[0] <= self.tactics.get("last_flight", 0)
        ):
            landing = [tuple(cell) for cell in self.tactics["landing"]]
            free = [
                cell
                for cell in landing
                if cell not in {unit.pos for unit in self.units if unit is not faller}
            ]
            self.log(
                f"   {faller.name} goes over the edge ({why}) from the last flight"
                " and drops safely to"
                " the bottom"
            )
            faller.pos = free[0] if free else landing[0]
            faller.fx.add("prone")
            faller.data = dict(faller.data, fallen=True)
            return
        super().fall(faller, why)

    def walls(self, me: lib.engine.Unit) -> set[lib.grid.Square]:
        # incorporeal, she flies through people
        return set() if me.data.get("incorporeal") else super().walls(me)


def patterned(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Joseph's fight pattern (Dec 22): round 1, Corrupting Touch on the front character (her scream
    that round is only flavor); round 2, the Wail; after that, Agonized Scream when it's ready and
    she has lost 40 HP, else Corrupting Touch.
    """
    pcs = [pc for pc in fight.foes_of(me) if pc.pc]
    on_steps = [pc for pc in pcs if pc.up and not pc.data.get("fallen")]
    if me.turns == 1:
        # the front of the line on the steps
        front = (
            sorted(
                [pc for pc in on_steps if not pc.data.get("flying")], key=lambda pc: pc.pos[0]
            )[:1]
            or on_steps[:1]
        )
        me.target = front[0] if front else None
    else:
        # with wail_at 1 (see setup), this is the Wail
        if not me.data.get("wailed"):
            lib.haunts.banshee(fight, me)
            return
        hearing = [pc for pc in pcs if "deaf" not in pc.fx and fight.dist(me, pc) <= 6]
        if fight.tactics.get("scream") and lib.haunts.agonized_scream(fight, me, hearing):
            return
        # Joseph, Dec 22: she prefers characters who can attack from range (everyone but the melee
        # fighters, and Blaze while he has javelins); her last target first, then lowest AC
        # Joseph, Dec 22: she leaves the fallen alone (the DM's choice, so the game isn't wrecked);
        # chase_fallen turns it off
        alive = [
            pc
            for pc in pcs
            if pc.up and (fight.tactics.get("chase_fallen") or not pc.data.get("fallen"))
        ]
        ranged = [
            pc for pc in alive if not pc.melee_class or (pc.name == "Blaze" and pc.res["javelins"])
        ]
        pool = ranged or alive
        me.target = (
            me.target
            if me.target in pool
            else (min(pool, key=lambda pc: (pc.ac, pc.hp)) if pool else None)
        )
    # at the base of the stairs she can't move: she touches whoever is beside her
    if me.data.get("solid"):
        alive = [
            pc
            for pc in pcs
            if pc.up
            and (fight.tactics.get("chase_fallen") or not pc.data.get("fallen"))
            and fight.within(me, pc, fight.reach(me))
        ]
        ranged = [
            pc for pc in alive if not pc.melee_class or (pc.name == "Blaze" and pc.res["javelins"])
        ]
        pool = ranged or alive
        me.target = (
            me.target
            if me.target in pool
            else (min(pool, key=lambda pc: (pc.ac, pc.hp)) if pool else None)
        )
    if me.target and fight.approach(me, me.target, fight.reach(me)):
        fight.attack(me, me.target, me.data["weapon"])
        home = None if me.data.get("solid") else fight.tactics.get("home")
        # back out over the well; a melee target who can react takes a swing as she goes
        if home and me.up:
            pc = me.target
            if (
                pc.up
                and pc.melee_class
                and fight.able(pc)
                and not pc.reacted
                and fight.within(pc, me, fight.reach(pc))
            ):
                pc.reacted = True
                fight.log(f"   {pc.name} swings as she pulls away")
                fight.attack(pc, me, lib.engine.make_weapon(pc.data["melee"], True))
            me.pos = tuple(home)


def can_heal(unit: lib.engine.Unit) -> bool:
    return bool(
        unit.res["loh"] or (unit.res["slots"] and "cure_wounds" in unit.data.get("spells", []))
    )


def descending(orig: lib.engine.Brain) -> lib.engine.Brain:
    """Joseph, Dec 22: when a friend has fallen into the well and lies there downed, someone who can
    heal goes down the steps to them: a healer first, else someone with a potion if no healer is
    left on the steps. One goes at a time, and nobody goes while a friend who can heal is already
    down there. The way down*: the bottom is 10 ft below the front of the line, and each place up
    the line is 5 ft more; going past another character on the steps costs half your speed (Joseph).
    If their speed gets them there, they move and heal in the same turn; else they Dash, and heal on
    the turn after they arrive. The descent check (DC 12, the better of Acrobatics and Athletics) is
    made once, when they start: a failure falls the rest of the way (2d6).
    """

    def brain(fight: lib.engine.Fight, me: lib.engine.Unit) -> object:
        if (
            not fight.tactics.get("descend")
            or off_the_steps(me)
            or me.fx & {"laughing", "lethargic"}
        ):
            return orig(fight, me)
        low = [
            friend for friend in fight.downed(me) if friend.data.get("fallen") and not friend.dead
        ]
        goal = me.data.get("going_to")
        # no longer needed
        if goal is not None and goal not in low:
            me.data = dict(me.data, going_to=None, to_go=None)
            goal = None
        if goal is None:
            started = start_descent(fight, me, low)
            if started in ("stays", "jumped"):
                return orig(fight, me)
            if started == "fell":
                return None
            goal = low[0]
        to_friend = functools.partial(arrive, fight, me, goal)
        if walk_down(fight, me, me.data["to_go"], to_friend, "to_go"):
            return orig(fight, me)
        return None

    return brain


def off_the_steps(me: lib.engine.Unit) -> bool:
    """True for a character who isn't standing on the steps: no place, flying, or down the well."""
    return bool(
        not me.pos or me.data.get("flying") or me.data.get("in_well") or me.data.get("fallen")
    )


def on_the_steps(fight: lib.engine.Fight, me: lib.engine.Unit) -> list[lib.engine.Unit]:
    """me's fellow characters standing on the steps."""
    return [
        friend
        for friend in fight.units
        if friend.side == me.side
        and friend.pc
        and friend.pos
        and friend.pos[1] == 0
        and friend is not me
    ]


def should_go_down(
    fight: lib.engine.Fight,
    me: lib.engine.Unit,
    low: list[lib.engine.Unit],
    steps: list[lib.engine.Unit],
) -> bool:
    """True when me should go down the steps to a downed friend in the well: someone lies there,
    nobody who can help is down there or beside me or already on the way, and me can heal (or has a
    potion and no healer is left standing on the steps)."""
    below = [
        friend
        for friend in fight.friends_of(me)
        if friend.data.get("fallen") or friend.data.get("in_well")
    ]
    helped = any(can_heal(friend) or friend.res["potion"] for friend in below)
    beside = [
        friend
        for friend in fight.downed(me)
        if not friend.data.get("fallen") and fight.dist(me, friend) <= 1
    ]
    going = any(friend.data.get("going_to") for friend in steps)
    go = can_heal(me) or (
        me.res["potion"] and not any(can_heal(friend) and friend.up for friend in steps)
    )
    return bool(low and not helped and not beside and not going and go)


def way_down(me: lib.engine.Unit, steps: list[lib.engine.Unit]) -> tuple[int, int]:
    """Feet from me's place on the steps to the bottom, and how many characters they pass on the
    way: 10 ft from the front of the line, 5 ft more for each place up it, and half their speed
    for each character passed."""
    speed = me.data.get("speed", 30)
    passes = len([friend for friend in steps if friend.pos[0] < me.pos[0]])
    return 5 * me.pos[0] + 5 + passes * speed // 2, passes


def fails_descent_check(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool:
    """The descent check, made once at the start: DC 12, the better of Athletics and Acrobatics."""
    bonus: int = max(me.data.get("athletics", 0), me.data.get("acrobatics", 0))
    return fight.d20() + bonus < 12


def fall_down_steps(
    fight: lib.engine.Fight, me: lib.engine.Unit, reach_bottom: collections.abc.Callable[[], None]
) -> None:
    """A failed descent check: me falls the rest of the way (2d6) and lands prone. reach_bottom()
    puts them at the bottom."""
    fight.log(f"  {me.name} starts down, steps on a false face and falls the rest of the way")
    reach_bottom()
    me.fx.add("prone")
    fight.hurt(me, fight.roll("2d6"), "the fall")


def start_descent(fight: lib.engine.Fight, me: lib.engine.Unit, low: list[lib.engine.Unit]) -> str:
    """Decide whether me sets off down the steps to the first friend in low, and start the way
    down. Gives "stays" (not needed), "jumped" (down from the last flight, can still act), "fell"
    (failed the descent check, turn over) or "started" (on the way, walk this turn)."""
    steps = on_the_steps(fight, me)
    if not should_go_down(fight, me, low, steps):
        return "stays"
    # on the last flight: jump down, no damage, no check
    if me.pos[0] <= fight.tactics.get("last_flight", 0):
        fight.log(f"  {me.name} jumps off the last flight")
        arrive(fight, me, low[0])
        return "jumped"
    cost, passes = way_down(me, steps)
    me.data = dict(me.data, going_to=low[0], to_go=cost)
    if fails_descent_check(fight, me):
        fall_down_steps(fight, me, functools.partial(arrive, fight, me, low[0]))
        return "fell"
    fight.log(f"  {me.name} starts down the steps toward {low[0].name} ({cost} ft, past {passes})")
    return "started"


def walk_down(
    fight: lib.engine.Fight,
    me: lib.engine.Unit,
    left: int,
    reach_bottom: collections.abc.Callable[[], None],
    distance_key: str,
) -> bool:
    """One turn on the way down the steps with left feet still to go. reach_bottom() puts them at
    the bottom; distance_key is where the feet still to go are kept in me.data. True when they get
    there with an action to spare; else they Dash (and are there or not)."""
    speed = me.data.get("speed", 30)
    # there with an action to spare
    if left <= speed:
        reach_bottom()
        return True
    if left <= 2 * speed:
        reach_bottom()
        fight.log("   (dashing)")
        return False
    me.data = {**me.data, distance_key: left - 2 * speed}
    fight.log(f"  {me.name} dashes on down ({left - 2 * speed} ft to go)")
    return False


def going_down(orig: lib.engine.Brain) -> lib.engine.Brain:
    """Joseph, Dec 23: once the banshee has fallen to the base of the stairs, the fight is there.
    *Who goes down: go_down "melee" (the characters who fight in melee), "all", or "none". The way
    down is the one in descending(): a jump with no damage or check from the last flight; else the
    steps (5 ft a place up the line, 10 ft to the first, half your speed to pass someone), the
    descent check once at the start (a failure falls the rest of the way, 2d6), and a Dash for each
    turn it takes. They land on the base of the stairs as close to her as they can."""

    def brain(fight: lib.engine.Fight, me: lib.engine.Unit) -> object:
        tactics = fight.tactics
        banshee = next(
            (
                unit
                for unit in fight.units
                if unit.name == "Mara's Banshee" and unit.up and unit.data.get("solid")
            ),
            None,
        )
        who = tactics.get("go_down", "melee")
        if not banshee or who == "none" or (who == "melee" and not me.melee_class):
            return orig(fight, me)
        if (
            off_the_steps(me)
            or me.pos[1] != 0
            or me.data.get("going_to")
            or me.fx & {"laughing", "lethargic"}
        ):
            return orig(fight, me)
        left = me.data.get("down_to_go")
        to_base = functools.partial(land, fight, me, banshee)
        if left is None:
            if me.pos[0] <= tactics.get("last_flight", 0):
                fight.log(f"  {me.name} jumps off the last flight to the base")
                land(fight, me, banshee)
                return orig(fight, me)
            left, _ = way_down(me, on_the_steps(fight, me))
            # the descent check
            if fails_descent_check(fight, me):
                fall_down_steps(fight, me, to_base)
                return None
            fight.log(f"  {me.name} starts down the steps to the base ({left} ft)")
        if walk_down(fight, me, left, to_base, "down_to_go"):
            return orig(fight, me)
        return None

    return brain


def land(fight: lib.engine.Fight, me: lib.engine.Unit, goal: lib.engine.Unit) -> None:
    free = [
        cell
        for cell in [tuple(cell) for cell in fight.tactics["landing"]]
        if cell not in fight.taken(me)
    ]
    if free:
        me.pos = min(free, key=lambda cell: (fight.grid.dist(cell, goal.pos), cell[0]))
    me.data = dict(me.data, in_well=True, down_to_go=None)
    fight.log(f"  {me.name} reaches the base of the stairs at {me.pos}")


def arrive(fight: lib.engine.Fight, me: lib.engine.Unit, goal: lib.engine.Unit) -> None:
    to = goal.pos
    spots = [
        cell
        for cell in [(to[0] + offset, to[1]) for offset in (-1, 1)]
        if cell in fight.grid.cells and cell not in fight.taken(me)
    ]
    me.pos = spots[0] if spots else to
    me.data = dict(me.data, in_well=True, going_to=None, to_go=None)
    fight.log(f"  {me.name} reaches the bottom beside {goal.name}")


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party single file down the
    face-stairs, the banshee (solid if the belladonna is out), and Iago when cfg says so."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    for unit in pcs:
        unit.brain = going_down(descending(unit.brain))
        if unit.name in cfg["deaf"]:
            unit.fx.add("deaf")
        if unit.name in cfg["muffled"]:
            unit.fx.add("muffled")
        if unit.name in cfg["no_potion"]:
            unit.res["potion"] = 0
            unit.start["potion"] = 0
    banshee = lib.engine.monster(
        "mara_banshee", brain=patterned if cfg["pattern"] else lib.haunts.banshee
    )
    # incorporeal: she flies (40 ft) through people and the open shaft, and resists
    if not cfg["belladonna"]:
        # thunder; nobody here deals acid, fire or lightning to her
        banshee.data["resist_nonmagical"] = True
        banshee.data["resist_words"] = ("Booming Blade",)
        banshee.data["incorporeal"] = True
        banshee.data["speed_sq"] = 8
    else:
        banshee.data["speed_sq"] = 0 if cfg["immobile"] else 6
    banshee.data["immune_words"] = ()
    if cfg["hp"]:
        banshee.hp = banshee.max = cfg["hp"]
    us = pcs + [banshee]
    if cfg["iago"]:
        us.append(lib.haunts.iago_ally(cfg["iago_at"]))
    # single file down the face-stairs; she lies on the step below the first of them.
    # Joseph, Dec 23: she waits until the characters are all on the stairs (Nokka hanging in the
    # well counts), so the fight starts with every one of them in place; the docs' "more than one
    # creature" is out of date
    order = [
        name for name in cfg["file"] if name in [unit.name for unit in us] and name != cfg["flier"]
    ]
    room = lib.grid.Grid(lib.haunts.box(1, 1, "the face-stairs"))
    room.cells = (
        {(column, row) for column, row in stairs_room(len(order))}
        | {(column, 2) for column in range(-1, len(order) + 2)}
    )
    for unit in us:
        # Joseph: no mobility at all
        if unit.name in order:
            unit.pos = (order.index(unit.name) + 1, 0)
            unit.data = dict(unit.data, speed_sq=0)
        # hangs in the well
        if unit.name == cfg["flier"]:
            unit.pos = (-1, 2)
            unit.data = dict(unit.data, speed_sq=0, flying=True)
    # solid, she lies on the step below; else she hangs in the shaft below them
    banshee.pos = (0, 0) if cfg["belladonna"] else (0, 1)
    # the middle of the well, 10 ft off the steps
    if cfg["hover"] and not cfg["belladonna"]:
        banshee.pos = ((len(order) + 1) // 2, 2)
    return us, room


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "on_stairs": True,
        "visage": cfg["visage"],
        "wail_at": 1 if cfg["pattern"] else cfg["wail_at"],
        "dampen_wail": cfg["dampen_wail"],
        "legendary": cfg["legendary"],
        "wail_recharge": cfg["wail_recharge"],
        "scream": cfg["scream"],
        "scream_once": cfg["scream_once"],
        "wail_dc": cfg["wail_dc"],
        "scream_min_dice": cfg["scream_min_dice"],
        "chase_fallen": cfg["chase_fallen"],
        "descend": cfg["descend"],
        "last_flight": cfg["last_flight"],
        "catch_dc": CATCH_DC,
        "landing": LANDING,
        "fortitude": cfg["fortitude"],
        "pattern": cfg["pattern"],
        "quake_dc": cfg["quake_dc"],
        "catch": cfg["catch"],
        "catch_check_dc": cfg["catch_check_dc"],
        "belladonna_when": cfg["belladonna_when"] if not cfg["belladonna"] else "never",
        "drop_fall": cfg["drop_fall"],
        "quake_after_drop": cfg["quake_after_drop"],
        "go_down": cfg["go_down"],
        "visage_start": cfg["visage_start"],
        "melee_throw": cfg["hover"],
        "home": (
            (
                (
                    len(
                        [
                            name
                            for name in cfg["file"]
                            if name in cfg["party"] and name != cfg["flier"]
                        ]
                    )
                    + 1
                )
                // 2,
                2,
            )
            if cfg["hover"] and not cfg["belladonna"]
            else None
        ),
    }


class Hooked(BansheeFight):
    """The banshee's fight with Iago's dampener able to cut the Wail when dampen_wail is on."""

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        if src == "the Wail" and self.tactics.get("dampen_wail"):
            damp = lib.haunts.dampener(self, target)
            if damp:
                amount = int(amount * damp[0]) if amount >= target.hp else int(amount * damp[1])
        super().hurt(target, amount, src, magic)


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=Hooked)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = Hooked(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["On the face-stairs"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()
