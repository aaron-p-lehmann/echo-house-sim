"""Brass peryton vs the level-2 party in the Foyer. Plain Python 3, stdlib only.
python3 peryton.py scenario.json --fights 2000      batch summary
python3 peryton.py scenario.json --seed 7 --log     one fight, blow by blow
Settings: defaults below; a scenario JSON overrides any of them ("peryton", "party", "tactics")."""
import contextvars, json, random, re, sys, statistics as st
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import statblock, house
SB = statblock.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "monsters", "brass_peryton.json"))

PERYTON = dict(  # numbers from lib/monsters/brass_peryton.json (the stat block); the rest is sim behavior
    hp=SB["hp"], ac=SB["ac"], dex=statblock.mod(SB["abilities"]["dex"]), atk=statblock.attack(SB, "Gore")["to_hit"],
    gore=statblock.attack(SB, "Gore")["damage"], talons=statblock.attack(SB, "Talons")["damage"],
    dive="1d8", dive_ok=True, resist_nonmagical=True, heat_metal=None, plumage="1d8", plumage_rounds=2,
    plumage_recharge=5, legendary=1, str_check=statblock.mod(SB["abilities"]["str"]), wis=statblock.mod(SB["abilities"]["wis"]), init=statblock.mod(SB["abilities"]["dex"]),
    breath="3d6", breath_dc=12, breath_recharge=5, breath_cone_max=3,
    flee_at=0.5, flee_with_legendary=False, fall="1d6", target="screen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "party"))
from load import load_party, hit_dice


def _weapon(w):   # shared sheet weapon -> (bonus, damage, magical)
    return (f"+{w['hit']}", w["dmg"], bool(w.get("magic") or w.get("magic_weapon") or "+1" in w.get("name", "")))


def from_sheet(d):
    """A character from party/parties/party_lN.json in this sim's shape."""
    o = dict(hp=d["hp"], ac=d["ac"], init=d["init"], melee=_weapon(d["melee"]), ranged=_weapon(d["ranged"]),
             dex_save=d["saves"]["dex"], con=d["saves"]["con"], ath=d["athletics"])
    if "bonus_attack" in d: o["bonus"] = _weapon(d["bonus_attack"])
    if "ammo" in d["ranged"]: o["javelins"] = d["ranged"]["ammo"]
    for mine, theirs in (("ki", "ki"), ("slots", "slots"), ("free_smite", "free_smite"), ("loh", "lay_on_hands"),
                         ("bi", "bardic_inspiration"), ("sp", "sorcery_points")):
        if theirs in d: o[mine] = d[theirs]
    if "bane" in d.get("spells", []): o["bane_dc"] = d["spell_dc"]
    if "faerie_fire" in d.get("spells", []): o["ff_dc"] = d["spell_dc"]
    if "cure_wounds" in d.get("spells", []): o["heal_mod"] = d["spell_mod"]
    if "control_flames" in d.get("cantrips", []): o["control_flames"] = True
    return o


# This fight's departures from the shared sheets (Joseph, 2026-12-13: the sheets are correct otherwise).
PARTY_OVERRIDES = {
    "Nokka": dict(slots=0),   # both slots spent on Detect Magic before the fight
}
PARTY = {n: {**from_sheet(d), **PARTY_OVERRIDES.get(n, {})} for n, d in load_party(2).items() if n != "Fauna"}

TACTICS = dict(party=["Thun", "Blaze", "G'Norma", "Nokka", "Iver"], ready_reach=0.5, grappler=None,
               potions_each=1, heal_at=0.4, bane=True, faerie_fire=True, max_rounds=12, tower=True, upstairs_reach=True, retreat_at=0.25,
               tower_dc=12, tower_fall="2d6", tower_ready_reach=0.3, tower_shove=False,
               # how the players actually fight (Joseph, 2026-12-13); off = the original tactics
               booming_blade=False, blaze_javelins=False, gnorma_table=False,
               iver_snuff=False,   # Joseph, 2026-12-13: Iver's control flame snuffs the Searing Plumage (his action)
               start="foyer",     # "tower": the tower fight on its own, the peryton at full HP (Joseph, Dec 23: a Foyer fight and a tower fight)
               flee_to="tower",   # or a room id: "14-west" = it flies up into the large guest room instead (the real fight)
               barrier_tries=2)   # with flee_to a room: tries to leave the house this often first (Joseph, Dec 12: front door, then upstairs)

# Where each phase happens (lib/rooms, built from Joseph's map). The room decides how the fight goes:
# 20 ft or more of open air lets the peryton hover out of melee reach and dive; a warded room next door is a refuge.
PHASE_ROOM = dict(air="2", fallen="2", tower="5a")
def scene(rid):
    h = house.height(rid)
    return dict(room=rid, name=house.room(rid)["name"], height=h, airborne=h >= 20,
                refuge=next((house.room(e)["name"] for e in sorted(house.exits(rid, indoor=True)) if house.warded(e)), None))

RNG = contextvars.ContextVar("rng", default=random)   # each run sets its own Random, so runs can share a process

def roll(expr, crit=False):
    total = 0
    for sign, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
        v = (sum(RNG.get().randint(1, int(d)) for _ in range(int(n or 1) * (2 if crit else 1))) if d else int(k))
        total += -v if sign == "-" else v
    return total
def d20(adv=0):
    a, b = RNG.get().randint(1, 20), RNG.get().randint(1, 20)
    return max(a, b) if adv > 0 else min(a, b) if adv < 0 else a

class PC:
    def __init__(s, name, d, potions):
        s.name, s.d = name, d
        s.hp = s.max = d["hp"]; s.ac = d["ac"]
        s.res = {k: d.get(k, 0) for k in ("slots", "ki", "loh", "bi", "free_smite", "javelins", "sp")}
        s.res["potion"] = potions; s.start = dict(s.res)
        s.saves = [0, 0]; s.dead = False; s.away = False; s.conc = None; s.has_bi = False; s.ready = False
    up = property(lambda s: s.hp > 0)

class Fight:
    def __init__(s, cfg, log=False):
        s.p = {**PERYTON, **cfg.get("peryton", {})}; s.t = {**TACTICS, **cfg.get("tactics", {})}
        pd = {k: {**PARTY[k], **cfg.get("party", {}).get(k, {})} for k in s.t["party"]}
        s.pcs = [PC(n, d, s.t["potions_each"]) for n, d in pd.items()]
        s.hp = s.p["hp"]; s.phase = "air"; s.grappled_by = None; s.bane = s.ff = False
        s.melee_turns = s.climb_turns = s.shoves = s.shoved = 0
        s.plumage_ready = True; s.plumage_left = 0
        s.breath_ready = bool(s.p["breath"]); s.legendary = s.p["legendary"]; s.logon = log; s.lines = []
        s.round = 0; s.result = None; s.dmg_by = {}; s.melee_on_it = set(); s.p_turns = 0
        s.bb_mark = s.laugh = s.mocked = False
        s.barrier_left = s.t["barrier_tries"]
    def log(s, *a):
        if s.logon: s.lines.append(" ".join(str(x) for x in a))
    def up(s): return [c for c in s.pcs if c.up and not c.away]
    def here(s): return scene(s.t["flee_to"] if s.phase == "room" else PHASE_ROOM[s.phase])
    def perch(s): return s.here()["height"] // 10   # the tower's top floor

    # ---------- damage ----------
    def hurt_peryton(s, who, n, magical):
        if s.p["resist_nonmagical"] and not magical: n //= 2
        s.hp -= n; s.dmg_by[who] = s.dmg_by.get(who, 0) + n
        s.log(f"   {who} deals {n} -> peryton {max(s.hp, 0)}/{s.p['hp']}")
        if s.hp <= 0 and not s.result: s.result = "win"
        if s.laugh and n > 0 and d20(1) + s.p["wis"] >= s.gnorma_dc(): s.end_laugh("the pain snaps it out of the laughter")
    def hurt_pc(s, c, n, src):
        if not c.up:
            c.saves[1] += 1; s.log(f"   {c.name} (down) hit by {src}: failed death save"); s.check_dead(c); return
        c.hp -= n; s.log(f"   {c.name} takes {n} from {src} -> {max(c.hp, 0)}/{c.max}")
        if c.hp <= 0:
            if -c.hp >= c.max: c.dead = True; s.log(f"   {c.name} DIES (massive damage)")
            c.hp = 0; s.drop_conc(c)
            if s.grappled_by is c: s.grappled_by = None
            s.log(f"   {c.name} drops")
        elif c.conc and d20() + c.d["con"] < max(10, n // 2): s.drop_conc(c)
    def drop_conc(s, c):
        if c.conc == "bane": s.bane = False
        if c.conc == "ff": s.ff = False
        if c.conc == "laugh": s.laugh = False
        if c.conc: s.log(f"   {c.name} loses {c.conc}")
        c.conc = None
    def check_dead(s, c):
        if c.saves[1] >= 3: c.dead = True; s.log(f"   {c.name} DIES")
    def heal(s, c, n, src):
        if c.dead: return
        if c.hp == 0: c.saves = [0, 0]
        c.hp = min(c.max, c.hp + n); s.log(f"   {src} heals {c.name} {n} -> {c.hp}/{c.max}")

    # ---------- the peryton ----------
    def p_attack(s, c, bonus_dice=None):
        adv = 0
        hit_any = False
        for i, (name, dmg) in enumerate((("gore", s.p["gore"]), ("talons", s.p["talons"]))):
            if not c.up: break
            r = d20(-1 if s.mocked else adv); crit = r == 20; s.mocked = False
            tot = r + s.p["atk"] - (roll("1d4") if s.bane else 0)
            if crit or tot >= c.ac:
                n = roll(dmg, crit) + (roll(s.p["plumage"], crit) if s.p["plumage"] and s.plumage_left else 0)
                if bonus_dice and not hit_any: n += roll(bonus_dice, crit)
                hit_any = True
                s.hurt_pc(c, n, name)
                if name == "talons" and s.p["heat_metal"] and c.up:
                    s.hurt_pc(c, roll(s.p["heat_metal"]), "heat metal")
            else: s.log(f"   {name} misses {c.name}")
    def pick_target(s):
        up = s.up()
        if s.p["target"] == "screen":   # Joseph: Nokka on its first turn, then the melee characters attacking it
            nokka = [c for c in up if c.name == "Nokka"]
            screen = [c for c in up if c.name in s.melee_on_it]
            if nokka and (s.p_turns == 1 or not screen): return nokka[0]   # *Nokka is also the fallback
            return min(screen or up, key=lambda c: (c.ac, c.hp))
        if s.p["target"] == "random": return RNG.get().choice(up)
        if s.p["target"] == "lowest_ac": return min(up, key=lambda c: (c.ac, c.hp))
        return min(up, key=lambda c: (c.hp, c.ac))
    def peryton_turn(s):
        s.legendary = s.p["legendary"]
        if s.p["plumage"]:
            if not s.plumage_ready and not s.plumage_left and RNG.get().randint(1, 6) >= s.p["plumage_recharge"]:
                s.plumage_ready = True
            if s.plumage_ready and not s.plumage_left:
                s.plumage_ready = False; s.plumage_left = s.p["plumage_rounds"]; s.log("  peryton's plumage glows red-hot (bonus action)")
        s.p_turns += 1
        if s.laugh:   # Tasha's Hideous Laughter: prone and incapacitated; saves at the end of its turn
            s.log("  peryton lies on the floor, cackling")
            s.legendary = 0
            if d20() + s.p["wis"] >= s.gnorma_dc(): s.end_laugh("it stops laughing")
        else:
            s.p_turn()
            if s.bb_mark and not s.result and s.here()["airborne"]:   # it moved willingly: Booming Blade thunder
                s.bb_mark = False; s.hurt_peryton("Thun (Booming Blade)", roll("1d8"), True)
        s.melee_on_it = set()
        if s.plumage_left: s.plumage_left -= 1
    def magic_healer(s):   # someone still standing who can heal with Lay on Hands or a spell slot
        return any((a.name == "Blaze" and a.res["loh"]) or (a.name in ("G'Norma", "Nokka") and a.res["slots"]) for a in s.up())
    def gnorma_dc(s):
        return next((c.d.get("spell_dc", 13) for c in s.pcs if c.name == "G'Norma"), 13)
    def end_laugh(s, why):
        s.laugh = False; s.log(f"   {why}")
        for c in s.pcs:
            if c.conc == "laugh": c.conc = None
    def p_turn(s):
        if s.p["breath"] and not s.breath_ready and RNG.get().randint(1, 6) >= s.p["breath_recharge"]:
            s.breath_ready = True
        if s.phase == "fallen":
            g = s.grappled_by
            if g and g.up:
                theirs = d20() + max(g.d["ath"], 0)
                mine = d20() + s.p["str_check"]
                burn = s.p["heat_metal"] or (s.p["plumage"] if s.plumage_left else None)
                if burn: s.hurt_pc(g, roll(burn), "red-hot brass (grappling)")
                if mine > theirs and s.result is None:
                    s.log("  peryton breaks the grapple and flees toward the tower"); s.result = "escaped"
                else: s.log("  peryton strains against the grapple and fails")
                return
            if s.t["flee_to"] != "tower":
                if s.barrier_left: s.flee(); return
                s.log(f"  peryton gives up on getting out and flies up into the {scene(s.t['flee_to'])['name']}"); s.result = "escaped"; return
            s.log("  peryton takes off and flees toward the tower"); s.result = "escaped"; return
        if s.hp <= s.p["hp"] * s.p["flee_at"] and s.phase == "air":
            if s.t["flee_to"] == "tower" or s.barrier_left: s.flee(); return
            s.log(f"  peryton flees up through the second-floor hall into the {scene(s.t['flee_to'])['name']}"); s.result = "escaped"; return
        if s.hp <= s.p["hp"] * s.p["flee_at"] and s.phase == "room" and not s.cornered():
            s.log("  peryton slips past the party and flees deeper into the house"); s.result = "escaped"; return
        if s.breath_ready and len(s.up()) >= 2:
            s.breath_ready = False
            k = min(len(s.up()), RNG.get().randint(2, 2 if s.phase == "tower" else s.p["breath_cone_max"]))
            s.log(f"  peryton breathes fire on {k}")
            for c in RNG.get().sample(s.up(), k):
                r = d20() + c.d["dex_save"] - 0
                if r < s.p["breath_dc"] and c.has_bi and r + roll("1d6") >= s.p["breath_dc"]: c.has_bi = False; r = 99
                n = roll(s.p["breath"]); s.hurt_pc(c, n if r < s.p["breath_dc"] else n // 2, "fire breath")
            return
        if s.phase == "tower" and s.t["tower_shove"] and s.shove(): return
        c = s.pick_target()
        s.log(f"  peryton dives at {c.name}")
        for r in s.pcs:   # readied melee attacks as it dives into reach
            reach = s.t["tower_ready_reach"] if s.phase == "tower" else s.t["ready_reach"]
            if r.up and r.ready and (r is c or RNG.get().random() < reach):
                r.ready = False; s.log(f"   {r.name}'s readied attack:"); s.pc_attack(r, r.d["melee"], smite=True)
                if s.result: return
        if not s.here()["airborne"]: s.log(f"  peryton attacks {c.name}"); s.p_attack(c); return
        s.p_attack(c, s.p["dive"] if s.p["dive_ok"] else None)
        s.log("  peryton flies back up out of reach")
    def cornered(s):
        """It can't leave the house (Joseph, 2026-12-13), so outdoor doors are no way out; the indoor ones are
        blocked while Thun or Blaze stands in the room."""
        ways = house.exits(s.t["flee_to"], indoor=True)
        return not ways or any(c.name in ("Thun", "Blaze") for c in s.up())
    def shove(s):
        """Variant: a melee character who has reached its perch (4th floor) gets shoved into the open shaft
        (contested: its Athletics vs their Athletics or Acrobatics; a 30-ft fall, 3d6, unless Iver casts Feather Fall)."""
        top = [c for c in s.up() if c.name in ("Thun", "Blaze") and c.floor == s.perch()]
        if not top: return False
        c = min(top, key=lambda c: max(c.d["ath"], c.d["dex_save"]))
        s.log(f"  peryton tries to shove {c.name} off the stairs"); s.shoves += 1
        if d20() + s.p["str_check"] <= d20() + max(c.d["ath"], c.d["dex_save"]): s.log("   it holds on"); return True
        c.floor = 1; c.ready = False; s.shoved += 1
        if not s.feather_fall(): s.hurt_pc(c, roll(f"{s.perch() - 1}d6"), "the fall")
        return True
    def feather_fall(s):
        it = next((x for x in s.up() if x.name == "Iver" and (x.res["slots"] or x.res["sp"] >= 2)), None)
        if not it: return False
        if it.res["slots"]: it.res["slots"] -= 1
        else: it.res["sp"] -= 2
        s.log("   Iver casts Feather Fall"); return True
    def flee(s):
        s.phase = "fallen"
        if s.t["flee_to"] != "tower":   # it can't leave the house: the barrier ends its turn and drops it prone, unhurt (Joseph)
            s.barrier_left -= 1; s.log("  peryton tries to leave the house; the barrier rings like a bell and knocks it to the floor, prone"); return
        n = roll(s.p["fall"]) if s.p["fall"] else 0
        s.log("  peryton flees south and slams into the Parlor ward; it falls prone in the doorway")
        if n: s.hurt_peryton("fall", n, False)
    def end_of_turn(s, who):  # legendary Dash
        if s.result or s.phase != "air" or s.legendary <= 0: return
        if s.p["flee_with_legendary"] and s.hp <= s.p["hp"] * s.p["flee_at"]:
            s.legendary -= 1; s.log(f"  (legendary Dash after {who.name}'s turn)"); s.flee()

    # ---------- the party ----------
    def pc_attack(s, c, weapon, smite=False, adv=0):
        bonus, dmg, magical = weapon
        if weapon in (c.d["melee"], c.d.get("bonus")): s.melee_on_it.add(c.name)
        melee = weapon in (c.d["melee"], c.d.get("bonus"))
        if s.laugh: adv = 1 if melee else -1   # prone
        if s.ff: adv = max(adv, 0) + 1 if adv >= 0 else 0
        ac = s.p["ac"] - (s.p["dex"] if s.phase == "fallen" else 0)
        r = d20(adv); crit = r == 20; tot = r + int(bonus)
        if not crit and tot < ac and c.has_bi and tot + 6 >= ac:
            c.has_bi = False; tot += roll("1d6")
        if not (crit or tot >= ac): s.log(f"   {c.name} misses"); return False
        s.hurt_peryton(c.name, roll(dmg, crit), magical)
        if c.name == "Thun" and weapon is c.d["melee"] and s.t["booming_blade"]: s.bb_mark = True
        if smite and c.name == "Blaze" and not s.result:
            if c.res["free_smite"]: c.res["free_smite"] -= 1; s.hurt_peryton("Blaze (smite)", roll("2d8", crit), True)
            elif c.res["slots"]: c.res["slots"] -= 1; s.hurt_peryton("Blaze (smite)", roll("2d8", crit), True)
        return True
    def shoot(s, c):
        if c.name == "G'Norma" and s.t["gnorma_table"] and (s.laugh or RNG.get().random() < 0.5):
            s.log("   G'Norma: Vicious Mockery")
            if d20() + s.p["wis"] < c.d["bane_dc"]: s.mocked = True; s.hurt_peryton("G'Norma", roll("1d4"), True)
            return
        if c.name == "Iver" and (c.res["slots"] or c.res["sp"] >= 2):
            if c.res["slots"]: c.res["slots"] -= 1
            else: c.res["sp"] -= 2   # Flexible Casting: 2 sorcery points -> a 1st-level slot
            s.log(f"   Iver: Magic Missile"); s.hurt_peryton("Iver", roll("3d4+3"), True); return True
        return s.pc_attack(c, c.d["ranged"])
    def pc_turn(s, c):
        if c.dead or c.away: return
        if not c.up:
            r = d20()
            if r == 20: c.hp = 1; c.saves = [0, 0]; s.log(f"  {c.name} rolls a 20 and gets up"); return
            if r == 1: c.saves[1] += 2
            elif r < 10: c.saves[1] += 1
            else: c.saves[0] += 1
            s.check_dead(c)
            if c.saves[0] >= 3: c.saves = [0, 0]; c.dead = False
            return
        c.ready = False
        if c.name == "Thun": s.bb_mark = False   # Booming Blade lasts until the start of his next turn
        down = [a for a in s.pcs if not a.up and not a.dead and not a.away]
        # healing: magic before potions, since slots and Lay on Hands come back after a long rest (Joseph, 2026-12-13)
        hurt = (down or sorted((a for a in s.up() if a.hp <= a.max * s.t["heal_at"]), key=lambda a: a.hp / a.max))[:1]
        if hurt and c.name == "Blaze" and c.res["loh"]:   # Lay on Hands takes his action
            tgt = hurt[0]; n = min(c.res["loh"], tgt.max - tgt.hp if tgt.up else 5); c.res["loh"] -= n; s.heal(tgt, n, "Lay on Hands"); return
        if hurt and c.name in ("G'Norma", "Nokka") and c.res["slots"]:
            c.res["slots"] -= 1; s.heal(hurt[0], roll("1d8") + c.d["heal_mod"], f"{c.name} (Cure Wounds)"); return
        if down and c.res["potion"] and not s.magic_healer():
            c.res["potion"] -= 1; s.heal(down[0], roll("2d4+2"), f"{c.name}'s potion"); return
        if c.hp <= c.max * s.t["heal_at"] and c.res["potion"] and s.phase in ("air", "tower", "room") and not s.magic_healer():
            c.res["potion"] -= 1; s.heal(c, roll("2d4+2"), "potion"); return
        if s.phase == "air" and s.t["retreat_at"] and c.hp <= c.max * s.t["retreat_at"] and not c.res["potion"] and s.here()["refuge"]:
            c.away = True; s.drop_conc(c); s.log(f"  {c.name} retreats into the {s.here()['refuge']}"); return   # rejoins for the tower
        # buffs
        if c.name == "G'Norma":
            if s.t["gnorma_table"] and not s.laugh and not c.conc and c.res["slots"] >= 2 and s.phase in ("air", "tower", "room"):
                c.res["slots"] -= 1
                if d20() + s.p["wis"] < c.d["bane_dc"]:
                    s.laugh = True; c.conc = "laugh"; s.log("  G'Norma: Tasha's Hideous Laughter, it collapses laughing")
                    # no fall damage: it hovers within reach of the stair, under 10 ft up (Joseph, Dec 12)
                else: s.log("  G'Norma: Tasha's Hideous Laughter fails")
                return
            if s.t["bane"] and not s.t["gnorma_table"] and not s.bane and c.res["slots"] >= 2 and s.phase in ("air", "tower", "room"):
                c.res["slots"] -= 1
                if d20() + 0 < c.d["bane_dc"]: s.bane = True; c.conc = "bane"; s.log("  G'Norma: Bane takes hold")
                else: s.log("  G'Norma: Bane fails")
                return
            if c.res["bi"]:
                tgt = next((a for a in s.up() if a is not c and not a.has_bi), None)
                if tgt: c.res["bi"] -= 1; tgt.has_bi = True
        if c.name == "Nokka" and s.t["faerie_fire"] and not s.ff and c.res["slots"] >= 2 and s.phase in ("air", "tower", "room"):
            c.res["slots"] -= 1
            if d20() + s.p["dex"] < c.d["ff_dc"]: s.ff = True; c.conc = "ff"; s.log("  Nokka: Faerie Fire outlines it")
            else: s.log("  Nokka: Faerie Fire misses")
            return
        if c.name == "Iver" and s.t["iver_snuff"] and c.d.get("control_flames") and s.plumage_left:
            s.plumage_left = 0; s.log("  Iver: control flame snuffs the searing plumage"); return
        if s.phase == "tower": s.tower_pc(c); return
        if s.phase == "room":   # cornered in a 10-ft room: everyone can reach it
            if c.name == "Blaze" and s.t["blaze_javelins"] and c.res["javelins"] and not s.laugh:
                c.res["javelins"] -= 1; s.log("  Blaze throws a javelin"); s.pc_attack(c, c.d["ranged"]); return
            if c.name in ("Thun", "Blaze"): s.log(f"  {c.name} attacks it"); s.strike(c); return
            s.log(f"  {c.name} shoots"); s.shoot(c); return
        if s.phase == "fallen":
            g = s.t["grappler"]
            if c.name == g and s.grappled_by is None:
                theirs = d20() + s.p["str_check"]
                if d20() + c.d["ath"] >= theirs: s.grappled_by = c; s.log(f"  {c.name} grapples the fallen peryton")
                else: s.log(f"  {c.name} fails to grapple it")
                return
            if s.grappled_by is c: return   # holding on
            melee = c.name in ("Thun", "Blaze")
            s.log(f"  {c.name} attacks the fallen peryton")
            if melee: s.strike(c, adv=1)
            else: s.shoot(c)   # they step adjacent: prone adv and point-blank disadv cancel
            return
        # the peryton is in the air, up at the second story
        if c.name == "Blaze" and s.t["blaze_javelins"] and c.res["javelins"] and not s.laugh:
            c.res["javelins"] -= 1; s.log("  Blaze throws a javelin"); s.pc_attack(c, c.d["ranged"]); return
        if c.name in ("Thun", "Blaze"):
            if not s.t["upstairs_reach"]:
                c.ready = True; s.log(f"  {c.name} readies an attack"); return
            s.log(f"  {c.name} runs up the curved stair and attacks it")   # Joseph: reachable on the second story
            s.strike(c); return
        s.log(f"  {c.name} shoots"); s.shoot(c)

    def tower_pc(s, c):
        """The tower: a 4x4 open shaft four stories high. The peryton perches at the top between dives.
        Melee characters climb the stairs (one floor per move, two with a Dash); ranged ones shoot from below."""
        def step():
            c.floor += 1
            if c.floor == 3 and not c.checked:
                c.checked = True
                if d20() + c.d["ath"] < s.t["tower_dc"]:
                    s.log(f"  {c.name} is pushed off the stairs"); c.floor = 1
                    if s.feather_fall(): return False
                    s.hurt_pc(c, roll(s.t["tower_fall"]), "the fall"); return False
            return True
        if c.name == "Blaze" and s.t["blaze_javelins"] and c.res["javelins"] and c.floor < 4:
            c.res["javelins"] -= 1; s.log("  Blaze throws a javelin up the shaft"); s.pc_attack(c, c.d["ranged"]); return
        if c.name not in ("Thun", "Blaze"):
            s.log(f"  {c.name} shoots up the shaft"); s.shoot(c); return
        s.melee_turns += 1
        top = s.perch()
        if c.floor < top:
            s.climb_turns += 1
            if not step(): return
            if c.floor < top:
                step(); s.log(f"  {c.name} dashes up the stairs to floor {c.floor}")
                if c.floor < top: c.ready = True
                return
        s.log(f"  {c.name} attacks it on its perch")
        s.strike(c)
    def strike(s, c, adv=0):   # a melee turn: Blaze smites on a hit; Thun adds his Martial Arts strike and Flurry
        s.pc_attack(c, c.d["melee"], smite=True, adv=adv)
        if c.name == "Thun" and not s.result:
            if c.res["ki"]: c.res["ki"] -= 1; s.pc_attack(c, c.d["bonus"], adv=adv)
            if not s.result: s.pc_attack(c, c.d["bonus"], adv=adv)

    def tower_start(s):   # everyone still standing starts at the bottom of the shaft; downed characters stay behind
        for c in s.pcs: c.away = not c.up; c.floor = 1; c.checked = False; c.ready = False
    def tower_run(s, order):
        s.foyer_rounds, s.foyer_res = s.round, s.resources()
        s.tower_start()
        s.melee_turns = s.climb_turns = s.shoves = s.shoved = 0
        s.phase, s.result, s.round = "tower", None, 0
        s.log("== The tower (downed characters stay behind in the Foyer)")
        s.loop(order)
    def room_run(s, order):   # it fled into a room off the hall and the party follows it in
        s.foyer_rounds, s.foyer_res = s.round, s.resources()
        for c in s.pcs: c.away = not c.up; c.ready = False
        s.phase, s.result, s.round = "room", None, 0
        s.log(f"== The {s.here()['name']} (downed characters stay behind in the Foyer)")
        s.loop(order)

    def run(s):
        order = [(d20() + c.d["init"], c) for c in s.pcs] + [(d20() + s.p["init"], None)]
        order.sort(key=lambda x: -x[0])
        s.foyer_rounds = None
        if s.t["start"] == "tower":   # the tower fight on its own: it perches at the top from the start
            s.tower_start(); s.phase = "tower"; s.log("== The tower")
            s.loop(order); s.foyer_result = s.result; return s
        s.loop(order); s.foyer_result = s.result
        if s.result == "escaped" and s.t["flee_to"] != "tower": s.room_run(order)
        elif s.result == "escaped" and s.t["tower"]: s.tower_run(order)
        return s
    def loop(s, order):
        while s.result is None:
            s.round += 1
            if s.round > s.t["max_rounds"]: s.result = "timeout"; break
            s.log(f"-- Round {s.round}")
            for _, c in order:
                if s.result: break
                if c is None: s.log(" Peryton"); s.peryton_turn()
                else:
                    s.log(f" {c.name}"); s.pc_turn(c); s.end_of_turn(c)
                if not s.up() and s.result is None: s.result = "loss"

    def resources(s):
        lost = sum(c.max - c.hp for c in s.pcs) / sum(c.max for c in s.pcs)
        w = dict(slots=1, ki=1, loh=0.2, bi=1, free_smite=1, potion=1, sp=0.5)
        tot = sum(c.start[k] * w[k] for c in s.pcs for k in w)
        spent = sum((c.start[k] - c.res[k]) * w[k] for c in s.pcs for k in w)
        return lost, spent / tot if tot else 0

def batch(cfg, n, seed=1):
    RNG.set(random.Random(seed)); out = []
    for _ in range(n):
        f = Fight(cfg).run(); hp, ex = f.resources()
        cat = {k: (sum(c.start[k] - c.res[k] for c in f.pcs), sum(c.start[k] for c in f.pcs))
               for k in ("slots", "ki", "loh", "bi", "free_smite", "potion", "sp")}
        tw = f.foyer_rounds is not None
        out.append(dict(result=f.foyer_result, rounds=f.foyer_rounds if tw else f.round,
                        tower=f.result if tw else None, t_rounds=f.round if tw else 0,
                        foyer_combo=sum(f.foyer_res) / 2 if tw else (hp + ex) / 2, hp=hp, ex=ex, combo=(hp + ex) / 2, cat=cat,
                        drops=sum(1 for c in f.pcs if c.hp == 0 or c.dead), dead=sum(c.dead for c in f.pcs)))
    w = [o for o in out if o["result"] in ("win", "escaped")]   # fleeing counts as a party win
    pct = lambda xs: 100 * len(xs) / n
    m = lambda k: 100 * statistics_mean([o[k] for o in out])
    catpct = {k: 100 * sum(o["cat"][k][0] for o in out) / max(1, sum(o["cat"][k][1] for o in out))
              for k in out[0]["cat"]}
    return dict(n=n, win=pct(w), killed=pct([o for o in out if o["result"] == "win"]),
                fled=pct([o for o in out if o["result"] == "escaped"]),
                loss=pct([o for o in out if o["result"] in ("loss", "timeout")]),
                win_3_6=pct([o for o in w if 3 <= o["rounds"] <= 6]),
                win_half=pct([o for o in w if o["combo"] >= 0.5]),
                target=pct([o for o in w if 3 <= o["rounds"] <= 6 and o["combo"] >= 0.5]),
                rounds=statistics_mean([o["rounds"] for o in w]),
                combo=m("combo"), hp_lost=m("hp"), spent=m("ex"),
                **{"used_" + k: v for k, v in catpct.items()},
                foyer_combo=m("foyer_combo"),
                t_kill=pct([o for o in out if o["tower"] == "win"]),
                t_loss=pct([o for o in out if o["tower"] in ("loss", "timeout")]),
                t_rounds=statistics_mean([o["t_rounds"] for o in out if o["tower"]]),
                drop=pct([o for o in out if o["drops"]]), death=pct([o for o in out if o["dead"]]))
def one_fight(cfg, seed=1):
    # one fight, blow by blow -> {"result", "round", "hp_lost", "spent", "log"}
    RNG.set(random.Random(seed)); f = Fight(cfg, log=True).run(); hp, ex = f.resources()
    return dict(result=f.result, round=f.round, hp_lost=hp, spent=ex, log=f.lines)
def statistics_mean(xs): return st.mean(xs) if xs else 0

if __name__ == "__main__":
    args = sys.argv[1:]; cfg = json.load(open(args[0])) if args and args[0].endswith(".json") else {}
    if "--log" in args:
        r = one_fight(cfg, int(args[args.index("--seed") + 1]) if "--seed" in args else 1); print("\n".join(r["log"]))
        print(f"Result: {'fled (party win)' if r['result'] == 'escaped' else r['result']} in round {r['round']}; party HP lost {r['hp_lost']:.0%}, expendables spent {r['spent']:.0%}")
    else:
        n = int(args[args.index("--fights") + 1]) if "--fights" in args else 2000
        print(json.dumps(batch(cfg, n), indent=1))
