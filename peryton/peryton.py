"""Brass peryton vs the level-2 party in the Foyer. Plain Python 3, stdlib only.
python3 peryton.py scenario.json --fights 2000      batch summary
python3 peryton.py scenario.json --seed 7 --log     one fight, blow by blow
Settings: defaults below; a scenario JSON overrides any of them ("peryton", "party", "tactics")."""

import contextvars
import json
import random
import re
import sys
import statistics as st
import os
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))
import statblock
import house

SB = statblock.load(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "lib", "monsters", "brass_peryton.json"
    )
)

# numbers from lib/monsters/brass_peryton.json (the stat block); the rest is sim behavior
PERYTON = {
    "hp": SB["hp"],
    "ac": SB["ac"],
    "dex": statblock.mod(SB["abilities"]["dex"]),
    "atk": statblock.attack(SB, "Gore")["to_hit"],
    "gore": statblock.attack(SB, "Gore")["damage"],
    "talons": statblock.attack(SB, "Talons")["damage"],
    "dive": "1d8",
    "dive_ok": True,
    "resist_nonmagical": True,
    "heat_metal": None,
    "plumage": "1d8",
    "plumage_rounds": 2,
    "plumage_recharge": 5,
    "legendary": 1,
    "str_check": statblock.mod(SB["abilities"]["str"]),
    "wis": statblock.mod(SB["abilities"]["wis"]),
    "init": statblock.mod(SB["abilities"]["dex"]),
    "breath": "3d6",
    "breath_dc": 12,
    "breath_recharge": 5,
    "breath_cone_max": 3,
    "flee_at": 0.5,
    "flee_with_legendary": False,
    "fall": "1d6",
    "target": "screen",
}
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "party"))
from load import load_party


def _weapon(w):  # shared sheet weapon -> (bonus, damage, magical)
    return (
        f"+{w['hit']}",
        w["dmg"],
        bool(w.get("magic") or w.get("magic_weapon") or "+1" in w.get("name", "")),
    )


def from_sheet(d):
    """A character from party/parties/party_lN.json in this sim's shape."""
    o = {
        "hp": d["hp"],
        "ac": d["ac"],
        "init": d["init"],
        "melee": _weapon(d["melee"]),
        "ranged": _weapon(d["ranged"]),
        "dex_save": d["saves"]["dex"],
        "con": d["saves"]["con"],
        "ath": d["athletics"],
    }
    if "bonus_attack" in d:
        o["bonus"] = _weapon(d["bonus_attack"])
    if "ammo" in d["ranged"]:
        o["javelins"] = d["ranged"]["ammo"]
    for mine, theirs in (
        ("ki", "ki"),
        ("slots", "slots"),
        ("free_smite", "free_smite"),
        ("loh", "lay_on_hands"),
        ("bi", "bardic_inspiration"),
        ("sp", "sorcery_points"),
    ):
        if theirs in d: o[mine] = d[theirs]  # noqa: E701  # pylint: disable=multiple-statements
    if "bane" in d.get("spells", []):
        o["bane_dc"] = d["spell_dc"]
    if "faerie_fire" in d.get("spells", []):
        o["ff_dc"] = d["spell_dc"]
    if "cure_wounds" in d.get("spells", []):
        o["heal_mod"] = d["spell_mod"]
    if "control_flames" in d.get("cantrips", []):
        o["control_flames"] = True
    return o


# This fight's departures from the shared sheets (Joseph, 2026-12-13: the sheets are correct
# otherwise).
PARTY_OVERRIDES = {
    "Nokka": {"slots": 0},  # both slots spent on Detect Magic before the fight
}
PARTY = {
    n: {**from_sheet(d), **PARTY_OVERRIDES.get(n, {})}
    for n, d in load_party(2).items()
    if n != "Fauna"
}

TACTICS = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "ready_reach": 0.5,
    "grappler": None,
    "potions_each": 1,
    "heal_at": 0.4,
    "bane": True,
    "faerie_fire": True,
    "max_rounds": 12,
    "tower": True,
    "upstairs_reach": True,
    "retreat_at": 0.25,
    "tower_dc": 12,
    "tower_fall": "2d6",
    "tower_ready_reach": 0.3,
    "tower_shove": False,
    # how the players actually fight (Joseph, 2026-12-13); off = the original tactics
    "booming_blade": False,
    "blaze_javelins": False,
    "gnorma_table": False,
    # Joseph, 2026-12-13: Iver's control flame snuffs the Searing Plumage (his action)
    "iver_snuff": False,
    # "tower": the tower fight on its own, the peryton at full HP (Joseph, Dec 23: a
    # Foyer fight and a tower fight)
    "start": "foyer",
    # or a room id: "14-west" = it flies up into the large guest room instead (the real
    # fight)
    "flee_to": "tower",
    # with flee_to a room: tries to leave the house this often first (Joseph, Dec 12:
    # front door, then upstairs)
    "barrier_tries": 2,
}

# Where each phase happens (lib/rooms, built from Joseph's map). The room decides how the fight
# goes: 20 ft or more of open air lets the peryton hover out of melee reach and dive; a warded room
# next door is a refuge.
PHASE_ROOM = {"air": "2", "fallen": "2", "tower": "5a"}


def scene(rid):
    h = house.height(rid)
    return {
        "room": rid,
        "name": house.room(rid)["name"],
        "height": h,
        "airborne": h >= 20,
        "refuge": next(
            (
                house.room(e)["name"]
                for e in sorted(house.exits(rid, indoor=True))
                if house.warded(e)
            ),
            None,
        ),
    }


# each run sets its own Random, so runs can share a process
RNG = contextvars.ContextVar("rng", default=random)


def roll(expr, crit=False):
    total = 0
    for sign, n, d, k in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
        v = (
            sum(RNG.get().randint(1, int(d)) for _ in range(int(n or 1) * (2 if crit else 1)))
            if d
            else int(k)
        )
        total += -v if sign == "-" else v
    return total


def d20(adv=0):
    a, b = RNG.get().randint(1, 20), RNG.get().randint(1, 20)
    return max(a, b) if adv > 0 else min(a, b) if adv < 0 else a


class PC:
    """A party member in the peryton fight: their sheet, hit points, AC, resources (slots, ki,
    potions and the like) and death saves."""
    def __init__(self, name, d, potions):
        self.name, self.d = name, d
        self.hp = self.max = d["hp"]
        self.ac = d["ac"]
        self.res = {
            k: d.get(k, 0) for k in ("slots", "ki", "loh", "bi", "free_smite", "javelins", "sp")
        }
        self.res["potion"] = potions
        self.start = dict(self.res)
        self.saves = [0, 0]
        self.dead = False
        self.away = False
        self.conc = None
        self.has_bi = False
        self.ready = False

    up = property(lambda s: s.hp > 0)


class Fight:
    """One fight against the brass peryton; cfg overrides the default peryton, party and tactics
    settings, and log keeps a blow-by-blow record."""
    def __init__(self, cfg, log=False):
        self.p = {**PERYTON, **cfg.get("peryton", {})}
        self.t = {**TACTICS, **cfg.get("tactics", {})}
        # how the foyer part went, when it flees up the tower
        self.foyer_rounds, self.foyer_res, self.foyer_result = None, None, None
        pd = {k: {**PARTY[k], **cfg.get("party", {}).get(k, {})} for k in self.t["party"]}
        self.pcs = [PC(n, d, self.t["potions_each"]) for n, d in pd.items()]
        self.hp = self.p["hp"]
        self.phase = "air"
        self.grappled_by = None
        self.bane = self.ff = False
        self.melee_turns = self.climb_turns = self.shoves = self.shoved = 0
        self.plumage_ready = True
        self.plumage_left = 0
        self.breath_ready = bool(self.p["breath"])
        self.legendary = self.p["legendary"]
        self.logon = log
        self.lines = []
        self.round = 0
        self.result = None
        self.dmg_by = {}
        self.melee_on_it = set()
        self.p_turns = 0
        self.bb_mark = self.laugh = self.mocked = False
        self.barrier_left = self.t["barrier_tries"]

    def log(self, *a):
        if self.logon:
            self.lines.append(" ".join(str(x) for x in a))

    def up(self):
        return [c for c in self.pcs if c.up and not c.away]

    def here(self):
        return scene(self.t["flee_to"] if self.phase == "room" else PHASE_ROOM[self.phase])

    def perch(self):
        return self.here()["height"] // 10  # the tower's top floor

    # ---------- damage ----------
    def hurt_peryton(self, who, n, magical):
        if self.p["resist_nonmagical"] and not magical:
            n //= 2
        self.hp -= n
        self.dmg_by[who] = self.dmg_by.get(who, 0) + n
        self.log(f"   {who} deals {n} -> peryton {max(self.hp, 0)}/{self.p['hp']}")
        if self.hp <= 0 and not self.result:
            self.result = "win"
        if self.laugh and n > 0 and d20(1) + self.p["wis"] >= self.gnorma_dc():
            self.end_laugh("the pain snaps it out of the laughter")

    def hurt_pc(self, c, n, src):
        """Deal n damage from src to character c. A hit on a downed character is a failed death
        save; dropping to 0 ends their concentration and grapple, and a lighter hit may still break
        concentration."""
        if not c.up:
            c.saves[1] += 1
            self.log(f"   {c.name} (down) hit by {src}: failed death save")
            self.check_dead(c)
            return
        c.hp -= n
        self.log(f"   {c.name} takes {n} from {src} -> {max(c.hp, 0)}/{c.max}")
        if c.hp <= 0:
            if -c.hp >= c.max:
                c.dead = True
                self.log(f"   {c.name} DIES (massive damage)")
            c.hp = 0
            self.drop_conc(c)
            if self.grappled_by is c:
                self.grappled_by = None
            self.log(f"   {c.name} drops")
        elif c.conc and d20() + c.d["con"] < max(10, n // 2):
            self.drop_conc(c)

    def drop_conc(self, c):
        if c.conc == "bane": self.bane = False  # noqa: E701  # pylint: disable=multiple-statements
        if c.conc == "ff": self.ff = False  # noqa: E701  # pylint: disable=multiple-statements
        if c.conc == "laugh":
            self.laugh = False
        if c.conc:
            self.log(f"   {c.name} loses {c.conc}")
        c.conc = None

    def check_dead(self, c):
        if c.saves[1] >= 3:
            c.dead = True
            self.log(f"   {c.name} DIES")

    def heal(self, c, n, src):
        if c.dead: return  # noqa: E701  # pylint: disable=multiple-statements
        if c.hp == 0: c.saves = [0, 0]  # noqa: E701  # pylint: disable=multiple-statements
        c.hp = min(c.max, c.hp + n)
        self.log(f"   {src} heals {c.name} {n} -> {c.hp}/{c.max}")

    # ---------- the peryton ----------
    def p_attack(self, c, bonus_dice=None):
        """The peryton's gore and talons against character c. bonus_dice (its dive) add to the first
        hit, and red-hot plumage or Heat Metal add fire."""
        adv = 0
        hit_any = False
        for name, dmg in (("gore", self.p["gore"]), ("talons", self.p["talons"])):
            if not c.up: break  # noqa: E701  # pylint: disable=multiple-statements
            r = d20(-1 if self.mocked else adv)
            crit = r == 20
            self.mocked = False
            tot = r + self.p["atk"] - (roll("1d4") if self.bane else 0)
            if crit or tot >= c.ac:
                n = roll(dmg, crit) + (
                    roll(self.p["plumage"], crit) if self.p["plumage"] and self.plumage_left else 0
                )
                if bonus_dice and not hit_any:
                    n += roll(bonus_dice, crit)
                hit_any = True
                self.hurt_pc(c, n, name)
                if name == "talons" and self.p["heat_metal"] and c.up:
                    self.hurt_pc(c, roll(self.p["heat_metal"]), "heat metal")
            else:
                self.log(f"   {name} misses {c.name}")

    def pick_target(self):
        """Pick the character the peryton attacks, by the tactics' target setting: screen, random,
        lowest AC, or else lowest hit points."""
        up = self.up()
        # Joseph: Nokka on its first turn, then the melee characters attacking it
        if self.p["target"] == "screen":
            nokka = [c for c in up if c.name == "Nokka"]
            screen = [c for c in up if c.name in self.melee_on_it]
            # *Nokka is also the fallback
            if nokka and (self.p_turns == 1 or not screen):
                return nokka[0]
            return min(screen or up, key=lambda c: (c.ac, c.hp))
        if self.p["target"] == "random":
            return RNG.get().choice(up)
        if self.p["target"] == "lowest_ac":
            return min(up, key=lambda c: (c.ac, c.hp))
        return min(up, key=lambda c: (c.hp, c.ac))

    def peryton_turn(self):
        """The peryton's whole turn: recharge and light its plumage, then either lie laughing and
        try to save or act (p_turn), and take Booming Blade thunder if it moved."""
        self.legendary = self.p["legendary"]
        if self.p["plumage"]:
            if (
                not self.plumage_ready
                and not self.plumage_left
                and RNG.get().randint(1, 6) >= self.p["plumage_recharge"]
            ):
                self.plumage_ready = True
            if self.plumage_ready and not self.plumage_left:
                self.plumage_ready = False
                self.plumage_left = self.p["plumage_rounds"]
                self.log("  peryton's plumage glows red-hot (bonus action)")
        self.p_turns += 1
        # Tasha's Hideous Laughter: prone and incapacitated; saves at the end of its turn
        if self.laugh:
            self.log("  peryton lies on the floor, cackling")
            self.legendary = 0
            if d20() + self.p["wis"] >= self.gnorma_dc():
                self.end_laugh("it stops laughing")
        else:
            self.p_turn()
            # it moved willingly: Booming Blade thunder
            if self.bb_mark and not self.result and self.here()["airborne"]:
                self.bb_mark = False
                self.hurt_peryton("Thun (Booming Blade)", roll("1d8"), True)
        self.melee_on_it = set()
        if self.plumage_left:
            self.plumage_left -= 1

    # someone still standing who can heal with Lay on Hands or a spell slot
    def magic_healer(self):
        return any(
            (a.name == "Blaze" and a.res["loh"])
            or (a.name in ("G'Norma", "Nokka") and a.res["slots"])
            for a in self.up()
        )

    def gnorma_dc(self):
        return next((c.d.get("spell_dc", 13) for c in self.pcs if c.name == "G'Norma"), 13)

    def end_laugh(self, why):
        self.laugh = False
        self.log(f"   {why}")
        for c in self.pcs:
            if c.conc == "laugh": c.conc = None  # noqa: E701  # pylint: disable=multiple-statements

    def p_turn(self):
        """What the peryton does on its turn: struggle against a grapple, flee when hurt enough,
        breathe fire, shove someone off the tower stairs, or dive at a target."""
        if (
            self.p["breath"]
            and not self.breath_ready
            and RNG.get().randint(1, 6) >= self.p["breath_recharge"]
        ):
            self.breath_ready = True
        if self.phase == "fallen":
            g = self.grappled_by
            if g and g.up:
                theirs = d20() + max(g.d["ath"], 0)
                mine = d20() + self.p["str_check"]
                burn = self.p["heat_metal"] or (self.p["plumage"] if self.plumage_left else None)
                if burn:
                    self.hurt_pc(g, roll(burn), "red-hot brass (grappling)")
                if mine > theirs and self.result is None:
                    self.log("  peryton breaks the grapple and flees toward the tower")
                    self.result = "escaped"
                else:
                    self.log("  peryton strains against the grapple and fails")
                return
            if self.t["flee_to"] != "tower":
                if self.barrier_left:
                    self.flee()
                    return
                self.log(
                    "  peryton gives up on getting out and flies up into the"
                    f" {scene(self.t['flee_to'])['name']}"
                )
                self.result = "escaped"
                return
            self.log("  peryton takes off and flees toward the tower")
            self.result = "escaped"
            return
        if self.hp <= self.p["hp"] * self.p["flee_at"] and self.phase == "air":
            if self.t["flee_to"] == "tower" or self.barrier_left:
                self.flee()
                return
            self.log(
                "  peryton flees up through the second-floor hall into the"
                f" {scene(self.t['flee_to'])['name']}"
            )
            self.result = "escaped"
            return
        if (
            self.hp <= self.p["hp"] * self.p["flee_at"]
            and self.phase == "room"
            and not self.cornered()
        ):
            self.log("  peryton slips past the party and flees deeper into the house")
            self.result = "escaped"
            return
        if self.breath_ready and len(self.up()) >= 2:
            self.breath_ready = False
            k = min(
                len(self.up()),
                RNG.get().randint(2, 2 if self.phase == "tower" else self.p["breath_cone_max"]),
            )
            self.log(f"  peryton breathes fire on {k}")
            for c in RNG.get().sample(self.up(), k):
                r = d20() + c.d["dex_save"] - 0
                if r < self.p["breath_dc"] and c.has_bi and r + roll("1d6") >= self.p["breath_dc"]:
                    c.has_bi = False
                    r = 99
                n = roll(self.p["breath"])
                self.hurt_pc(c, n if r < self.p["breath_dc"] else n // 2, "fire breath")
            return
        if self.phase == "tower" and self.t["tower_shove"] and self.shove():
            return
        c = self.pick_target()
        self.log(f"  peryton dives at {c.name}")
        for r in self.pcs:  # readied melee attacks as it dives into reach
            reach = self.t["tower_ready_reach"] if self.phase == "tower" else self.t["ready_reach"]
            if r.up and r.ready and (r is c or RNG.get().random() < reach):
                r.ready = False
                self.log(f"   {r.name}'s readied attack:")
                self.pc_attack(r, r.d["melee"], smite=True)
                if self.result: return  # noqa: E701  # pylint: disable=multiple-statements
        if not self.here()["airborne"]:
            self.log(f"  peryton attacks {c.name}")
            self.p_attack(c)
            return
        self.p_attack(c, self.p["dive"] if self.p["dive_ok"] else None)
        self.log("  peryton flies back up out of reach")

    def cornered(self):
        """It can't leave the house (Joseph, 2026-12-13), so outdoor doors are no way out; the
        indoor ones are blocked while Thun or Blaze stands in the room."""
        ways = house.exits(self.t["flee_to"], indoor=True)
        return not ways or any(c.name in ("Thun", "Blaze") for c in self.up())

    def shove(self):
        """Variant: a melee character who has reached its perch (4th floor) gets shoved into the
        open shaft (contested: its Athletics vs their Athletics or Acrobatics; a 30-ft fall, 3d6,
        unless Iver casts Feather Fall).
        """
        top = [c for c in self.up() if c.name in ("Thun", "Blaze") and c.floor == self.perch()]
        if not top: return False  # noqa: E701  # pylint: disable=multiple-statements
        c = min(top, key=lambda c: max(c.d["ath"], c.d["dex_save"]))
        self.log(f"  peryton tries to shove {c.name} off the stairs")
        self.shoves += 1
        if d20() + self.p["str_check"] <= d20() + max(c.d["ath"], c.d["dex_save"]):
            self.log("   it holds on")
            return True
        c.floor = 1
        c.ready = False
        self.shoved += 1
        if not self.feather_fall():
            self.hurt_pc(c, roll(f"{self.perch() - 1}d6"), "the fall")
        return True

    def feather_fall(self):
        """Iver casts Feather Fall if standing with a slot or 2 sorcery points to spend -> True,
        else False."""
        it = next(
            (x for x in self.up() if x.name == "Iver" and (x.res["slots"] or x.res["sp"] >= 2)),
            None,
        )
        if not it: return False  # noqa: E701  # pylint: disable=multiple-statements
        if it.res["slots"]:
            it.res["slots"] -= 1
        else:
            it.res["sp"] -= 2
        self.log("   Iver casts Feather Fall")
        return True

    def flee(self):
        """The peryton flees: the house barrier knocks it prone to the floor, or, when fleeing to
        the tower, it slams into the Parlor ward and falls prone."""
        self.phase = "fallen"
        # it can't leave the house: the barrier ends its turn and drops it prone, unhurt (Joseph)
        if self.t["flee_to"] != "tower":
            self.barrier_left -= 1
            self.log(
                "  peryton tries to leave the house; the barrier rings like a bell and knocks it to"
                " the floor, prone"
            )
            return
        n = roll(self.p["fall"]) if self.p["fall"] else 0
        self.log(
            "  peryton flees south and slams into the Parlor ward; it falls prone in the doorway"
        )
        if n:
            self.hurt_peryton("fall", n, False)

    def end_of_turn(self, who):  # legendary Dash
        if self.result or self.phase != "air" or self.legendary <= 0:
            return
        if self.p["flee_with_legendary"] and self.hp <= self.p["hp"] * self.p["flee_at"]:
            self.legendary -= 1
            self.log(f"  (legendary Dash after {who.name}'s turn)")
            self.flee()

    # ---------- the party ----------
    def pc_attack(self, c, weapon, smite=False, adv=0):
        """Character c attacks the peryton with weapon (bonus, damage, magical), adding Bardic
        Inspiration to a near miss and Blaze's smite on a hit -> True if it hit."""
        bonus, dmg, magical = weapon
        if weapon in (c.d["melee"], c.d.get("bonus")):
            self.melee_on_it.add(c.name)
        melee = weapon in (c.d["melee"], c.d.get("bonus"))
        if self.laugh:
            adv = 1 if melee else -1  # prone
        if self.ff:
            adv = max(adv, 0) + 1 if adv >= 0 else 0
        ac = self.p["ac"] - (self.p["dex"] if self.phase == "fallen" else 0)
        r = d20(adv)
        crit = r == 20
        tot = r + int(bonus)
        if not crit and tot < ac and c.has_bi and tot + 6 >= ac:
            c.has_bi = False
            tot += roll("1d6")
        if not (crit or tot >= ac):
            self.log(f"   {c.name} misses")
            return False
        self.hurt_peryton(c.name, roll(dmg, crit), magical)
        if c.name == "Thun" and weapon is c.d["melee"] and self.t["booming_blade"]:
            self.bb_mark = True
        if smite and c.name == "Blaze" and not self.result:
            if c.res["free_smite"]:
                c.res["free_smite"] -= 1
                self.hurt_peryton("Blaze (smite)", roll("2d8", crit), True)
            elif c.res["slots"]:
                c.res["slots"] -= 1
                self.hurt_peryton("Blaze (smite)", roll("2d8", crit), True)
        return True

    def shoot(self, c):
        """Character c's ranged turn: G'Norma may use Vicious Mockery, Iver casts Magic Missile
        while a slot or sorcery points remain, and anyone else uses their ranged weapon."""
        if (
            c.name == "G'Norma"
            and self.t["gnorma_table"]
            and (self.laugh or RNG.get().random() < 0.5)
        ):
            self.log("   G'Norma: Vicious Mockery")
            if d20() + self.p["wis"] < c.d["bane_dc"]:
                self.mocked = True
                self.hurt_peryton("G'Norma", roll("1d4"), True)
            return None
        if c.name == "Iver" and (c.res["slots"] or c.res["sp"] >= 2):
            if c.res["slots"]:
                c.res["slots"] -= 1
            else:
                c.res["sp"] -= 2  # Flexible Casting: 2 sorcery points -> a 1st-level slot
            self.log("   Iver: Magic Missile")
            self.hurt_peryton("Iver", roll("3d4+3"), True)
            return True
        return self.pc_attack(c, c.d["ranged"])

    def pc_turn(self, c):
        """Character c's turn: death saves if down, else heal someone (magic before potions), drink
        a potion, retreat, cast a buff, or attack."""
        if c.dead or c.away: return  # noqa: E701  # pylint: disable=multiple-statements
        if not c.up:
            r = d20()
            if r == 20:
                c.hp = 1
                c.saves = [0, 0]
                self.log(f"  {c.name} rolls a 20 and gets up")
                return
            if r == 1:
                c.saves[1] += 2
            elif r < 10:
                c.saves[1] += 1
            else:
                c.saves[0] += 1
            self.check_dead(c)
            if c.saves[0] >= 3:
                c.saves = [0, 0]
                c.dead = False
            return
        c.ready = False
        # Booming Blade lasts until the start of his next turn
        if c.name == "Thun":
            self.bb_mark = False
        down = [a for a in self.pcs if not a.up and not a.dead and not a.away]
        # healing: magic before potions, since slots and Lay on Hands come back after a long rest
        # (Joseph, 2026-12-13)
        hurt = (
            down
            or sorted(
                (a for a in self.up() if a.hp <= a.max * self.t["heal_at"]),
                key=lambda a: a.hp / a.max,
            )
        )[:1]
        if hurt and c.name == "Blaze" and c.res["loh"]:  # Lay on Hands takes his action
            tgt = hurt[0]
            n = min(c.res["loh"], tgt.max - tgt.hp if tgt.up else 5)
            c.res["loh"] -= n
            self.heal(tgt, n, "Lay on Hands")
            return
        if hurt and c.name in ("G'Norma", "Nokka") and c.res["slots"]:
            c.res["slots"] -= 1
            self.heal(hurt[0], roll("1d8") + c.d["heal_mod"], f"{c.name} (Cure Wounds)")
            return
        if down and c.res["potion"] and not self.magic_healer():
            c.res["potion"] -= 1
            self.heal(down[0], roll("2d4+2"), f"{c.name}'s potion")
            return
        if (
            c.hp <= c.max * self.t["heal_at"]
            and c.res["potion"]
            and self.phase in ("air", "tower", "room")
            and not self.magic_healer()
        ):
            c.res["potion"] -= 1
            self.heal(c, roll("2d4+2"), "potion")
            return
        if (
            self.phase == "air"
            and self.t["retreat_at"]
            and c.hp <= c.max * self.t["retreat_at"]
            and not c.res["potion"]
            and self.here()["refuge"]
        ):
            # rejoins for the tower
            c.away = True
            self.drop_conc(c)
            self.log(f"  {c.name} retreats into the {self.here()['refuge']}")
            return
        # buffs
        if c.name == "G'Norma":
            if (
                self.t["gnorma_table"]
                and not self.laugh
                and not c.conc
                and c.res["slots"] >= 2
                and self.phase in ("air", "tower", "room")
            ):
                c.res["slots"] -= 1
                if d20() + self.p["wis"] < c.d["bane_dc"]:
                    self.laugh = True
                    c.conc = "laugh"
                    self.log("  G'Norma: Tasha's Hideous Laughter, it collapses laughing")
                    # no fall damage: it hovers within reach of the stair, under 10 ft up (Joseph,
                    # Dec 12)
                else:
                    self.log("  G'Norma: Tasha's Hideous Laughter fails")
                return
            if (
                self.t["bane"]
                and not self.t["gnorma_table"]
                and not self.bane
                and c.res["slots"] >= 2
                and self.phase in ("air", "tower", "room")
            ):
                c.res["slots"] -= 1
                if d20() + 0 < c.d["bane_dc"]:
                    self.bane = True
                    c.conc = "bane"
                    self.log("  G'Norma: Bane takes hold")
                else:
                    self.log("  G'Norma: Bane fails")
                return
            if c.res["bi"]:
                tgt = next((a for a in self.up() if a is not c and not a.has_bi), None)
                if tgt:
                    c.res["bi"] -= 1
                    tgt.has_bi = True
        if (
            c.name == "Nokka"
            and self.t["faerie_fire"]
            and not self.ff
            and c.res["slots"] >= 2
            and self.phase in ("air", "tower", "room")
        ):
            c.res["slots"] -= 1
            if d20() + self.p["dex"] < c.d["ff_dc"]:
                self.ff = True
                c.conc = "ff"
                self.log("  Nokka: Faerie Fire outlines it")
            else:
                self.log("  Nokka: Faerie Fire misses")
            return
        if (
            c.name == "Iver"
            and self.t["iver_snuff"]
            and c.d.get("control_flames")
            and self.plumage_left
        ):
            self.plumage_left = 0
            self.log("  Iver: control flame snuffs the searing plumage")
            return
        if self.phase == "tower":
            self.tower_pc(c)
            return
        if self.phase == "room":  # cornered in a 10-ft room: everyone can reach it
            if (
                c.name == "Blaze"
                and self.t["blaze_javelins"]
                and c.res["javelins"]
                and not self.laugh
            ):
                c.res["javelins"] -= 1
                self.log("  Blaze throws a javelin")
                self.pc_attack(c, c.d["ranged"])
                return
            if c.name in ("Thun", "Blaze"):
                self.log(f"  {c.name} attacks it")
                self.strike(c)
                return
            self.log(f"  {c.name} shoots")
            self.shoot(c)
            return
        if self.phase == "fallen":
            g = self.t["grappler"]
            if c.name == g and self.grappled_by is None:
                theirs = d20() + self.p["str_check"]
                if d20() + c.d["ath"] >= theirs:
                    self.grappled_by = c
                    self.log(f"  {c.name} grapples the fallen peryton")
                else:
                    self.log(f"  {c.name} fails to grapple it")
                return
            if self.grappled_by is c:
                return  # holding on
            melee = c.name in ("Thun", "Blaze")
            self.log(f"  {c.name} attacks the fallen peryton")
            if melee:
                self.strike(c, adv=1)
            else:
                self.shoot(c)  # they step adjacent: prone adv and point-blank disadv cancel
            return
        # the peryton is in the air, up at the second story
        if c.name == "Blaze" and self.t["blaze_javelins"] and c.res["javelins"] and not self.laugh:
            c.res["javelins"] -= 1
            self.log("  Blaze throws a javelin")
            self.pc_attack(c, c.d["ranged"])
            return
        if c.name in ("Thun", "Blaze"):
            if not self.t["upstairs_reach"]:
                c.ready = True
                self.log(f"  {c.name} readies an attack")
                return
            # Joseph: reachable on the second story
            self.log(f"  {c.name} runs up the curved stair and attacks it")
            self.strike(c)
            return
        self.log(f"  {c.name} shoots")
        self.shoot(c)

    def tower_pc(self, c):
        """The tower: a 4x4 open shaft four stories high. The peryton perches at the top between
        dives. Melee characters climb the stairs (one floor per move, two with a Dash); ranged ones
        shoot from below.
        """

        def step():
            c.floor += 1
            if c.floor == 3 and not c.checked:
                c.checked = True
                if d20() + c.d["ath"] < self.t["tower_dc"]:
                    self.log(f"  {c.name} is pushed off the stairs")
                    c.floor = 1
                    if self.feather_fall():
                        return False
                    self.hurt_pc(c, roll(self.t["tower_fall"]), "the fall")
                    return False
            return True

        if c.name == "Blaze" and self.t["blaze_javelins"] and c.res["javelins"] and c.floor < 4:
            c.res["javelins"] -= 1
            self.log("  Blaze throws a javelin up the shaft")
            self.pc_attack(c, c.d["ranged"])
            return
        if c.name not in ("Thun", "Blaze"):
            self.log(f"  {c.name} shoots up the shaft")
            self.shoot(c)
            return
        self.melee_turns += 1
        top = self.perch()
        if c.floor < top:
            self.climb_turns += 1
            if not step(): return  # noqa: E701  # pylint: disable=multiple-statements
            if c.floor < top:
                step()
                self.log(f"  {c.name} dashes up the stairs to floor {c.floor}")
                if c.floor < top:
                    c.ready = True
                return
        self.log(f"  {c.name} attacks it on its perch")
        self.strike(c)

    # a melee turn: Blaze smites on a hit; Thun adds his Martial Arts strike and Flurry
    def strike(self, c, adv=0):
        self.pc_attack(c, c.d["melee"], smite=True, adv=adv)
        if c.name == "Thun" and not self.result:
            if c.res["ki"]:
                c.res["ki"] -= 1
                self.pc_attack(c, c.d["bonus"], adv=adv)
            if not self.result:
                self.pc_attack(c, c.d["bonus"], adv=adv)

    # everyone still standing starts at the bottom of the shaft; downed characters stay behind
    def tower_start(self):
        for c in self.pcs:
            c.away = not c.up
            c.floor = 1
            c.checked = False
            c.ready = False

    def tower_run(self, order):
        self.foyer_rounds, self.foyer_res = self.round, self.resources()
        self.tower_start()
        self.melee_turns = self.climb_turns = self.shoves = self.shoved = 0
        self.phase, self.result, self.round = "tower", None, 0
        self.log("== The tower (downed characters stay behind in the Foyer)")
        self.loop(order)

    def room_run(self, order):  # it fled into a room off the hall and the party follows it in
        self.foyer_rounds, self.foyer_res = self.round, self.resources()
        for c in self.pcs:
            c.away = not c.up
            c.ready = False
        self.phase, self.result, self.round = "room", None, 0
        self.log(f"== The {self.here()['name']} (downed characters stay behind in the Foyer)")
        self.loop(order)

    def run(self):
        """Roll initiative and run the fight (the foyer, then the room or tower it flees to, or the
        tower alone) -> this Fight."""
        order = [(d20() + c.d["init"], c) for c in self.pcs] + [(d20() + self.p["init"], None)]
        order.sort(key=lambda x: -x[0])
        self.foyer_rounds = None
        # the tower fight on its own: it perches at the top from the start
        if self.t["start"] == "tower":
            self.tower_start()
            self.phase = "tower"
            self.log("== The tower")
            self.loop(order)
            self.foyer_result = self.result
            return self
        self.loop(order)
        self.foyer_result = self.result
        if self.result == "escaped" and self.t["flee_to"] != "tower":
            self.room_run(order)
        elif self.result == "escaped" and self.t["tower"]:
            self.tower_run(order)
        return self

    def loop(self, order):
        """Run rounds in initiative order until the fight has a result: a loss when no one is
        standing, a timeout past max_rounds."""
        while self.result is None:
            self.round += 1
            if self.round > self.t["max_rounds"]:
                self.result = "timeout"
                break
            self.log(f"-- Round {self.round}")
            for _, c in order:
                if self.result: break  # noqa: E701  # pylint: disable=multiple-statements
                if c is None:
                    self.log(" Peryton")
                    self.peryton_turn()
                else:
                    self.log(f" {c.name}")
                    self.pc_turn(c)
                    self.end_of_turn(c)
                if not self.up() and self.result is None:
                    self.result = "loss"

    def resources(self):
        lost = sum(c.max - c.hp for c in self.pcs) / sum(c.max for c in self.pcs)
        w = {"slots": 1, "ki": 1, "loh": 0.2, "bi": 1, "free_smite": 1, "potion": 1, "sp": 0.5}
        tot = sum(c.start[k] * weight for c in self.pcs for k, weight in w.items())
        spent = sum((c.start[k] - c.res[k]) * weight for c in self.pcs for k, weight in w.items())
        return lost, spent / tot if tot else 0


def batch(cfg, n, seed=1):
    """Run n fights from cfg with a fixed seed -> a summary of win, loss and flee rates, rounds, hit
    points lost and resources spent."""
    RNG.set(random.Random(seed))
    out = []
    for _ in range(n):
        f = Fight(cfg).run()
        hp, ex = f.resources()
        cat = {
            k: (sum(c.start[k] - c.res[k] for c in f.pcs), sum(c.start[k] for c in f.pcs))
            for k in ("slots", "ki", "loh", "bi", "free_smite", "potion", "sp")
        }
        tw = f.foyer_rounds is not None
        out.append(
            {
                "result": f.foyer_result,
                "rounds": f.foyer_rounds if tw else f.round,
                "tower": f.result if tw else None,
                "t_rounds": f.round if tw else 0,
                "foyer_combo": sum(f.foyer_res) / 2 if tw else (hp + ex) / 2,
                "hp": hp,
                "ex": ex,
                "combo": (hp + ex) / 2,
                "cat": cat,
                "drops": sum(1 for c in f.pcs if c.hp == 0 or c.dead),
                "dead": sum(c.dead for c in f.pcs),
            }
        )
    w = [o for o in out if o["result"] in ("win", "escaped")]  # fleeing counts as a party win

    def pct(xs):
        return 100 * len(xs) / n

    def m(k):
        return 100 * statistics_mean([o[k] for o in out])
    catpct = {
        k: 100 * sum(o["cat"][k][0] for o in out) / max(1, sum(o["cat"][k][1] for o in out))
        for k in out[0]["cat"]
    }
    return {
        "n": n,
        "win": pct(w),
        "killed": pct([o for o in out if o["result"] == "win"]),
        "fled": pct([o for o in out if o["result"] == "escaped"]),
        "loss": pct([o for o in out if o["result"] in ("loss", "timeout")]),
        "win_3_6": pct([o for o in w if 3 <= o["rounds"] <= 6]),
        "win_half": pct([o for o in w if o["combo"] >= 0.5]),
        "target": pct([o for o in w if 3 <= o["rounds"] <= 6 and o["combo"] >= 0.5]),
        "rounds": statistics_mean([o["rounds"] for o in w]),
        "combo": m("combo"),
        "hp_lost": m("hp"),
        "spent": m("ex"),
        **{"used_" + k: v for k, v in catpct.items()},
        "foyer_combo": m("foyer_combo"),
        "t_kill": pct([o for o in out if o["tower"] == "win"]),
        "t_loss": pct([o for o in out if o["tower"] in ("loss", "timeout")]),
        "t_rounds": statistics_mean([o["t_rounds"] for o in out if o["tower"]]),
        "drop": pct([o for o in out if o["drops"]]),
        "death": pct([o for o in out if o["dead"]]),
    }


def one_fight(cfg, seed=1):
    # one fight, blow by blow -> {"result", "round", "hp_lost", "spent", "log"}
    RNG.set(random.Random(seed))
    f = Fight(cfg, log=True).run()
    hp, ex = f.resources()
    return {"result": f.result, "round": f.round, "hp_lost": hp, "spent": ex, "log": f.lines}


def statistics_mean(xs):
    return st.mean(xs) if xs else 0


def main():
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    cfg = (
        json.loads(Path(args[0]).read_text(encoding="utf-8"))
        if args and args[0].endswith(".json")
        else {}
    )
    if "--log" in args:
        r = one_fight(cfg, int(args[args.index("--seed") + 1]) if "--seed" in args else 1)
        print("\n".join(r["log"]))
        print(
            f"Result: {'fled (party win)' if r['result'] == 'escaped' else r['result']} in round"
            f" {r['round']}; party HP lost {r['hp_lost']:.0%}, expendables spent {r['spent']:.0%}"
        )
    else:
        n = int(args[args.index("--fights") + 1]) if "--fights" in args else 2000
        print(json.dumps(batch(cfg, n), indent=1))


if __name__ == "__main__":
    main()
