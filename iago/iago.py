"""Iago Drastrom vs the level-2 party, the night he climbs out of the grave they dug for Loren.
Plain Python 3, stdlib only. Runs on ../lib/engine.py through ../lib/haunts.py. His numbers:
../lib/monsters/iago_drastrom.json (partly a guess).
python3 -m iago.iago --log --seed 7             one fight, blow by blow
python3 -m iago.iago --fights 2000              counts over many fights
python3 -m iago.iago '{"gasping": true}'        he's still half-suffocated: he starts at half HP
python3 -m iago.iago '{"version": "level5"}'    a bigger Iago (see VERSIONS)
python3 -m iago.iago '{"hunt_casters": true}'   he goes for the nearest spellcaster

VERSIONS (Dec 23, for Joseph to pick "a big deal, not boss-level"); every number past the
doc's stat block is a guess:
  standard  the default, Joseph's pick (Dec 25): level5 at 90 HP, without Dreadful Aspect
  sheet   the stat block in NPCs & Entities as it is: level 3, 39 HP, one axe swing, a smite on
          a hit (3 first-level slots)
  kit     the same level 3, plus what a level 3 Oathbreaker has that the sim left out: Dreadful
          Aspect (Channel Divinity, his action: everyone within 30 ft makes a DC 12 Wisdom save or
          is frightened of him for a minute; a frightened character can't move closer to him and
          gets a new save only when it ends its turn more than 30 ft away) and Lay on Hands (15 HP
          on himself, his action, once he's at 40% HP or less)
  level4  kit at level 4: 52 HP, Str 18 (his level 4 increase), axe +6 for 1d12+4, Lay on
          Hands 20
  level5  kit at level 5: 65 HP, Str 18, Extra Attack (two swings), axe +7 for 1d12+4, 4 first-
          and 2 second-level slots (a second-level smite is 3d8, used first), Dreadful Aspect
          DC 13, Lay on Hands 25"""

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.settings

SCENE: lib.settings.JsonObject = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    "gasping": False,
    "version": "standard",
    "hunt_casters": False,
    # on the grounds, a few steps from the grave
    "party_at": [[2, 2], [3, 2], [2, 1], [4, 1], [3, 1]],
    "iago_at": [3, 5],
}

KIT: lib.settings.JsonObject = {"aspect_dc": 12, "lay_on_hands": 15}
VERSIONS: dict[str, lib.settings.JsonObject] = {
    "sheet": {},
    "kit": dict(KIT),
    "level4": {**KIT, "hp": 52, "hit": 6, "dmg": "1d12+4", "lay_on_hands": 20},
    "level5": {
        **KIT,
        "hp": 65,
        "hit": 7,
        "dmg": "1d12+4",
        "lay_on_hands": 25,
        "attacks": 2,
        "slots": 4,
        "second_level_slots": 2,
        "aspect_dc": 13,
    },
}
# Joseph's pick (Dec 25): level 5 at 90 HP, without Dreadful Aspect (it costs him his action)
VERSIONS["standard"] = {**VERSIONS["level5"], "hp": 90, "aspect_dc": 0}

ASPECT_RANGE = 6  # squares: Dreadful Aspect reaches 30 ft, and its fear lets go beyond 30 ft
FEAR_ROUNDS = 10  # a minute
CASTER_CLASSES = ("sorcerer", "bard", "artificer")


class IagoFight(lib.haunts.HauntFight):
    """Dreadful Aspect's fear: a frightened character can't move closer to Iago, and only shakes
    it off when it ends a turn more than 30 ft from him. It ends after a minute."""

    def iago(self) -> lib.engine.Unit | None:
        return next((unit for unit in self.units if unit.data.get("is_iago")), None)

    def approach(self, mover: lib.engine.Unit, goal: lib.engine.Placed, sq: int = 1) -> bool:
        iago = self.iago()
        near_iago = iago is not None and iago.up and self.dist(mover, iago) <= ASPECT_RANGE
        if mover.data.get("iago_fear") and iago is not None and near_iago:
            if self.within(mover, goal, sq):
                return True
            # every useful step toward a goal nearer Iago is a step closer to him
            if goal is iago or self.dist(goal, iago) < self.dist(mover, iago):
                return False
        return super().approach(mover, goal, sq)

    def turn(self, actor: lib.engine.Unit) -> None:
        super().turn(actor)
        fear = actor.data.get("iago_fear")
        if not fear or not actor.up:
            return
        iago = self.iago()
        far = iago is not None and self.dist(actor, iago) > ASPECT_RANGE
        if self.round >= fear["until"] or (far and self.save(actor, "wis", fear["dc"])):
            actor.data["iago_fear"] = None
            actor.fx.discard("frightened")
            self.log(f"  {actor.name} is no longer frightened of Iago")


def dreadful_aspect(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool:
    """His Channel Divinity, on his first turn with two or more of the party within 30 ft. True
    if he used it (his action)."""
    if not me.data.get("aspect_dc") or not me.res.get("aspect", 0):
        return False
    near = [foe for foe in fight.foes_of(me) if fight.within(me, foe, ASPECT_RANGE)]
    if len(near) < 2:
        return False
    me.res["aspect"] = 0
    fight.log(f"   Iago's Dreadful Aspect (DC {me.data['aspect_dc']})")
    for foe in near:
        if not fight.save(foe, "wis", me.data["aspect_dc"]):
            foe.fx.add("frightened")
            foe.data["fear_dc"] = 99  # haunts' every-turn save doesn't apply to this fear
            foe.data["iago_fear"] = {"dc": me.data["aspect_dc"], "until": fight.round + FEAR_ROUNDS}
            fight.log(f"   {foe.name} is frightened of Iago")
    return True


def lay_on_hands(fight: lib.engine.Fight, me: lib.engine.Unit) -> bool:
    """Lay on Hands on himself, his action (2014 rules), once he's at 40% HP or less. True if he
    used it."""
    if not me.res.get("lay", 0) or me.hp > 0.4 * me.max:
        return False
    amount = min(me.res["lay"], me.max - me.hp)
    me.res["lay"] -= amount
    fight.heal(me, amount, "Iago's Lay on Hands")
    return True


def hunt(fight: lib.engine.Fight, me: lib.engine.Unit) -> lib.engine.Unit | None:
    """hunt_casters: he goes for the nearest spellcaster still standing, walking past the
    others."""
    casters = [foe for foe in fight.foes_of(me) if foe.data.get("class") in CASTER_CLASSES]
    if not casters:
        return lib.engine.pick_target(fight, me)
    beside = [caster for caster in casters if fight.within(me, caster, 1)]
    if me.target in beside:
        return me.target
    return min(beside or casters, key=lambda caster: (fight.dist(me, caster), caster.hp))


def smite(fight: lib.engine.Fight, me: lib.engine.Unit, target: lib.engine.Unit) -> None:
    """A smite on a hit while he has slots, second-level ones (3d8) first."""
    if me.res.get("second_level_slots", 0):
        me.res["second_level_slots"] -= 1
        fight.hurt(target, fight.roll("3d8"), "Iago's smite", magic=True)
    elif me.res["slots"]:
        me.res["slots"] -= 1
        fight.hurt(target, fight.roll("2d8"), "Iago's smite", magic=True)


def blackguard(fight: lib.engine.Fight, me: lib.engine.Unit) -> None:
    """Iago as a foe: Dreadful Aspect, then Lay on Hands when he needs it, otherwise his axe, as
    many swings as he has, a smite on every hit while he has slots."""
    if dreadful_aspect(fight, me) or lay_on_hands(fight, me):
        return
    for _ in range(me.data.get("attacks", 1)):
        if fight.tactics.get("hunt_casters"):
            me.target = hunt(fight, me)
        else:
            me.target = lib.engine.pick_target(fight, me)
        if not me.target or not fight.approach(me, me.target, 1):
            return
        if fight.attack(me, me.target, me.data["weapon"]) and me.target.up:
            smite(fight, me, me.target)


def version(cfg: lib.settings.JsonObject) -> lib.settings.JsonObject:
    """The version's numbers, with any "iago" changes on top."""
    if cfg["version"] not in VERSIONS:
        raise ValueError(f"version: {cfg['version']!r} is not one of {sorted(VERSIONS)}")
    return {**VERSIONS[cfg["version"]], **cfg.get("iago", {})}


def make_iago(numbers: lib.settings.JsonObject) -> lib.engine.Unit:
    """Iago from his stat block, with a version's numbers on top."""
    iago = lib.engine.monster("iago_drastrom", brain=blackguard)
    iago.data["is_iago"] = True
    if "hp" in numbers:
        iago.hp = iago.max = numbers["hp"]
    weapon = iago.data["weapon"]
    iago.data["weapon"] = {
        **weapon,
        "hit": numbers.get("hit", weapon["hit"]),
        "dmg": numbers.get("dmg", weapon["dmg"]),
    }
    for key in ("attacks", "aspect_dc"):
        if key in numbers:
            iago.data[key] = numbers[key]
    iago.res["slots"] = numbers["slots"] if "slots" in numbers else iago.data["slots"]
    iago.res["second_level_slots"] = numbers.get("second_level_slots") or 0
    iago.res["aspect"] = 1
    iago.res["lay"] = numbers.get("lay_on_hands") or 0
    return iago


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    iago = make_iago(version(cfg))
    if cfg["gasping"]:
        iago.hp = iago.max // 2
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    iago.pos = tuple(cfg["iago_at"])
    return pcs + [iago], lib.grid.Grid(lib.haunts.box(8, 8, "the grounds"))


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    tactics = {"hunt_casters": cfg["hunt_casters"], **cfg.get("tactics", {})}
    if version(cfg).get("aspect_dc"):
        # a frightened melee character who can't close in throws instead
        tactics.setdefault("melee_throw", True)
    return cfg, tactics


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=IagoFight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = IagoFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {
        "result": fight.result,
        "rounds": fight.round,
        "log": ["On the grounds, by the open grave"] + fight.lines,
    }


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()
