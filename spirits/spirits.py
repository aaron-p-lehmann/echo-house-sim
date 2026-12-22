"""The angry spirits that wake when the nursery ward breaks, in the Children's Bedroom (Room 23; Joseph, 2026-12-22)
vs the party. The docs give them no stats, so they're Monster Manual specters for now (a guess: see
../lib/monsters/angry_spirit.json). Runs on ../lib/engine.py through ../lib/haunts.py.
python3 spirits.py --log --seed 7             one fight, blow by blow
python3 spirits.py --fights 2000              counts over many fights
python3 spirits.py '{"count": 3, "level": 2}'"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import engine, grid, haunts, house

SCENE = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],   # Fauna out, as in the other sims
             level=3,      # the ward breaks after the first smash, before the children's burial in Mordent 1 (level 3)*
             count=4,      # a guess: the docs say "many"
             # *the party has just opened the nursery door (Room 23's south door); the spirits come up through it and the walls
             party_at=[[9, 11], [10, 11], [9, 10], [10, 10], [9, 9]],
             spirits_at=[[10, 13], [11, 13], [11, 12], [12, 12], [12, 11], [11, 11]])

class SpiritFight(haunts.HauntFight):
    def attack(s, a, t, w, adv=0, extra=None):
        hp0 = t.hp
        hit = super().attack(a, t, w, adv, extra)
        if hit and a.d.get("drain") and t.pc:   # Life Drain: Con save or the damage comes off its maximum
            n = max(0, hp0 - max(t.hp, 0)) if hp0 > 0 else 0
            if n and not s.save(t, "con", 10):
                t.max = max(0, t.max - n); t.hp = min(t.hp, t.max); s.log(f"   {t.name}'s maximum drops by {n} -> {t.max}")
                if t.max == 0: t.dead = True; s.log(f"   {t.name} DIES (drained)")
        return hit

def units(cfg):
    pcs = engine.party(cfg["level"], cfg["party"])
    sp = []
    for i in range(cfg["count"]):
        g = engine.monster("angry_spirit", brain=engine.brute, name=f"Spirit {i + 1}")
        g.d.update(drain=True, resist_nonmagical=True, resist_words=("Booming Blade", "Fire Bolt"))
        g.pos = tuple(cfg["spirits_at"][i]); sp.append(g)
    for u, at in zip(pcs, cfg["party_at"]): u.pos = tuple(at)
    return pcs + sp, grid.Grid(house.room("23"))

def setup(over=None):
    cfg = {**SCENE, **(over or {})}; return cfg, dict(cfg.get("tactics", {}))

def batch(over=None, n=2000, seed=1):
    cfg, t = setup(over); return engine.batch(lambda: units(cfg), t, n, seed, fight=SpiritFight)

def one_fight(over=None, seed=1):
    cfg, t = setup(over); f = SpiritFight(*units(cfg), t, seed=seed, log=True).run()
    return dict(result=f.result, rounds=f.round, log=["In the Children's Bedroom"] + f.lines)

if __name__ == "__main__":
    a = sys.argv[1:]; over = json.loads(a.pop(0)) if a and a[0].startswith("{") else {}
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a: print("\n".join(one_fight(over, opt("--seed", 1))["log"]))
    else: print(json.dumps(batch(over, opt("--fights", 2000), opt("--seed", 1)), indent=1))
