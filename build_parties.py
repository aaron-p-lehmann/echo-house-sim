"""Write parties/party_l2.json ... party_l10.json from characters/.

    python3 build_parties.py

Each character has characters/<name>.json (level-2 numbers from the sheet, plus what the class adds
at each level), characters/subclasses/<subclass>.json (what the subclass adds), and
characters/<name>.choices.json (subclass, ability score increases, spells, infusions). Fix a fact
once there and every level picks it up. Max HP follows the house rule (max per Hit Die plus Con).
"""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).parent
WEAPONS = ("melee", "ranged", "bonus_attack", "fallback_ranged")


def apply(d, step):
    # one level's entry (set / add / features / pools / spells_always) -> merged into d
    for k, v in step.get("set", {}).items():
        d[k] = copy.deepcopy(v)
    for k, v in step.get("add", {}).items():
        d[k] = d.get(k, 0) + v
    d.setdefault("features", {}).update(step.get("features", {}))
    for name, pool in step.get("pools", {}).items():
        mine = d.setdefault("pools", {}).setdefault(name, {})
        costs = {**mine.get("costs", {}), **pool.get("costs", {})}
        mine.update(pool)
        mine["costs"] = costs
    d.setdefault("spells_always", []).extend(step.get("spells_always", []))


def build(char, level, subclass=None):
    # a character file + level -> that character's numbers at that level (subclass: try one not chosen yet)
    d = copy.deepcopy(char["base"])
    d.update(copy.deepcopy(char.get("base_extra", {})))
    d["level"], d["class"] = level, char["class"]
    choices = json.loads((ROOT / "characters" / f"{char['file']}.choices.json").read_text())
    sub = subclass or choices.get("subclass") or char.get("subclass")
    steps = [char["by_level"].get(str(n), {}) for n in range(3, level + 1)]
    if sub:
        sfile = ROOT / "characters" / "subclasses" / f"{sub}.json"
        sdata = json.loads(sfile.read_text())
        steps += [sdata["by_level"].get(str(n), {}) for n in range(1, level + 1)]
    for step in steps:
        apply(d, step)
    d["subclass"] = sub
    # numbers that come straight from the level
    d["hp"] = char["base"]["hp"] + (level - 2) * (char["hit_die"] + char["con_mod"])
    pb = 2 + (level - 1) // 4
    delta = pb - 2
    prof = char["proficient"]
    if prof.get("attacks"):
        for w in WEAPONS:
            if w in d:
                d[w]["hit"] += delta
    for s in prof.get("saves", []):
        if s in d["saves"]:
            d["saves"][s] += delta
    for sk in prof.get("skills", []):
        d[sk] += delta
    for sk in prof.get("jack_of_all_trades", []):
        d[sk] += pb // 2 - 1
    if prof.get("spell_dc") and "spell_dc" in d:
        d["spell_dc"] += delta
    if "martial_arts_die" in d:                      # monk: unarmed strikes and the sun bolt grow
        for w in ("bonus_attack", "ranged"):
            if w in d and (w == "bonus_attack" or d[w]["name"] == "Radiant Sun Bolt"):
                d[w]["dmg"] = d["martial_arts_die"] + "+" + d[w]["dmg"].split("+")[1]
    # spell slots: slot_levels by level, "slots" = the total the engine spends from
    levels = {"1": d.get("slots", 0)}
    for i, name in ((2, "slots_2nd"), (3, "slots_3rd"), (4, "slots_4th"), (5, "slots_5th")):
        if d.get(name):
            levels[str(i)] = d[name]
    if levels["1"]:
        d["slot_levels"] = levels
        d["slots"] = sum(levels.values())
    if "ki_dc" in d:
        d["ki_dc"] += delta                          # 8 + proficiency + Wis
    # pools the engine reads directly
    pools = d.get("pools", {})
    if "ki" in pools:
        d["ki"] = pools["ki"]["size"]
    if "lay_on_hands" in pools:
        d["lay_on_hands"] = pools["lay_on_hands"]["size"]
    d["proficiency_bonus"] = pb
    d["choices"] = choices
    return d


def party(level, **subclasses):
    # the party at `level`, built fresh; subclasses by file name try one not chosen yet, e.g. blaze="vengeance"
    out = {}
    for f in sorted((ROOT / "characters").glob("*.json")):
        if f.name.endswith(".choices.json"):
            continue
        c = json.loads(f.read_text())
        c["file"] = f.stem
        out[c["name"]] = build(c, level, subclass=subclasses.get(f.stem))
    return out


def main():
    chars = []
    for f in sorted((ROOT / "characters").glob("*.json")):
        if f.name.endswith(".choices.json"):
            continue
        c = json.loads(f.read_text())
        c["file"] = f.stem
        chars.append(c)
    out = ROOT / "parties"
    out.mkdir(exist_ok=True)
    order = ["Thun", "Blaze", "Fauna", "G'Norma", "Nokka"]
    chars.sort(key=lambda c: order.index(c["name"]) if c["name"] in order else 99)
    for level in range(2, 11):
        party = {"_note": f"Level {level}, built by build_parties.py from characters/. Don't edit by hand."}
        for c in chars:
            party[c["name"]] = build(c, level)
        (out / f"party_l{level}.json").write_text(json.dumps(party, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote parties/party_l2.json ... party_l10.json ({len(chars)} characters)")


if __name__ == "__main__":
    main()
