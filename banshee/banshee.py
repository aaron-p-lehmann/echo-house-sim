"""Mara's banshee vs the level-2 party on the face-stairs (Room 30). She haunts the Amethyst Cavity
(Room 31) but comes up to the tower to fight them (Joseph, Dec 23); the old fight in the cavity is
gone. Plain Python 3, stdlib only. Runs on ../lib/engine.py through ../lib/haunts.py. Her numbers:
../lib/monsters/mara_banshee.json. python3 banshee.py --log --seed 7
one fight, blow by blow python3 banshee.py --fights 2000                                    counts
over many fights python3 banshee.py '{"belladonna": false, "deaf": ["Thun"]}' --fights 2000"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts

# on the face-stairs (Room 30): anyone the Wail drops also falls, 2d6.
SCENE = {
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


def stairs_room(n):
    """The face-stairs as a line of steps: her step at x=0, the party's from x=1 up, and the landing
    below, cut off. Beside the steps (y=1) is the open shaft, air only a flier can use."""
    cells = (
        [[x, 0] for x in range(1, n + 1)]
        + [[0, 0]]
        + [list(c) for c in LANDING]
        + [[x, 1] for x in range(0, n + 2)]
    )
    return cells


class BansheeFight(haunts.EdgeFight):
    """Mara's banshee on the face-stairs: an EdgeFight with G'Norma's belladonna, Quake as a lair
    action, neighbours who can catch a faller, and a banshee who flies through people."""
    boss_name = "Mara's Banshee"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.someone_dropped = False  # for belladonna_when "after drop"
        self.going = set()  # who is going over the edge this turn

    def turn(self, u):
        when = self.t.get("belladonna_when") or "never"
        if u.name == "G'Norma" and when != "never" and self.able(u):
            b = self.boss()
            ready = {
                "first turn": True,
                "after wail": bool(b and b.d.get("wailed")),
                "after drop": self.someone_dropped,
            }[when]
            if ready and b and b.d.get("incorporeal") and self.dist(u, b) <= 2:
                self.drop(b, u)
        if (
            u.name == "Iago Drastrom"
            and u.up
            and not u.d.get("dampener_ready")
            and self.rng.randint(1, 6) == 1
        ):
            u.d["dampener_ready"] = True  # recharges on a 1 at the start of his turn
        super().turn(u)

    def hurt(self, t, n, src, magic=False):
        super().hurt(t, n, src, magic)
        if t.pc and not t.up:
            self.someone_dropped = True  # for belladonna_when "after drop"

    def drop(self, b, by):
        """Joseph, Dec 23: G'Norma pulls out her belladonna on the stairs. The banshee turns solid
        and loses her resistances (Estate Metaphysics), falls to the base of the stairs and takes
        the fall; there she can't move at all, her legs horribly broken (NPCs & Entities), but she
        can still touch whoever is beside her, wail and scream.
        """
        self.log(f"  {by.name} pulls out her belladonna: Mara's Banshee turns solid and falls")
        b.d.update(
            incorporeal=False, resist_nonmagical=False, resist_words=(), speed_sq=0, solid=True
        )
        landing = [tuple(c) for c in self.t["landing"]]
        free = [c for c in landing if c not in self.taken(b)] or landing
        b.pos = min(free, key=lambda c: (abs(c[0] - b.pos[0]), c[0]))
        b.move = 0
        self.hurt(b, self.roll(self.t.get("drop_fall", "2d6")), "the fall")

    def lair(self):
        """Quake as a lair action at initiative 20 (Joseph, Dec 22): round 1, then from round 3
        whenever three or more still stand."""
        b = self.boss()
        if not b: return  # noqa: E701  # pylint: disable=multiple-statements
        if self.t.get("visage_start") and self.round == 1:
            self.log("  they behold her Horrifying Visage")
            for x in [x for x in self.foes_of(b) if x.pc]:
                if not self.save(x, "wis", 13):
                    x.fx.add("frightened")
                    x.d = dict(x.d, fear_until=11)
                    self.log(f"   {x.name} is frightened")
        for x in self.units:  # the fear lasts 10 rounds
            if "frightened" in x.fx and self.round >= x.d.get("fear_until", 99):
                x.fx.discard("frightened")
                self.log(f"   {x.name}'s fear wears off")
        if not self.t.get("pattern"): return  # noqa: E701  # pylint: disable=multiple-statements
        if b.d.get("solid") and not self.t.get("quake_after_drop", True):
            return
        foes = [
            x
            for x in self.foes_of(b)
            if x.up and not x.d.get("fallen") and not x.d.get("flying") and not x.d.get("in_well")
        ]
        standing = [x for x in foes if "prone" not in x.fx]
        if self.round == 1 or (self.round >= 3 and len(standing) >= 3):
            self.log("  (lair) Quake")
            over = []  # everyone saves at once; the falls come after
            for x in foes:
                r = self.d20() + x.saves.get("dex", 0)
                dc = self.t.get("quake_dc", 13)
                if r >= dc: continue  # noqa: E701  # pylint: disable=multiple-statements
                x.fx.add("prone")
                if dc - r >= 5:
                    over.append(x)
                else:
                    self.log(f"   {x.name} is knocked prone (the quake)")
            for x in over:
                self.going = {y.name for y in over}
                self.over_edge(x, "the quake")
            self.going = set()

    def fall(self, x, why):
        """Joseph, Dec 22: the characters on the steps above and below each get an Athletics check
        (their reaction) to catch the faller and lay them on their own step: no fall, no damage,
        still in reach."""
        if x.d.get("fallen") or x.d.get("in_well"):
            return  # already down the well
        if self.t.get("catch") and x.pos and x.pos[1] == 0:
            for dx in (1, -1):
                c = next(
                    (
                        u
                        for u in self.units
                        if u.side == x.side
                        and u.up
                        and not u.reacted
                        and not u.d.get("fallen")
                        and u.name not in self.going
                        and u.pos == (x.pos[0] + dx, 0)
                    ),
                    None,
                )
                if not c: continue  # noqa: E701  # pylint: disable=multiple-statements
                c.reacted = True
                # fear: disadvantage on checks
                if self.d20(-1 if "frightened" in c.fx else 0) + c.d.get(
                    "athletics", 0
                ) >= self.t.get("catch_check_dc", 12):
                    x.fx.add("prone")
                    self.log(f"   {c.name} catches {x.name} ({why}) and lays them on their step")
                    return
                self.log(f"   {c.name} grabs for {x.name} and misses")
        # off the last flight: no damage
        if x.pos and x.pos[1] == 0 and x.pos[0] <= self.t.get("last_flight", 0):
            landing = [tuple(c) for c in self.t["landing"]]
            free = [c for c in landing if c not in {u.pos for u in self.units if u is not x}]
            self.log(
                f"   {x.name} goes over the edge ({why}) from the last flight and drops safely to"
                " the bottom"
            )
            x.pos = free[0] if free else landing[0]
            x.fx.add("prone")
            x.d = dict(x.d, fallen=True)
            return
        super().fall(x, why)

    def walls(self, me):  # incorporeal, she flies through people
        return set() if me.d.get("incorporeal") else super().walls(me)


def wail_hook(f):
    """Wrap hurt so Iago's dampener can cut the Wail when dampen_wail is on."""
    real = f.hurt

    def hurt(t, n, src, magic=False):
        if src == "the Wail" and f.t.get("dampen_wail"):
            m = haunts.dampener(f, t)
            if m:
                n = int(n * m[0]) if n >= t.hp else int(n * m[1])
        return real(t, n, src, magic)

    f.hurt = hurt


def patterned(f, me):
    """Joseph's fight pattern (Dec 22): round 1, Corrupting Touch on the front character (her scream
    that round is only flavor); round 2, the Wail; after that, Agonized Scream when it's ready and
    she has lost 40 HP, else Corrupting Touch.
    """
    pcs = [x for x in f.foes_of(me) if x.pc]
    on_steps = [x for x in pcs if x.up and not x.d.get("fallen")]
    if me.turns == 1:
        # the front of the line on the steps
        front = (
            sorted([x for x in on_steps if not x.d.get("flying")], key=lambda x: x.pos[0])[:1]
            or on_steps[:1]
        )
        me.target = front[0] if front else None
    else:
        # with wail_at 1 (see setup), this is the Wail
        if not me.d.get("wailed"):
            haunts.banshee(f, me)
            return
        hearing = [x for x in pcs if "deaf" not in x.fx and f.dist(me, x) <= 6]
        if f.t.get("scream") and haunts.agonized_scream(f, me, hearing):
            return
        # Joseph, Dec 22: she prefers characters who can attack from range (everyone but the melee
        # fighters, and Blaze while he has javelins); her last target first, then lowest AC
        # Joseph, Dec 22: she leaves the fallen alone (the DM's choice, so the game isn't wrecked);
        # chase_fallen turns it off
        alive = [x for x in pcs if x.up and (f.t.get("chase_fallen") or not x.d.get("fallen"))]
        ranged = [
            x for x in alive if not x.melee_class or (x.name == "Blaze" and x.res["javelins"])
        ]
        pool = ranged or alive
        me.target = (
            me.target
            if me.target in pool
            else (min(pool, key=lambda x: (x.ac, x.hp)) if pool else None)
        )
    # at the base of the stairs she can't move: she touches whoever is beside her
    if me.d.get("solid"):
        alive = [
            x
            for x in pcs
            if x.up
            and (f.t.get("chase_fallen") or not x.d.get("fallen"))
            and f.within(me, x, f.reach(me))
        ]
        ranged = [
            x for x in alive if not x.melee_class or (x.name == "Blaze" and x.res["javelins"])
        ]
        pool = ranged or alive
        me.target = (
            me.target
            if me.target in pool
            else (min(pool, key=lambda x: (x.ac, x.hp)) if pool else None)
        )
    if me.target and f.approach(me, me.target, f.reach(me)):
        f.attack(me, me.target, me.d["weapon"])
        home = None if me.d.get("solid") else f.t.get("home")
        # back out over the well; a melee target who can react takes a swing as she goes
        if home and me.up:
            x = me.target
            if (
                x.up
                and x.melee_class
                and f.able(x)
                and not x.reacted
                and f.within(x, me, f.reach(x))
            ):
                x.reacted = True
                f.log(f"   {x.name} swings as she pulls away")
                f.attack(x, me, engine.weapon(x.d["melee"], True))
            me.pos = tuple(home)


def can_heal(u):
    return u.res["loh"] or (u.res["slots"] and "cure_wounds" in u.d.get("spells", []))


def descending(orig):
    """Joseph, Dec 22: when a friend has fallen into the well and lies there downed, someone who can
    heal goes down the steps to them: a healer first, else someone with a potion if no healer is
    left on the steps. One goes at a time, and nobody goes while a friend who can heal is already
    down there. The way down*: the bottom is 10 ft below the front of the line, and each place up
    the line is 5 ft more; going past another character on the steps costs half your speed (Joseph).
    If their speed gets them there, they move and heal in the same turn; else they Dash, and heal on
    the turn after they arrive. The descent check (DC 12, the better of Acrobatics and Athletics) is
    made once, when they start: a failure falls the rest of the way (2d6).
    """

    def brain(f, me):
        t = f.t
        if (
            not t.get("descend")
            or not me.pos
            or me.d.get("flying")
            or me.d.get("in_well")
            or me.d.get("fallen")
        ):
            return orig(f, me)
        if me.fx & {"laughing", "lethargic"}:
            return orig(f, me)
        low = [x for x in f.downed(me) if x.d.get("fallen") and not x.dead]
        goal = me.d.get("going_to")
        # no longer needed
        if goal is not None and goal not in low:
            me.d = dict(me.d, going_to=None, to_go=None)
            goal = None
        if goal is None:
            below = [x for x in f.friends_of(me) if x.d.get("fallen") or x.d.get("in_well")]
            helped = any(can_heal(x) or x.res["potion"] for x in below)
            steps = [
                x
                for x in f.units
                if x.side == me.side and x.pc and x.pos and x.pos[1] == 0 and x is not me
            ]
            beside = [x for x in f.downed(me) if not x.d.get("fallen") and f.dist(me, x) <= 1]
            going = any(x.d.get("going_to") for x in steps)
            go = can_heal(me) or (me.res["potion"] and not any(can_heal(x) and x.up for x in steps))
            if not (low and not helped and not beside and not going and go):
                return orig(f, me)
            # on the last flight: jump down, no damage, no check
            if me.pos[0] <= t.get("last_flight", 0):
                f.log(f"  {me.name} jumps off the last flight")
                arrive(f, me, low[0])
                return orig(f, me)
            speed = me.d.get("speed", 30)
            passes = len([x for x in steps if x.pos[0] < me.pos[0]])
            cost = 5 * me.pos[0] + 5 + passes * speed // 2
            me.d = dict(me.d, going_to=low[0], to_go=cost)
            goal = low[0]
            bonus = max(me.d.get("athletics", 0), me.d.get("acrobatics", 0))
            if f.d20() + bonus < 12:  # the descent check
                f.log(
                    f"  {me.name} starts down, steps on a false face and falls the rest of the way"
                )
                arrive(f, me, goal)
                me.fx.add("prone")
                f.hurt(me, f.roll("2d6"), "the fall")
                return None
            f.log(
                f"  {me.name} starts down the steps toward {goal.name} ({cost} ft, past {passes})"
            )
        speed = me.d.get("speed", 30)
        left = me.d["to_go"]
        # there with an action to spare
        if left <= speed:
            arrive(f, me, goal)
            return orig(f, me)
        if left <= 2 * speed:
            arrive(f, me, goal)
            f.log("   (dashing)")
            return None
        me.d = dict(me.d, to_go=left - 2 * speed)
        f.log(f"  {me.name} dashes on down ({left - 2 * speed} ft to go)")
        return None

    return brain


def going_down(orig):
    """Joseph, Dec 23: once the banshee has fallen to the base of the stairs, the fight is there.
    *Who goes down: go_down "melee" (the characters who fight in melee), "all", or "none". The way
    down is the one in descending(): a jump with no damage or check from the last flight; else the
    steps (5 ft a place up the line, 10 ft to the first, half your speed to pass someone), the
    descent check once at the start (a failure falls the rest of the way, 2d6), and a Dash for each
    turn it takes. They land on the base of the stairs as close to her as they can."""

    def brain(f, me):
        t = f.t
        b = next(
            (x for x in f.units if x.name == "Mara's Banshee" and x.up and x.d.get("solid")), None
        )
        who = t.get("go_down", "melee")
        if (
            not b
            or who == "none"
            or (who == "melee" and not me.melee_class)
            or not me.pos
            or me.pos[1] != 0
            or me.d.get("flying")
            or me.d.get("in_well")
            or me.d.get("fallen")
            or me.d.get("going_to")
            or me.fx & {"laughing", "lethargic"}
        ):
            return orig(f, me)
        left = me.d.get("down_to_go")
        if left is None:
            if me.pos[0] <= t.get("last_flight", 0):
                f.log(f"  {me.name} jumps off the last flight to the base")
                land(f, me, b)
                return orig(f, me)
            speed = me.d.get("speed", 30)
            steps = [
                x
                for x in f.units
                if x.side == me.side and x.pc and x.pos and x.pos[1] == 0 and x is not me
            ]
            left = 5 * me.pos[0] + 5 + len([x for x in steps if x.pos[0] < me.pos[0]]) * speed // 2
            # the descent check
            if f.d20() + max(me.d.get("athletics", 0), me.d.get("acrobatics", 0)) < 12:
                f.log(
                    f"  {me.name} starts down, steps on a false face and falls the rest of the way"
                )
                land(f, me, b)
                me.fx.add("prone")
                f.hurt(me, f.roll("2d6"), "the fall")
                return None
            f.log(f"  {me.name} starts down the steps to the base ({left} ft)")
        speed = me.d.get("speed", 30)
        if left <= speed:
            land(f, me, b)
            return orig(f, me)
        if left <= 2 * speed:
            land(f, me, b)
            f.log("   (dashing)")
            return None
        me.d = dict(me.d, down_to_go=left - 2 * speed)
        f.log(f"  {me.name} dashes on down ({left - 2 * speed} ft to go)")
        return None

    return brain


def land(f, me, goal):
    free = [c for c in [tuple(c) for c in f.t["landing"]] if c not in f.taken(me)]
    if free:
        me.pos = min(free, key=lambda c: (f.grid.dist(c, goal.pos), c[0]))
    me.d = dict(me.d, in_well=True, down_to_go=None)
    f.log(f"  {me.name} reaches the base of the stairs at {me.pos}")


def arrive(f, me, goal):
    to = goal.pos
    spots = [
        c
        for c in [(to[0] + d, to[1]) for d in (-1, 1)]
        if c in f.grid.cells and c not in f.taken(me)
    ]
    me.pos = spots[0] if spots else to
    me.d = dict(me.d, in_well=True, going_to=None, to_go=None)
    f.log(f"  {me.name} reaches the bottom beside {goal.name}")


def units(cfg):
    """The fight's combatants and room, from its settings (cfg): the party single file down the
    face-stairs, the banshee (solid if the belladonna is out), and Iago when cfg says so."""
    pcs = engine.party(cfg["level"], cfg["party"])
    for u in pcs:
        u.brain = going_down(descending(u.brain))
        if u.name in cfg["deaf"]:
            u.fx.add("deaf")
        if u.name in cfg["muffled"]:
            u.fx.add("muffled")
        if u.name in cfg["no_potion"]:
            u.res["potion"] = 0
            u.start["potion"] = 0
    b = engine.monster("mara_banshee", brain=patterned if cfg["pattern"] else haunts.banshee)
    # incorporeal: she flies (40 ft) through people and the open shaft, and resists
    if not cfg["belladonna"]:
        # thunder; nobody here deals acid, fire or lightning to her
        b.d["resist_nonmagical"] = True
        b.d["resist_words"] = ("Booming Blade",)
        b.d["incorporeal"] = True
        b.d["speed_sq"] = 8
    else:
        b.d["speed_sq"] = 0 if cfg["immobile"] else 6
    b.d["immune_words"] = ()
    if cfg["hp"]: b.hp = b.max = cfg["hp"]  # noqa: E701  # pylint: disable=multiple-statements
    us = pcs + [b]
    if cfg["iago"]:
        i = engine.monster("iago_drastrom", side="party", brain=haunts.ally)
        i.res["slots"] = i.d["slots"]
        i.d["dampener_ready"] = True
        i.pos = tuple(cfg["iago_at"])
        us.append(i)
    # single file down the face-stairs; she lies on the step below the first of them.
    # Joseph, Dec 23: she waits until the characters are all on the stairs (Nokka hanging in the
    # well counts), so the fight starts with every one of them in place; the docs' "more than one
    # creature" is out of date
    order = [n for n in cfg["file"] if n in [u.name for u in us] and n != cfg["flier"]]
    g = grid.Grid(haunts.box(1, 1, "the face-stairs"))
    g.cells = (
        {tuple(c) for c in stairs_room(len(order))}
        | {(x, 2) for x in range(-1, len(order) + 2)}
    )
    for u in us:
        # Joseph: no mobility at all
        if u.name in order:
            u.pos = (order.index(u.name) + 1, 0)
            u.d = dict(u.d, speed_sq=0)
        # hangs in the well
        if u.name == cfg["flier"]:
            u.pos = (-1, 2)
            u.d = dict(u.d, speed_sq=0, flying=True)
    # solid, she lies on the step below; else she hangs in the shaft below them
    b.pos = (0, 0) if cfg["belladonna"] else (0, 1)
    # the middle of the well, 10 ft off the steps
    if cfg["hover"] and not cfg["belladonna"]:
        b.pos = ((len(order) + 1) // 2, 2)
    return us, g


def setup(over=None):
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
            ((len([n for n in cfg["file"] if n in cfg["party"] and n != cfg["flier"]]) + 1) // 2, 2)
            if cfg["hover"] and not cfg["belladonna"]
            else None
        ),
    }


class Hooked(BansheeFight):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        wail_hook(self)


def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over)
    return engine.batch(lambda: units(cfg), t, n, seed, fight=Hooked)


def one_fight(over=None, seed=1):
    cfg, t = setup(over)
    f = Hooked(*units(cfg), t, seed=seed, log=True).run()
    return {"result": f.result, "rounds": f.round, "log": ["On the face-stairs"] + f.lines}


def main():
    """The command line (see the top of this file)."""
    a = sys.argv[1:]
    over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}

    def opt(k, d):
        return int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a:
        print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else:
        print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))


if __name__ == "__main__":
    main()
