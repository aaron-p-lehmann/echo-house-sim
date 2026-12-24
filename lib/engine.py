"""A general fight: any combatants on two sides, each played by a brain. Plain Python 3, stdlib
only. PCs come from party/parties (party.load), monsters from their settings or lib/monsters/*.json
(statblock.find). A sim picks the combatants, the brains and the tactics; the engine does
initiative, attacks, saves, damage, death saves, healing and the counts.

    f = Fight([pc("Thun", sheet), ..., monster("lady_mara_silva", brain=fighter)], grid.Grid(room),
    tactics, seed=1, log=True).run() batch(make_units, tactics, n=2000) -> counts

Positions are squares of one room (lib/grid.py; each unit's .pos). Everyone moves 30 ft (6 squares,
half to stand up); leaving an enemy's reach draws an opportunity attack; spells and shots need a
clear line (furniture blocks it); a ranged attack while an enemy stands next to you has
disadvantage. No Dash, no Disengage, no flanking.
"""

import os
import random
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "party"))
import statblock
from load import load_party

MELEE_CLASSES = ("monk", "paladin", "fighter", "barbarian", "rogue", "ranger")
RES = (
    "slots",
    "ki",
    "loh",
    "bi",
    "free_smite",
    "javelins",
    "sp",
    "potion",
    "sup",
    "second_wind",
    "action_surge",
)
TACTICS = {
    "potions_each": 1,
    "heal_at": 0.4,
    "max_rounds": 20,
    "withdraw_at": None,
    # how the players actually fight (party-tactics; Joseph, 2026-12-13)
    "booming_blade": True,
    "blaze_javelins": True,
    "gnorma_table": True,
    "faerie_fire": True,
    "bane": False,
}


class Unit:
    """One combatant: a character, monster or captive, with its hit points, resources, effects and
    position."""
    def __init__(self, name, side, hp, ac, init, saves, data, brain, res, killable=True):
        self.name, self.side, self.d, self.brain, self.killable = name, side, data, brain, killable
        self.hp = self.max = hp
        self.ac, self.init, self.saves = ac, init, saves
        self.res = {k: res.get(k, 0) for k in RES}
        self.start = dict(self.res)
        # laughing, prone, hasted, faerie_fire, bane, mocked, bb_mark (Booming Blade), inspired
        self.fx = set()
        self.conc = None
        self.ds = [0, 0]
        self.dead = self.gone = False
        self.pos = None
        self.move = 0
        self.target = None
        self.turns = 0
        self.reacted = False

    up = property(lambda s: s.hp > 0 and not s.dead and not s.gone)
    pc = property(lambda s: s.side == "party")
    melee_class = property(lambda s: s.d.get("class") in MELEE_CLASSES)


def weapon(w, melee):  # sheet weapon -> engine weapon
    return {
        "name": w["name"],
        "hit": w["hit"],
        "dmg": w["dmg"],
        "melee": melee,
        "reach": w.get("reach", 5),
        "magic": bool(w.get("magic") or w.get("magic_weapon") or "+1" in w["name"]),
    }


def pc(name, d, potions=1):
    """A character from party/parties/party_lN.json."""
    res = {
        "slots": d.get("slots", 0),
        "ki": d.get("ki", 0),
        "loh": d.get("lay_on_hands", 0),
        "bi": d.get("bardic_inspiration", 0),
        "free_smite": d.get("free_smite", 0),
        "javelins": d["ranged"].get("ammo", 0),
        "sp": d.get("sorcery_points", 0),
        "potion": potions,
    }
    saves = {**{k: statblock.mod(v) for k, v in d["abilities"].items()}, **d["saves"]}
    return Unit(name, "party", d["hp"], d["ac"], d["init"], saves, d, pc_brain, res)


def party(level, names, overrides=None, potions=1):
    sheets = load_party(level)
    return [pc(n, {**sheets[n], **(overrides or {}).get(n, {})}, potions) for n in names]


def monster(key, side="foes", brain=None, killable=True, name=None):
    """A monster by its key (its settings, or lib/monsters/<key>.json: statblock.find), or its stat
    block itself as a dict (a monster's settings with a fight's changes, as settings.monster(key,
    changes).as_dict() gives). Its first attack with to_hit is its weapon."""
    m = statblock.find(key) if isinstance(key, str) else key
    saves = {k: statblock.mod(v) for k, v in m["abilities"].items()}
    for ab, b in re.findall(r"(\w+) ([+-]\d+)", m.get("saves", "")):
        saves[ab.lower()] = int(b)
    a = next(x for x in m["actions"] if statblock.is_attack(x))
    d = dict(
        m,
        weapon={
            "name": a["name"],
            "hit": a["to_hit"],
            "dmg": a["damage"],
            "melee": bool(a.get("reach")),
            "magic": bool(a.get("magic")),
            "reach": a.get("reach") or 5,
        },
    )
    # its fastest way of moving, in squares (it used to be 6, 30 ft, for every monster)
    sp = m.get("speed")
    feet = [
        int(v)
        for v in (sp.values() if isinstance(sp, dict) else re.findall(r"\d+", str(sp or "")))
        if str(v).isdigit()
    ]
    if feet and max(feet) > 0 and "speed_sq" not in d:
        d["speed_sq"] = max(feet) // 5
    names = " ".join(x["name"] for x in m.get("actions", []) + m.get("bonus_actions", []))
    res = {
        "sup": m.get("superiority_dice", 0),
        "second_wind": int("Second Wind" in names),
        "action_surge": int("Action Surge" in names),
    }
    return Unit(
        name or m["name"],
        side,
        m["hp"],
        m["ac"],
        m.get("init", saves["dex"]),
        saves,
        d,
        brain or brute,
        res,
        killable,
    )


class Fight:
    """One fight on a grid: initiative, movement, attacks, saves, damage, death saves and healing,
    with each unit played by its brain (see the top of this file)."""
    def __init__(self, units, grid, tactics=None, seed=1, log=False, rng=None):
        """units need a .pos: a square of grid (lib/grid.py)."""
        self.units, self.grid, self.t = units, grid, {**TACTICS, **(tactics or {})}
        self.rng = rng or random.Random(seed)
        self.logon, self.lines = log, []
        self.round = 0
        self.result = None
        # someone the party came to free
        self.captive = next((u for u in units if u.side == "captive"), None)
        self.out = self.leaving = False

    # ---------- dice ----------
    def roll(self, expr, crit=False):
        total = 0
        for sign, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
            v = (
                sum(self.rng.randint(1, int(d)) for _ in range(int(n or 1) * (2 if crit else 1)))
                if d
                else int(k)
            )
            total += -v if sign == "-" else v
        return total

    def d20(self, adv=0):
        a, b = self.rng.randint(1, 20), self.rng.randint(1, 20)
        return max(a, b) if adv > 0 else min(a, b) if adv < 0 else a

    def log(self, *a):
        if self.logon:
            self.lines.append(" ".join(str(x) for x in a))

    # ---------- who's who, and where ----------
    def foes_of(self, u):  # a captive is nobody's target but his keepers', and only theirs to stop
        if u.side == "captive":
            return [x for x in self.units if x.side == "foes" and x.up]
        return [x for x in self.units if x.side not in (u.side, "captive") and x.up]

    def loose(self):
        c = self.captive
        return c if c and c.d["freed"] and c.up else None

    def friends_of(self, u):
        return [x for x in self.units if x.side == u.side and x.up]

    def downed(self, u):
        return [
            x for x in self.units if x.side == u.side and not x.up and not x.dead and not x.gone
        ]

    def able(self, u):
        return u.up and not u.fx & {"laughing", "lethargic"}  # can take reactions

    def dist(self, a, b):
        return self.grid.dist(a.pos, b.pos)

    def sees(self, a, b):
        return self.grid.sees(a.pos, b.pos)

    def reach(self, u):  # squares
        w = melee_weapon(u)
        return w["reach"] // 5 if w else 0

    def within(self, a, t, sq):
        return self.dist(a, t) <= sq and self.sees(a, t)

    def engaged(self, u):
        return any(self.able(x) and self.within(x, u, 1) for x in self.foes_of(u))

    # squares you can't stop in; a unit with "shares_squares" may stop in an enemy's square
    def taken(self, me):
        return {
            x.pos
            for x in self.units
            if x is not me and x.up and not (me.d.get("shares_squares") and x.side != me.side)
        }

    # you can pass allies and the fallen, not enemies (unless you have "shares_squares")
    def walls(self, me):
        return set() if me.d.get("shares_squares") else {x.pos for x in self.foes_of(me)}

    def approach(self, a, goal, sq=1):
        """a walks toward goal (a unit) until it's within sq squares with a clear line, as far as
        a's movement goes. Leaving an enemy's reach draws an opportunity attack. True if a ends
        within sq of goal."""
        if self.within(a, goal, sq):
            return True
        prev = self.grid.paths(a.pos, self.walls(a))
        taken = self.taken(a)
        ends = [
            c
            for c in prev
            if c not in taken and self.grid.dist(c, goal.pos) <= sq and self.grid.sees(c, goal.pos)
        ]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        return self.walk(
            a,
            self.grid.route(prev, min(ends, key=lambda c: len(self.grid.route(prev, c)))),
            goal,
            sq,
        )

    def walk(self, a, route, goal=None, sq=1):
        """a moves along route, one square at a time, until out of movement or within sq squares of
        goal; leaving an enemy's reach draws its opportunity attack. True if a ends within sq
        squares of goal."""
        moved = False
        for c in route[1:]:
            if a.move <= 0 or not a.up: break  # noqa: E701  # pylint: disable=multiple-statements
            if c in self.taken(a) and a.move == 1:
                break  # can't stop in a friend's square
            before = a.pos
            for e in self.foes_of(a):  # opportunity attacks: leaving an enemy's reach
                w = melee_weapon(e)
                r = self.reach(e)
                if (
                    w
                    and self.able(e)
                    and not e.reacted
                    and not e.d.get("saves_reaction")
                    and self.grid.dist(before, e.pos) <= r < self.grid.dist(c, e.pos)
                    and self.grid.sees(before, e.pos)
                ):
                    e.reacted = True
                    self.log(f"   {e.name}: opportunity attack on {a.name}")
                    if self.attack(e, a, w) and e.d.get("sentinel"):
                        a.move = 0
                        self.log(f"   {a.name} is stopped (Sentinel)")
            if a.move <= 0 or not a.up: break  # noqa: E701  # pylint: disable=multiple-statements
            a.pos = c
            a.move -= 1
            moved = True
            if goal and self.within(a, goal, sq):
                break
        if moved:
            self.log(f"   {a.name} moves to {a.pos}")
        if moved and "bb_mark" in a.fx:
            a.fx.discard("bb_mark")
            self.log(f"   {a.name} moves: Booming Blade")
            self.hurt(a, self.roll("1d8"), "Booming Blade", magic=True)
        return bool(goal) and self.within(a, goal, sq)

    def step_to_see(self, a, foes):
        """a walks to the nearest square that has a clear line to one of foes. True if it can see
        one after."""
        if any(self.sees(a, x) for x in foes):
            return True
        prev = self.grid.paths(a.pos, self.walls(a))
        taken = self.taken(a)
        ends = [c for c in prev if c not in taken and any(self.grid.sees(c, x.pos) for x in foes)]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        self.walk(a, self.grid.route(prev, min(ends, key=lambda c: len(self.grid.route(prev, c)))))
        return any(self.sees(a, x) for x in foes)

    # ---------- attacks, saves, damage ----------
    def attack(self, a, t, w, adv=0, extra=None):
        """One attack roll (a must already be within reach, or see t for a ranged attack). True on a
        hit. extra(crit) -> bonus damage dice on a hit."""
        if not t.up or not a.up: return False  # noqa: E701  # pylint: disable=multiple-statements
        if not w["melee"] and self.engaged(a):
            adv -= 1
        if t.fx & {"laughing", "prone"}:
            adv += 1 if self.dist(a, t) <= 1 else -1
        if "prone" in a.fx: adv -= 1  # noqa: E701  # pylint: disable=multiple-statements
        if "faerie_fire" in t.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        if "mocked" in a.fx:
            a.fx.discard("mocked")
            adv -= 1
        r = self.d20((adv > 0) - (adv < 0))
        crit = r == 20
        tot = r + w["hit"] - (self.roll("1d4") if "bane" in a.fx else 0)
        if not crit and tot < t.ac and "inspired" in a.fx and tot + 6 >= t.ac:
            a.fx.discard("inspired")
            tot += self.roll("1d6")
        hit = r != 1 and (crit or tot >= t.ac + (2 if "hasted" in t.fx else 0))
        if not hit:
            self.log(f"   {a.name}'s {w['name']} misses {t.name}")
            # Riposte
            if (
                w["melee"]
                and self.able(t)
                and t.d.get("riposte")
                and not t.reacted
                and t.res["sup"]
                and self.within(t, a, self.reach(t))
            ):
                t.reacted = True
                die = sup_die(t)
                t.res["sup"] -= 1
                self.log(f"   {t.name} ripostes")
                self.attack(t, a, t.d["weapon"], extra=die)
        else:
            n = self.roll(w["dmg"], crit) + (self.roll(extra, crit) if extra else 0)
            g = next(
                (
                    g
                    for g in self.foes_of(a)
                    if g is not t
                    and g.d.get("interception")
                    and self.able(g)
                    and not g.reacted
                    and self.within(g, t, 1)
                    and (g.d.get("ward") in (None, t.name))
                ),
                None,
            )
            if g:  # Interception (reaction): 1d10 + proficiency off the damage
                g.reacted = True
                cut = self.roll(f"1d10+{g.d.get('prof', 2)}")
                n = max(0, n - cut)
                self.log(f"   {g.name} intercepts ({cut})")
            self.hurt(t, n, f"{a.name}'s {w['name']}", magic=w["magic"])
        for g in self.foes_of(a):  # Sentinel: a, beside the guard, attacked someone else
            if (
                g is not t
                and g.d.get("sentinel")
                and self.able(g)
                and not g.reacted
                and a.up
                and self.within(g, a, 1)
            ):
                g.reacted = True
                self.log(f"   {g.name}: Sentinel")
                self.attack(g, a, melee_weapon(g))
                break
        return hit

    def save(self, t, ab, dc, adv=0):
        return self.d20(adv) + t.saves.get(ab, 0) >= dc

    # magic matters only to the fights that override hurt() with resistances (lib/haunts.py)
    # pylint: disable-next=unused-argument
    def hurt(self, t, n, src, magic=False):
        """t takes n damage from src: a character already down fails a death save instead; at 0 HP t
        drops, or dies of massive damage."""
        if not t.up and (t.pc or t.side == "captive"):
            t.ds[1] += 1
            t.fx.discard("stable")
            self.log(f"   {t.name} (down) hit by {src}: a failed death save")
            if t.ds[1] >= 3:
                t.dead = True
                self.log(f"   {t.name} DIES")
            return
        t.hp -= n
        self.log(f"   {src} deals {n} to {t.name} -> {max(t.hp, 0)}/{t.max}")
        if "laughing" in t.fx and n > 0 and t.up and self.save(t, "wis", t.laughed_dc, 1):
            self.end_laughter(t, "the pain snaps it out")
        if t.conc and t.up and not self.save(t, "con", max(10, n // 2)):
            self.drop_conc(t)
        if t.hp > 0: return  # noqa: E701  # pylint: disable=multiple-statements
        if (t.pc or t.side == "captive") and -t.hp >= t.max:
            t.dead = True
            self.log(f"   {t.name} DIES (massive damage)")
        t.hp = 0
        self.drop_conc(t)
        t.fx -= {"laughing", "hasted"}
        self.log(
            f"   {t.name}"
            + (
                " drops"
                if t.pc or t.side == "captive"
                else " is beaten" if t.killable else " is overwhelmed by the pain"
            )
        )

    def heal(self, t, n, src):
        if t.dead: return  # noqa: E701  # pylint: disable=multiple-statements
        if t.hp == 0:
            t.ds = [0, 0]
            t.fx.discard("stable")
        # Joseph: any healing and he can walk and dash normally
        if t.side == "captive":
            t.fx.add("restored")
        t.hp = min(t.max, t.hp + n)
        self.log(f"   {src} heals {t.name} {n} -> {t.hp}/{t.max}")

    def drop_conc(self, c):
        if not c.conc: return  # noqa: E701  # pylint: disable=multiple-statements
        what, on = c.conc
        c.conc = None
        on.fx.discard(what)
        self.log(f"   {c.name} loses {what}")
        if what == "hasted" and on.up:
            on.fx.add("lethargic")
            self.log(f"   {on.name} is lethargic until after her next turn")

    def end_laughter(self, t, why):
        t.fx.discard("laughing")
        self.log(f"   {why}")
        for c in self.units:
            if c.conc and c.conc[1] is t and c.conc[0] == "laughing":
                c.conc = None

    def concentrate(self, c, what, on):
        self.drop_conc(c)
        c.conc = (what, on)
        on.fx.add(what)

    # ---------- the loop ----------
    def turn(self, u):
        """u takes a turn: a death save if down; otherwise lethargy, laughter and standing up come
        first, then its brain acts."""
        if u.dead or u.gone: return  # noqa: E701  # pylint: disable=multiple-statements
        if not u.up:
            # Joseph: Chamas makes death saves too
            if not (u.pc or u.side == "captive") or "stable" in u.fx:
                return
            r = self.d20()
            if r == 20:
                u.hp = 1
                u.ds = [0, 0]
                self.log(f"  {u.name} rolls a 20 and gets up")
                return
            u.ds[1] += 2 if r == 1 else 1 if r < 10 else 0
            u.ds[0] += r >= 10
            if u.ds[1] >= 3:
                u.dead = True
                self.log(f"  {u.name} DIES")
            elif u.ds[0] >= 3:
                u.ds = [0, 0]
                u.fx.add("stable")
                self.log(f"  {u.name} is stable")
            return
        u.turns += 1
        u.reacted = False
        u.move = u.d.get("speed_sq", 6)
        if "lethargic" in u.fx:
            u.fx.discard("lethargic")
            self.log(f"  {u.name} can't act (Haste's lethargy)")
            return
        if "laughing" in u.fx:
            self.log(f"  {u.name} lies on the floor, laughing")
            if self.save(u, "wis", u.laughed_dc):
                self.end_laughter(u, f"{u.name} stops laughing")
            return
        if "prone" in u.fx:
            u.fx.discard("prone")
            u.move //= 2
            self.log(f"  {u.name} stands up")
        if u.name == "Thun":  # Booming Blade lasts until the start of his next turn
            for x in self.units:
                x.fx.discard("bb_mark")
        u.brain(self, u)

    def check(self):
        """Sets result once the fight is over: a win, a loss, an escape, or a withdrawal when enough
        of the party is down."""
        party = [x for x in self.units if x.pc]
        # escaped: everyone still alive got out; anyone left lying in the room makes it a loss
        if not any(x.up for x in party):
            self.result = (
                "escaped" if any(x.gone for x in party) and not self.downed(party[0]) else "loss"
            )
        # her guards give up
        elif any(x.d.get("leader") and not x.up for x in self.units if not x.pc):
            self.result = "win"
        elif not any(x.up for x in self.units if x.side == "foes"):
            self.result = "win"
        elif self.t["withdraw_at"] and sum(not x.up for x in party) >= self.t["withdraw_at"]:
            self.result = "withdrew"

    def run(self):
        """Rolls initiative and plays rounds until there's a result or the round limit runs out (a
        timeout); returns the fight."""
        order = sorted(self.units, key=lambda u: -(self.d20() + u.init + u.init / 100))
        while self.result is None:
            self.round += 1
            if self.round > self.t["max_rounds"]:
                self.result = "timeout"
                break
            self.log(f"-- Round {self.round}")
            for u in order:
                self.log(f" {u.name}")
                self.turn(u)
                self.check()
                if self.result: break  # noqa: E701  # pylint: disable=multiple-statements
        self.log(f"== {self.result} after {self.round} rounds")
        return self


# ---------- brains ----------
def captive(f, me):
    """Chamas (Joseph, 2026-12-13): once freed he limps 3 squares a turn to his exit, or dashes 12
    once he's had any healing. Leaving his keepers' reach draws their opportunity attacks. Out of
    the room, he's gone until the echo restarts; then her guards block the doors."""
    if not me.d["freed"]: return  # noqa: E701  # pylint: disable=multiple-statements
    me.move = 12 if "restored" in me.fx else 3
    door = f.grid.exits[me.d["exit"]]
    if me.pos != door:
        prev = f.grid.paths(me.pos, f.walls(me))
        if door not in prev:
            f.log("   can't get past them")
            return
        f.walk(me, f.grid.route(prev, door))
    if me.pos == door and me.move > 0 and me.up:
        me.gone = True
        f.out = True
        f.log(f"  {me.name} gets out of the room and vanishes")
        f.log(
            "  Lady Mara Silva: \"I'll have you back, traitor. Don't run far.\" Guards, the doors!"
        )


def melee_weapon(u):
    if u.pc:
        return weapon(u.d["melee"], True) if u.d.get("melee") else None
    return u.d["weapon"] if u.d["weapon"]["melee"] else None


def brute(f, me):
    """A monster with one weapon: walks up to its target and attacks."""
    me.target = pick_target(f, me)
    if me.target and f.approach(me, me.target, f.reach(me)):
        f.attack(me, me.target, me.d["weapon"])


def pick_target(f, me):
    """Whoever it can already reach (its last target first, then lowest AC: Joseph likes monsters to
    hit the melee screeners), else the nearest standing enemy. Never a downed character."""
    foes = f.foes_of(me)
    if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
    close = [x for x in foes if f.within(me, x, f.reach(me))]
    if me.target in close: return me.target  # noqa: E701  # pylint: disable=multiple-statements
    return (
        min(close, key=lambda x: (x.ac, x.hp))
        if close
        else min(foes, key=lambda x: (f.dist(me, x), x.hp))
    )


def sup_die(me):
    return (
        me.d.get("superiority_die", "1d8")
        if me.res["sup"] > me.d.get("small_dice", 0)
        else me.d.get("small_die", "1d6")
    )


def fighter(f, me):
    """A Battle Master: Second Wind when bloodied, Action Surge on her first turn, Extra Attack from
    level 5, and one more attack if hasted; she walks between swings if she has to. A superiority
    die on each hit: Trip Attack (Str save or prone) if she knows it and the target is standing,
    else plain damage. With riposte she keeps a die back for Riposte (in Fight.attack)."""
    if f.t.get("wait_behind_screen") and not any(f.sees(me, x) for x in f.foes_of(me)):
        f.log("   waits behind the screen")
        return
    # "always": the ring's haste never ends; "concentration": it works like the spell
    if f.t.get("haste") and me.turns == 1:
        if f.t["haste"] == "concentration":
            f.concentrate(me, "hasted", me)
        else:
            me.fx.add("hasted")
        f.log("   her ring: Haste")
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1
        f.heal(me, f.roll(f"1d10+{me.d.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]:
        me.res["action_surge"] -= 1
        actions = 2
        f.log("   Action Surge")
    swings = actions * (2 if me.d.get("fighter_level", 1) >= 5 else 1) + ("hasted" in me.fx)
    cs_used = skip = False
    for done in range(swings):
        if skip:
            skip = False
            continue
        me.target = t = f.loose() or pick_target(f, me)  # Joseph: keeping Chamas in comes first
        if not t or not f.approach(me, t, f.reach(me)):
            return
        spare = me.res["sup"] > (1 if me.d.get("riposte") else 0)
        die = sup_die(me) if spare else None
        if f.attack(me, t, me.d["weapon"], extra=die) and die:
            me.res["sup"] -= 1
            if (
                me.d.get("trip")
                and t.up
                and "prone" not in t.fx
                and not f.save(t, "str", me.d["maneuver_dc"])
            ):
                t.fx.add("prone")
                f.log(f"   Trip Attack: {t.name} falls prone")
        if (
            f.t.get("commanders_strike")
            and not cs_used
            and swings - done > 1
            and t.up
            and "prone" in t.fx
            and me.res["sup"] > (1 if me.d.get("riposte") else 0)
        ):
            g = next(
                (
                    g
                    for g in sorted(f.friends_of(me), key=lambda g: bool(g.d.get("saves_reaction")))
                    if g is not me
                    and f.able(g)
                    and not g.reacted
                    and melee_weapon(g)
                    and f.within(g, t, f.reach(g))
                ),
                None,
            )
            # Commander's Strike: she gives up her next attack and her bonus action; a guard swings
            # at the prone target
            if g:
                cs_used = True
                skip = True
                die = sup_die(me)
                me.res["sup"] -= 1
                g.reacted = True
                f.log(f"   Commander's Strike: {g.name}")
                f.attack(g, t, melee_weapon(g), extra=die)


def bodyguard(f, me):
    """A guard (Joseph, 2026-12-13): keeps to the side of d["ward"] and swings a halberd (reach 10)
    at whoever is nearest her. Interception and Sentinel work as reactions (Fight.attack,
    Fight.walk). Second Wind when bloodied, Action Surge on turn 1. If she's out of reach and nobody
    threatens her, it fights whoever is nearest.
    """
    ward = next((x for x in f.units if x.name == me.d["ward"] and x.up), None)
    if f.out:  # Chamas got out: Mara has them block the doors, one each
        guards = [x for x in f.units if x.brain is bodyguard]
        doors = sorted(f.grid.exits.values())
        f.approach(me, types.SimpleNamespace(pos=doors[guards.index(me) % len(doors)]), 0)
    elif ward:
        f.approach(me, ward, 1)
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1
        f.heal(me, f.roll(f"1d10+{me.d.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]:
        me.res["action_surge"] -= 1
        actions = 2
        f.log("   Action Surge")
    for _ in range(actions):
        near = [x for x in f.foes_of(me) if f.within(me, x, f.reach(me))]
        t = (
            min(near, key=lambda x: (f.dist(ward, x) if ward else 0, x.ac, x.hp))
            if near
            else pick_target(f, me)
        )
        if not t or not f.approach(me, t, f.reach(me)):
            return
        f.attack(me, t, me.d["weapon"])


def pc_brain(f, me):
    """How each PC fights, from the sheet plus the table tactics (party-tactics in project memory).
    Spells and shots need a clear line; touch spells and melee need them to walk up first."""
    t, d, foes = f.t, me.d, f.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    # leave a laughing foe alone: damage gives it a save to stop (unless that's all there is)
    if t.get("spare_laughing"):
        foes = [x for x in foes if "laughing" not in x.fx] or foes
    cap = f.captive if f.captive and not f.captive.gone and not f.captive.dead else None
    rescuers = [x for x in f.friends_of(me) if cap and x.name in cap.d["rescuers"]]
    # screening: everyone hits whoever is nearest the rescuer
    screen = t.get("screen") and cap and not cap.d["freed"] and rescuers

    # else whoever is nearest him
    def near_cap(x):
        return (
            (min(f.dist(x, r) for r in rescuers) if screen else f.grid.dist(x.pos, cap.pos))
            if cap
            else 0
        )

    def choose(pool):
        return next((x for x in pool if x.name == t.get("focus")), None) or min(
            pool, key=lambda x: (near_cap(x), x.hp, f.dist(me, x))
        )
    down = f.downed(me)
    # get Chamas on his feet
    if not down and cap and cap.d["freed"] and (not cap.up or "restored" not in cap.fx):
        down = [cap]
    lt = next((x for x in foes if x.name == t.get("laugh_at")), None)
    # Laughter before healing
    if (
        t.get("laugh_first")
        and me.name == "G'Norma"
        and lt
        and not me.conc
        and me.res["slots"] >= 2
    ):
        down = []
        hurt = []
    else:
        hurt = (
            down
            or sorted(
                (a for a in f.friends_of(me) if a.hp <= a.max * t["heal_at"]),
                key=lambda a: a.hp / a.max,
            )
        )[:1]
    if screen and me in rescuers:
        down = hurt = []  # the rescuer goes straight for him
    healers = [
        a
        for a in f.friends_of(me)
        if a.res["loh"] or (a.res["slots"] and "cure_wounds" in a.d.get("spells", []))
    ]
    # healing: magic before potions (Joseph, 2026-12-13); all of it by touch
    if (
        hurt
        and (me.res["loh"] or (me.res["slots"] and "cure_wounds" in d.get("spells", [])))
        and f.approach(me, hurt[0], 1)
    ):
        h = hurt[0]
        if me.res["loh"]:  # Lay on Hands takes Blaze's action
            n = min(me.res["loh"], h.max - h.hp if h.up and h.pc else 5)
            me.res["loh"] -= n
            f.heal(h, n, f"{me.name}'s Lay on Hands")
            return
        me.res["slots"] -= 1
        f.heal(h, f.roll(f"1d8+{d['spell_mod']}"), f"{me.name}'s Cure Wounds")
        return
    if down and me.res["potion"] and not healers and f.approach(me, down[0], 1):
        me.res["potion"] -= 1
        f.heal(down[0], f.roll("2d4+2"), f"{me.name}'s potion")
        return
    if (
        me.hp <= me.max * t["heal_at"]
        and me.res["potion"]
        and not healers
        and not (screen and me in rescuers)
    ):
        me.res["potion"] -= 1
        f.heal(me, f.roll("2d4+2"), f"{me.name}'s potion")
        return
    # a rescuer goes to the captive and spends an action on his chains: d20 + Str or Dex (forcing or
    # picking) + proficiency
    if cap and not cap.d["freed"] and me.name in cap.d["rescuers"]:
        if f.approach(me, cap, 1):
            ab = max(statblock.mod(d["abilities"]["str"]), statblock.mod(d["abilities"]["dex"]))
            if f.d20() + ab + d.get("prof", 2) >= cap.d["dc"]:
                cap.d["freed"] = True
                f.log(f"  {me.name} frees {cap.name}")
            else:
                f.log(f"  {me.name} struggles with {cap.name}'s frame")
        return
    # once Chamas is out (Joseph): they fight their way to an open door, gather by it, then go
    # together, dragging out anyone who falls (dragging halves speed)
    if f.out and t.get("fight_out"):
        open_ = [c for c in f.grid.exits.values() if c not in {x.pos for x in foes}]

        def near(u):
            return any(f.grid.dist(u.pos, c) <= 1 for c in open_)
        down = f.downed(me)
        # someone can drag each fallen friend
        carried = all(any(f.grid.dist(x.pos, y.pos) <= 1 for y in f.friends_of(me)) for x in down)
        if (
            open_
            and not f.leaving
            and carried
            and len(down) < len(f.friends_of(me))
            and all(near(x) for x in f.friends_of(me))
        ):
            f.leaving = True
            f.log("  the party makes a break for it")
        if f.leaving and open_:
            drag = next((x for x in down if f.grid.dist(x.pos, me.pos) <= 1), None)
            # back for a fallen friend
            if down and not drag:
                f.approach(me, min(down, key=lambda x: f.dist(me, x)), 1)
                return
            if drag: me.move //= 2  # noqa: E701  # pylint: disable=multiple-statements
            door = min(open_, key=lambda c: f.grid.dist(me.pos, c))
            prev = f.grid.paths(me.pos, f.walls(me))
            if door in prev:
                route = f.grid.route(prev, door)
                f.walk(me, route)
                if drag and me.pos in route and route.index(me.pos):
                    drag.pos = route[route.index(me.pos) - 1]
            if me.pos == door and me.move > 0 and me.up:
                me.gone = True
                f.log(f"  {me.name} gets out" + (f", dragging {drag.name}" if drag else ""))
                if drag: drag.gone = True  # noqa: E701  # pylint: disable=multiple-statements
            return
        if open_ and not near(me):
            f.approach(
                me, types.SimpleNamespace(pos=min(open_, key=lambda c: f.grid.dist(me.pos, c))), 1
            )
        if open_ and near(me):
            me.move = 0  # hold by the door and fight from there
        blockers = [x for x in foes if x.pos in f.grid.exits.values()]
        if not open_ and blockers:
            t = dict(t, focus=min(blockers, key=lambda x: (f.dist(me, x), x.hp)).name)

    # melee characters walk to their foe (around the screen if they must)
    # melee_throw: with nobody in reach and no way to get there, a melee character throws (darts,
    # javelins) instead
    def in_reach():
        return any(f.within(me, x, f.reach(me)) for x in foes)
    throw = (
        t.get("melee_throw")
        and me.melee_class
        and not in_reach()
        and not f.approach(me, choose(foes), f.reach(me))
        and not in_reach()
    )
    if (
        me.melee_class
        and not throw
        and not (
            me.name == "Blaze" and t["blaze_javelins"] and me.res["javelins"] and not f.engaged(me)
        )
    ):
        foe = choose(foes)
        if not f.approach(me, foe, f.reach(me)):
            near = [x for x in foes if f.within(me, x, f.reach(me))]
            if not near: return  # noqa: E701  # pylint: disable=multiple-statements
            foe = choose(near)
        if me.name == "Thun" and t["booming_blade"] and "booming_blade" in d.get("cantrips", []):
            if f.attack(me, foe, weapon(d["melee"], True)):
                foe.fx.add("bb_mark")
        else:
            hit = f.attack(me, foe, weapon(d["melee"], True))
            if (
                hit
                and "divine_smite" in d.get("spells", [])
                and foe.up
                and foe.d.get("just_broke") != me.name
                and (me.res["free_smite"] or me.res["slots"])
            ):
                me.res["free_smite" if me.res["free_smite"] else "slots"] -= 1
                f.hurt(foe, f.roll("2d8"), f"{me.name}'s smite", magic=True)
        if "bonus_attack" in d and foe.up:  # Martial Arts, then Flurry of Blows for a ki point
            f.attack(me, foe, weapon(d["bonus_attack"], True))
            if me.res["ki"] and foe.up:
                me.res["ki"] -= 1
                f.attack(me, foe, weapon(d["bonus_attack"], True))
        return
    # the rest need to see their foe: step out to where they can, or knock the screen over
    seen = [x for x in foes if f.sees(me, x)]
    wanted = next((x for x in foes if x.name == t.get("focus")), None)
    if (
        not seen or (wanted and wanted not in seen) or me.name == t.get("knock_screen")
    ) and "screen" in f.grid.furniture:
        if f.grid.next_to(me.pos, "screen"):
            del f.grid.furniture["screen"]
            f.log(f"  {me.name} knocks the screen over")
            return
        if not seen or me.name == t.get("knock_screen"):
            prev = f.grid.paths(me.pos, f.walls(me))
            spots = [c for c in prev if f.grid.next_to(c, "screen") and c not in f.taken(me)]
            if spots:
                f.walk(me, f.grid.route(prev, min(spots, key=lambda c: len(f.grid.route(prev, c)))))
            if f.grid.next_to(me.pos, "screen") and not any(f.sees(me, x) for x in foes):
                return  # it takes the action next turn
    if not seen and not f.step_to_see(me, foes):
        return
    # go where she can see her
    if me.name == "G'Norma" and lt and not me.conc and me.res["slots"] >= 2:
        f.step_to_see(me, [lt])
    seen = [x for x in foes if f.sees(me, x)]
    foe = choose(seen)
    # openers: control and buffs, keeping a slot back for Cure Wounds
    if me.name == "G'Norma":
        if me.res["bi"]:
            ally = next(
                (a for a in f.friends_of(me) if a is not me and "inspired" not in a.fx), None
            )
            if ally:
                me.res["bi"] -= 1
                ally.fx.add("inspired")
        lt = (
            next((x for x in seen if x.name == t["laugh_at"]), None)
            if t.get("laugh_at")
            else max(seen, key=lambda x: x.hp)
        )
        if (
            lt
            and t["gnorma_table"]
            and not t.get("mindless")
            and not me.conc
            and me.res["slots"] >= 2
            and not any("laughing" in x.fx for x in f.foes_of(me))
        ):
            me.res["slots"] -= 1
            foe = lt
            if not f.save(foe, "wis", d["spell_dc"]):
                foe.laughed_dc = d["spell_dc"]
                f.concentrate(me, "laughing", foe)
                foe.fx.add("prone")
                f.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} collapses laughing")
            else:
                f.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} shrugs it off")
            return
        if t["bane"] and not me.conc and me.res["slots"] >= 2:
            me.res["slots"] -= 1
            if not f.save(foe, "cha", d["spell_dc"]):
                f.concentrate(me, "bane", foe)
                f.log("  G'Norma: Bane")
            return
        if t["gnorma_table"] and ("laughing" in foe.fx or f.rng.random() < 0.5):
            f.log("  G'Norma: Vicious Mockery")
            if not f.save(foe, "wis", d["spell_dc"]):
                foe.fx.add("mocked")
                f.hurt(foe, f.roll("1d4"), "Vicious Mockery", magic=True)
            return
    if (
        me.name == "Nokka"
        and t["faerie_fire"]
        and "faerie_fire" in d.get("spells", [])
        and not me.conc
        and me.res["slots"] >= 2
    ):
        me.res["slots"] -= 1
        if not f.save(foe, "dex", d["spell_dc"]):
            f.concentrate(me, "faerie_fire", foe)
            f.log(f"  Nokka: Faerie Fire outlines {foe.name}")
        else:
            f.log("  Nokka: Faerie Fire misses")
        return
    if "magic_missile" in d.get("spells", []) and (me.res["slots"] or me.res["sp"] >= 2):
        if me.res["slots"]:
            me.res["slots"] -= 1
        else:
            me.res["sp"] -= 2  # Flexible Casting
        f.log(f"  {me.name}: Magic Missile")
        f.hurt(foe, f.roll("3d4+3"), "Magic Missile", magic=True)
        return
    if me.name == "Blaze" and me.res["javelins"]:
        me.res["javelins"] -= 1
        f.attack(me, foe, weapon(d["ranged"], False))
        return
    if d["ranged"].get("ammo") and not me.res["javelins"]:
        return  # out of javelins (melee_throw)
    f.attack(me, foe, weapon(d["ranged"], False))


# ---------- many fights ----------
def batch(make_units, tactics=None, n=2000, seed=1, fight=None):
    """Run n fights; counts, not percentages. make_units() -> (a fresh list of placed Units, a fresh
    Grid). fight: the Fight class to use (a subclass such as haunts.HauntFight), Fight by
    default."""
    rng = random.Random(seed)
    out = {"fights": n}

    def tally(k, v=1):
        out[k] = out.get(k, 0) + v

    rounds = []
    for _ in range(n):
        units, grid = make_units()
        f = (fight or Fight)(units, grid, tactics, rng=rng).run()
        tally(f.result)
        if f.result == "win":
            rounds.append(f.round)
        if f.captive:
            tally("captive_freed", f.captive.d["freed"])
            tally("captive_out", f.out)
            tally("captive_died", f.captive.dead)
            tally("captive_out_and_" + f.result, f.out)
        pcs = [u for u in f.units if u.pc]
        drops = sum(u.hp == 0 or u.dead for u in pcs)
        tally("pcs_got_out", sum(u.gone for u in pcs))
        tally("fights_with_a_pc_down", drops > 0)
        tally("pcs_down_at_end", drops)
        tally("pc_deaths", sum(u.dead for u in pcs))
        tally("fights_a_potion_was_drunk", any(u.res["potion"] < u.start["potion"] for u in pcs))
        for k in ("potion", "slots", "ki", "loh", "bi", "javelins", "sp"):
            tally("used_" + k, sum(u.start[k] - u.res[k] for u in pcs))
            out.setdefault("had_" + k, sum(u.start[k] for u in pcs) * n)
        tally("pc_hp_lost", sum(u.max - u.hp for u in pcs))
    for k in ("win", "loss", "escaped", "withdrew", "timeout"):
        out.setdefault(k, 0)
    out["avg_rounds_to_win"] = round(sum(rounds) / len(rounds), 1) if rounds else None
    out["win_rounds"] = {r: rounds.count(r) for r in sorted(set(rounds))}
    out["avg_pc_hp_lost"] = round(out.pop("pc_hp_lost") / n, 1)
    return out
