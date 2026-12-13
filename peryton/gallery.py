"""Gallery variant: four gnashing death's heads (VRGtR stat block from Joseph) wake in the Gallery
and must be killed before the party reaches the tower. python3 gallery.py [--fights N]"""
import random, statistics as st, sys
import peryton
from peryton import Fight, roll, d20, RNG

# The first warden (Joseph, 2026-12-12): +3 to hit, 1d8+3 (1d10+3 once the palm seal breaks), immune to poison and
# psychic. Its life is its seals (3 hp, AC 13 each) and crystal (8 hp, AC 12); per The Golem the crystal can't be hurt
# until both seals break. 10 damage to its body (AC 11) in a round staggers it (The Golem): it loses its next attack
# and its seals and crystal take double damage until the end of its next turn.
WARDEN = dict(atk=3, body_ac=11, stagger=10, parts=[("palm", 3, 13), ("forehead", 3, 13), ("crystal", 8, 12)])
HEAD = dict(hp=25, ac=16, atk=3, bite="1d6+1", necrotic="2d6", count=4)   # 25 = 5d4+5 at max (house rule)

# Short rest (house rule: class features come back only if the character spends a Hit Die).
# Hit Die and Con modifier from level-2 max HP: hp = 2 x die + 2 x Con.
HIT_DIE = {"Thun": (8, 2), "Blaze": (10, 3), "G'Norma": (8, 4), "Nokka": (8, 3), "Itet": (6, 0)}

class GalleryFight(Fight):
    heads_awake = True
    rest = False            # party short-rests in the Foyer before entering the Gallery
    peryton_rests = False   # the peryton spends its Hit Dice (17d8+1 each) in the tower meanwhile
    long_rest = False       # 2 short rests, a long rest (no HP, Estate Metaphysics), 2 short rests; homunculus joins
    warden = False          # the first warden fights alongside the heads
    stagger = False         # party tactic: "always" = stagger it whenever it isn't; "crystal" = only once both seals are gone
    def w_aim(s):   # what the next attack is aimed at, and its AC
        if not s.wparts: s.p["ac"] = HEAD["ac"]; s.w_target = None
        elif s.stagger and not s.w_stag and (s.stagger == "always" or s.wparts[0][0] == "crystal"): s.p["ac"] = WARDEN["body_ac"]; s.w_target = "body"
        else: s.p["ac"] = s.wparts[0][2]; s.w_target = "part"
    full_hp = False         # long rest of 24 hours in the Parlor (Safe Place): everyone back to max HP
    def hd(s, c): return getattr(c, "hd", 2)   # Hit Dice left (level 2: 2 each)
    def short_rest(s):
        for c in s.pcs:
            if c.dead: continue
            die, con = HIT_DIE[c.name]; spent = 0
            while s.hd(c) and (c.max - c.hp >= die // 2 + 1 + con or (c.name == "Thun" and spent == 0 and c.res["ki"] < c.start["ki"])):
                spent += 1; c.hd = s.hd(c) - 1; c.hp = min(c.max, c.hp + max(0, roll(f"1d{die}") + con)); c.saves = [0, 0]
            if c.name == "Thun" and spent: c.res["ki"] = c.start["ki"]
            s.log(f"  {c.name} spends {spent} Hit Dice -> {c.hp}/{c.max}")
        if s.peryton_rests:
            before = s.hp; dice = 17
            while dice and s.hp < s.p["hp"]: dice -= 1; s.hp = min(s.p["hp"], s.hp + roll("1d8+1"))
            s.log(f"  the peryton rests in the tower: {before} -> {s.hp}")
        s.breath_ready = bool(s.p["breath"]); s.plumage_ready = True; s.plumage_left = 0
    def tower_run(s, order):
        if not s.heads_awake: return super().tower_run(order)
        foyer = (s.round, s.resources())
        if s.rest: s.log("== Short rest in the Foyer"); s.short_rest()
        if s.long_rest: s.rest_day()
        s.gallery_run(order)
        s.gallery_res = s.resources()
        if s.result == "loss": s.foyer_rounds, s.foyer_res = foyer; return
        super().tower_run(order); s.foyer_rounds, s.foyer_res = foyer
    def rest_day(s):
        s.log("== Two short rests, a long rest, two short rests")
        s.short_rest(); s.short_rest()
        for c in s.pcs:
            if c.dead: continue
            c.res = {**c.start, "potion": c.res["potion"]}; c.hd = 2; c.saves = [0, 0]
            c.hp = c.max if s.full_hp else max(c.hp, 1)   # a stable character is at 1 HP after 1d4 hours
        s.short_rest(); s.short_rest()
        s.hp = s.p["hp"]; s.t["homunculus"] = True
        s.bane = s.ff = False
        for c in s.pcs: c.conc = None
    def gallery_run(s, order):
        for c in s.pcs: c.away = not c.up
        s.heads = [HEAD["hp"]] * HEAD["count"]
        s.wparts = [list(p) for p in WARDEN["parts"]] if s.warden else []   # party goes for the warden first
        s.w_body = 0; s.w_stag = False; s.staggers = 0
        saved = dict(s.p); s.p.update(resist_nonmagical=False); s.w_aim()
        real_hurt = s.hurt_peryton
        def hurt_head(who, n, magical):
            if s.wparts:   # seals in order, then the crystal; extra damage on a 3-hp seal is wasted
                if s.w_target == "body":
                    s.w_body += n; s.log(f"   {who} deals {n} to the warden's body ({s.w_body} this round)")
                    if s.w_body >= WARDEN["stagger"]: s.w_stag = True; s.staggers += 1; s.log("   the warden staggers")
                    s.w_aim(); return
                part = s.wparts[0]; part[1] -= n * (2 if s.w_stag else 1)
                s.log(f"   {who} deals {n} to the warden's {part[0]} -> {max(part[1], 0)}")
                if part[1] <= 0:
                    s.wparts.pop(0)
                    if not s.wparts: s.log("   the warden crumbles")
                s.w_aim()
                if s.wparts or any(h > 0 for h in s.heads): return
                s.result = "heads_dead"; return
            live = [i for i, h in enumerate(s.heads) if h > 0]
            if not live: return
            i = min(live, key=lambda i: s.heads[i]); s.heads[i] -= n
            s.log(f"   {who} deals {n} to a death's head -> {max(s.heads[i], 0)}")
            if all(h <= 0 for h in s.heads): s.result = "heads_dead"
        s.hurt_peryton = hurt_head
        s.phase, s.result, s.round = "gallery", None, 0
        s.log("== The Gallery: four gnashing death's heads wake")
        while s.result is None:
            s.round += 1
            if s.round > 12: s.result = "loss"; break
            for _, c in order:
                if s.result: break
                if c is None: s.heads_turn()
                else: s.pc_turn(c); s.servant(c)
                if not s.up() and s.result is None: s.result = "loss"
        s.gallery_rounds = s.round
        s.hurt_peryton = real_hurt; s.p.clear(); s.p.update(saved)
        if s.result == "heads_dead": s.result = None
    def heads_turn(s):
        s.w_body = 0
        # the peryton, up in the tower, regains no HP but keeps rolling its recharges
        if s.p["breath"] and not s.breath_ready and RNG.get().randint(1, 6) >= s.p["breath_recharge"]: s.breath_ready = True
        if s.plumage_left: s.plumage_left -= 1
        elif not s.plumage_ready and RNG.get().randint(1, 6) >= s.p["plumage_recharge"]: s.plumage_ready = True
        if s.wparts and s.w_stag: s.log("  the warden reels"); s.w_stag = False
        elif s.wparts and s.up():
            c = RNG.get().choice(s.up()); r = d20(); crit = r == 20
            dmg = "1d8+3" if s.wparts[0][0] == "palm" else "1d10+3"
            if crit or r + WARDEN["atk"] >= c.ac: s.hurt_pc(c, roll(dmg, crit), "the warden")
        for h in s.heads:
            up = s.up()
            if h <= 0 or not up: continue
            c = RNG.get().choice(up); r = d20(); crit = r == 20
            if crit or r + HEAD["atk"] >= c.ac:
                s.hurt_pc(c, roll(HEAD["bite"], crit) + roll(HEAD["necrotic"], crit), "a death's head")
    def pc_turn(s, c):
        if s.phase != "gallery": return super().pc_turn(c)
        s.w_aim()
        s.phase = "air"; super().pc_turn(c); s.phase = "gallery"   # same choices as in the Foyer
        c.ready = False

def run(awake, n, seed=1, rest=False, peryton_rests=False, long_rest=False, full_hp=False, shove=False, warden=False, stagger=False):
    RNG.set(random.Random(seed)); GalleryFight.heads_awake = awake; out = []
    GalleryFight.rest, GalleryFight.peryton_rests = rest, peryton_rests
    GalleryFight.long_rest, GalleryFight.full_hp, GalleryFight.warden = long_rest, full_hp, warden
    GalleryFight.stagger = stagger
    for _ in range(n):
        f = GalleryFight({"tactics": {"tower_shove": shove}}).run()
        o = dict(res=f.foyer_result, fr=f.foyer_rounds or f.round, end=f.result,
                 foyer=sum(f.foyer_res) / 2 if f.foyer_rounds else sum(f.resources()) / 2,
                 total=sum(f.resources()) / 2, hp=f.resources()[0],
                 slots=sum(c.start["slots"] - c.res["slots"] for c in f.pcs) / max(1, sum(c.start["slots"] for c in f.pcs)),
                 drop=any(c.hp == 0 or c.dead for c in f.pcs), dead=any(c.dead for c in f.pcs),
                 g=getattr(f, "gallery_rounds", None), t=f.round if f.foyer_rounds else None,
                 mt=getattr(f, "melee_turns", 0), ct=getattr(f, "climb_turns", 0), sh=getattr(f, "shoved", 0))
        out.append(o)
    fled = [o for o in out if o["res"] == "escaped"]
    pct = lambda xs: 100 * len(xs) / n
    m = lambda xs: st.mean(xs) if xs else 0
    return dict(fled=pct(fled), foyer_rounds=m([o["fr"] for o in out]),
                gallery_rounds=m([o["g"] for o in fled if o["g"]]),
                tower_rounds=m([o["t"] for o in fled if o["t"] and o["end"] != "loss"]),
                loss=pct([o for o in out if o["end"] in ("loss", "timeout")]),
                foyer=100 * m([o["foyer"] for o in out]), total=100 * m([o["total"] for o in out]),
                hp=100 * m([o["hp"] for o in out]), slots=100 * m([o["slots"] for o in out]),
                drop=pct([o for o in out if o["drop"]]), death=pct([o for o in out if o["dead"]]),
                climb=100 * sum(o["ct"] for o in out) / max(1, sum(o["mt"] for o in out)),
                shoved=m([o["sh"] for o in fled]))

if __name__ == "__main__":
    n = int(sys.argv[sys.argv.index("--fights") + 1]) if "--fights" in sys.argv else 4000
    for name, kw in (("Sprint past (heads stay asleep)", dict(awake=False)),
                     ("Heads awake in the Gallery", dict(awake=True)),
                     ("Short rest, then heads (default: peryton only recharges, Joseph 2026-12-12)", dict(awake=True, rest=True)),
                     ("Not used: peryton also spends Hit Dice", dict(awake=True, rest=True, peryton_rests=True)),
                     ("Long rest (no HP back), peryton back to full, homunculus", dict(awake=True, long_rest=True)),
                     ("24-hour Parlor rest (full HP), peryton back to full, homunculus", dict(awake=True, long_rest=True, full_hp=True)),
                     ("Heads awake + tower shove", dict(awake=True, shove=True)),
                     ("Long rest + tower shove", dict(awake=True, long_rest=True, shove=True))):   # the first warden (warden=True) is off until Joseph sims it later
        print(name, {k: round(v, 1) for k, v in run(n=n, **kw).items()})
