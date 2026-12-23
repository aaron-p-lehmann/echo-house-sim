"""Helpers the tests share: small fights to test one rule in, and dice fixed to the rolls a test wants."""
import engine, grid, haunts

ZERO = dict(str=0, dex=0, con=0, int=0, wis=0, cha=0)


def foe(name="Foe", hp=30, ac=12, at=(5, 5), hit=4, dmg="1d6+2", reach=5, melee=True, init=0, **d):
    """A plain monster with one weapon and +0 saves."""
    data = dict(weapon=dict(name="claw", hit=hit, dmg=dmg, melee=melee, reach=reach, magic=False), **d)
    u = engine.Unit(name, "foes", hp, ac, init, dict(ZERO), data, engine.brute, {}); u.pos = at; return u

def hero(name="Thun", at=(1, 1)):
    """A character from the level-2 party sheets."""
    u = engine.party(2, [name])[0]; u.pos = at; return u

def room(w=10, h=10, furniture=()):
    r = haunts.box(w, h); r["furniture"] = [dict(name=n, lo=lo, hi=hi) for n, lo, hi in furniture]
    return grid.Grid(r)

def fight(*units, furniture=(), cls=engine.Fight, **tactics):
    return cls(list(units), room(furniture=furniture), tactics, seed=1, log=True)

def d20s(f, *rolls):
    """Every d20 from now on comes from rolls, in order (the last one repeats). Returns the advantage each was rolled with
    (1 advantage, -1 disadvantage, 0 neither)."""
    seen, left = [], list(rolls)
    def d20(adv=0): seen.append(adv); return left.pop(0) if len(left) > 1 else left[0]
    f.d20 = d20; return seen

def damage(f, n):
    """Every damage roll comes out as n. Returns the (dice, crit) of each roll."""
    seen = []
    def roll(expr, crit=False): seen.append((expr, crit)); return n
    f.roll = roll; return seen

