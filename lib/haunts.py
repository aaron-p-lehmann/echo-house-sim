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
(Mara's physical form with her lair), blackguard (Iago), and ally (Iago fighting on the party's
side)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine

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


class HauntFight(engine.Fight):
    """An engine.Fight with what the house's haunts need (see the top of this file)."""
    def __init__(self, units, grid, tactics=None, seed=1, log=False, rng=None):
        super().__init__(units, grid, tactics, seed, log, rng)
        self.cast_by = None
        self.order = None
        self.acting = None  # whose turn it is
        self.casters = set()  # who has cast a spell this fight

    # ---------- spells, fear ----------
    def log(self, *a):
        text = " ".join(str(x) for x in a)
        if self.cast_by is None and (
            any(w in text for w in SPELL_WORDS)
            or ("Thun's quarterstaff" in text and self.t.get("booming_blade"))
        ):
            self.cast_by = True  # Thun's quarterstaff swings are Booming Blade at the table
        super().log(*a)

    def on_cast(self, caster):
        pass

    def lair(self):
        pass

    def attack(self, a, t, w, adv=0, extra=None):
        if "frightened" in a.fx: adv -= 1  # noqa: E701  # pylint: disable=multiple-statements
        return super().attack(a, t, w, adv, extra)

    def turn(self, u):
        # a broken part only soaks the rest of the hit that broke it
        for x in self.units:
            x.d.pop("just_broke", None)
        # whose turn it is, so a part's damage can be credited (the warden's "hurting it most")
        self.cast_by = None
        self.acting = u
        super().turn(u)
        # who has cast a spell this fight
        if u.pc and self.cast_by:
            self.on_cast(u)
            self.casters = self.casters | {u.name}
        self.cast_by = None
        if "frightened" in u.fx and u.up and self.save(u, "wis", u.d.get("fear_dc", 13)):
            u.fx.discard("frightened")
            self.log(f"  {u.name} shakes off the fear")

    # ---------- damage ----------
    def hurt(self, t, n, src, magic=False):
        d = t.d
        if any(w in src for w in d.get("immune_words", ())):
            self.log(f"   {src}: {t.name} is unaffected")
            return
        if t.up and not t.pc:
            if d.get("resist_nonmagical") and not magic:
                n //= 2
            elif any(w in src for w in d.get("resist_words", ())):
                n //= 2
        parts = d.get("parts_left")
        # its life is in its parts, one at a time; extra damage on a part is wasted
        if parts and t.up:
            a = self.acting
            # part of the same hit
            if src.endswith("'s smite") and a is not None and d.pop("just_broke", None) == a.name:
                self.log(f"   {src}: wasted, the {d['last_broken']} already broke")
                return
            d.pop("just_broke", None)
            p = parts[0]
            p["hp"] -= n
            if a is not None and a.pc:
                d.setdefault("hurt_by", {})[a.name] = d.get("hurt_by", {}).get(a.name, 0) + min(
                    n, max(p["hp"] + n, 0)
                )
            self.log(f"   {src} deals {n} to {t.name}'s {p['name']} -> {max(p['hp'], 0)}")
            if p["hp"] <= 0:
                parts.pop(0)
                self.log(f"   {t.name}'s {p['name']} breaks")
                if a is not None:
                    d["just_broke"], d["last_broken"] = a.name, p["name"]
                if parts: t.ac = parts[0]["ac"]  # noqa: E701  # pylint: disable=multiple-statements
            t.hp = sum(max(x["hp"], 0) for x in parts)
            if not parts:
                t.hp = 0
                self.log(f"   {t.name} crumbles")
            return
        super().hurt(t, n, src, magic)

    # ---------- the loop, with a lair and late arrivals ----------
    def join(self, u, after):
        """u acts right after `after` from now on."""
        self.units.append(u)
        self.order.insert(self.order.index(after) + 1, u)

    def run(self):
        self.order = sorted(self.units, key=lambda u: -(self.d20() + u.init + u.init / 100))
        return self.loop()

    def run_sorted(self):
        """run() with the initiative order already in s.units (a fight that rolls initiative its own
        way)."""
        self.order = list(self.units)
        return self.loop()

    def loop(self):
        """Plays rounds in the order already set, with lair actions at the start of each round,
        until there's a result or the round limit runs out; returns the fight."""
        while self.result is None:
            self.round += 1
            if self.round > self.t["max_rounds"]:
                self.result = "timeout"
                break
            self.log(f"-- Round {self.round}")
            self.lair()
            self.check()
            i = 0
            while i < len(self.order) and not self.result:
                u = self.order[i]
                self.log(f" {u.name}")
                self.turn(u)
                self.check()
                i += 1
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

    boss_name = None

    def boss(self):
        return next((x for x in self.units if x.name == self.boss_name and x.up), None)

    def turn(self, u):
        b = self.boss()
        # the pool refills at the start of the boss's turn
        if u is b:
            b.d["la_left"] = self.t.get("legendary", 0)
        super().turn(u)
        if b and u is not b and b.up and not self.result:
            self.legendary(b)

    def over_edge(self, x, why):
        if self.t.get("catch_dc") is None and not self.t.get("landing"):
            x.fx.add("prone")
            self.log(f"   {x.name} is knocked prone ({why})")
            return
        if self.t.get("catch_dc") is not None and self.save(x, "dex", self.t["catch_dc"]):
            x.fx.add("prone")
            self.log(f"   {x.name} goes over the edge ({why}) but catches a hand in the wall")
            return
        self.fall(x, why)

    def fall(self, x, why):
        """x goes over the edge and lands prone on the first free landing square, taking the fall's
        damage unless Iver casts Feather Fall."""
        landing = [tuple(c) for c in self.t["landing"]]
        free = [c for c in landing if c not in {u.pos for u in self.units if u is not x}]
        self.log(f"   {x.name} goes over the edge ({why}) and falls")
        x.pos = free[0] if free else landing[0]
        x.fx.add("prone")
        x.d = dict(x.d, fallen=True)
        iver = next(
            (
                u
                for u in self.units
                if u.name == "Iver" and u.side == x.side and u.up and not u.reacted
            ),
            None,
        )
        if self.t.get("feather_fall") and iver and (iver.res["slots"] or iver.res["sp"] >= 2):
            iver.reacted = True
            if iver.res["slots"]:
                iver.res["slots"] -= 1
            else:
                iver.res["sp"] -= 2
            self.log(f"   Iver: Feather Fall, {x.name} floats down unhurt")
            return
        self.hurt(x, self.roll(self.t.get("fall_dice", "2d6")), "the fall")

    def legendary(self, b):
        """b's legendary actions: Quake when three or more foes still stand (a bad miss sends one
        over the edge), else a kick at a foe beside b that can send them over."""
        if not b.d.get("la_left"): return  # noqa: E701  # pylint: disable=multiple-statements
        foes = [x for x in self.foes_of(b) if x.up and not x.d.get("fallen")]
        standing = [x for x in foes if "prone" not in x.fx]
        if b.d["la_left"] >= 2 and len(standing) >= 3:
            b.d["la_left"] -= 2
            self.log("  (legendary) Quake")
            for x in foes:
                r = self.d20() + x.saves.get("dex", 0)
                dc = self.t.get("quake_dc", 13)
                if r >= dc: continue  # noqa: E701  # pylint: disable=multiple-statements
                if dc - r >= 5:
                    self.over_edge(x, "the quake")
                else:
                    x.fx.add("prone")
                    self.log(f"   {x.name} is knocked prone (the quake)")
            return
        near = [x for x in foes if self.dist(b, x) <= 1]
        if near:
            b.d["la_left"] -= 1
            x = near[0]
            self.log(f"  (legendary) Kick at {x.name}")
            if not self.save(x, "str", self.t.get("kick_dc", 13)):
                self.over_edge(x, "a kick")

    def hurt(self, t, n, src, magic=False):
        if t.name == self.boss_name and t.up and self.t.get("fortitude") and n >= t.hp:
            radiant = any(w in src for w in ("smite", "Starry Wisp"))
            # Undead Fortitude; crits aren't seen here, so they don't stop it
            if not radiant and self.save(t, "con", 5 + n):
                self.log(f"   {src} would finish {t.name}, but she clings on (Undead Fortitude)")
                t.hp = 1
                return
        super().hurt(t, n, src, magic)


def in_range(f, a, t, sq):
    return f.dist(a, t) <= sq


# ---------- brains ----------
def biter(f, me):
    """A monster with one attack whose damage expression already includes any extra dice (the
    death's heads)."""
    engine.brute(f, me)


def head(f, me):
    """A gnashing death's head (Joseph, Dec 22): it bites whoever is closest, and whoever shares its
    square is closest. Among equals, a character who has cast a spell this fight comes first, then
    its last target, then the lowest AC. Tactic caster_first: a caster anywhere in reach comes
    before a non-caster in its own square."""
    casters = getattr(f, "casters", set())
    near = [x for x in f.foes_of(me) if f.within(me, x, 1)]
    if not near: return biter(f, me)  # noqa: E701  # pylint: disable=multiple-statements
    if f.t.get("caster_first"):  # any caster in reach beats a non-caster in its own square
        def rank(x):
            return (x.name not in casters, f.dist(me, x), x is not me.target, x.ac, x.hp)
    # whoever shares its square first, a caster among them first; then a caster beside it; then the
    # rest
    else:
        def rank(x):
            return (f.dist(me, x), x.name not in casters, x is not me.target, x.ac, x.hp)
    me.target = min(near, key=rank)
    f.attack(me, me.target, me.d["weapon"])
    return None


def warden(f, me):
    """The first warden (The Golem): one action a turn, like the first golem (golem/RULES.md Q 9).
    It goes for whoever hurt its seals and crystal most since its last turn: a slam if they're in
    reach (+3, 1d8+3, or 1d10+3 once the palm seal is broken and it holds its sword two-handed),
    otherwise the Crystal Ray at them, if it has one. With nobody hurting it, it slams a random
    standing character in reach, or walks to the nearest."""
    foes = f.foes_of(me)
    hurt, me.d["hurt_by"] = me.d.get("hurt_by", {}), {}
    if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
    palm_gone = not any(p["name"] == "palm" for p in me.d["parts_left"])
    slam = dict(me.d["weapon"], dmg=me.d["two_handed"] if palm_gone else me.d["weapon"]["dmg"])
    worst = max((x for x in foes if hurt.get(x.name)), key=lambda x: hurt[x.name], default=None)
    if worst:
        if f.within(me, worst, 1):
            return f.attack(me, worst, slam)
        ray = me.d.get("ray")
        if ray and f.sees(me, worst):
            return f.attack(me, worst, ray)
    close = [x for x in foes if f.within(me, x, 1)]
    t = f.rng.choice(close) if close else min(foes, key=lambda x: f.dist(me, x))
    if not f.approach(me, t, 1): return None  # noqa: E701  # pylint: disable=multiple-statements
    f.attack(me, t, slam)
    return None


def banshee(f, me):
    """Mara's banshee (Monster Manual): she wails once, when at least `wail_at` characters who can
    hear her are within 30 ft; Horrifying Visage once, if the tactic `visage` is on; otherwise
    Corrupting Touch on the nearest character. Solid (belladonna out), she walks at 30 ft, or not at
    all if the tactic `banshee_immobile` is on (Joseph's "forcing her to the ground, where she is
    immobile")."""
    t = f.t
    pcs = [x for x in f.foes_of(me) if x.pc]
    hearing = [x for x in pcs if "deaf" not in x.fx and f.dist(me, x) <= 6]
    if me.d.get("wailed") and t.get("wail_recharge") and f.rng.randint(1, 6) >= 5:
        me.d["wailed"] = False
        f.log("   her Wail recharges")
    if not me.d.get("wailed") and len(hearing) >= t.get("wail_at", 2):
        me.d["wailed"] = True
        f.log("   she WAILS")
        dropped = []
        for x in hearing:  # everyone saves at once; the falls come after
            # wax in the ears: advantage, not immunity
            if f.save(x, "con", t.get("wail_dc", 13), 1 if "muffled" in x.fx else 0):
                f.hurt(x, f.roll("3d6"), "the Wail", magic=True)
            else:
                f.log(f"   {x.name} fails and drops")
                f.hurt(x, x.hp, "the Wail", magic=True)
                dropped.append(x)
        # Puzzles & Secrets: a creature that drops to 0 on the face-stairs also falls
        if t.get("on_stairs"):
            for x in dropped:
                if hasattr(f, "fall"):
                    f.fall(x, "the Wail")
                else:
                    f.hurt(x, f.roll("2d6"), "the fall down the face-stairs")
        return
    if t.get("scream") and agonized_scream(f, me, hearing):
        return
    if t.get("visage") and not me.d.get("visaged"):
        me.d["visaged"] = True
        f.log("   Horrifying Visage")
        for x in pcs:
            if f.sees(me, x) and not f.save(x, "wis", 13):
                x.fx.add("frightened")
                f.log(f"   {x.name} is frightened")
        return
    engine.brute(f, me)


def agonized_scream(f, me, hearing):
    """The banshee's Agonized Scream (Joseph, Dec 21): recharge 6. Everyone within 30 ft who can
    hear her makes a DC 13 Wis save (advantage with wax), taking 1d10 psychic per 20 HP she has lost
    (up to 5d10), half on a save. She uses it once she has lost at least 40 HP. Returns True if she
    screamed this turn."""
    if (
        not me.d.get("scream_ready", True)
        and not f.t.get("scream_once")
        and f.rng.randint(1, 6) == 6
    ):
        me.d["scream_ready"] = True
        f.log("   her Agonized Scream recharges")
    dice = min(5, (me.max - me.hp) // 20)
    if not me.d.get("scream_ready", True) or dice < f.t.get("scream_min_dice", 2) or not hearing:
        return False
    me.d["scream_ready"] = False
    f.log(f"   AGONIZED SCREAM ({dice}d10)")
    dropped = []
    for x in [x for x in hearing if x.up]:
        made = f.save(x, "wis", 13, 1 if "muffled" in x.fx else 0)
        n = f.roll(f"{dice}d10")
        damp = dampener(f, x)
        n = int(n * (damp[1] if made else damp[0])) if damp else (n // 2 if made else n)
        f.hurt(x, n, "Agonized Scream", magic=True)
        if not x.up: dropped.append(x)  # noqa: E701  # pylint: disable=multiple-statements
    if f.t.get("on_stairs"):  # everyone takes it at once; the falls come after
        for x in dropped:
            if hasattr(f, "fall"):
                f.fall(x, "Agonized Scream")
    return True


def gremlin(f, me):
    """A gremlin or a swarm: bites the nearest character (lowest AC first if several are in reach).
    A swarm at half HP or less bites for less (its half_damage)."""
    if me.d.get("half_damage") and me.hp <= me.max // 2:
        me.d["weapon"] = dict(me.d["weapon"], dmg=me.d["half_damage"])
    engine.brute(f, me)


def warlord(f, me):
    """Mara's physical form: the engine's Battle Master (engine.fighter). If she's held in the
    pentagram (d["held_to"], a set of squares), she can't step out of it: she swings at whoever is
    in reach, else shoots her light crossbow."""
    held = me.d.get("held_to")
    if not held: return engine.fighter(f, me)  # noqa: E701  # pylint: disable=multiple-statements
    foes = f.foes_of(me)
    close = [x for x in foes if f.within(me, x, 1)]
    if close:
        me.move = 0
        return engine.fighter(f, me)
    seen = [x for x in foes if f.sees(me, x)]
    if seen:
        t = min(seen, key=lambda x: (x.ac, x.hp))
        xb = me.d["crossbow"]
        f.attack(me, t, xb)
        f.attack(me, t, xb)  # Extra Attack
    return None


def blackguard(f, me):
    """Iago (NPCs & Entities): one greataxe swing a turn, a smite on a hit while he has slots."""
    me.target = engine.pick_target(f, me)
    if not me.target or not f.approach(me, me.target, 1):
        return
    if f.attack(me, me.target, me.d["weapon"]) and me.res["slots"] and me.target.up:
        me.res["slots"] -= 1
        f.hurt(me.target, f.roll("2d8"), "Iago's smite", magic=True)


def ally(f, me):
    """Iago on the party's side: the same axe and smites, at the party's foes."""
    blackguard(f, me)


def box(w, h, name="open ground"):
    """A plain rectangular room of w x h squares, for places the map doesn't cover (the Amethyst
    Cavity, the lawn)."""
    return {"id": name, "name": name, "corners": [[0, 0], [w, 0], [w, h], [0, h]], "exits": []}


def dampener(f, target):
    """Iago's Scream Dampener (NPCs & Entities): if Iago is up, has his reaction and is within 30 ft
    of the target, the scream does half, or none on a save. Returns the multiplier for (failed save,
    made save)."""
    iago = next(
        (x for x in f.units if x.name == "Iago Drastrom" and x.up and x.side == target.side), None
    )
    if not iago or not iago.d.get("dampener_ready") or f.dist(iago, target) > 6:
        return None
    iago.d["dampener_ready"] = False
    f.log(f"   Iago's dark aura soaks up the scream around {target.name}")
    return (0.5, 0)
