"""What the house's haunts need on top of engine.py. Plain Python 3, stdlib only.

HauntFight is an engine.Fight that also knows about
- resistances (incorporeal haunts halve nonmagical damage; Booming Blade's thunder is halved where thunder is resisted)
  and immunities (by the name of what hurt it: the warden shrugs off Vicious Mockery),
- monsters whose life is in their parts (the warden: palm seal, forehead seal, then the crystal),
- spells cast nearby (the gremlins' Magic Allergy reacts to them), via on_cast(),
- frightened characters (disadvantage on attacks; a Wisdom save at the end of each of their turns),
- deaf or ear-stopped characters ("deaf"), whom a wail can't touch,
- lair actions on initiative count 20, via lair(), and units that join mid-fight (a gremlin swarm), via join().

The brains here: biter (a monster whose bite adds extra dice), warden, banshee, gremlin, warlord (Mara's physical form
with her lair), blackguard (Iago), and ally (Iago fighting on the party's side)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine

SPELL_WORDS = ("Magic Missile", "Vicious Mockery", "Faerie Fire", "Cure Wounds", "Laughter", "Bane", "Starry Wisp",
               "Sorcerous Burst", "Produce Flame", "Booming Blade")


class HauntFight(engine.Fight):
    def __init__(s, units, grid, tactics=None, seed=1, log=False, rng=None):
        super().__init__(units, grid, tactics, seed, log, rng)
        s.cast_by = None; s.order = None

    # ---------- spells, fear ----------
    def log(s, *a):
        text = " ".join(str(x) for x in a)
        if s.cast_by is None and (any(w in text for w in SPELL_WORDS) or ("Thun's quarterstaff" in text and s.t.get("booming_blade"))):
            s.cast_by = True   # Thun's quarterstaff swings are Booming Blade at the table
        super().log(*a)
    def on_cast(s, caster): pass
    def lair(s): pass
    def attack(s, a, t, w, adv=0, extra=None):
        if "frightened" in a.fx: adv -= 1
        return super().attack(a, t, w, adv, extra)
    def turn(s, u):
        s.cast_by = None
        super().turn(u)
        if u.pc and s.cast_by: s.on_cast(u)
        s.cast_by = None
        if "frightened" in u.fx and u.up and s.save(u, "wis", u.d.get("fear_dc", 13)):
            u.fx.discard("frightened"); s.log(f"  {u.name} shakes off the fear")

    # ---------- damage ----------
    def hurt(s, t, n, src, magic=False):
        d = t.d
        if any(w in src for w in d.get("immune_words", ())): s.log(f"   {src}: {t.name} is unaffected"); return
        if t.up and not t.pc:
            if d.get("resist_nonmagical") and not magic: n //= 2
            elif any(w in src for w in d.get("resist_words", ())): n //= 2
        parts = d.get("parts_left")
        if parts and t.up:   # its life is in its parts, one at a time; extra damage on a part is wasted
            p = parts[0]; p["hp"] -= n
            s.log(f"   {src} deals {n} to {t.name}'s {p['name']} -> {max(p['hp'], 0)}")
            if p["hp"] <= 0:
                parts.pop(0); s.log(f"   {t.name}'s {p['name']} breaks")
                if parts: t.ac = parts[0]["ac"]
            t.hp = sum(max(x["hp"], 0) for x in parts)
            if not parts: t.hp = 0; s.log(f"   {t.name} crumbles")
            return
        super().hurt(t, n, src, magic)

    # ---------- the loop, with a lair and late arrivals ----------
    def join(s, u, after):
        """u acts right after `after` from now on."""
        s.units.append(u); s.order.insert(s.order.index(after) + 1, u)
    def run(s):
        s.order = sorted(s.units, key=lambda u: -(s.d20() + u.init + u.init / 100))
        while s.result is None:
            s.round += 1
            if s.round > s.t["max_rounds"]: s.result = "timeout"; break
            s.log(f"-- Round {s.round}")
            s.lair(); s.check()
            i = 0
            while i < len(s.order) and not s.result:
                u = s.order[i]; s.log(f" {u.name}"); s.turn(u); s.check(); i += 1
        s.log(f"== {s.result} after {s.round} rounds")
        return s


def in_range(f, a, t, sq): return f.dist(a, t) <= sq


# ---------- brains ----------
def biter(f, me):
    """A monster with one attack whose damage expression already includes any extra dice (the death's heads)."""
    engine.brute(f, me)

def warden(f, me):
    """The first warden (The Golem): one slam at a random standing character within reach, +3, 1d8+3, or 1d10+3 once
    the palm seal is broken and it holds its sword two-handed. It walks to someone if nobody is in reach."""
    foes = f.foes_of(me)
    if not foes: return
    close = [x for x in foes if f.within(me, x, 1)]
    t = f.rng.choice(close) if close else min(foes, key=lambda x: f.dist(me, x))
    if not f.approach(me, t, 1): return
    palm_gone = not any(p["name"] == "palm" for p in me.d["parts_left"])
    w = dict(me.d["weapon"], dmg=me.d["two_handed"] if palm_gone else me.d["weapon"]["dmg"])
    f.attack(me, t, w)

def banshee(f, me):
    """Mara's banshee (Monster Manual): she wails once, when at least `wail_at` characters who can hear her are within
    30 ft; Horrifying Visage once, if the tactic `visage` is on; otherwise Corrupting Touch on the nearest character.
    Solid (belladonna out), she walks at 30 ft, or not at all if the tactic `banshee_immobile` is on (Joseph's
    "forcing her to the ground, where she is immobile")."""
    t = f.t
    pcs = [x for x in f.foes_of(me) if x.pc]
    hearing = [x for x in pcs if "deaf" not in x.fx and f.dist(me, x) <= 6]
    if me.d.get("wailed") and t.get("wail_recharge") and f.rng.randint(1, 6) >= 5:
        me.d["wailed"] = False; f.log("   her Wail recharges")
    if not me.d.get("wailed") and len(hearing) >= t.get("wail_at", 2):
        me.d["wailed"] = True; f.log("   she WAILS")
        for x in hearing:
            if f.save(x, "con", 13, 1 if "muffled" in x.fx else 0):   # wax in the ears: advantage, not immunity
                f.hurt(x, f.roll("3d6"), "the Wail", magic=True)
            else:
                f.log(f"   {x.name} fails and drops"); f.hurt(x, x.hp, "the Wail", magic=True)
                if t.get("on_stairs"):   # Puzzles & Secrets: a creature that drops to 0 on the face-stairs also falls
                    if hasattr(f, "fall"): f.fall(x, "the Wail")
                    else: f.hurt(x, f.roll("2d6"), "the fall down the face-stairs")
        return
    if t.get("visage") and not me.d.get("visaged"):
        me.d["visaged"] = True; f.log("   Horrifying Visage")
        for x in pcs:
            if f.sees(me, x) and not f.save(x, "wis", 13): x.fx.add("frightened"); f.log(f"   {x.name} is frightened")
        return
    engine.brute(f, me)

def gremlin(f, me):
    """A gremlin or a swarm: bites the nearest character (lowest AC first if several are in reach). A swarm at half HP
    or less bites for less (its half_damage)."""
    if me.d.get("half_damage") and me.hp <= me.max // 2:
        me.d["weapon"] = dict(me.d["weapon"], dmg=me.d["half_damage"])
    engine.brute(f, me)

def warlord(f, me):
    """Mara's physical form: the engine's Battle Master (engine.fighter). If she's held in the pentagram
    (d["held_to"], a set of squares), she can't step out of it: she swings at whoever is in reach, else shoots her
    light crossbow."""
    held = me.d.get("held_to")
    if not held: return engine.fighter(f, me)
    foes = f.foes_of(me)
    close = [x for x in foes if f.within(me, x, 1)]
    if close:
        me.move = 0; return engine.fighter(f, me)
    seen = [x for x in foes if f.sees(me, x)]
    if seen:
        t = min(seen, key=lambda x: (x.ac, x.hp)); xb = me.d["crossbow"]
        f.attack(me, t, xb); f.attack(me, t, xb)   # Extra Attack

def blackguard(f, me):
    """Iago (NPCs & Entities): one greataxe swing a turn, a smite on a hit while he has slots."""
    me.target = engine.pick_target(f, me)
    if not me.target or not f.approach(me, me.target, 1): return
    if f.attack(me, me.target, me.d["weapon"]) and me.res["slots"] and me.target.up:
        me.res["slots"] -= 1; f.hurt(me.target, f.roll("2d8"), "Iago's smite", magic=True)

def ally(f, me):
    """Iago on the party's side: the same axe and smites, at the party's foes."""
    blackguard(f, me)


def box(w, h, name="open ground"):
    """A plain rectangular room of w x h squares, for places the map doesn't cover (the Amethyst Cavity, the lawn)."""
    import grid
    return dict(id=name, name=name, corners=[[0, 0], [w, 0], [w, h], [0, h]], exits=[])


def dampener(f, target):
    """Iago's Scream Dampener (NPCs & Entities): if Iago is up, has his reaction and is within 30 ft of the target,
    the scream does half, or none on a save. Returns the multiplier for (failed save, made save)."""
    iago = next((x for x in f.units if x.name == "Iago Drastrom" and x.up and x.side == target.side), None)
    if not iago or not iago.d.get("dampener_ready") or f.dist(iago, target) > 6: return None
    iago.d["dampener_ready"] = False; f.log(f"   Iago's dark aura soaks up the scream around {target.name}")
    return (0.5, 0)
