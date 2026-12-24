"""Monster stat blocks for Joseph's sims, laid out for D&D Beyond's homebrew Create Monster form.
python3 -m lib.statblock brass_peryton  (or a .json path)  prints the form fields, in form order
In code: ddb("brass_peryton") gives them as JSON-ready data, ddb_text() as Markdown.
In code: block = find("brass_peryton"); block["hp"], attack(block, "Gore") etc. give the sims
their numbers.
find() reads a monster's checked settings (lib/configs/monsters, settings.py) when it has them, and
lib/monsters/<key>.json when it doesn't yet.
"""

import json
import os
import re
import sys
import pathlib

import lib.settings


def mod(score: int) -> int:
    return (score - 10) // 2


def avg(dice: str) -> int:  # "2d6+3" -> 10
    total = 0.0
    for sign, count, sides, flat in re.findall(r"([+-]?)\s*(?:(\d*)d(\d+)|(\d+))", dice):
        value = int(count or 1) * (int(sides) + 1) / 2 if sides else int(flat)
        total += -value if sign == "-" else value
    return int(total)


def spaced(dice: str) -> str:
    return re.sub(r"\s*([+-])\s*", r" \1 ", dice)


def load(path: str | os.PathLike[str]) -> lib.settings.JsonObject:
    block: lib.settings.JsonObject = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return block


def save(block: lib.settings.JsonObject, ability: str) -> int:
    return mod(block["abilities"][ability])


# an action as the sims' {"hit", "dice", "bonus"}: "2d8+4" -> dice 2d8, bonus 4
def weapon(block: lib.settings.JsonObject, name: str) -> lib.settings.JsonObject:
    action = attack(block, name)
    dice, _, bonus = action["damage"].partition("+")
    return {"hit": action["to_hit"], "dice": dice, "bonus": int(bonus or 0)}


def attack(block: lib.settings.JsonObject, name: str) -> lib.settings.JsonObject:
    return next(action for action in block["actions"] if action["name"] == name)


def is_attack(action: lib.settings.JsonObject) -> bool:
    """Whether an action is an attack. A monster with settings says so with kind ("" when it isn't:
    every action gives every field); an old stat block in lib/monsters, by having a to_hit."""
    return bool(action["kind"]) if "kind" in action else "to_hit" in action


def render_action(action: lib.settings.JsonObject) -> str:
    """One action as D&D Beyond's text: an attack written out in full, anything else as its name and
    text."""
    if not is_attack(action):
        return f"{action['name']}. {action['text']}"
    kind = action.get("kind") or ("Melee Weapon" if action.get("reach") else "Ranged Weapon")
    rng = f"reach {action['reach']} ft." if action.get("reach") else f"range {action['range']} ft."
    hit = f"{avg(action['damage'])} ({spaced(action['damage'])}) {action['type']} damage"
    if action.get("extra"):
        hit += (
            f" plus {avg(action['extra'])} ({spaced(action['extra'])}) {action['extra_type']}"
            " damage"
        )
    return (
        f"{action['name']}. {kind} Attack: +{action['to_hit']} to hit, {rng},"
        f" {action.get('target') or 'one target'}. Hit: {hit}."
        + (" " + action["text"] if action.get("text") else "")
    )


MONSTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monsters")


def find(key: str) -> lib.settings.JsonObject:
    """A monster's stat block as a plain dict: its settings (defaults, checked) if it has a settings
    file, otherwise lib/monsters/<key>.json. A monster's settings also hold its own settings beside
    the stat block (the scarecrow's glare).
    """
    if os.path.exists(lib.settings.monster_files(key)[0]):
        return lib.settings.monster(key).as_dict()
    return load(os.path.join(MONSTERS, key + ".json"))


def keys() -> list[str]:
    """Every monster with a stat block: the ones in lib/monsters and the ones with settings
    files."""
    old = [name[:-5] for name in os.listdir(MONSTERS) if name.endswith(".json")]
    new = [
        name[: -len(".defaults.json")]
        for name in os.listdir(os.path.join(lib.settings.CONFIGS, "monsters"))
        if name.endswith(".defaults.json")
    ]
    return sorted(set(old) | set(new))


def ddb(monster: str | lib.settings.JsonObject) -> lib.settings.JsonObject:
    """A monster's D&D Beyond Create Monster fields as plain data (JSON-ready), in form order.
    monster: a monster's key ("brass_peryton", read with find()) or the stat block itself as a dict.
    -> {"name", "fields": [[label, value], ...], "sections": [[title, [line, ...]], ...], "notes"}
    """
    block = find(monster) if isinstance(monster, str) else monster
    scores = block["abilities"]
    rows = [
        ("Name", block["name"]),
        ("Size", block.get("size", "")),
        ("Type", block["type"]),
        ("Alignment", block.get("alignment", "")),
        ("Armor Class", block["ac"]),
        ("Armor Class Type", block.get("ac_type", "")),
        ("Hit Points", block["hp"]),
        ("Hit Dice", block.get("hit_dice", "")),
        # 0: it doesn't move that way
        (
            "Movement",
            ", ".join(
                f"{mode} {feet} ft."
                for mode, feet in block.get("speed", {}).items()
                if feet or mode == "walk"
            ),
        ),
        ("Challenge Rating", block.get("cr", "")),
        *[(ability.upper(), f"{score} ({mod(score):+d})") for ability, score in scores.items()],
        ("Saving Throws", block.get("saves", "")),
        ("Skills", block.get("skills", "")),
        ("Damage Vulnerabilities", block.get("vulnerable", "")),
        ("Damage Resistances", block.get("resist", "")),
        ("Damage Immunities", block.get("immune", "")),
        ("Condition Immunities", block.get("condition_immune", "")),
        ("Senses", block.get("senses", "")),
        ("Passive Perception", block.get("passive", 10 + mod(scores["wis"]))),
        ("Languages", block.get("languages", "")),
    ]
    sections = [
        [
            title,
            [
                render_action(action) if key == "actions" else f"{action['name']}. {action['text']}"
                for action in block[key]
            ],
        ]
        for title, key in (
            ("Special Traits", "traits"),
            ("Actions", "actions"),
            ("Bonus Actions", "bonus_actions"),
            ("Reactions", "reactions"),
        )
        if block.get(key)
    ]
    # a monster with settings has an empty one when it has none
    if block.get("legendary", {}).get("actions"):
        legendary = block["legendary"]
        sections.append([
            "Legendary Actions (tick the box)",
            [legendary["intro"]]
            + [f"{action['name']}. {action['text']}" for action in legendary["actions"]],
        ])
    return {
        "name": block["name"],
        "fields": [[label, value] for label, value in rows if value != ""],
        "sections": sections,
        "notes": block.get("notes", ""),
    }


def ddb_text(monster: str | lib.settings.JsonObject) -> str:
    """ddb() as Markdown, ready to type into D&D Beyond."""
    form = ddb(monster)
    out = (
        ["# " + form["name"] + " (D&D Beyond: Homebrew > Create Monster)", ""]
        + [f"- **{label}:** {value}" for label, value in form["fields"]]
    )
    for title, lines in form["sections"]:
        out += ["", f"## {title}", ""] + (
            lines[:1] + [""] + lines[1:] if title.startswith("Legendary") else lines
        )
    if form["notes"]:
        out += ["", "## Notes (not for the form)", "", form["notes"]]
    return "\n".join(out) + "\n"


def main() -> None:
    """The command line (see the top of this file)."""
    arg = sys.argv[1]
    print(ddb_text(load(arg) if arg.endswith(".json") else arg), end="")


if __name__ == "__main__":
    main()
