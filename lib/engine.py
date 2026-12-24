"""A general fight: any combatants on two sides, each played by a brain. Plain Python 3, stdlib
only. PCs come from party/parties (party.load), monsters from their settings or lib/monsters/*.json
(statblock.find). A sim picks the combatants, the brains and the tactics; the engine does
initiative, attacks, saves, damage, death saves, healing and the counts.

    fight = Fight([pc("Thun", sheet), ..., monster("lady_mara_silva", brain=fighter)],
    grid.Grid(room), tactics, seed=1, log=True).run()
    batch(make_units, tactics, runs=2000) -> counts

Positions are squares of one room (lib/grid.py; each unit's .pos). Everyone moves 30 ft (6 squares,
half to stand up); leaving an enemy's reach draws an opportunity attack; spells and shots need a
clear line (furniture blocks it); a ranged attack while an enemy stands next to you has
disadvantage. No Dash, no Disengage, no flanking.
"""

import os
import random
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "party"))
import statblock
from load import load_party

MELEE_CLASSES = ("monk", "paladin", "fighter", "barbarian", "rogue", "ranger")
RES = (
    "slots",
    "ki",
    "loh",
    "bi",
    "free_smite",
    "javelins",
    "sp",
    "potion",
    "sup",
    "second_wind",
    "action_surge",
)
TACTICS = {
    "potions_each": 1,
    "heal_at": 0.4,
    "max_rounds": 20,
    "withdraw_at": None,
    # how the players actually fight (party-tactics; Joseph, 2026-12-13)
    "booming_blade": True,
    "blaze_javelins": True,
    "gnorma_table": True,
    "faerie_fire": True,
    "bane": False,
}


class Unit:
    """One combatant: a character, monster or captive, with its hit points, resources, effects and
    position."""
    def __init__(self, name, side, hp, ac, init, saves, data, brain, res, killable=True):
        self.name, self.side, self.data, self.brain, self.killable = (
            name,
            side,
            data,
            brain,
            killable,
        )
        self.hp = self.max = hp
        self.ac, self.init, self.saves = ac, init, saves
        self.res = {key: res.get(key, 0) for key in RES}
        self.start = dict(self.res)
        # laughing, prone, hasted, faerie_fire, bane, mocked, bb_mark (Booming Blade), inspired
        self.fx = set()
        self.conc = None
        self.ds = [0, 0]
        self.dead = self.gone = False
        self.pos = None
        self.move = 0
        self.target = None
        self.turns = 0
        self.reacted = False

    up = property(lambda s: s.hp > 0 and not s.dead and not s.gone)
    pc = property(lambda s: s.side == "party")
    melee_class = property(lambda s: s.data.get("class") in MELEE_CLASSES)


def weapon(sheet_weapon, melee):  # sheet weapon -> engine weapon
    return {
        "name": sheet_weapon["name"],
        "hit": sheet_weapon["hit"],
        "dmg": sheet_weapon["dmg"],
        "melee": melee,
        "reach": sheet_weapon.get("reach", 5),
        "magic": bool(
            sheet_weapon.get("magic")
            or sheet_weapon.get("magic_weapon")
            or "+1" in sheet_weapon["name"]
        ),
    }


def pc(name, sheet, potions=1):
    """A character from party/parties/party_lN.json."""
    res = {
        "slots": sheet.get("slots", 0),
        "ki": sheet.get("ki", 0),
        "loh": sheet.get("lay_on_hands", 0),
        "bi": sheet.get("bardic_inspiration", 0),
        "free_smite": sheet.get("free_smite", 0),
        "javelins": sheet["ranged"].get("ammo", 0),
        "sp": sheet.get("sorcery_points", 0),
        "potion": potions,
    }
    saves = {
        **{ability: statblock.mod(score) for ability, score in sheet["abilities"].items()},
        **sheet["saves"],
    }
    return Unit(name, "party", sheet["hp"], sheet["ac"], sheet["init"], saves, sheet, pc_brain, res)


def party(level, names, overrides=None, potions=1):
    sheets = load_party(level)
    return [
        pc(name, {**sheets[name], **(overrides or {}).get(name, {})}, potions) for name in names
    ]


def monster(key, side="foes", brain=None, killable=True, name=None):
    """A monster by its key (its settings, or lib/monsters/<key>.json: statblock.find), or its stat
    block itself as a dict (a monster's settings with a fight's changes, as settings.monster(key,
    changes).as_dict() gives). Its first attack with to_hit is its weapon."""
    block = statblock.find(key) if isinstance(key, str) else key
    saves = {ability: statblock.mod(score) for ability, score in block["abilities"].items()}
    for ab, bonus in re.findall(r"(\w+) ([+-]\d+)", block.get("saves", "")):
        saves[ab.lower()] = int(bonus)
    weapon_action = next(action for action in block["actions"] if statblock.is_attack(action))
    data = dict(
        block,
        weapon={
            "name": weapon_action["name"],
            "hit": weapon_action["to_hit"],
            "dmg": weapon_action["damage"],
            "melee": bool(weapon_action.get("reach")),
            "magic": bool(weapon_action.get("magic")),
            "reach": weapon_action.get("reach") or 5,
        },
    )
    # its fastest way of moving, in squares (it used to be 6, 30 ft, for every monster)
    sp = block.get("speed")
    feet = [
        int(value)
        for value in (sp.values() if isinstance(sp, dict) else re.findall(r"\d+", str(sp or "")))
        if str(value).isdigit()
    ]
    if feet and max(feet) > 0 and "speed_sq" not in data:
        data["speed_sq"] = max(feet) // 5
    names = " ".join(
        action["name"] for action in block.get("actions", []) + block.get("bonus_actions", [])
    )
    res = {
        "sup": block.get("superiority_dice", 0),
        "second_wind": int("Second Wind" in names),
        "action_surge": int("Action Surge" in names),
    }
    return Unit(
        name or block["name"],
        side,
        block["hp"],
        block["ac"],
        block.get("init", saves["dex"]),
        saves,
        data,
        brain or brute,
        res,
        killable,
    )


class Fight:
    """One fight on a grid: initiative, movement, attacks, saves, damage, death saves and healing,
    with each unit played by its brain (see the top of this file)."""
    def __init__(self, units, grid, tactics=None, seed=1, log=False, rng=None):
        """units need a .pos: a square of grid (lib/grid.py)."""
        self.units, self.grid, self.tactics = units, grid, {**TACTICS, **(tactics or {})}
        self.rng = rng or random.Random(seed)
        self.logon, self.lines = log, []
        self.round = 0
        self.result = None
        # someone the party came to free
        self.captive = next((unit for unit in units if unit.side == "captive"), None)
        self.out = self.leaving = False

    # ---------- dice ----------
    def roll(self, expr, crit=False):
        """Rolls a dice expression ("2d6+3"); a crit doubles the dice, not the modifier."""
        total = 0
        for sign, count, sides, flat in re.findall(r"([+-]?)(?:(\d*)d(\d+)|(\d+))", expr):
            value = (
                sum(
                    self.rng.randint(1, int(sides))
                    for _ in range(int(count or 1) * (2 if crit else 1))
                )
                if sides
                else int(flat)
            )
            total += -value if sign == "-" else value
        return total

    def d20(self, adv=0):
        first, second = self.rng.randint(1, 20), self.rng.randint(1, 20)
        return max(first, second) if adv > 0 else min(first, second) if adv < 0 else first

    def log(self, *a):
        if self.logon:
            self.lines.append(" ".join(str(part) for part in a))

    # ---------- who's who, and where ----------
    # a captive is nobody's target but his keepers', and only theirs to stop
    def foes_of(self, who):
        if who.side == "captive":
            return [unit for unit in self.units if unit.side == "foes" and unit.up]
        return [unit for unit in self.units if unit.side not in (who.side, "captive") and unit.up]

    def loose(self):
        prisoner = self.captive
        return prisoner if prisoner and prisoner.data["freed"] and prisoner.up else None

    def friends_of(self, unit):
        return [other for other in self.units if other.side == unit.side and other.up]

    def downed(self, unit):
        return [
            other
            for other in self.units
            if other.side == unit.side and not other.up and not other.dead and not other.gone
        ]

    def able(self, unit):
        return unit.up and not unit.fx & {"laughing", "lethargic"}  # can take reactions

    def dist(self, one, other):
        return self.grid.dist(one.pos, other.pos)

    def sees(self, one, other):
        return self.grid.sees(one.pos, other.pos)

    def reach(self, unit):  # squares
        melee = melee_weapon(unit)
        return melee["reach"] // 5 if melee else 0

    def within(self, unit, target, sq):
        return self.dist(unit, target) <= sq and self.sees(unit, target)

    def engaged(self, unit):
        return any(self.able(foe) and self.within(foe, unit, 1) for foe in self.foes_of(unit))

    # squares you can't stop in; a unit with "shares_squares" may stop in an enemy's square
    def taken(self, me):
        return {
            other.pos
            for other in self.units
            if other is not me
            and other.up
            and not (me.data.get("shares_squares") and other.side != me.side)
        }

    # you can pass allies and the fallen, not enemies (unless you have "shares_squares")
    def walls(self, me):
        return set() if me.data.get("shares_squares") else {foe.pos for foe in self.foes_of(me)}

    def approach(self, mover, goal, sq=1):
        """mover walks toward goal (a unit) until it's within sq squares with a clear line, as far
        as its movement goes. Leaving an enemy's reach draws an opportunity attack. True if mover
        ends within sq of goal."""
        if self.within(mover, goal, sq):
            return True
        prev = self.grid.paths(mover.pos, self.walls(mover))
        taken = self.taken(mover)
        ends = [
            square
            for square in prev
            if square not in taken
            and self.grid.dist(square, goal.pos) <= sq
            and self.grid.sees(square, goal.pos)
        ]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        return self.walk(
            mover,
            self.grid.route(prev, min(ends, key=lambda c: len(self.grid.route(prev, c)))),
            goal,
            sq,
        )

    def walk(self, mover, route, goal=None, sq=1):
        """mover moves along route, one square at a time, until out of movement or within sq
        squares of goal; leaving an enemy's reach draws its opportunity attack. True if mover ends
        within sq squares of goal."""
        moved = False
        for square in route[1:]:
            if mover.move <= 0 or not mover.up:
                break
            if square in self.taken(mover) and mover.move == 1:
                break  # can't stop in a friend's square
            before = mover.pos
            for foe in self.foes_of(mover):  # opportunity attacks: leaving an enemy's reach
                foe_weapon = melee_weapon(foe)
                foe_reach = self.reach(foe)
                if (
                    foe_weapon
                    and self.able(foe)
                    and not foe.reacted
                    and not foe.data.get("saves_reaction")
                    and self.grid.dist(before, foe.pos)
                    <= foe_reach
                    < self.grid.dist(square, foe.pos)
                    and self.grid.sees(before, foe.pos)
                ):
                    foe.reacted = True
                    self.log(f"   {foe.name}: opportunity attack on {mover.name}")
                    if self.attack(foe, mover, foe_weapon) and foe.data.get("sentinel"):
                        mover.move = 0
                        self.log(f"   {mover.name} is stopped (Sentinel)")
            if mover.move <= 0 or not mover.up:
                break
            mover.pos = square
            mover.move -= 1
            moved = True
            if goal and self.within(mover, goal, sq):
                break
        if moved:
            self.log(f"   {mover.name} moves to {mover.pos}")
        if moved and "bb_mark" in mover.fx:
            mover.fx.discard("bb_mark")
            self.log(f"   {mover.name} moves: Booming Blade")
            self.hurt(mover, self.roll("1d8"), "Booming Blade", magic=True)
        return bool(goal) and self.within(mover, goal, sq)

    def step_to_see(self, mover, foes):
        """mover walks to the nearest square that has a clear line to one of foes. True if it can
        see one after."""
        if any(self.sees(mover, foe) for foe in foes):
            return True
        prev = self.grid.paths(mover.pos, self.walls(mover))
        taken = self.taken(mover)
        ends = [
            square
            for square in prev
            if square not in taken and any(self.grid.sees(square, foe.pos) for foe in foes)
        ]
        if not ends: return False  # noqa: E701  # pylint: disable=multiple-statements
        self.walk(
            mover, self.grid.route(prev, min(ends, key=lambda c: len(self.grid.route(prev, c))))
        )
        return any(self.sees(mover, foe) for foe in foes)

    # ---------- attacks, saves, damage ----------
    def attack(self, attacker, target, weapon, adv=0, extra=None):
        """One attack roll (a must already be within reach, or see t for a ranged attack). True on a
        hit. extra(crit) -> bonus damage dice on a hit."""
        if not target.up or not attacker.up:
            return False
        if not weapon["melee"] and self.engaged(attacker):
            adv -= 1
        if target.fx & {"laughing", "prone"}:
            adv += 1 if self.dist(attacker, target) <= 1 else -1
        if "prone" in attacker.fx: adv -= 1  # noqa: E701  # pylint: disable=multiple-statements
        if "faerie_fire" in target.fx: adv += 1  # noqa: E701  # pylint: disable=multiple-statements
        if "mocked" in attacker.fx:
            attacker.fx.discard("mocked")
            adv -= 1
        die_roll = self.d20((adv > 0) - (adv < 0))
        crit = die_roll == 20
        tot = die_roll + weapon["hit"] - (self.roll("1d4") if "bane" in attacker.fx else 0)
        if not crit and tot < target.ac and "inspired" in attacker.fx and tot + 6 >= target.ac:
            attacker.fx.discard("inspired")
            tot += self.roll("1d6")
        hit = die_roll != 1 and (crit or tot >= target.ac + (2 if "hasted" in target.fx else 0))
        if not hit:
            self.log(f"   {attacker.name}'s {weapon['name']} misses {target.name}")
            # Riposte
            if (
                weapon["melee"]
                and self.able(target)
                and target.data.get("riposte")
                and not target.reacted
                and target.res["sup"]
                and self.within(target, attacker, self.reach(target))
            ):
                target.reacted = True
                die = sup_die(target)
                target.res["sup"] -= 1
                self.log(f"   {target.name} ripostes")
                self.attack(target, attacker, target.data["weapon"], extra=die)
        else:
            damage = self.roll(weapon["dmg"], crit) + (self.roll(extra, crit) if extra else 0)
            guard = next(
                (
                    guard
                    for guard in self.foes_of(attacker)
                    if guard is not target
                    and guard.data.get("interception")
                    and self.able(guard)
                    and not guard.reacted
                    and self.within(guard, target, 1)
                    and (guard.data.get("ward") in (None, target.name))
                ),
                None,
            )
            if guard:  # Interception (reaction): 1d10 + proficiency off the damage
                guard.reacted = True
                cut = self.roll(f"1d10+{guard.data.get('prof', 2)}")
                damage = max(0, damage - cut)
                self.log(f"   {guard.name} intercepts ({cut})")
            self.hurt(target, damage, f"{attacker.name}'s {weapon['name']}", magic=weapon["magic"])
        for guard in self.foes_of(attacker):  # Sentinel: a, beside the guard, attacked someone else
            if (
                guard is not target
                and guard.data.get("sentinel")
                and self.able(guard)
                and not guard.reacted
                and attacker.up
                and self.within(guard, attacker, 1)
            ):
                guard.reacted = True
                self.log(f"   {guard.name}: Sentinel")
                self.attack(guard, attacker, melee_weapon(guard))
                break
        return hit

    def save(self, target, ab, dc, adv=0):
        return self.d20(adv) + target.saves.get(ab, 0) >= dc

    # magic matters only to the fights that override hurt() with resistances (lib/haunts.py)
    # pylint: disable-next=unused-argument
    def hurt(self, target, amount, src, magic=False):
        """t takes n damage from src: a character already down fails a death save instead; at 0 HP t
        drops, or dies of massive damage."""
        if not target.up and (target.pc or target.side == "captive"):
            target.ds[1] += 1
            target.fx.discard("stable")
            self.log(f"   {target.name} (down) hit by {src}: a failed death save")
            if target.ds[1] >= 3:
                target.dead = True
                self.log(f"   {target.name} DIES")
            return
        target.hp -= amount
        self.log(f"   {src} deals {amount} to {target.name} -> {max(target.hp, 0)}/{target.max}")
        if (
            "laughing" in target.fx
            and amount > 0
            and target.up
            and self.save(target, "wis", target.laughed_dc, 1)
        ):
            self.end_laughter(target, "the pain snaps it out")
        if target.conc and target.up and not self.save(target, "con", max(10, amount // 2)):
            self.drop_conc(target)
        if target.hp > 0: return  # noqa: E701  # pylint: disable=multiple-statements
        if (target.pc or target.side == "captive") and -target.hp >= target.max:
            target.dead = True
            self.log(f"   {target.name} DIES (massive damage)")
        target.hp = 0
        self.drop_conc(target)
        target.fx -= {"laughing", "hasted"}
        self.log(
            f"   {target.name}"
            + (
                " drops"
                if target.pc or target.side == "captive"
                else " is beaten" if target.killable else " is overwhelmed by the pain"
            )
        )

    def heal(self, target, amount, src):
        if target.dead: return  # noqa: E701  # pylint: disable=multiple-statements
        if target.hp == 0:
            target.ds = [0, 0]
            target.fx.discard("stable")
        # Joseph: any healing and he can walk and dash normally
        if target.side == "captive":
            target.fx.add("restored")
        target.hp = min(target.max, target.hp + amount)
        self.log(f"   {src} heals {target.name} {amount} -> {target.hp}/{target.max}")

    def drop_conc(self, caster):
        if not caster.conc: return  # noqa: E701  # pylint: disable=multiple-statements
        what, on = caster.conc
        caster.conc = None
        on.fx.discard(what)
        self.log(f"   {caster.name} loses {what}")
        if what == "hasted" and on.up:
            on.fx.add("lethargic")
            self.log(f"   {on.name} is lethargic until after her next turn")

    def end_laughter(self, target, why):
        target.fx.discard("laughing")
        self.log(f"   {why}")
        for caster in self.units:
            if caster.conc and caster.conc[1] is target and caster.conc[0] == "laughing":
                caster.conc = None

    def concentrate(self, caster, what, on):
        self.drop_conc(caster)
        caster.conc = (what, on)
        on.fx.add(what)

    # ---------- the loop ----------
    def turn(self, actor):
        """u takes a turn: a death save if down; otherwise lethargy, laughter and standing up come
        first, then its brain acts."""
        if actor.dead or actor.gone: return  # noqa: E701  # pylint: disable=multiple-statements
        if not actor.up:
            # Joseph: Chamas makes death saves too
            if not (actor.pc or actor.side == "captive") or "stable" in actor.fx:
                return
            die_roll = self.d20()
            if die_roll == 20:
                actor.hp = 1
                actor.ds = [0, 0]
                self.log(f"  {actor.name} rolls a 20 and gets up")
                return
            actor.ds[1] += 2 if die_roll == 1 else 1 if die_roll < 10 else 0
            actor.ds[0] += die_roll >= 10
            if actor.ds[1] >= 3:
                actor.dead = True
                self.log(f"  {actor.name} DIES")
            elif actor.ds[0] >= 3:
                actor.ds = [0, 0]
                actor.fx.add("stable")
                self.log(f"  {actor.name} is stable")
            return
        actor.turns += 1
        actor.reacted = False
        actor.move = actor.data.get("speed_sq", 6)
        if "lethargic" in actor.fx:
            actor.fx.discard("lethargic")
            self.log(f"  {actor.name} can't act (Haste's lethargy)")
            return
        if "laughing" in actor.fx:
            self.log(f"  {actor.name} lies on the floor, laughing")
            if self.save(actor, "wis", actor.laughed_dc):
                self.end_laughter(actor, f"{actor.name} stops laughing")
            return
        if "prone" in actor.fx:
            actor.fx.discard("prone")
            actor.move //= 2
            self.log(f"  {actor.name} stands up")
        if actor.name == "Thun":  # Booming Blade lasts until the start of his next turn
            for unit in self.units:
                unit.fx.discard("bb_mark")
        actor.brain(self, actor)

    def check(self):
        """Sets result once the fight is over: a win, a loss, an escape, or a withdrawal when enough
        of the party is down."""
        pcs = [unit for unit in self.units if unit.pc]
        # escaped: everyone still alive got out; anyone left lying in the room makes it a loss
        if not any(member.up for member in pcs):
            self.result = (
                "escaped"
                if any(member.gone for member in pcs) and not self.downed(pcs[0])
                else "loss"
            )
        # her guards give up
        elif any(unit.data.get("leader") and not unit.up for unit in self.units if not unit.pc):
            self.result = "win"
        elif not any(unit.up for unit in self.units if unit.side == "foes"):
            self.result = "win"
        elif (
            self.tactics["withdraw_at"]
            and sum(not member.up for member in pcs) >= self.tactics["withdraw_at"]
        ):
            self.result = "withdrew"

    def run(self):
        """Rolls initiative and plays rounds until there's a result or the round limit runs out (a
        timeout); returns the fight."""
        order = sorted(self.units, key=lambda u: -(self.d20() + u.init + u.init / 100))
        while self.result is None:
            self.round += 1
            if self.round > self.tactics["max_rounds"]:
                self.result = "timeout"
                break
            self.log(f"-- Round {self.round}")
            for unit in order:
                self.log(f" {unit.name}")
                self.turn(unit)
                self.check()
                if self.result: break  # noqa: E701  # pylint: disable=multiple-statements
        self.log(f"== {self.result} after {self.round} rounds")
        return self


# ---------- brains ----------
def captive(fight, me):
    """Chamas (Joseph, 2026-12-13): once freed he limps 3 squares a turn to his exit, or dashes 12
    once he's had any healing. Leaving his keepers' reach draws their opportunity attacks. Out of
    the room, he's gone until the echo restarts; then her guards block the doors."""
    if not me.data["freed"]: return  # noqa: E701  # pylint: disable=multiple-statements
    me.move = 12 if "restored" in me.fx else 3
    door = fight.grid.exits[me.data["exit"]]
    if me.pos != door:
        prev = fight.grid.paths(me.pos, fight.walls(me))
        if door not in prev:
            fight.log("   can't get past them")
            return
        fight.walk(me, fight.grid.route(prev, door))
    if me.pos == door and me.move > 0 and me.up:
        me.gone = True
        fight.out = True
        fight.log(f"  {me.name} gets out of the room and vanishes")
        fight.log(
            "  Lady Mara Silva: \"I'll have you back, traitor. Don't run far.\" Guards, the doors!"
        )


def melee_weapon(unit):
    if unit.pc:
        return weapon(unit.data["melee"], True) if unit.data.get("melee") else None
    return unit.data["weapon"] if unit.data["weapon"]["melee"] else None


def brute(fight, me):
    """A monster with one weapon: walks up to its target and attacks."""
    me.target = pick_target(fight, me)
    if me.target and fight.approach(me, me.target, fight.reach(me)):
        fight.attack(me, me.target, me.data["weapon"])


def pick_target(fight, me):
    """Whoever it can already reach (its last target first, then lowest AC: Joseph likes monsters to
    hit the melee screeners), else the nearest standing enemy. Never a downed character."""
    foes = fight.foes_of(me)
    if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
    close = [foe for foe in foes if fight.within(me, foe, fight.reach(me))]
    if me.target in close: return me.target  # noqa: E701  # pylint: disable=multiple-statements
    return (
        min(close, key=lambda x: (x.ac, x.hp))
        if close
        else min(foes, key=lambda x: (fight.dist(me, x), x.hp))
    )


def sup_die(me):
    return (
        me.data.get("superiority_die", "1d8")
        if me.res["sup"] > me.data.get("small_dice", 0)
        else me.data.get("small_die", "1d6")
    )


def fighter(fight, me):
    """A Battle Master: Second Wind when bloodied, Action Surge on her first turn, Extra Attack from
    level 5, and one more attack if hasted; she walks between swings if she has to. A superiority
    die on each hit: Trip Attack (Str save or prone) if she knows it and the target is standing,
    else plain damage. With riposte she keeps a die back for Riposte (in Fight.attack)."""
    if fight.tactics.get("wait_behind_screen") and not any(
        fight.sees(me, foe) for foe in fight.foes_of(me)
    ):
        fight.log("   waits behind the screen")
        return
    # "always": the ring's haste never ends; "concentration": it works like the spell
    if fight.tactics.get("haste") and me.turns == 1:
        if fight.tactics["haste"] == "concentration":
            fight.concentrate(me, "hasted", me)
        else:
            me.fx.add("hasted")
        fight.log("   her ring: Haste")
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1
        fight.heal(me, fight.roll(f"1d10+{me.data.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]:
        me.res["action_surge"] -= 1
        actions = 2
        fight.log("   Action Surge")
    swings = actions * (2 if me.data.get("fighter_level", 1) >= 5 else 1) + ("hasted" in me.fx)
    cs_used = skip = False
    for done in range(swings):
        if skip:
            skip = False
            continue
        # Joseph: keeping Chamas in comes first
        me.target = target = fight.loose() or pick_target(fight, me)
        if not target or not fight.approach(me, target, fight.reach(me)):
            return
        spare = me.res["sup"] > (1 if me.data.get("riposte") else 0)
        die = sup_die(me) if spare else None
        if fight.attack(me, target, me.data["weapon"], extra=die) and die:
            me.res["sup"] -= 1
            if (
                me.data.get("trip")
                and target.up
                and "prone" not in target.fx
                and not fight.save(target, "str", me.data["maneuver_dc"])
            ):
                target.fx.add("prone")
                fight.log(f"   Trip Attack: {target.name} falls prone")
        if (
            fight.tactics.get("commanders_strike")
            and not cs_used
            and swings - done > 1
            and target.up
            and "prone" in target.fx
            and me.res["sup"] > (1 if me.data.get("riposte") else 0)
        ):
            guard = next(
                (
                    helper
                    for helper in sorted(
                        fight.friends_of(me),
                        key=lambda friend: bool(friend.data.get("saves_reaction")),
                    )
                    if helper is not me
                    and fight.able(helper)
                    and not helper.reacted
                    and melee_weapon(helper)
                    and fight.within(helper, target, fight.reach(helper))
                ),
                None,
            )
            # Commander's Strike: she gives up her next attack and her bonus action; a guard swings
            # at the prone target
            if guard:
                cs_used = True
                skip = True
                die = sup_die(me)
                me.res["sup"] -= 1
                guard.reacted = True
                fight.log(f"   Commander's Strike: {guard.name}")
                fight.attack(guard, target, melee_weapon(guard), extra=die)


def bodyguard(fight, me):
    """A guard (Joseph, 2026-12-13): keeps to the side of d["ward"] and swings a halberd (reach 10)
    at whoever is nearest her. Interception and Sentinel work as reactions (Fight.attack,
    Fight.walk). Second Wind when bloodied, Action Surge on turn 1. If she's out of reach and nobody
    threatens her, it fights whoever is nearest.
    """
    ward = next((unit for unit in fight.units if unit.name == me.data["ward"] and unit.up), None)
    if fight.out:  # Chamas got out: Mara has them block the doors, one each
        guards = [unit for unit in fight.units if unit.brain is bodyguard]
        doors = sorted(fight.grid.exits.values())
        fight.approach(me, types.SimpleNamespace(pos=doors[guards.index(me) % len(doors)]), 0)
    elif ward:
        fight.approach(me, ward, 1)
    if me.res["second_wind"] and me.hp <= me.max // 2:
        me.res["second_wind"] -= 1
        fight.heal(me, fight.roll(f"1d10+{me.data.get('fighter_level', 1)}"), "Second Wind")
    actions = 1
    if me.res["action_surge"]:
        me.res["action_surge"] -= 1
        actions = 2
        fight.log("   Action Surge")
    for _ in range(actions):
        near = [foe for foe in fight.foes_of(me) if fight.within(me, foe, fight.reach(me))]
        target = (
            min(near, key=lambda x: (fight.dist(ward, x) if ward else 0, x.ac, x.hp))
            if near
            else pick_target(fight, me)
        )
        if not target or not fight.approach(me, target, fight.reach(me)):
            return
        fight.attack(me, target, me.data["weapon"])


def pc_brain(fight, me):
    """How each PC fights, from the sheet plus the table tactics (party-tactics in project memory).
    Spells and shots need a clear line; touch spells and melee need them to walk up first."""
    tactics, sheet, foes = fight.tactics, me.data, fight.foes_of(me)
    if not foes: return  # noqa: E701  # pylint: disable=multiple-statements
    # leave a laughing foe alone: damage gives it a save to stop (unless that's all there is)
    if tactics.get("spare_laughing"):
        foes = [foe for foe in foes if "laughing" not in foe.fx] or foes
    cap = (
        fight.captive
        if fight.captive and not fight.captive.gone and not fight.captive.dead
        else None
    )
    rescuers = [
        friend for friend in fight.friends_of(me) if cap and friend.name in cap.data["rescuers"]
    ]
    # screening: everyone hits whoever is nearest the rescuer
    screen = tactics.get("screen") and cap and not cap.data["freed"] and rescuers

    # else whoever is nearest him
    def near_cap(foe):
        return (
            (
                min(fight.dist(foe, rescuer) for rescuer in rescuers)
                if screen
                else fight.grid.dist(foe.pos, cap.pos)
            )
            if cap
            else 0
        )

    def choose(pool):
        return next((foe for foe in pool if foe.name == tactics.get("focus")), None) or min(
            pool, key=lambda x: (near_cap(x), x.hp, fight.dist(me, x))
        )
    down = fight.downed(me)
    # get Chamas on his feet
    if not down and cap and cap.data["freed"] and (not cap.up or "restored" not in cap.fx):
        down = [cap]
    lt = next((foe for foe in foes if foe.name == tactics.get("laugh_at")), None)
    # Laughter before healing
    if (
        tactics.get("laugh_first")
        and me.name == "G'Norma"
        and lt
        and not me.conc
        and me.res["slots"] >= 2
    ):
        down = []
        hurt = []
    else:
        hurt = (
            down
            or sorted(
                (
                    friend
                    for friend in fight.friends_of(me)
                    if friend.hp <= friend.max * tactics["heal_at"]
                ),
                key=lambda a: a.hp / a.max,
            )
        )[:1]
    if screen and me in rescuers:
        down = hurt = []  # the rescuer goes straight for him
    healers = [
        friend
        for friend in fight.friends_of(me)
        if friend.res["loh"]
        or (friend.res["slots"] and "cure_wounds" in friend.data.get("spells", []))
    ]
    # healing: magic before potions (Joseph, 2026-12-13); all of it by touch
    if (
        hurt
        and (me.res["loh"] or (me.res["slots"] and "cure_wounds" in sheet.get("spells", [])))
        and fight.approach(me, hurt[0], 1)
    ):
        patient = hurt[0]
        if me.res["loh"]:  # Lay on Hands takes Blaze's action
            amount = min(
                me.res["loh"], patient.max - patient.hp if patient.up and patient.pc else 5
            )
            me.res["loh"] -= amount
            fight.heal(patient, amount, f"{me.name}'s Lay on Hands")
            return
        me.res["slots"] -= 1
        fight.heal(patient, fight.roll(f"1d8+{sheet['spell_mod']}"), f"{me.name}'s Cure Wounds")
        return
    if down and me.res["potion"] and not healers and fight.approach(me, down[0], 1):
        me.res["potion"] -= 1
        fight.heal(down[0], fight.roll("2d4+2"), f"{me.name}'s potion")
        return
    if (
        me.hp <= me.max * tactics["heal_at"]
        and me.res["potion"]
        and not healers
        and not (screen and me in rescuers)
    ):
        me.res["potion"] -= 1
        fight.heal(me, fight.roll("2d4+2"), f"{me.name}'s potion")
        return
    # a rescuer goes to the captive and spends an action on his chains: d20 + Str or Dex (forcing or
    # picking) + proficiency
    if cap and not cap.data["freed"] and me.name in cap.data["rescuers"]:
        if fight.approach(me, cap, 1):
            ab = max(
                statblock.mod(sheet["abilities"]["str"]), statblock.mod(sheet["abilities"]["dex"])
            )
            if fight.d20() + ab + sheet.get("prof", 2) >= cap.data["dc"]:
                cap.data["freed"] = True
                fight.log(f"  {me.name} frees {cap.name}")
            else:
                fight.log(f"  {me.name} struggles with {cap.name}'s frame")
        return
    # once Chamas is out (Joseph): they fight their way to an open door, gather by it, then go
    # together, dragging out anyone who falls (dragging halves speed)
    if fight.out and tactics.get("fight_out"):
        open_ = [
            square
            for square in fight.grid.exits.values()
            if square not in {foe.pos for foe in foes}
        ]

        def near(unit):
            return any(fight.grid.dist(unit.pos, square) <= 1 for square in open_)
        down = fight.downed(me)
        # someone can drag each fallen friend
        carried = all(
            any(fight.grid.dist(fallen.pos, friend.pos) <= 1 for friend in fight.friends_of(me))
            for fallen in down
        )
        if (
            open_
            and not fight.leaving
            and carried
            and len(down) < len(fight.friends_of(me))
            and all(near(friend) for friend in fight.friends_of(me))
        ):
            fight.leaving = True
            fight.log("  the party makes a break for it")
        if fight.leaving and open_:
            drag = next(
                (fallen for fallen in down if fight.grid.dist(fallen.pos, me.pos) <= 1), None
            )
            # back for a fallen friend
            if down and not drag:
                fight.approach(me, min(down, key=lambda x: fight.dist(me, x)), 1)
                return
            if drag: me.move //= 2  # noqa: E701  # pylint: disable=multiple-statements
            door = min(open_, key=lambda c: fight.grid.dist(me.pos, c))
            prev = fight.grid.paths(me.pos, fight.walls(me))
            if door in prev:
                route = fight.grid.route(prev, door)
                fight.walk(me, route)
                if drag and me.pos in route and route.index(me.pos):
                    drag.pos = route[route.index(me.pos) - 1]
            if me.pos == door and me.move > 0 and me.up:
                me.gone = True
                fight.log(f"  {me.name} gets out" + (f", dragging {drag.name}" if drag else ""))
                if drag: drag.gone = True  # noqa: E701  # pylint: disable=multiple-statements
            return
        if open_ and not near(me):
            fight.approach(
                me,
                types.SimpleNamespace(pos=min(open_, key=lambda c: fight.grid.dist(me.pos, c))),
                1,
            )
        if open_ and near(me):
            me.move = 0  # hold by the door and fight from there
        blockers = [foe for foe in foes if foe.pos in fight.grid.exits.values()]
        if not open_ and blockers:
            tactics = dict(
                tactics, focus=min(blockers, key=lambda x: (fight.dist(me, x), x.hp)).name
            )

    # melee characters walk to their foe (around the screen if they must)
    # melee_throw: with nobody in reach and no way to get there, a melee character throws (darts,
    # javelins) instead
    def in_reach():
        return any(fight.within(me, foe, fight.reach(me)) for foe in foes)
    throw = (
        tactics.get("melee_throw")
        and me.melee_class
        and not in_reach()
        and not fight.approach(me, choose(foes), fight.reach(me))
        and not in_reach()
    )
    if (
        me.melee_class
        and not throw
        and not (
            me.name == "Blaze"
            and tactics["blaze_javelins"]
            and me.res["javelins"]
            and not fight.engaged(me)
        )
    ):
        foe = choose(foes)
        if not fight.approach(me, foe, fight.reach(me)):
            near = [foe for foe in foes if fight.within(me, foe, fight.reach(me))]
            if not near: return  # noqa: E701  # pylint: disable=multiple-statements
            foe = choose(near)
        if (
            me.name == "Thun"
            and tactics["booming_blade"]
            and "booming_blade" in sheet.get("cantrips", [])
        ):
            if fight.attack(me, foe, weapon(sheet["melee"], True)):
                foe.fx.add("bb_mark")
        else:
            hit = fight.attack(me, foe, weapon(sheet["melee"], True))
            if (
                hit
                and "divine_smite" in sheet.get("spells", [])
                and foe.up
                and foe.data.get("just_broke") != me.name
                and (me.res["free_smite"] or me.res["slots"])
            ):
                me.res["free_smite" if me.res["free_smite"] else "slots"] -= 1
                fight.hurt(foe, fight.roll("2d8"), f"{me.name}'s smite", magic=True)
        if "bonus_attack" in sheet and foe.up:  # Martial Arts, then Flurry of Blows for a ki point
            fight.attack(me, foe, weapon(sheet["bonus_attack"], True))
            if me.res["ki"] and foe.up:
                me.res["ki"] -= 1
                fight.attack(me, foe, weapon(sheet["bonus_attack"], True))
        return
    # the rest need to see their foe: step out to where they can, or knock the screen over
    seen = [foe for foe in foes if fight.sees(me, foe)]
    wanted = next((foe for foe in foes if foe.name == tactics.get("focus")), None)
    if (
        not seen or (wanted and wanted not in seen) or me.name == tactics.get("knock_screen")
    ) and "screen" in fight.grid.furniture:
        if fight.grid.next_to(me.pos, "screen"):
            del fight.grid.furniture["screen"]
            fight.log(f"  {me.name} knocks the screen over")
            return
        if not seen or me.name == tactics.get("knock_screen"):
            prev = fight.grid.paths(me.pos, fight.walls(me))
            spots = [
                square
                for square in prev
                if fight.grid.next_to(square, "screen") and square not in fight.taken(me)
            ]
            if spots:
                fight.walk(
                    me,
                    fight.grid.route(
                        prev, min(spots, key=lambda c: len(fight.grid.route(prev, c)))
                    ),
                )
            if fight.grid.next_to(me.pos, "screen") and not any(
                fight.sees(me, foe) for foe in foes
            ):
                return  # it takes the action next turn
    if not seen and not fight.step_to_see(me, foes):
        return
    # go where she can see her
    if me.name == "G'Norma" and lt and not me.conc and me.res["slots"] >= 2:
        fight.step_to_see(me, [lt])
    seen = [foe for foe in foes if fight.sees(me, foe)]
    foe = choose(seen)
    # openers: control and buffs, keeping a slot back for Cure Wounds
    if me.name == "G'Norma":
        if me.res["bi"]:
            ally = next(
                (
                    friend
                    for friend in fight.friends_of(me)
                    if friend is not me and "inspired" not in friend.fx
                ),
                None,
            )
            if ally:
                me.res["bi"] -= 1
                ally.fx.add("inspired")
        lt = (
            next((foe for foe in seen if foe.name == tactics["laugh_at"]), None)
            if tactics.get("laugh_at")
            else max(seen, key=lambda x: x.hp)
        )
        if (
            lt
            and tactics["gnorma_table"]
            and not tactics.get("mindless")
            and not me.conc
            and me.res["slots"] >= 2
            and not any("laughing" in foe.fx for foe in fight.foes_of(me))
        ):
            me.res["slots"] -= 1
            foe = lt
            if not fight.save(foe, "wis", sheet["spell_dc"]):
                foe.laughed_dc = sheet["spell_dc"]
                fight.concentrate(me, "laughing", foe)
                foe.fx.add("prone")
                fight.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} collapses laughing")
            else:
                fight.log(f"  G'Norma: Tasha's Hideous Laughter, {foe.name} shrugs it off")
            return
        if tactics["bane"] and not me.conc and me.res["slots"] >= 2:
            me.res["slots"] -= 1
            if not fight.save(foe, "cha", sheet["spell_dc"]):
                fight.concentrate(me, "bane", foe)
                fight.log("  G'Norma: Bane")
            return
        if tactics["gnorma_table"] and ("laughing" in foe.fx or fight.rng.random() < 0.5):
            fight.log("  G'Norma: Vicious Mockery")
            if not fight.save(foe, "wis", sheet["spell_dc"]):
                foe.fx.add("mocked")
                fight.hurt(foe, fight.roll("1d4"), "Vicious Mockery", magic=True)
            return
    if (
        me.name == "Nokka"
        and tactics["faerie_fire"]
        and "faerie_fire" in sheet.get("spells", [])
        and not me.conc
        and me.res["slots"] >= 2
    ):
        me.res["slots"] -= 1
        if not fight.save(foe, "dex", sheet["spell_dc"]):
            fight.concentrate(me, "faerie_fire", foe)
            fight.log(f"  Nokka: Faerie Fire outlines {foe.name}")
        else:
            fight.log("  Nokka: Faerie Fire misses")
        return
    if "magic_missile" in sheet.get("spells", []) and (me.res["slots"] or me.res["sp"] >= 2):
        if me.res["slots"]:
            me.res["slots"] -= 1
        else:
            me.res["sp"] -= 2  # Flexible Casting
        fight.log(f"  {me.name}: Magic Missile")
        fight.hurt(foe, fight.roll("3d4+3"), "Magic Missile", magic=True)
        return
    if me.name == "Blaze" and me.res["javelins"]:
        me.res["javelins"] -= 1
        fight.attack(me, foe, weapon(sheet["ranged"], False))
        return
    if sheet["ranged"].get("ammo") and not me.res["javelins"]:
        return  # out of javelins (melee_throw)
    fight.attack(me, foe, weapon(sheet["ranged"], False))


# ---------- many fights ----------
def batch(make_units, tactics=None, runs=2000, seed=1, fight=None):
    """Run that many fights (runs); counts, not percentages. make_units() -> (a fresh list of
    placed Units, a fresh Grid). fight: the Fight class to use (a subclass such as
    haunts.HauntFight), Fight by default."""
    rng = random.Random(seed)
    out = {"fights": runs}

    def tally(key, amount=1):
        out[key] = out.get(key, 0) + amount

    rounds = []
    for _ in range(runs):
        units, grid = make_units()
        played = (fight or Fight)(units, grid, tactics, rng=rng).run()
        tally(played.result)
        if played.result == "win":
            rounds.append(played.round)
        if played.captive:
            tally("captive_freed", played.captive.data["freed"])
            tally("captive_out", played.out)
            tally("captive_died", played.captive.dead)
            tally("captive_out_and_" + played.result, played.out)
        pcs = [unit for unit in played.units if unit.pc]
        drops = sum(unit.hp == 0 or unit.dead for unit in pcs)
        tally("pcs_got_out", sum(unit.gone for unit in pcs))
        tally("fights_with_a_pc_down", drops > 0)
        tally("pcs_down_at_end", drops)
        tally("pc_deaths", sum(unit.dead for unit in pcs))
        tally(
            "fights_a_potion_was_drunk",
            any(unit.res["potion"] < unit.start["potion"] for unit in pcs),
        )
        for key in ("potion", "slots", "ki", "loh", "bi", "javelins", "sp"):
            tally("used_" + key, sum(unit.start[key] - unit.res[key] for unit in pcs))
            out.setdefault("had_" + key, sum(unit.start[key] for unit in pcs) * runs)
        tally("pc_hp_lost", sum(unit.max - unit.hp for unit in pcs))
    for key in ("win", "loss", "escaped", "withdrew", "timeout"):
        out.setdefault(key, 0)
    out["avg_rounds_to_win"] = round(sum(rounds) / len(rounds), 1) if rounds else None
    out["win_rounds"] = {length: rounds.count(length) for length in sorted(set(rounds))}
    out["avg_pc_hp_lost"] = round(out.pop("pc_hp_lost") / runs, 1)
    return out
