"""The angry spirits that wake when the nursery ward breaks, in the Children's Bedroom (Room 23) vs
the party. Joseph, 2026-12-22: two carrionettes and a scarecrow (later two scarecrows). Runs on
../lib/engine.py through ../lib/haunts.py. Its settings: ../lib/configs/fights/spirits.defaults.json
(the room, where the party starts, and its two groups, one pincer each: every monster, where it
starts and who it goes for), inheriting fight.defaults.json and checked against spirits.schema.json.
The monsters' own settings, their stat blocks among them, are in
../lib/configs/monsters/carrionette.* and scarecrow.*. The party and its level aren't in its
settings (Joseph, Dec 23): they're given when it's run. On the command line they default to Joseph's
party (party/load.py PARTY) at level 2. python3 spirits.py --log --seed 7                one fight,
blow by blow python3 spirits.py --fights 2000 --level 3       counts over many fights, the party at
level 3 python3 spirits.py --party Thun,Nokka,Iver       another party, in marching order
python3 spirits.py --party "Echo House"          a party by its name in party/parties.json
python3 spirits.py '{"team_up": false}'          any of the fight's settings changed (checked like
the rest): here a
                                                 scarecrow's fright doesn't send its carrionette
                                                 after the same character
Each monster in a group is its kind and what this fight changes: {"inherits": "monsters/scarecrow",
"name": "Goliath", "ac": 13, "hp": 48}; its glare, claw_target, needle_dc and the rest are in its
schema. A monster built on a scarecrow or a carrionette (say, a teddy bear that inherits the
scarecrow) plays like one."""

import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine
import grid
import haunts
import house
import settings


class SpiritFight(haunts.HauntFight):
    """Cursed (the needle; Joseph, Dec 22): -1d4 on attack rolls and saving throws, and speed -10
    ft. Scared (the scarecrow): disadvantage on attack rolls until the end of the scarecrow's next
    turn. A swapped character fights for the spirits with their own weapon and no class features
    until they drop; the party then has them back once someone pricks them with the needle (after
    the fight).
    """

    def attack(self, a, t, w, adv=0, extra=None):
        if a.d.get("scared_until") is not None:
            adv -= 1
        if "cursed" in a.fx:
            w = dict(w, hit=w["hit"] - self.roll("1d4"))
        if "paralyzed" in t.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        hit = super().attack(a, t, w, adv, extra)
        # a hit within 5 ft is a critical
        if hit and "paralyzed" in t.fx and w.get("melee") and self.dist(a, t) <= 1 and t.up:
            dice = "+".join(re.findall(r"\d*d\d+", w["dmg"]))
            if dice:
                self.hurt(
                    t,
                    self.roll(dice),
                    f"{a.name}'s critical on the paralyzed {t.name}",
                    magic=w.get("magic", False),
                )
        if hit and t.up and t.pc:
            if (
                a.d.get("needle")
                and "cursed" not in t.fx
                and not self.save(t, "cha", a.d["needle_dc"])
            ):
                t.fx.add("cursed")
                self.log(f"   {t.name} is cursed by the needle")
                t.d = dict(t.d, speed_sq=max(1, t.d.get("speed_sq", 6) - 2))  # speed -10 ft
            if a.d.get("scarecrow") and not self.save(t, "wis", a.d["claw_dc"]):
                self.scare(t, a, "the scarecrow's claws")
        return hit

    def save(self, t, ab, dc, adv=0):
        """Cursed (Joseph, Dec 22): -1d4 on ability rolls, so on saving throws here (the sim rolls
        no ability checks)."""
        if "cursed" in t.fx:
            return self.d20(adv) + t.saves.get(ab, 0) - self.roll("1d4") >= dc
        return super().save(t, ab, dc, adv)

    def scare(self, t, src, why, paralyze=False):
        """src frightens t, and paralyzes them too if paralyze is set."""
        t.d = dict(t.d, scared_until=src.name, scared_on=self.round)
        self.log(f"   {t.name} is frightened ({why})")
        if paralyze:
            t.fx.add("paralyzed")
            self.log(f"   {t.name} is paralyzed")
        # Joseph, Dec 22: the carrionette on its team goes for whoever it scared
        if self.t["team_up"] and src.d.get("scarecrow"):
            mate = next(
                (
                    u
                    for u in self.units
                    if u.d.get("needle") and src.d["team"] and u.d["team"] == src.d["team"]
                ),
                None,
            )
            if mate and mate.up:
                mate.d = dict(mate.d, mark=t.name)

    def turn(self, u):
        if "paralyzed" in u.fx:
            self.log(f"  {u.name} is paralyzed")
            u.turns += 1
            return
        super().turn(u)
        if u.d.get("scarecrow"):  # its fear (and paralysis) ends at the end of its next turn
            # (fixed Dec 22: a fright it set this turn used to end right here)
            for x in self.units:
                if (
                    x.d.get("scared_until") == u.name
                    and x.d.get("scared_on", self.round) < self.round
                ):
                    x.d = dict(x.d, scared_until=None)
                    x.fx.discard("paralyzed")


def fall_back(f, me):
    """With the movement it has left, it gets back behind the scarecrows: a free square no character
    can reach next to, as close to a scarecrow as it can, and as far from the characters as it can.
    Leaving a character's reach draws an opportunity attack."""
    pcs = [x for x in f.foes_of(me) if x.up and f.able(x)]
    crows = [x for x in f.units if x.d.get("scarecrow") and x.up and x.side == me.side]
    if not pcs: return  # noqa: E701  # pylint: disable=multiple-statements
    prev = f.grid.paths(me.pos, f.walls(me))
    taken = f.taken(me)

    def near(c):
        return min(f.grid.dist(c, x.pos) for x in pcs)
    cells = (
        [me.pos]
        + [c for c in prev if c not in taken and len(f.grid.route(prev, c)) - 1 <= me.move]
    )
    best = min(
        cells,
        key=lambda c: (
            near(c) < 2,
            min((f.grid.dist(c, x.pos) for x in crows), default=0),
            -near(c),
        ),
    )
    if best == me.pos: return  # noqa: E701  # pylint: disable=multiple-statements
    if me.d["nimble_escape"]:  # a bonus-action Disengage: no opportunity attacks on the way out
        held = [(x, x.reacted) for x in pcs]
        for x, _ in held:
            x.reacted = True
        f.walk(me, f.grid.route(prev, best))
        for x, r in held:
            x.reacted = r
    else:
        f.walk(me, f.grid.route(prev, best))


def goes_for(f, me):
    """The character this monster goes for (Joseph, Dec 23: the pincer, one team on the first
    character and one on the last): its goes_for, "first" or "last", as a place in the marching
    order among those still standing. "": none.
    """
    pcs = sorted(
        (x for x in f.units if x.pc and x.up and "order" in x.d), key=lambda x: x.d["order"]
    )
    if not pcs or not me.d["goes_for"]:
        return None
    return pcs[0] if me.d["goes_for"] == "first" else pcs[-1]


def reach_this_turn(f, me, t):
    if f.within(me, t, 1): return True  # noqa: E701  # pylint: disable=multiple-statements
    prev = f.grid.paths(me.pos, f.walls(me))
    taken = f.taken(me)
    return any(
        c not in taken
        and f.grid.dist(c, t.pos) <= 1
        and f.grid.sees(c, t.pos)
        and len(f.grid.route(prev, c)) - 1 <= me.move
        for c in prev
    )


def carrionette(f, me):
    """Joseph, Dec 22: scary little debuffers that never front-line and never Soul Swap (that's a
    plot point). Each turn it picks a character who isn't cursed yet (its goes_for first: the first
    or the last character in the marching order, as its team's end of the pincer; then
    for the nearest one a fellow carrionette isn't after; everyone cursed: the nearest), runs in and
    needles them if it can reach them this turn, then falls back behind the scarecrows. If it can't
    reach anyone this turn, it stays back.
    """
    if me.d["soul_swap"]:  # the printed Soul Swap, off by default
        cursed = [
            x
            for x in f.foes_of(me)
            if x.pc and "cursed" in x.fx and f.dist(me, x) <= 3 and f.sees(me, x)
        ]
        if cursed:
            t = cursed[0]
            if not f.save(t, "cha", 12):
                f.log(
                    f"   SOUL SWAP: {me.name} takes {t.name}'s body; {t.name} lies unconscious in"
                    " the doll"
                )
                me.gone = True
                t.side = "foes"
                t.fx.discard("cursed")
                t.brain = possessed
                m = t.d["melee"]  # the body's own weapon, no magic of its own beyond the weapon's
                t.d = dict(
                    t.d,
                    swapped=True,
                    weapon={
                        "name": m["name"],
                        "hit": m["hit"],
                        "dmg": m["dmg"],
                        "melee": True,
                        "reach": m.get("reach", 5),
                        "magic": bool(m.get("magic") or "+1" in m["name"]),
                    },
                )
                f.swaps = getattr(f, "swaps", 0) + 1
            else:
                f.log(f"   {t.name} resists the Soul Swap")
            return
    pcs = [x for x in f.foes_of(me) if x.pc and x.up]
    if not pcs: return  # noqa: E701  # pylint: disable=multiple-statements
    calm = [x for x in pcs if "cursed" not in x.fx] or pcs
    mates = [
        o
        for o in f.units
        if o is not me and o.d.get("needle") and o.up and not getattr(o, "gone", False)
    ]
    claimed = {getattr(o, "claim", None) for o in mates}
    mine = [x for x in calm if x is goes_for(f, me)]
    free = (
        [x for x in calm if x.name not in claimed and x not in mine]
        or [x for x in calm if x.name not in claimed]
        or calm
    )
    mark = [x for x in pcs if x.name == me.d.get("mark") and "cursed" not in x.fx]
    order = mark + mine + sorted(free, key=lambda x: f.dist(me, x))
    t = next((x for x in order if reach_this_turn(f, me, x)), None)
    if t and me.d["hidden"]:
        me.d = dict(me.d, hidden=False)
        f.log(f"   {me.name} was no toy")
    if t:
        me.claim = t.name
        me.target = t
        if f.approach(me, t, 1):
            f.attack(me, t, me.d["weapon"])
    if me.up: fall_back(f, me)  # noqa: E701  # pylint: disable=multiple-statements


def possessed(f, me):
    """The carrionette in a character's body: the body's own weapon, no class features or spells."""
    w = me.d["weapon"]
    foes = f.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    t = min(foes, key=lambda x: (f.dist(me, x), x.hp))
    if f.approach(me, t, 1): f.attack(me, t, w)  # noqa: E701  # pylint: disable=multiple-statements


def glare_at(f, me):
    """Its Terrifying Glare at the nearest character it can see within 30 ft who isn't already
    frightened of it: DC 11 Wis or frightened, and paralyzed if its glare_paralyzes, until the end
    of its next turn. False if there's no one.
    """
    seen = [
        x
        for x in f.foes_of(me)
        if x.pc and f.sees(me, x) and f.dist(me, x) <= 6 and x.d.get("scared_until") is None
    ]
    if not seen: return False  # noqa: E701  # pylint: disable=multiple-statements
    t = min(seen, key=lambda x: f.dist(me, x))
    if not f.save(t, "wis", 11):
        f.scare(t, me, "Terrifying Glare", paralyze=me.d["glare_paralyzes"])
    else:
        f.log(f"   {t.name} meets the scarecrow's glare")
    return True


def scarecrow(f, me):
    """Its glare setting says when it glares instead of clawing (Joseph, Dec 22: "first turn and out
    of reach": if it acts before every character, and whenever it can't reach anyone). Otherwise two
    claws at its target: claw_target says who ("last target, then lowest AC in reach" is how every
    monster picks; or the nearest it hasn't frightened yet).
    """
    glare = me.d["glare"]
    first = (
        glare in ("first turn and out of reach", "first turn only")
        and f.round == 1
        and all(x.turns == 0 for x in f.units if x.pc)
    )
    # False Appearance ends
    if me.d["hidden"]:
        me.d = dict(me.d, hidden=False)
        f.log(f"   {me.name} was no scarecrow")
    if (glare == "every turn" or first) and glare_at(f, me):
        return
    # its end of the pincer first (Joseph, Dec 23)
    me.target = goes_for(f, me) or engine.pick_target(f, me)
    if me.d["claw_target"] == "nearest not yet frightened" and not goes_for(f, me):
        calm = [x for x in f.foes_of(me) if x.up and x.d.get("scared_until") is None]
        if calm:
            me.target = min(calm, key=lambda x: f.dist(me, x))
    if not me.target: return  # noqa: E701  # pylint: disable=multiple-statements
    if f.approach(me, me.target, 1):
        f.attack(me, me.target, me.d["weapon"])
        f.attack(me, me.target, me.d["weapon"])
        return
    if glare in ("first turn and out of reach", "out of reach only", "every turn"):
        glare_at(f, me)


def units(cfg, pcs):
    """The fight's combatants and room, from its settings (cfg:
    settings.fight("spirits").as_dict()). pcs: the party's units, in marching order, given when the
    fight is run. Each monster comes from its own settings with this fight's changes; the
    carrionettes' needle and the scarecrows' resistances and fire weakness are rules, so they're
    here.
    """
    foes, late, placed = [], [], []  # late: toys still waking up; they join on their round
    for group in cfg["groups"]:  # each group fights together (in the bedroom, one pincer)
        for p in group["monsters"]:
            st, kinds = settings.monster_of(p["monster"])
            m = st.as_dict()
            if "monsters/carrionette" in kinds:  # a carrionette, or a monster built on one
                u = engine.monster(m, brain=carrionette)
                b = u.d["actions"][0]
                u.d["weapon"] = dict(u.d["weapon"], dmg=f"{b['damage']}+{b['extra']}")
                u.d.update(needle=True, resist_words=("Vicious Mockery",))  # resists psychic
            elif "monsters/scarecrow" in kinds:
                u = engine.monster(m, brain=scarecrow)
                u.d.update(
                    scarecrow=True,
                    resist_nonmagical=True,
                    vulnerable_words=("Fire Bolt", "Produce Flame"),
                )
            else:
                raise ValueError(f"the bedroom fight has no brain for {m['name']!r} ({kinds[0]})")
            u.d.update(team=group["name"], goes_for=p["goes_for"])
            placed.append((u, p["position"]))
            if p["wakes"] > 1:
                u.d.update(wakes=p["wakes"])
                late.append(u)
            else:
                foes.append(u)
    g = grid.Grid(house.room(cfg["room"]))
    g.late = late
    pf = cfg["party_formation"]  # any party size (Joseph, Dec 23)
    squares = grid.formation(g, pf["front"], pf["width"], pf["row"], pf["back"], len(pcs))
    # marching order
    for i, (u, at) in enumerate(zip(pcs, squares)):
        u.pos = at
        u.d = dict(u.d, order=i + 1)
    taken = list(squares)
    # a square in the room, or offset from the start of the row of the first or last character
    for u, pos in placed:
        x, y, _ = pos["offset"]  # z: the room's own level for now (issue #10)
        if pos["from"] == "room":
            want = (x, y)
        else:
            r = 0 if pos["from"] == "first" else (len(pcs) - 1) // pf["width"]
            want = (pf["front"][0] + r * pf["back"][0] + x, pf["front"][1] + r * pf["back"][1] + y)
        u.pos = grid.nearest_open(g, want, taken)
        taken.append(u.pos)
    if cfg["start_cursed"]:
        for u in pcs:
            u.fx.add("cursed")
            u.d = dict(u.d, speed_sq=max(1, u.d.get("speed_sq", 6) - 2))
    return pcs + foes, g


class BedroomFight(SpiritFight):
    """The spirits' fight: initiative gives anything still sitting still advantage (False Object)
    and, under the 2024 surprise rule, surprised characters disadvantage."""
    def run(self):  # False Object: a carrionette still sitting still has advantage on initiative
        roll = self.d20
        self.d20 = lambda adv=0: roll(adv)
        sur = self.t["surprise"]

        # 2024 rules: surprised means disadvantage on initiative
        def adv(u):
            return 1 if u.d.get("hidden") else (-1 if sur == "2024" and u.pc else 0)
        order = {id(u): -(roll(adv(u)) + u.init + u.init / 100) for u in self.units}
        self.d20 = roll
        self.units.sort(key=lambda u: order[id(u)])
        return super().run_sorted()

    # 2014 rules: a surprised character can't move, act or react on its first turn
    def turn(self, u):
        if self.t["surprise"] == "2014" and self.round == 1 and u.pc:
            u.reacted = True
            self.log(f"   {u.name} is surprised")
            return None
        if self.round == 2 and u.pc and self.t["surprise"] == "2014":
            u.reacted = False
        return super().turn(u)

    def foes_of(self, u):  # False Object: the party takes a carrionette for a toy until it moves
        foes = super().foes_of(u)
        return [x for x in foes if not x.d.get("hidden")] if u.pc else foes

    def lair(self):
        for u in list(getattr(self.grid, "late", [])):
            if self.round >= u.d["wakes"]:
                self.grid.late.remove(u)
                self.log(f"   {u.name} wakes up")
                self.join(u, self.order[-1])
        super().lair()

    def hurt(self, t, n, src, magic=False):
        # the scarecrow burns
        if t.up and any(w in src for w in t.d.get("vulnerable_words", ())):
            n *= 2
        super().hurt(t, n, src, magic)


# its settings: ../lib/configs/fights/spirits.*. lineup.py gives it the party when it runs it
FIGHT = "spirits"


def setup(changes=None):
    """The fight's settings with changes (a plain dict) on top, checked, and the tactics the fight
    plays by."""
    cfg = settings.fight(FIGHT, changes).as_dict()
    return cfg, {"surprise": cfg["surprise"], "team_up": cfg["team_up"]}


def batch(party, level, over=None, n=2000, seed=1):
    """Counts over n fights. party: the characters' names (party/), in marching order, at level
    (Joseph, Dec 23: the party and its level are given when the fight is run, not kept in its
    settings)."""
    cfg, t = setup(over)
    return engine.batch(
        lambda: units(cfg, engine.party(level, party)), t, n, seed, fight=BedroomFight
    )


def one_fight(pcs, over=None, seed=1):
    """One fight with its log. pcs: the party's units, in marching order (engine.party(level,
    names), or test characters)."""
    cfg, t = setup(over)
    f = BedroomFight(*units(cfg, pcs), t, seed=seed, log=True).run()
    return {"result": f.result, "rounds": f.round, "log": ["In the Children's Bedroom"] + f.lines}


def main():
    """The command line (see the top of this file)."""
    # party/load.py: the parties in parties.json; Joseph's is the default
    from load import PARTY, members

    a = sys.argv[1:]
    over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}

    def opt(k, d):
        return int(a[a.index(k) + 1]) if k in a else d
    # a party in parties.json, or names with commas
    who = a[a.index("--party") + 1] if "--party" in a else None
    names = PARTY if who is None else who.split(",") if "," in who else members(who)
    if "--log" in a:
        print(
            "\n".join(
                one_fight(engine.party(opt("--level", 2), names), over, opt("--seed", 1))["log"]
            )
        )
    else:
        print(
            json.dumps(
                batch(names, opt("--level", 2), over, opt("--fights", 2000), opt("--seed", 1)),
                indent=1,
            )
        )


if __name__ == "__main__":
    main()
