"""Monster stat blocks for Joseph's sims, laid out for D&D Beyond's homebrew Create Monster form.
python3 statblock.py brass_peryton  (or a .json path)  prints the form fields, in form order
In code: ddb("brass_peryton") gives them as JSON-ready data, ddb_text() as Markdown.
In code: m = find("brass_peryton"); m["hp"], attack(m, "Gore") etc. give the sims their numbers.
find() reads a monster's checked settings (lib/configs/monsters, settings.py) when it has them, and
lib/monsters/<key>.json when it doesn't yet.
"""

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import settings


def mod(score):
    return (score - 10) // 2


def avg(dice):  # "2d6+3" -> 10
    t = 0.0
    for sign, n, d, k in re.findall(r"([+-]?)\s*(?:(\d*)d(\d+)|(\d+))", dice):
        v = int(n or 1) * (int(d) + 1) / 2 if d else int(k)
        t += -v if sign == "-" else v
    return int(t)


def spaced(dice):
    return re.sub(r"\s*([+-])\s*", r" \1 ", dice)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(m, ability):
    return mod(m["abilities"][ability])


# an action as the sims' {"hit", "dice", "bonus"}: "2d8+4" -> dice 2d8, bonus 4
def weapon(m, name):
    a = attack(m, name)
    dice, _, bonus = a["damage"].partition("+")
    return {"hit": a["to_hit"], "dice": dice, "bonus": int(bonus or 0)}


def attack(m, name):
    return next(a for a in m["actions"] if a["name"] == name)


def is_attack(a):
    """Whether an action is an attack. A monster with settings says so with kind ("" when it isn't:
    every action gives every field); an old stat block in lib/monsters, by having a to_hit."""
    return bool(a["kind"]) if "kind" in a else "to_hit" in a


def render_action(a):
    if not is_attack(a):
        return f"{a['name']}. {a['text']}"
    kind = a.get("kind") or ("Melee Weapon" if a.get("reach") else "Ranged Weapon")
    rng = f"reach {a['reach']} ft." if a.get("reach") else f"range {a['range']} ft."
    hit = f"{avg(a['damage'])} ({spaced(a['damage'])}) {a['type']} damage"
    if a.get("extra"):
        hit += f" plus {avg(a['extra'])} ({spaced(a['extra'])}) {a['extra_type']} damage"
    return (
        f"{a['name']}. {kind} Attack: +{a['to_hit']} to hit, {rng},"
        f" {a.get('target') or 'one target'}. Hit: {hit}."
        + (" " + a["text"] if a.get("text") else "")
    )


MONSTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monsters")


def find(key):
    """A monster's stat block as a plain dict: its settings (defaults, checked) if it has a settings
    file, otherwise lib/monsters/<key>.json. A monster's settings also hold its own settings beside
    the stat block (the scarecrow's glare).
    """
    if os.path.exists(settings.monster_files(key)[0]):
        return settings.monster(key).as_dict()
    return load(os.path.join(MONSTERS, key + ".json"))


def keys():
    """Every monster with a stat block: the ones in lib/monsters and the ones with settings
    files."""
    old = [f[:-5] for f in os.listdir(MONSTERS) if f.endswith(".json")]
    new = [
        f[: -len(".defaults.json")]
        for f in os.listdir(os.path.join(settings.CONFIGS, "monsters"))
        if f.endswith(".defaults.json")
    ]
    return sorted(set(old) | set(new))


def ddb(monster):
    """A monster's D&D Beyond Create Monster fields as plain data (JSON-ready), in form order.
    monster: a monster's key ("brass_peryton", read with find()) or the stat block itself as a dict.
    -> {"name", "fields": [[label, value], ...], "sections": [[title, [line, ...]], ...], "notes"}
    """
    m = find(monster) if isinstance(monster, str) else monster
    s = m["abilities"]
    rows = [
        ("Name", m["name"]),
        ("Size", m.get("size", "")),
        ("Type", m["type"]),
        ("Alignment", m.get("alignment", "")),
        ("Armor Class", m["ac"]),
        ("Armor Class Type", m.get("ac_type", "")),
        ("Hit Points", m["hp"]),
        ("Hit Dice", m.get("hit_dice", "")),
        # 0: it doesn't move that way
        (
            "Movement",
            ", ".join(f"{k} {v} ft." for k, v in m.get("speed", {}).items() if v or k == "walk"),
        ),
        ("Challenge Rating", m.get("cr", "")),
        *[(k.upper(), f"{v} ({mod(v):+d})") for k, v in s.items()],
        ("Saving Throws", m.get("saves", "")),
        ("Skills", m.get("skills", "")),
        ("Damage Vulnerabilities", m.get("vulnerable", "")),
        ("Damage Resistances", m.get("resist", "")),
        ("Damage Immunities", m.get("immune", "")),
        ("Condition Immunities", m.get("condition_immune", "")),
        ("Senses", m.get("senses", "")),
        ("Passive Perception", m.get("passive", 10 + mod(s["wis"]))),
        ("Languages", m.get("languages", "")),
    ]
    sections = [
        [
            title,
            [render_action(a) if key == "actions" else f"{a['name']}. {a['text']}" for a in m[key]],
        ]
        for title, key in (
            ("Special Traits", "traits"),
            ("Actions", "actions"),
            ("Bonus Actions", "bonus_actions"),
            ("Reactions", "reactions"),
        )
        if m.get(key)
    ]
    # a monster with settings has an empty one when it has none
    if m.get("legendary", {}).get("actions"):
        legendary = m["legendary"]
        sections.append([
            "Legendary Actions (tick the box)",
            [legendary["intro"]] + [f"{a['name']}. {a['text']}" for a in legendary["actions"]],
        ])
    return {
        "name": m["name"],
        "fields": [[k, v] for k, v in rows if v != ""],
        "sections": sections,
        "notes": m.get("notes", ""),
    }


def ddb_text(monster):
    """ddb() as Markdown, ready to type into D&D Beyond."""
    d = ddb(monster)
    out = (
        ["# " + d["name"] + " (D&D Beyond: Homebrew > Create Monster)", ""]
        + [f"- **{k}:** {v}" for k, v in d["fields"]]
    )
    for title, lines in d["sections"]:
        out += ["", f"## {title}", ""] + (
            lines[:1] + [""] + lines[1:] if title.startswith("Legendary") else lines
        )
    if d["notes"]:
        out += ["", "## Notes (not for the form)", "", d["notes"]]
    return "\n".join(out) + "\n"


def main():
    """The command line (see the top of this file)."""
    a = sys.argv[1]
    print(ddb_text(load(a) if a.endswith(".json") else a), end="")


if __name__ == "__main__":
    main()
