"""The angry spirits that wake when the nursery ward breaks, in the Children's Bedroom (Room 23) vs the party.
Joseph, 2026-12-22: two carrionettes and a scarecrow. Runs on ../lib/engine.py through ../lib/haunts.py.
Stat blocks: ../lib/monsters/carrionette.json (VRGtR); the scarecrow's (Monster Manual) is in its settings, ../lib/configs/monsters/scarecrow.defaults.json.
python3 spirits.py --log --seed 7                one fight, blow by blow
python3 spirits.py --fights 2000                 counts over many fights
python3 spirits.py '{"level": 2}'                the level-2 party
python3 spirits.py '{"glare_paralyzes": false}'  the scarecrow's Terrifying Glare only frightens
python3 spirits.py '{"glare_first": false}'      it claws whoever it can reach, and glares only when it reaches nobody
python3 spirits.py '{"glare_first": false, "no_glare": true, "claw_unfrightened": true}'   no glare; it claws the nearest character it has not frightened yet
python3 spirits.py '{"soul_swap": false}'        the carrionettes only use their needles"""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],   # Fauna out, as in the other sims
             level=2,       # Joseph, Dec 22: the nursery ward ran its course on December 12, so the toys are waking now
             carrionettes=2, scarecrow=2,   # how many scarecrows (Joseph, Dec 22: two)
             needle_dc=15,            # Cha save against the Silver Needle's curse (printed 12; Joseph, Dec 22: higher)
             claw_dc=11,              # Wis save against the scarecrow's claws (printed 11; the Glare stays 11)
             soul_swap=False,         # Joseph, Dec 22: never in a fight; a carrionette taking a body would be a major plot point
             start_cursed=False,      # every character starts the fight cursed (to see the most the curse can do)
             first_target=1,          # the first carrionette goes for this place in the marching order (Joseph, Dec 22: Thun, at the front); None: no one
             nimble_escape=True,      # Joseph, Dec 22: yes. A homebrew bonus-action Disengage, so falling back draws no opportunity attacks
             glare_paralyzes=True,    # Joseph, Dec 22 (later): it only lasts a round, so the Glare can keep paralyzing
             no_glare=False,          # never uses Terrifying Glare at all (its claws still frighten)
             claw_unfrightened=False, # its claws go for the nearest character it hasn't frightened yet
             team_up=True,            # Joseph, Dec 22: when a scarecrow frightens someone, its side's carrionette tries to curse them
             surprise="2014",         # Joseph, Dec 22: 2014 rules. "2014": the party loses its first turn; "2024": the party rolls initiative with disadvantage
             hidden_scarecrows=True,  # Joseph, Dec 22: False Appearance, run like the carrionettes' False Object: unseen until they act, advantage on initiative
             glare_if_first=True,     # Joseph, Dec 22: it glares if it acts before any character, else it claws
             glare_first=False,       # True: it glares every turn it has someone to glare at, and claws only when it hasn't*
             # *the party has just opened the nursery door (Room 23's south door); the spirits are among the toys
             party_at=[[9, 11], [10, 11], [9, 10], [10, 10], [9, 9]],
             carrionettes_at=[[12, 8], [12, 12], [12, 11], [12, 10]], scarecrow_at=[11, 7], scarecrow2_at=[11, 13],   # split: one pair at each end (Joseph, Dec 22)
             hidden_toys=True,        # Joseph, Dec 22: False Object: the party doesn't target a carrionette until it moves, and it has advantage on initiative
             carrionette_hp=None,     # Joseph, Dec 22: full HP (42)
             scarecrow_ac=13,         # Joseph, Dec 22: AC 13 (printed 11)
             scarecrow_hp=48,         # Joseph, Dec 22: 75% of the full 64
             scarecrow2_hp=None,      # the second scarecrow's HP, only if Joseph says it's hurt (monsters are at full HP)
             scarecrow2_wakes=1,      # the round the second scarecrow wakes and joins (Joseph, Dec 22: all four awake at once)
             carrionette2_wakes=1)    # the round the second carrionette wakes (1: there from the start)

class SpiritFight(haunts.HauntFight):
    """Cursed (the needle; Joseph, Dec 22): -1d4 on attack rolls and saving throws, and speed -10 ft. Scared (the scarecrow): disadvantage on attack rolls until the end of
    the scarecrow's next turn. A swapped character fights for the spirits with their own weapon and no class
    features until they drop; the party then has them back once someone pricks them with the needle (after the fight)."""
    def attack(s, a, t, w, adv=0, extra=None):
        if a.d.get("scared_until") is not None: adv -= 1
        if "cursed" in a.fx: w = dict(w, hit=w["hit"] - s.roll("1d4"))
        if "paralyzed" in t.fx: adv += 1
        hp0 = t.hp
        hit = super().attack(a, t, w, adv, extra)
        if hit and "paralyzed" in t.fx and w.get("melee") and s.dist(a, t) <= 1 and t.up:   # a hit within 5 ft is a critical
            dice = "+".join(re.findall(r"\d*d\d+", w["dmg"]))
            if dice: s.hurt(t, s.roll(dice), f"{a.name}'s critical on the paralyzed {t.name}", magic=w.get("magic", False))
        if hit and t.up and t.pc:
            if a.d.get("needle") and "cursed" not in t.fx and not s.save(t, "cha", s.t.get("needle_dc", 12)):
                t.fx.add("cursed"); s.log(f"   {t.name} is cursed by the needle")
                t.d = dict(t.d, speed_sq=max(1, t.d.get("speed_sq", 6) - 2))   # speed -10 ft
            if a.d.get("scarecrow") and not s.save(t, "wis", s.t.get("claw_dc", 11)): s.scare(t, a, "the scarecrow's claws")
        return hit
    def save(s, t, ab, dc, adv=0):
        """Cursed (Joseph, Dec 22): -1d4 on ability rolls, so on saving throws here (the sim rolls no ability checks)."""
        if "cursed" in t.fx: return s.d20(adv) + t.saves.get(ab, 0) - s.roll("1d4") >= dc
        return super().save(t, ab, dc, adv)
    def scare(s, t, src, why, paralyze=False):
        t.d = dict(t.d, scared_until=src.name, scared_on=s.round); s.log(f"   {t.name} is frightened ({why})")
        if paralyze: t.fx.add("paralyzed"); s.log(f"   {t.name} is paralyzed")
        if s.t.get("team_up") and src.d.get("scarecrow"):   # Joseph, Dec 22: that side's carrionette goes for whoever it scared
            mate = next((u for u in s.units if u.name == "Carrionette " + (src.name.split()[-1] if src.name[-1].isdigit() else "1")), None)
            if mate and mate.up: mate.d = dict(mate.d, mark=t.name)
    def turn(s, u):
        if "paralyzed" in u.fx: s.log(f"  {u.name} is paralyzed"); u.turns += 1; return
        super().turn(u)
        if u.d.get("scarecrow"):   # its fear (and paralysis) ends at the end of its next turn
            for x in s.units:   # (fixed Dec 22: a fright it set this turn used to end right here)
                if x.d.get("scared_until") == u.name and x.d.get("scared_on", s.round) < s.round:
                    x.d = dict(x.d, scared_until=None); x.fx.discard("paralyzed")
    def check(s):
        super().check()

def fall_back(f, me):
    """With the movement it has left, it gets back behind the scarecrows: a free square no character can reach next to,
    as close to a scarecrow as it can, and as far from the characters as it can. Leaving a character's reach draws an
    opportunity attack."""
    pcs = [x for x in f.foes_of(me) if x.up and f.able(x)]
    crows = [x for x in f.units if x.d.get("scarecrow") and x.up and x.side == me.side]
    if not pcs: return
    prev = f.grid.paths(me.pos, f.walls(me)); taken = f.taken(me)
    near = lambda c: min(f.grid.dist(c, x.pos) for x in pcs)
    cells = [me.pos] + [c for c in prev if c not in taken and len(f.grid.route(prev, c)) - 1 <= me.move]
    best = min(cells, key=lambda c: (near(c) < 2, min((f.grid.dist(c, x.pos) for x in crows), default=0), -near(c)))
    if best == me.pos: return
    if f.t.get("nimble_escape"):   # a bonus-action Disengage: no opportunity attacks on the way out
        held = [(x, x.reacted) for x in pcs]
        for x, _ in held: x.reacted = True
        f.walk(me, f.grid.route(prev, best))
        for x, r in held: x.reacted = r
    else: f.walk(me, f.grid.route(prev, best))

def reach_this_turn(f, me, t):
    if f.within(me, t, 1): return True
    prev = f.grid.paths(me.pos, f.walls(me)); taken = f.taken(me)
    return any(c not in taken and f.grid.dist(c, t.pos) <= 1 and f.grid.sees(c, t.pos) and len(f.grid.route(prev, c)) - 1 <= me.move
               for c in prev)

def carrionette(f, me):
    """Joseph, Dec 22: scary little debuffers that never front-line and never Soul Swap (that's a plot point).
    Each turn it picks a character who isn't cursed yet (the first carrionette goes for the character at first_target in the
    marching order, the front by default; the others
    for the nearest one a fellow carrionette isn't after; everyone cursed: the nearest), runs in and needles them if it can
    reach them this turn, then falls back behind the scarecrows. If it can't reach anyone this turn, it stays back."""
    if f.t.get("soul_swap"):   # the printed Soul Swap, off by default
        cursed = [x for x in f.foes_of(me) if x.pc and "cursed" in x.fx and f.dist(me, x) <= 3 and f.sees(me, x)]
        if cursed:
            t = cursed[0]
            if not f.save(t, "cha", 12):
                f.log(f"   SOUL SWAP: {me.name} takes {t.name}'s body; {t.name} lies unconscious in the doll")
                me.gone = True; t.side = "foes"; t.fx.discard("cursed"); t.brain = possessed
                m = t.d["melee"]   # the body's own weapon, no magic of its own beyond the weapon's
                t.d = dict(t.d, swapped=True, weapon=dict(name=m["name"], hit=m["hit"], dmg=m["dmg"], melee=True, reach=m.get("reach", 5),
                                                          magic=bool(m.get("magic") or "+1" in m["name"])))
                f.swaps = getattr(f, "swaps", 0) + 1
            else: f.log(f"   {t.name} resists the Soul Swap")
            return
    pcs = [x for x in f.foes_of(me) if x.pc and x.up]
    if not pcs: return
    calm = [x for x in pcs if "cursed" not in x.fx] or pcs
    mates = [o for o in f.units if o is not me and o.d.get("needle") and o.up and not getattr(o, "gone", False)]
    claimed = {getattr(o, "claim", None) for o in mates}
    first = f.t.get("first_target")
    mine = [x for x in calm if x.d.get("order") == first] if me.name.endswith(" 1") else []
    free = [x for x in calm if x.name not in claimed and x.d.get("order") != first] or [x for x in calm if x.name not in claimed] or calm
    mark = [x for x in pcs if x.name == me.d.get("mark") and "cursed" not in x.fx]
    order = mark + mine + sorted(free, key=lambda x: f.dist(me, x))
    t = next((x for x in order if reach_this_turn(f, me, x)), None)
    if t and me.d.get("hidden"):
        me.d = dict(me.d, hidden=False); f.log(f"   {me.name} was no toy")
    if t:
        me.claim = t.name; me.target = t
        if f.approach(me, t, 1): f.attack(me, t, me.d["weapon"])
    if me.up: fall_back(f, me)

def possessed(f, me):
    """The carrionette in a character's body: the body's own weapon, no class features or spells."""
    w = me.d["weapon"]
    foes = f.foes_of(me)
    if not foes: return
    t = min(foes, key=lambda x: (f.dist(me, x), x.hp))
    if f.approach(me, t, 1): f.attack(me, t, w)

def scarecrow(f, me):
    """glare_first: its Terrifying Glare at the nearest character it can see within 30 ft who isn't already frightened
    of it (DC 11 Wis or frightened, and paralyzed if glare_paralyzes, until the end of its next turn); otherwise two
    claws at whoever it can reach, or the Glare if it reaches nobody."""
    seen = [x for x in f.foes_of(me) if x.pc and f.sees(me, x) and f.dist(me, x) <= 6 and x.d.get("scared_until") is None]
    first = f.t.get("glare_if_first") and f.round == 1 and all(x.turns == 0 for x in f.units if x.pc)
    if me.d.get("hidden"): me.d = dict(me.d, hidden=False); f.log(f"   {me.name} was no scarecrow")   # False Appearance ends
    if (f.t.get("glare_first") or first) and seen:
        t = min(seen, key=lambda x: f.dist(me, x))
        if not f.save(t, "wis", 11): f.scare(t, me, "Terrifying Glare", paralyze=f.t.get("glare_paralyzes"))
        else: f.log(f"   {t.name} meets the scarecrow's glare")
        return
    me.target = engine.pick_target(f, me)
    if f.t.get("claw_unfrightened"):    # goes for the nearest character it hasn't frightened yet
        calm = [x for x in f.foes_of(me) if x.up and x.d.get("scared_until") is None]
        if calm: me.target = min(calm, key=lambda x: f.dist(me, x))
    if not me.target: return
    if f.approach(me, me.target, 1):
        f.attack(me, me.target, me.d["weapon"]); f.attack(me, me.target, me.d["weapon"])
        return
    seen = [x for x in f.foes_of(me) if x.pc and f.sees(me, x) and f.dist(me, x) <= 6 and x.d.get("scared_until") is None]
    if seen and not f.t.get("no_glare"):
        t = min(seen, key=lambda x: f.dist(me, x))
        if not f.save(t, "wis", 11): f.scare(t, me, "Terrifying Glare", paralyze=f.t.get("glare_paralyzes"))
        else: f.log(f"   {t.name} meets the scarecrow's glare")

def units(cfg, pcs=None):
    """The fight's combatants and room. pcs: the party, in marching order (default: cfg["party"] at cfg["level"])."""
    pcs = pcs if pcs is not None else engine.party(cfg["level"], cfg["party"])
    foes = []
    late = []   # toys still waking up; they join on their round
    for i in range(cfg["carrionettes"]):
        c = engine.monster("carrionette", brain=carrionette, name=f"Carrionette {i + 1}")
        b = c.d["actions"][0]; c.d["weapon"] = dict(c.d["weapon"], dmg=f"{b['damage']}+{b['extra']}")
        c.d.update(needle=True, resist_words=("Vicious Mockery",), speed_sq=5)   # resists psychic; 25 ft
        c.pos = tuple(cfg["carrionettes_at"][i]); foes.append(c)
        if cfg["carrionette_hp"]: c.hp = c.max = cfg["carrionette_hp"]
        if cfg["hidden_toys"]: c.d.update(hidden=True)
        if i == 1 and cfg["carrionette2_wakes"] > 1: c.d.update(wakes=cfg["carrionette2_wakes"]); late.append(c); foes.remove(c)
    n = int(cfg["scarecrow"])
    for i in range(n):
        sc = engine.monster("scarecrow", brain=scarecrow, name="Scarecrow" if n == 1 else f"Scarecrow {i + 1}")
        sc.d.update(hidden=bool(cfg["hidden_scarecrows"]))
        sc.d.update(scarecrow=True, resist_nonmagical=True, vulnerable_words=("Fire Bolt", "Produce Flame"))
        sc.pos = tuple(cfg["scarecrow_at"] if i == 0 else cfg["scarecrow2_at"]); foes.append(sc)
        if cfg["scarecrow_ac"]: sc.ac = cfg["scarecrow_ac"]
        if cfg["scarecrow_hp"]: sc.hp = sc.max = cfg["scarecrow_hp"]
        if i and cfg["scarecrow2_hp"]: sc.hp = sc.max = cfg["scarecrow2_hp"]
        if i and cfg["scarecrow2_wakes"] > 1: sc.d.update(wakes=cfg["scarecrow2_wakes"]); late.append(sc); foes.remove(sc)
    for i, (u, at) in enumerate(zip(pcs, cfg["party_at"])): u.pos = tuple(at); u.d = dict(u.d, order=i + 1)   # marching order
    if cfg["start_cursed"]:
        for u in pcs: u.fx.add("cursed"); u.d = dict(u.d, speed_sq=max(1, u.d.get("speed_sq", 6) - 2))
    g = grid.Grid(house.room("23")); g.late = late
    return pcs + foes, g

class _Fight(SpiritFight):
    def run(s):   # False Object: a carrionette still sitting still has advantage on initiative
        roll = s.d20
        s.d20 = lambda adv=0: roll(adv)
        sur = s.t.get("surprise")
        adv = lambda u: 1 if u.d.get("hidden") else (-1 if sur == "2024" and u.pc else 0)   # 2024 rules: surprised means disadvantage on initiative
        order = {id(u): -(roll(adv(u)) + u.init + u.init / 100) for u in s.units}
        s.d20 = roll
        s.units.sort(key=lambda u: order[id(u)])
        return super().run_sorted()
    def turn(s, u):   # 2014 rules: a surprised character can't move, act or react on its first turn
        if s.t.get("surprise") == "2014" and s.round == 1 and u.pc:
            u.reacted = True; s.log(f"   {u.name} is surprised"); return
        if s.round == 2 and u.pc and s.t.get("surprise") == "2014": u.reacted = False
        return super().turn(u)
    def foes_of(s, u):   # False Object: the party takes a carrionette for a toy until it moves
        foes = super().foes_of(u)
        return [x for x in foes if not x.d.get("hidden")] if u.pc else foes
    def lair(s):
        for u in list(getattr(s.grid, "late", [])):
            if s.round >= u.d["wakes"]:
                s.grid.late.remove(u); s.log(f"   {u.name} wakes up"); s.join(u, s.order[-1])
        super().lair()
    def hurt(s, t, n, src, magic=False):
        if t.up and any(w in src for w in t.d.get("vulnerable_words", ())): n *= 2   # the scarecrow burns
        super().hurt(t, n, src, magic)

def setup(over=None):
    cfg = {**SCENE, **(over or {})}
    return cfg, {**cfg.get("tactics", {}), "soul_swap": cfg["soul_swap"], "first_target": cfg["first_target"], "nimble_escape": cfg["nimble_escape"], "glare_paralyzes": cfg["glare_paralyzes"], "glare_first": cfg["glare_first"], "glare_if_first": cfg["glare_if_first"], "surprise": cfg["surprise"], "team_up": cfg["team_up"], "no_glare": cfg["no_glare"], "claw_unfrightened": cfg["claw_unfrightened"], "needle_dc": cfg["needle_dc"], "claw_dc": cfg["claw_dc"]}

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=_Fight)

def one_fight(over=None, seed=1, pcs=None):
    """One fight with its log. pcs: a party of your own, in marching order (default: the settings' party)."""
    cfg, t = setup(over); f = _Fight(*units(cfg, pcs), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["In the Children's Bedroom"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))
