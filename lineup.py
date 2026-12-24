"""Run Echo House fights in any order, back to back or with rests between, and carry the party's
state through.
    python3 lineup.py "gallery, gremlins, short rest, ghouls" [--runs 2000] [--level 2] [--log
    --seed 7]
Names between commas, in the order they happen. Two fights with nothing between them run back to
back.
Fights:  gallery, gremlins, gremlins stronger, ghouls, scullery, spirits, iago, banshee stairs,
         breakfast (Mara's echo, Room 15), tower (Mara's body, Room 26), golem (the first smash;
         level 2, last only), peryton foyer (it flees at half HP, a win), peryton tower (the tower
         shaft, Room 5a, the peryton at full HP)
Rests (Estate Metaphysics, Rest and safe places):
  short rest   about an hour: each character spends Hit Dice while they're hurt; Thun's ki comes
               back
  long rest    8 hours in the house: slots, ki, Lay on Hands, Bardic Inspiration, sorcery points,
               Hit Dice and drained maximum HP come back, but no hit points
  parlor       24 hours in the Parlor (a Safe Place): a long rest and full hit points
Between fights (my choice, marked * in the report): the dead stay dead; anyone at 0 HP is stable,
and Blaze gives them 1 point of Lay on Hands while he has points, so they can fight; anyone still at
0 sits out the next fight. Potions (one each to start) don't come back. A run stops at the first
fight the party loses. A fight's own settings can follow its name in braces, e.g. "ghouls {"effect":
"frightened"}"."""

import importlib.util
import json
import os
import random
import re
import sys
import types
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
sys.path.insert(0, os.path.join(HERE, "party"))
import engine
from load import hit_dice

from load import PARTY  # party/load.py: Joseph's party, in marching order

RESTS = ("short rest", "long rest", "parlor")


def load_module(folder, name):
    sys.path.insert(0, os.path.join(HERE, folder))
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, folder, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


BANSHEE_STAIRS = {
    "belladonna": False,
    "pattern": True,
    "catch": True,
    "flier": "Nokka",
    "hover": True,
    "visage_start": True,
    "hp": 80,
    "scream_min_dice": 3,
    "descend": True,
    "last_flight": 2,
}
# name -> (folder, module, settings, the Fight class's name in the module, what to call it)
FIGHTS = {
    "gallery": (
        "gallery",
        "gallery",
        {},
        "GalleryFight",
        "Gallery: the warden and 3 death's heads, G'Norma at the harp, party surprised",
    ),
    "gremlins": ("gremlins", "gremlins", {"returns": 0}, "CellarFight", "Wine Cellar: 3 gremlins"),
    "gremlins stronger": (
        "gremlins",
        "gremlins",
        {"returns": 1},
        "CellarFight",
        "Wine Cellar: 3 gremlins, back stronger once",
    ),
    "ghouls": ("ghouls", "ghouls", {}, "GhoulFight", "Family Room: 4 ghouls, two at a time"),
    "scullery": ("scullery", "scullery", {}, "KitchenFight", "Kitchen: Mother Scullery"),
    "spirits": (
        "spirits",
        "spirits",
        {},
        "BedroomFight",
        (
            "Children's Bedroom: 2 hidden carrionettes and 2 hidden scarecrows (75% HP), one pair"
            " at each end, party surprised"
        ),
    ),
    "iago": ("iago", "iago", {}, None, "The grounds: Iago"),
    "banshee stairs": (
        "banshee",
        "banshee",
        BANSHEE_STAIRS,
        "Hooked",
        (
            "Face-stairs: the banshee (Dec 22 version; G'Norma's belladonna drops her once someone"
            " drops)"
        ),
    ),
    "breakfast": ("mara", "mara", {}, "-", "Master's Library: Mara's echo and her guards"),
    "tower": ("mara", "armor", {}, "TowerFight", "Tower Chamber: Mara's body"),
    "golem": (None, None, {}, None, "Amethyst Cavity: the golem's first smash"),
    # the brass peryton, on its own engine (peryton/): Joseph, Dec 23: a Foyer fight and a tower
    # fight, none in the Gallery
    "peryton foyer": (
        "peryton",
        "peryton",
        {"tower": False},
        "peryton",
        "Foyer: the brass peryton (it flees at half HP)",
    ),
    "peryton tower": (
        "peryton",
        "peryton",
        {"start": "tower"},
        "peryton",
        "Tower shaft: the brass peryton at full HP",
    ),
}
# not on lib/engine.py
OWN_ENGINE = {n for n, f in FIGHTS.items() if f[3] == "peryton" or n == "golem"}


def parse(text):
    """The steps in a lineup's text: each fight or rest by name, in order, with any settings given
    in braces. An unknown name stops with a list of the names."""
    steps = []
    for part in re.split(r",(?![^{]*})", text):
        part = part.strip()
        if not part: continue  # noqa: E701  # pylint: disable=multiple-statements
        m = re.match(r"([^{]+?)\s*(\{.*\})?$", part)
        name, over = m.group(1).strip().lower(), json.loads(m.group(2)) if m.group(2) else {}
        if name in RESTS:
            steps.append(("rest", name, {}))
        elif name in FIGHTS:
            steps.append(("fight", name, over))
        else:
            raise SystemExit(
                f"Unknown fight or rest: {name!r}. Fights: {', '.join(FIGHTS)}. Rests:"
                f" {', '.join(RESTS)}."
            )
    return steps


class Party:
    """The party between fights."""

    def __init__(self, level):
        self.level = level
        self.dice = hit_dice()
        self.pcs = {
            u.name: {
                "hp": u.hp,
                "top": u.max,
                "max": u.max,
                "res": dict(u.res),
                "start": dict(u.res),
                "dead": False,
                "hd": level,
            }
            for u in engine.party(level, PARTY)
        }

    def ready(self):
        return [n for n in PARTY if not self.pcs[n]["dead"] and self.pcs[n]["hp"] > 0]

    def patch(self, units):
        for u in units:
            if u.pc and u.name in self.pcs:
                p = self.pcs[u.name]
                u.hp, u.max = p["hp"], p["max"]
                u.res.update(p["res"])
                u.start = dict(u.res)

    def take(self, units):
        for u in units:
            if u.name in self.pcs and (u.pc or u.d.get("swapped")):
                p = self.pcs[u.name]
                p["dead"] = p["dead"] or u.dead
                p["hp"] = max(0, u.hp)
                p["max"] = u.max
                p["res"] = {k: u.res[k] for k in p["res"]}

    def patch_up(self):
        """*Between fights: Lay on Hands brings the fallen to 1 while Blaze is up with points."""
        blaze = self.pcs["Blaze"]
        for n in PARTY:
            p = self.pcs[n]
            if (
                not p["dead"]
                and p["hp"] == 0
                and blaze["res"]["loh"]
                and not blaze["dead"]
                and blaze["hp"] > 0
            ):
                blaze["res"]["loh"] -= 1
                p["hp"] = 1

    def rest(self, kind, rng):
        """A short rest, long rest or parlor rest for everyone alive (see the top of this file)."""
        for n in PARTY:
            p = self.pcs[n]
            if p["dead"]: continue  # noqa: E701  # pylint: disable=multiple-statements
            if kind == "short rest":
                die, con = self.dice[n]
                while p["hd"] and p["hp"] < p["max"] - die // 2:
                    p["hd"] -= 1
                    p["hp"] = min(p["max"], p["hp"] + max(1, rng.randint(1, die) + con))
                p["res"]["ki"] = p["start"]["ki"]
            else:
                potions = p["res"]["potion"]
                p["res"] = dict(p["start"])
                p["res"]["potion"] = potions
                p["hd"] = self.level
                p["max"] = p["top"]
                if kind == "parlor":
                    p["hp"] = p["max"]


def make_fight(name, over, party, rng, log=False):
    """One fight set up with what the party has, not yet run (not the golem, which runs on its own
    engine)."""
    folder, modname, base, cls, _ = FIGHTS[name]
    who = party.ready()
    m = load_module(folder, modname)
    if cls == "peryton":
        return PerytonFight(m, {**base, **over}, party, rng, log)
    # a fight on the settings: the party is given when it's run, not in its settings
    if getattr(m, "FIGHT", None):
        cfg, t = m.setup({**base, **over})
        made = m.units(cfg, engine.party(party.level, who))
    else:
        cfg, t = m.setup({
            **base,
            "party": who,
            "level": party.level,
            **(
                {"file": [n for n in m.SCENE.get("file", PARTY) if n in who]}
                if "file" in getattr(m, "SCENE", {})
                else {}
            ),
            **over,
        })
        made = m.units(cfg)
    if name == "ghouls":
        us, g, res = made

        def mk():
            return m.GhoulFight(us, g, t, rng=rng, reserves=res, log=log)
    else:
        us, g = made
        fight_class = (
            engine.Fight
            if cls == "-"
            else getattr(m, cls) if cls else load_module("lib", "haunts").HauntFight
        )

        def mk():
            return fight_class(us, g, t, rng=rng, log=log)
    party.patch(us)
    return mk()


def run_fight(name, over, party, rng, log=False, seed=None):
    """One fight with what the party has; returns (result, the fight or None, extra counts)."""
    if not party.ready():
        return "loss", None, {}
    if name == "golem":
        return run_golem(party, rng)
    f = make_fight(name, over, party, rng, log).run()
    party.take(f.units)
    extra = {"swaps": getattr(f, "swaps", 0)}
    return f.result, f, extra


class PerytonFight:
    """A peryton fight (peryton/peryton.py, its own engine) in the shape run_fight needs: run(),
    result, round, lines, and units for Party.take. Its characters start with what the party has, so
    a lineup's HP and slots carry over (for a fresh party that means Nokka has her slots; peryton.py
    on its own spends them on Detect Magic first).
    """

    def __init__(self, m, tactics, party, rng, log=False):
        self.m, self.rng, self.party = m, rng, party
        self.result, self.round, self.lines, self.units = None, 0, [], []  # set by run()
        self.f = m.Fight({"tactics": {**tactics, "party": party.ready()}}, log=log)
        for c in self.f.pcs:
            p = party.pcs[c.name]
            c.hp, c.max = p["hp"], p["max"]
            c.res.update({k: p["res"][k] for k in c.res})
            c.start = dict(c.res)

    def run(self):
        """Runs the peryton fight on the lineup's dice and gathers its result, rounds, log and the
        characters' state for Party.take; returns itself."""
        token = self.m.RNG.set(self.rng)
        try:
            self.f.run()
        finally:
            self.m.RNG.reset(token)
        self.result = {"escaped": "fled"}.get(self.f.result, self.f.result)
        self.round, self.lines = self.f.round, self.f.lines
        self.units = [
            types.SimpleNamespace(
                name=c.name,
                pc=True,
                hp=c.hp,
                max=c.max,
                dead=c.dead,
                d={},
                res={**self.party.pcs[c.name]["res"], **c.res},
            )
            for c in self.f.pcs
        ]
        return self


def run_golem(party, rng):
    """The golem's first smash on its own engine (golem/), started with what the party has (level 2
    only)."""
    if party.level != 2:
        raise SystemExit("The golem sim only has the level-2 party.")
    sys.path.insert(0, os.path.join(HERE, "golem"))
    from build_parties import party as golem_party
    from golem_sim.fight import campaign

    scen = json.loads(
        Path(HERE, "golem", "scenarios", "first_smash_thun_duck9.json").read_text(encoding="utf-8")
    )
    who = party.ready()
    start = {
        n: {
            "hp": party.pcs[n]["hp"],
            "slots": {"1": party.pcs[n]["res"]["slots"]},
            "lay_on_hands": party.pcs[n]["res"]["loh"],
            "potions": party.pcs[n]["res"]["potion"],
            "sorcery_points": party.pcs[n]["res"]["sp"],
            "bardic_inspiration": party.pcs[n]["res"]["bi"],
            "ki": party.pcs[n]["res"]["ki"],
        }
        for n in who
    }
    r = campaign(
        golem_party(2, {}),
        {**scen, "party": [x for x in scen["party"] if x in start], "start": start},
        rng.randint(0, 10**9),
    )[0]
    for n in r.get("dead", []):
        party.pcs[n]["dead"] = True
    out = {"wipe": "loss"}.get(r["outcome"], r["outcome"])  # win, retreat, timeout
    return out, None, {}


def runs(text, n=2000, level=2, seed=1):
    """Runs the lineup in text n times on fresh parties: the steps, each fight's counts across the
    runs, and how many runs got through it all."""
    steps = parse(text)
    rng = random.Random(seed)
    fights = [(i, s) for i, s in enumerate(steps) if s[0] == "fight"]
    tally = {
        i: {
            "reached": 0,
            "win": 0,
            "fled": 0,
            "loss": 0,
            "retreat": 0,
            "timeout": 0,
            "other": 0,
            "deaths": 0,
            "rounds": 0,
            "wins_r": 0,
            "hp": 0,
            "slots": 0,
            "loh": 0,
            "potions": 0,
            "swaps": 0,
            "sat_out": 0,
        }
        for i, _ in fights
    }
    finished = 0
    for _ in range(n):
        party = Party(level)
        lost = False
        for i, (kind, name, over) in enumerate(steps):
            if kind == "rest":
                party.rest(name, rng)
                continue
            totals = tally[i]
            totals["reached"] += 1
            before = {
                k: {"hp": p["hp"], "res": dict(p["res"]), "dead": p["dead"]}
                for k, p in party.pcs.items()
            }
            totals["sat_out"] += sum(
                1 for k, p in party.pcs.items() if not p["dead"] and p["hp"] == 0
            )
            result, f, extra = run_fight(name, over, party, rng)
            key = result if result in ("win", "fled", "loss", "retreat", "timeout") else "other"
            totals[key] += 1
            if f and result in ("win", "fled"):
                totals["rounds"] += f.round
                totals["wins_r"] += 1
            totals["swaps"] += extra.get("swaps", 0)
            for k, p in party.pcs.items():
                b = before[k]
                totals["deaths"] += p["dead"] and not b["dead"]
                totals["hp"] += max(0, b["hp"] - p["hp"])
                for r, key2 in (("slots", "slots"), ("loh", "loh"), ("potion", "potions")):
                    totals[key2] += b["res"][r] - p["res"][r]
            if result not in ("win", "fled"):
                lost = True
                break
            party.patch_up()
        finished += not lost
    return steps, tally, finished


def report(text, n=2000, level=2, seed=1):
    """The counts from runs() written out, one line per fight or rest."""
    steps, tally, finished = runs(text, n, level, seed)
    lines = [f"{n} runs of: {text} (level {level})"]
    for i, (kind, name, over) in enumerate(steps):
        if kind == "rest":
            lines.append(f"  -- {name}")
            continue
        totals = tally[i]
        r = totals["reached"] or 1
        lines.append(
            f"  {FIGHTS[name][4]}{' ' + json.dumps(over) if over else ''}: reached"
            f" {100 * totals['reached'] / n:.0f}% of runs;"
            f" of those, won {100 * totals['win'] / r:.0f}%"
            + (f", fled {100 * totals['fled'] / r:.0f}%" if totals["fled"] else "")
            + f", lost {100 * (totals['loss'] + totals['other']) / r:.0f}%"
            + (f", retreated {100 * totals['retreat'] / r:.0f}%" if totals["retreat"] else "")
            + (
                f", still going after 20 rounds {100 * totals['timeout'] / r:.0f}%"
                if totals["timeout"]
                else ""
            )
            + f"; {totals['deaths'] / r:.2f} deaths, "
            + (
                f"{totals['rounds'] / totals['wins_r']:.1f} rounds to win, "
                if totals["wins_r"]
                else ""
            )
            + f"HP lost {totals['hp'] / r:.0f}, slots {totals['slots'] / r:.1f}, "
            f"Lay on Hands {totals['loh'] / r:.1f}, potions {totals['potions'] / r:.2f}"
            + (f", sat out {totals['sat_out'] / r:.2f}" if totals["sat_out"] else "")
            + (f", soul swaps {totals['swaps'] / r:.2f}" if totals["swaps"] else "")
        )
    lines.append(f"  the party got through it all in {100 * finished / n:.0f}% of runs")
    return "\n".join(lines)


def one_log(text, level=2, seed=1):
    """One run of the lineup in text, blow by blow, with the party's HP before each fight and after
    each rest; it stops at the first fight that isn't won or fled from."""
    party = Party(level)
    rng = random.Random(seed)
    out = []
    for kind, name, over in parse(text):
        if kind == "rest":
            party.rest(name, rng)
            out.append(
                f"=== {name}: "
                + ", ".join(
                    f"{k} {p['hp']}/{p['max']}" for k, p in party.pcs.items() if not p["dead"]
                )
            )
            continue
        out.append(
            f"=== {FIGHTS[name][4]}: "
            + ", ".join(f"{k} {p['hp']}/{p['max']}" for k, p in party.pcs.items() if not p["dead"])
        )
        result, f, _ = run_fight(name, over, party, rng, log=True)
        if f:
            out += f.lines
        else:
            out.append(f"== {result}")
        if result not in ("win", "fled"): break  # noqa: E701  # pylint: disable=multiple-statements
        party.patch_up()
    return "\n".join(out)


def main():
    """The command line (see the top of this file)."""
    a = sys.argv[1:]
    if not a or a[0].startswith("-"):
        print(__doc__)
        raise SystemExit
    text = a.pop(0)

    def opt(k, d):
        return int(a[a.index(k) + 1]) if k in a else d
    if "--log" in a:
        print(one_log(text, opt("--level", 2), opt("--seed", 1)))
    else:
        print(report(text, opt("--runs", 2000), opt("--level", 2), opt("--seed", 1)))


if __name__ == "__main__":
    main()
