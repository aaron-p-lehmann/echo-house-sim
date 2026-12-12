"""Monster stat blocks for Joseph's sims, laid out for D&D Beyond's homebrew Create Monster form.
python3 statblock.py monsters/brass_peryton.json        prints the form fields, in form order
In code: m = load("monsters/brass_peryton.json"); m["hp"], attack(m, "Gore") etc. give the sims their numbers."""
import json, re, sys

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
    return (f"{a['name']}. {kind} Attack: +{a['to_hit']} to hit, {rng}, {a.get('target', 'one target')}. Hit: {hit}."
            + (" " + a["text"] if a.get("text") else ""))

def ddb_fields(m):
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
    out = ["# " + m["name"] + " (D&D Beyond: Homebrew > Create Monster)", ""]
    out += [f"- **{k}:** {v}" for k, v in rows if v != ""]
    for title, key in (("Special Traits", "traits"), ("Actions", "actions"), ("Bonus Actions", "bonus_actions"),
                       ("Reactions", "reactions")):
        if m.get(key):
            out += ["", f"## {title}", ""] + [render_action(a) if key == "actions" else f"{a['name']}. {a['text']}"
                                              for a in m[key]]
    if m.get("legendary"):
        L = m["legendary"]
        out += ["", "## Legendary Actions (tick the box)", "", L["intro"], ""] + [f"{a['name']}. {a['text']}" for a in L["actions"]]
    if m.get("notes"): out += ["", "## Notes (not for the form)", "", m["notes"]]
    return "\n".join(out) + "\n"

if __name__ == "__main__":
    print(ddb_fields(load(sys.argv[1])), end="")
