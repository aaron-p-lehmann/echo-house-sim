"""A general fight: any combatants on two sides, each played by a brain. Plain Python 3, stdlib only.
PCs come from party/parties (party.load), monsters from lib/monsters/*.json (statblock). A sim picks the combatants,
the brains and the tactics; the engine does initiative, attacks, saves, damage, death saves, healing and the counts.

    f = Fight([pc("Thun", sheet), ..., monster("lady_mara_silva", brain=fighter)], tactics, seed=1, log=True).run()
    batch(make_units, tactics, n=2000) -> counts

Positions are abstract (one small room): a melee attack puts the two side by side; a monster that switches targets
steps away from everyone else. A ranged attack while an enemy stands next to you has disadvantage."""
import os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "party"))
import statblock
from load import load_party

MELEE_CLASSES = ("monk", "paladin", "fighter", "barbarian", "rogue", "ranger")
RES = ("slots", "ki", "loh", "bi", "free_smite", "javelins", "sp", "potion", "sup", "second_wind", "action_surge")
TACTICS = dict(potions_each=1, heal_at=0.4, max_rounds=20, withdraw_at=None,
               # how the players actually fight (party-tactics; Joseph, 2026-12-13)
               booming_blade=True, blaze_javelins=True, gnorma_table=True, faerie_fire=True, bane=False)


class Unit:
    def __init__(s, name, side, hp, ac, init, saves, data, brain, res, killable=True):
        s.name, s.side, s.d, s.brain, s.killable = name, side, data, brain, killable
        s.hp = s.max = hp; s.ac, s.init, s.saves = ac, init, saves
        s.res = {k: res.get(k, 0) for k in RES}; s.start = dict(s.res)
        s.fx = set()            # laughing, prone, hasted, faerie_fire, bane, mocked, bb_mark (Booming Blade), inspired
        s.conc = None; s.ds = [0, 0]; s.dead = False; s.next_to = set(); s.target = None; s.turns = 0; s.reacted = False
    up = property(lambda s: s.hp > 0 and not s.dead)
    pc = property(lambda s: s.side == "party")
    melee_class = property(lambda s: s.d.get("class") in MELEE_CLASSES)


def weapon(w, melee):   # sheet weapon -> engine weapon
    return dict(name=w["name"], hit=w["hit"], dmg=w["dmg"], melee=melee,
                magic=bool(w.get("magic") or w.get("magic_weapon") or "+1" in w["name"]))


def pc(name, d, potions=1):
    """A character from party/parties/party_lN.json."""
    res = dict(slots=d.get("slots", 0), ki=d.get("ki", 0), loh=d.get("lay_on_hands", 0), bi=d.get("bardic_inspiration", 0),
               free_smite=d.get("free_smite", 0), javelins=d["ranged"].get("ammo", 0), sp=d.get("sorcery_points", 0), potion=potions)
    saves = {**{k: statblock.mod(v) for k, v in d["abilities"].items()}, **d["saves"]}
    return Unit(name, "party", d["hp"], d["ac"], d["init"], saves, d, pc_brain, res)


def party(level, names, overrides=None, potions=1):
    sheets = load_party(level)
    return [pc(n, {**sheets[n], **(overrides or {}).get(n, {})}, potions) for n in names]


def monster(key, side="foes", brain=None, killable=True, name=None):
    """A monster from lib/monsters/<key>.json; its first attack with to_hit is its weapon."""
    m = statblock.load(os.path.join(HERE, "monsters", key + ".json"))
    saves = {k: statblock.mod(v) for k, v in m["abilities"].items()}
    for ab, b in re.findall(r"(\w+) ([+-]\d+)", m.get("saves", "")): saves[ab.lower()] = int(b)
    a = next(x for x in m["actions"] if "to_hit" in x)
    d = dict(m, weapon=dict(name=a["name"], hit=a["to_hit"], dmg=a["damage"], melee=bool(a.get("reach")), magic=bool(a.get("magic")), reach=a.get("reach", 5)))
    names = " ".join(x["name"] for x in m.get("actions", []) + m.get("bonus_actions", []))
    res = dict(sup=m.get("superiority_dice", 0), second_wind=int("Second Wind" in names), action_surge=int("Action Surge" in names))
    return Unit(name or m["name"], side, m["hp"], m["ac"], m.get("init", saves["dex"]), saves, d, brain or brute, res, killable)


class Fight:
    def __init__(s, units, tactics=None, seed=1, log=False, rng=None):
        s.units, s.t = units, {**TACTICS, **(tactics or {})}
        s.rng = rng or random.Random(seed); s.logon, s.lines = log, []
        s.round = 0; s.result = None

    # ---------- dice ----------
    def roll(s, expr, crit=False):
        total = 0
        for sign, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
            v = sum(s.rng.randint(1, int(d)) for _ in range(int(n or 1) * (2 if crit else 1))) if d else int(k)
            total += -v if sign == "-" else v
        return total
    def d20(s, adv=0):
        a, b = s.rng.randint(1, 20), s.rng.randint(1, 20)
        return max(a, b) if adv > 0 else min(a, b) if adv < 0 else a
    def log(s, *a):
        if s.logon: s.lines.append(" ".join(str(x) for x in a))

    # ---------- who's who ----------
    def foes_of(s, u): return [x for x in s.units if x.side != u.side and x.up]
    def friends_of(s, u): return [x for x in s.units if x.side == u.side and x.up]
    def downed(s, u): return [x for x in s.units if x.side == u.side and not x.up and not x.dead]
    def engaged(s, u): return any(x.up and x.side != u.side for x in u.next_to)
    def step_next_to(s, a, t): a.next_to.add(t); t.next_to.add(a)
    def move_to(s, a, t):   # a walks over to t, leaving her enemies (her bodyguards keep up; Booming Blade goes off if a was marked)
        if t in a.next_to: return
        for x in [x for x in a.next_to if x.side != a.side]: x.next_to.discard(a); a.next_to.discard(x)
        if "bb_mark" in a.fx:
            a.fx.discard("bb_mark"); s.log(f"   {a.name} moves: Booming Blade"); s.hurt(a, s.roll("1d8"), "Booming Blade", magic=True)
        s.step_next_to(a, t)

    # ---------- attacks, saves, damage ----------
    def attack(s, a, t, w, adv=0, extra=None):
        """One attack roll. Returns True on a hit. extra(crit) -> bonus damage dice on a hit."""
        if w["melee"] and "screened" in a.fx: a.fx.discard("screened"); s.log(f"   {a.name} comes around the screen")
        t = s.sentinel(a, t, w["melee"])
        if not t.up or not a.up: return False
        if w["melee"]:
            if a.pc: s.step_next_to(a, t)
            elif w.get("reach", 5) < 10: s.move_to(a, t)   # a reach weapon hits from where she stands
        elif s.engaged(a): adv -= 1
        if t.fx & {"laughing", "prone"}: adv += 1 if w["melee"] else -1
        if "prone" in a.fx: adv -= 1
        if "faerie_fire" in t.fx: adv += 1
        if "mocked" in a.fx: a.fx.discard("mocked"); adv -= 1
        r = s.d20((adv > 0) - (adv < 0)); crit = r == 20
        tot = r + w["hit"] - (s.roll("1d4") if "bane" in a.fx else 0)
        if not crit and tot < t.ac and "inspired" in a.fx and tot + 6 >= t.ac:
            a.fx.discard("inspired"); tot += s.roll("1d6")
        if r == 1 or not (crit or tot >= t.ac + (2 if "hasted" in t.fx else 0)):
            s.log(f"   {a.name}'s {w['name']} misses {t.name}")
            if w["melee"] and t.up and t.d.get("riposte") and not t.reacted and t.res["sup"]:   # Riposte (reaction)
                t.reacted = True; die = sup_die(t); t.res["sup"] -= 1; s.log(f"   {t.name} ripostes")
                s.attack(t, a, t.d["weapon"], extra=die)
            return False
        n = s.roll(w["dmg"], crit) + (s.roll(extra, crit) if extra else 0)
        g = s.guard(t, "intercept")
        if g and g in t.next_to:   # Interception (reaction): 1d10 + proficiency off the damage
            g.reacted = True; cut = s.roll(f"1d10+{g.d.get('prof', 2)}"); n = max(0, n - cut); s.log(f"   {g.name} intercepts ({cut})")
        s.hurt(t, n, f"{a.name}'s {w['name']}", magic=w["magic"]); return True
    def guard(s, t, role):   # a bodyguard of t with this role whose reaction is free
        return next((g for g in s.units if g.up and not g.reacted and g is not t and g.d.get("ward") == t.name and g.d.get("role") == role), None)
    def sentinel(s, a, t, melee):
        """The Sentinel guard: an opportunity attack when a walks up to her ward past the guard (a hit stops a there:
        it fights the guard instead), or an attack on a when a stands next to the guard and attacks one of the guard's
        side. Returns a's target."""
        g = next((g for g in s.units if g.up and not g.reacted and g.d.get("role") == "sentinel" and g.side == t.side and g is not t), None)
        if not g or a.side == g.side: return t
        if melee and t.name == g.d["ward"] and t not in a.next_to:
            g.reacted = True; s.log(f"   {g.name}: opportunity attack (Sentinel)")
            if s.attack(g, a, g.d["weapon"]) and a.up: s.log(f"   {a.name} is stopped short"); s.step_next_to(a, g); return g
        elif a in g.next_to:
            g.reacted = True; s.log(f"   {g.name}: Sentinel"); s.attack(g, a, g.d["weapon"])
        return t
    def save(s, t, ab, dc, adv=0): return s.d20(adv) + t.saves.get(ab, 0) >= dc
    def hurt(s, t, n, src, magic=False):
        if not t.up and t.pc:
            t.ds[1] += 1; s.log(f"   {t.name} (down) hit by {src}: a failed death save")
            if t.ds[1] >= 3: t.dead = True; s.log(f"   {t.name} DIES")
            return
        t.hp -= n; s.log(f"   {src} deals {n} to {t.name} -> {max(t.hp, 0)}/{t.max}")
        if "laughing" in t.fx and n > 0 and t.up and s.save(t, "wis", t.laughed_dc, 1): s.end_laughter(t, "the pain snaps it out")
        if t.conc and t.up and not s.save(t, "con", max(10, n // 2)): s.drop_conc(t)
        if t.hp > 0: return
        if t.pc and -t.hp >= t.max: t.dead = True; s.log(f"   {t.name} DIES (massive damage)")
        t.hp = 0; s.drop_conc(t); t.fx -= {"laughing", "hasted"}
        s.log(f"   {t.name} {'drops' if t.pc else 'is beaten' if t.killable else 'is overwhelmed by the pain'}")
    def heal(s, t, n, src):
        if t.dead: return
        if t.hp == 0: t.ds = [0, 0]
        t.hp = min(t.max, t.hp + n); s.log(f"   {src} heals {t.name} {n} -> {t.hp}/{t.max}")
    def drop_conc(s, c):
        if not c.conc: return
        what, on = c.conc; c.conc = None; on.fx.discard(what); s.log(f"   {c.name} loses {what}")
        if what == "hasted" and on.up: on.fx.add("lethargic"); s.log(f"   {on.name} is lethargic until after her next turn")
    def end_laughter(s, t, why):
        t.fx.discard("laughing"); s.log(f"   {why}")
        for c in s.units:
            if c.conc and c.conc[1] is t and c.conc[0] == "laughing": c.conc = None
    def concentrate(s, c, what, on):
        s.drop_conc(c); c.conc = (what, on); on.fx.add(what)

    # ---------- the loop ----------
    def turn(s, u):
        if u.dead: return
        if not u.up:
            if not u.pc: return
            r = s.d20()
            if r == 20: u.hp = 1; u.ds = [0, 0]; s.log(f"  {u.name} rolls a 20 and gets up"); return
            u.ds[1] += 2 if r == 1 else 1 if r < 10 else 0; u.ds[0] += r >= 10
            if u.ds[1] >= 3: u.dead = True; s.log(f"  {u.name} DIES")
            elif u.ds[0] >= 3: u.ds = [0, 0]; s.log(f"  {u.name} is stable")
            return
        u.turns += 1; u.reacted = False
        if "prone" in u.fx: u.fx.discard("prone"); s.log(f"  {u.name} stands up")
        if "lethargic" in u.fx: u.fx.discard("lethargic"); s.log(f"  {u.name} can't act (Haste's lethargy)"); return
        if "laughing" in u.fx:
            s.log(f"  {u.name} lies on the floor, laughing")
            if s.save(u, "wis", u.laughed_dc): s.end_laughter(u, f"{u.name} stops laughing")
            return
        if u.name == "Thun":   # Booming Blade lasts until the start of his next turn
            for x in s.units: x.fx.discard("bb_mark")
        u.brain(s, u)
    def check(s):
        party = [x for x in s.units if x.pc]
        if not any(x.up for x in party): s.result = "loss"
        elif any(x.d.get("leader") and not x.up for x in s.units if not x.pc): s.result = "win"   # her guards give up
        elif not any(x.up for x in s.units if not x.pc): s.result = "win"
        elif s.t["withdraw_at"] and sum(not x.up for x in party) >= s.t["withdraw_at"]: s.result = "withdrew"
    def run(s):
        order = sorted(s.units, key=lambda u: -(s.d20() + u.init + u.init / 100))
        while s.result is None:
            s.round += 1
            if s.round > s.t["max_rounds"]: s.result = "timeout"; break
            s.log(f"-- Round {s.round}")
            for u in order:
                s.log(f" {u.name}"); s.turn(u); s.check()
                if s.result: break
        s.log(f"== {s.result} after {s.round} rounds")
        return s


# ---------- brains ----------
def brute(f, me):
    """A monster with one weapon: attacks whoever is fighting it in melee (lowest AC first, Joseph's preference),
    else a random standing enemy. Never a downed character."""
    me.target = pick_target(f, me)
    if me.target: f.attack(me, me.target, me.d["weapon"])

def pick_target(f, me):
    foes = f.foes_of(me)
    if not foes: return None
    close = [x for x in me.next_to if x.up and x.side != me.side]
    if me.target in close: return me.target
    return min(close, key=lambda x: (x.ac, x.hp)) if close else f.rng.choice(foes)

def sup_die(me): return me.d.get("superiority_die", "1d8") if me.res["sup"] > me.d.get("small_dice", 0) else me.d.get("small_die", "1d6")

def fighter(f, me):
    """A Battle Master: Second Wind when bloodied, Action Surge on her first turn, Extra Attack from level 5,
    and one more attack if hasted. A superiority die on each hit: Trip Attack (Str save or prone) if she knows it and
    the target is standing, else plain damage. With riposte she keeps a die back for Riposte (in Fight.attack)."""
    if f.t.get("wait_behind_screen") and "screened" in me.fx and not f.engaged(me):
        f.log("   waits behind the screen"); return
    if f.t.get("haste") and me.turns == 1:   # "always": the ring's haste never ends; "concentration": it works like the spell
        f.concentrate(me, "hasted", me) if f.t["haste"] == "concentration" else me.fx.add("hasted"); f.log("   her ring: Haste")
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1; f.heal(me, f.roll(f"1d10+{me.d.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]: me.res["action_surge"] -= 1; actions = 2; f.log("   Action Surge")
    swings = actions * (2 if me.d.get("fighter_level", 1) >= 5 else 1) + ("hasted" in me.fx)
    for _ in range(swings):
        me.target = pick_target(f, me)
        if not me.target: return
        t = me.target; spare = me.res["sup"] > (1 if me.d.get("riposte") else 0)
        die = sup_die(me) if spare else None
        if f.attack(me, t, me.d["weapon"], extra=die) and die:
            me.res["sup"] -= 1
            if me.d.get("trip") and t.up and "prone" not in t.fx and not f.save(t, "str", me.d["maneuver_dc"]):
                t.fx.add("prone"); f.log(f"   Trip Attack: {t.name} falls prone")

def bodyguard(f, me):
    """A guard (Joseph, 2026-12-13): stays at the side of d["ward"] and swings a halberd (reach 10) at whoever is
    closest to her. role "intercept" keeps the reaction for Interception; role "sentinel" steps up to the attacker
    so Sentinel and opportunity attacks can stop them (Fight.sentinel). Second Wind when bloodied, Action Surge on turn 1."""
    ward = next((x for x in f.units if x.name == me.d["ward"] and x.up), None)
    if ward: f.step_next_to(me, ward)
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1; f.heal(me, f.roll(f"1d10+{me.d.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]: me.res["action_surge"] -= 1; actions = 2; f.log("   Action Surge")
    for _ in range(actions):
        near = [x for x in (ward.next_to if ward else set()) | me.next_to if x.up and x.side != me.side]
        t = min(near, key=lambda x: (x.ac, x.hp)) if near else pick_target(f, me)
        if not t: return
        f.attack(me, t, me.d["weapon"])
        if me.d.get("role") == "sentinel" and t.up: f.step_next_to(me, t)

def pc_brain(f, me):
    """How each PC fights, from the sheet plus the table tactics (party-tactics in project memory)."""
    t, d, foes = f.t, me.d, f.foes_of(me)
    if not foes: return
    choose = lambda pool: next((x for x in pool if x.name == t.get("focus")), None) or min(pool, key=lambda x: x.hp)   # focus: a foe they gang up on
    seen = [x for x in foes if "screened" not in x.fx]   # a foe behind a screen can't be seen, only walked around to
    if len(seen) < len(foes) and (me.name == t.get("knock_screen") or not seen or (not me.melee_class and t.get("focus") not in [x.name for x in seen])):
        for x in foes: x.fx.discard("screened")
        f.log(f"  {me.name} knocks the screen over"); return
    foe = choose(seen)
    down = f.downed(me)
    hurt = (down or sorted((a for a in f.friends_of(me) if a.hp <= a.max * t["heal_at"]), key=lambda a: a.hp / a.max))[:1]
    healers = [a for a in f.friends_of(me) if a.res["loh"] or (a.res["slots"] and "cure_wounds" in a.d.get("spells", []))]
    # healing: magic before potions (Joseph, 2026-12-13)
    if hurt and me.res["loh"]:   # Lay on Hands takes Blaze's action
        h = hurt[0]; n = min(me.res["loh"], h.max - h.hp if h.up else 5); me.res["loh"] -= n; f.heal(h, n, f"{me.name}'s Lay on Hands"); return
    if hurt and me.res["slots"] and "cure_wounds" in d.get("spells", []):
        me.res["slots"] -= 1; f.heal(hurt[0], f.roll(f"1d8+{d['spell_mod']}"), f"{me.name}'s Cure Wounds"); return
    if down and me.res["potion"] and not healers:
        me.res["potion"] -= 1; f.heal(down[0], f.roll("2d4+2"), f"{me.name}'s potion"); return
    if me.hp <= me.max * t["heal_at"] and me.res["potion"] and not healers:
        me.res["potion"] -= 1; f.heal(me, f.roll("2d4+2"), f"{me.name}'s potion"); return
    # openers: control and buffs, keeping a slot back for Cure Wounds
    if me.name == "G'Norma":
        if me.res["bi"]:
            ally = next((a for a in f.friends_of(me) if a is not me and "inspired" not in a.fx), None)
            if ally: me.res["bi"] -= 1; ally.fx.add("inspired")
        if t["gnorma_table"] and not me.conc and me.res["slots"] >= 2 and not any("laughing" in x.fx for x in foes):
            me.res["slots"] -= 1; foe = max(seen, key=lambda x: x.hp)
            if not f.save(foe, "wis", d["spell_dc"]):
                foe.laughed_dc = d["spell_dc"]; f.concentrate(me, "laughing", foe); f.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} collapses laughing")
            else: f.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} shrugs it off")
            return
        if t["bane"] and not me.conc and me.res["slots"] >= 2:
            me.res["slots"] -= 1
            if not f.save(foe, "cha", d["spell_dc"]): f.concentrate(me, "bane", foe); f.log("  G'Norma: Bane")
            return
        if t["gnorma_table"] and ("laughing" in foe.fx or f.rng.random() < 0.5):
            f.log("  G'Norma: Vicious Mockery")
            if not f.save(foe, "wis", d["spell_dc"]): foe.fx.add("mocked"); f.hurt(foe, f.roll("1d4"), "Vicious Mockery", magic=True)
            return
    if me.name == "Nokka" and t["faerie_fire"] and "faerie_fire" in d.get("spells", []) and not me.conc and me.res["slots"] >= 2:
        me.res["slots"] -= 1
        if not f.save(foe, "dex", d["spell_dc"]): f.concentrate(me, "faerie_fire", foe); f.log(f"  Nokka: Faerie Fire outlines {foe.name}")
        else: f.log("  Nokka: Faerie Fire misses")
        return
    if "magic_missile" in d.get("spells", []) and (me.res["slots"] or me.res["sp"] >= 2):
        if me.res["slots"]: me.res["slots"] -= 1
        else: me.res["sp"] -= 2   # Flexible Casting
        f.log(f"  {me.name}: Magic Missile"); f.hurt(foe, f.roll("3d4+3"), "Magic Missile", magic=True); return
    # weapons
    if me.name == "Blaze" and t["blaze_javelins"] and me.res["javelins"] and not f.engaged(me) and "laughing" not in foe.fx:
        me.res["javelins"] -= 1; f.attack(me, foe, weapon(d["ranged"], False)); return
    if me.melee_class:
        foe = choose(foes)   # melee can walk around the screen
        if me.name == "Thun" and t["booming_blade"] and "booming_blade" in d.get("cantrips", []):
            if f.attack(me, foe, weapon(d["melee"], True)): foe.fx.add("bb_mark")
        else:
            hit = f.attack(me, foe, weapon(d["melee"], True))
            if hit and "divine_smite" in d.get("spells", []) and foe.up and (me.res["free_smite"] or me.res["slots"]):
                me.res["free_smite" if me.res["free_smite"] else "slots"] -= 1; f.hurt(foe, f.roll("2d8"), f"{me.name}'s smite", magic=True)
        if "bonus_attack" in d and foe.up:   # Martial Arts, then Flurry of Blows for a ki point
            f.attack(me, foe, weapon(d["bonus_attack"], True))
            if me.res["ki"] and foe.up: me.res["ki"] -= 1; f.attack(me, foe, weapon(d["bonus_attack"], True))
        return
    f.attack(me, foe, weapon(d["ranged"], False))


# ---------- many fights ----------
def batch(make_units, tactics=None, n=2000, seed=1):
    """Run n fights; counts, not percentages. make_units() -> a fresh list of Units."""
    rng = random.Random(seed); out = {"fights": n}
    tally = lambda k, v=1: out.__setitem__(k, out.get(k, 0) + v)
    rounds = []
    for _ in range(n):
        f = Fight(make_units(), tactics, rng=rng).run()
        tally(f.result)
        if f.result == "win": rounds.append(f.round)
        pcs = [u for u in f.units if u.pc]
        drops = sum(u.hp == 0 or u.dead for u in pcs)
        tally("fights_with_a_pc_down", drops > 0); tally("pcs_down_at_end", drops); tally("pc_deaths", sum(u.dead for u in pcs))
        tally("fights_a_potion_was_drunk", any(u.res["potion"] < u.start["potion"] for u in pcs))
        for k in ("potion", "slots", "ki", "loh", "bi", "javelins", "sp"):
            tally("used_" + k, sum(u.start[k] - u.res[k] for u in pcs)); out.setdefault("had_" + k, sum(u.start[k] for u in pcs) * n)
        tally("pc_hp_lost", sum(u.max - u.hp for u in pcs))
    for k in ("win", "loss", "withdrew", "timeout"): out.setdefault(k, 0)
    out["avg_rounds_to_win"] = round(sum(rounds) / len(rounds), 1) if rounds else None
    out["win_rounds"] = {r: rounds.count(r) for r in sorted(set(rounds))}
    out["avg_pc_hp_lost"] = round(out.pop("pc_hp_lost") / n, 1)
    return out
