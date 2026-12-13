"""Monster stat blocks for Joseph's sims, laid out for D&D Beyond's homebrew Create Monster form.
python3 statblock.py brass_peryton  (or a .json path)  prints the form fields, in form order
In code: ddb("brass_peryton") gives them as JSON-ready data, ddb_text() as Markdown.
In code: m = load("monsters/brass_peryton.json"); m["hp"], attack(m, "Gore") etc. give the sims their numbers."""
import json, os, re, sys

def mod(score): return (score - 10) // 2
def avg(dice):   # "2d6+3" -> 10
    t = 0.0
    for sign, n, d, k in re.findall(r"([+-]?)\s*(?:(\d*)d(\d+)|(\d+))", dice):
        v = int(n or 1) * (int(d) + 1) / 2 if d else int(k)
        t += -v if sign == "-" else v
    return int(t)
def spaced(dice): return re.sub(r"\s*([+-])\s*", r" \1 ", dice)

def load(path):
    return json.load(open(path))

def save(m, ability): return mod(m["abilities"][ability])

def weapon(m, name):   # an action as the sims' {"hit", "dice", "bonus"}: "2d8+4" -> dice 2d8, bonus 4
    a = attack(m, name); dice, _, bonus = a["damage"].partition("+")
    return {"hit": a["to_hit"], "dice": dice, "bonus": int(bonus or 0)}

def attack(m, name):
    return next(a for a in m["actions"] if a["name"] == name)

def render_action(a):
    if "to_hit" not in a: return f"{a['name']}. {a['text']}"
    kind = a.get("kind") or ("Melee Weapon" if a.get("reach") else "Ranged Weapon")
    rng = f"reach {a['reach']} ft." if a.get("reach") else f"range {a['range']} ft."
    hit = f"{avg(a['damage'])} ({spaced(a['damage'])}) {a['type']} damage"
    if a.get("extra"): hit += f" plus {avg(a['extra'])} ({spaced(a['extra'])}) {a['extra_type']} damage"
    return (f"{a['name']}. {kind} Attack: +{a['to_hit']} to hit, {rng}, {a.get('target', 'one target')}. Hit: {hit}."
            + (" " + a["text"] if a.get("text") else ""))

MONSTERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monsters")

def ddb(monster):
    """A monster's D&D Beyond Create Monster fields as plain data (JSON-ready), in form order.
    monster: a name in monsters/ ("brass_peryton") or the stat block itself as a dict.
    -> {"name", "fields": [[label, value], ...], "sections": [[title, [line, ...]], ...], "notes"}"""
    m = load(os.path.join(MONSTERS, monster + ".json")) if isinstance(monster, str) else monster
    s = m["abilities"]
    rows = [("Name", m["name"]), ("Size", m["size"]), ("Type", m["type"]), ("Alignment", m["alignment"]),
            ("Armor Class", m["ac"]), ("Armor Class Type", m.get("ac_type", "")),
            ("Hit Points", m["hp"]), ("Hit Dice", m.get("hit_dice", "")),
            ("Movement", ", ".join(f"{k} {v} ft." for k, v in m["speed"].items())),
            ("Challenge Rating", m["cr"]),
            *[(k.upper(), f"{v} ({mod(v):+d})") for k, v in s.items()],
            ("Saving Throws", m.get("saves", "")), ("Skills", m.get("skills", "")),
            ("Damage Resistances", m.get("resist", "")), ("Damage Immunities", m.get("immune", "")),
            ("Condition Immunities", m.get("condition_immune", "")),
            ("Senses", m.get("senses", "")), ("Passive Perception", m.get("passive", 10 + mod(s["wis"]))),
            ("Languages", m.get("languages", ""))]
    sections = [[title, [render_action(a) if key == "actions" else f"{a['name']}. {a['text']}" for a in m[key]]]
                for title, key in (("Special Traits", "traits"), ("Actions", "actions"),
                                   ("Bonus Actions", "bonus_actions"), ("Reactions", "reactions")) if m.get(key)]
    if m.get("legendary"):
        L = m["legendary"]
        sections.append(["Legendary Actions (tick the box)", [L["intro"]] + [f"{a['name']}. {a['text']}" for a in L["actions"]]])
    return {"name": m["name"], "fields": [[k, v] for k, v in rows if v != ""], "sections": sections, "notes": m.get("notes", "")}

def ddb_text(monster):
    """ddb() as Markdown, ready to type into D&D Beyond."""
    d = ddb(monster)
    out = ["# " + d["name"] + " (D&D Beyond: Homebrew > Create Monster)", ""] + [f"- **{k}:** {v}" for k, v in d["fields"]]
    for title, lines in d["sections"]:
        out += ["", f"## {title}", ""] + (lines[:1] + [""] + lines[1:] if title.startswith("Legendary") else lines)
    if d["notes"]: out += ["", "## Notes (not for the form)", "", d["notes"]]
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    a = sys.argv[1]; print(ddb_text(load(a) if a.endswith(".json") else a), end="")
