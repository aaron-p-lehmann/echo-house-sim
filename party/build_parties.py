"""Write parties/party_l2.json ... party_l10.json from characters/.

    python3 build_parties.py

Each character has characters/<name>.json (level-2 numbers from the sheet, plus what the class adds
at each level), characters/subclasses/<subclass>.json (what the subclass adds), and
characters/<name>.choices.json (subclass, ability score increases, spells, infusions). Fix a fact
once there and every level picks it up. Max HP follows the house rule (max per Hit Die plus Con).
"""

import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import jsonfmt

ROOT = Path(__file__).parent
WEAPONS = ("melee", "ranged", "bonus_attack", "fallback_ranged")


def apply(d, step):
    """Merges one level's entry (set, add, features, pools, spells_always) into d."""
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


def bump(d, path, n):
    """Adds n to the number at path ("ac", "saves.dex", "pools.flash_of_genius.size"); a weapon name
    ("melee") means its attack and damage bonus."""
    if path in WEAPONS:
        if path in d:
            w = d[path]
            w["hit"] += n
            dice, bonus = (w["dmg"].split("+") + ["0"])[:2]
            w["dmg"] = f"{dice}+{int(bonus) + n}" if int(bonus) + n else dice
        return
    keys = path.split(".")
    node = d
    for k in keys[:-1]:
        if k not in node:
            return
        node = node[k]
    if keys[-1] in node and node[keys[-1]] is not None:
        node[keys[-1]] += n


def apply_asi(d, char, asi, level):
    """Applies the ability score increases taken by `level`, e.g. {"4": {"cha": 2}}: the modifiers
    rise and move what they feed."""
    scores = dict(char.get("abilities", {}))
    for lvl, inc in sorted((asi or {}).items(), key=lambda t: int(t[0])):
        if not inc or int(lvl) > level:
            continue
        for ab, n in inc.items():
            old = scores[ab]
            scores[ab] = min(20, old + n)
            delta = (scores[ab] - 10) // 2 - (old - 10) // 2
            for path in char.get("ability_uses", {}).get(ab, []):
                if path == "hp":
                    d["hp"] += delta * level
                else:
                    bump(d, path, delta)
    d["abilities"] = scores

    def mod(ab):
        return (scores.get(ab, 10) - 10) // 2
    # Battle Smith: Int for weapons
    if d.get("features", {}).get("battle_ready") and mod("int") > mod("dex"):
        for w in ("ranged", "melee"):
            bump(d, w, mod("int") - (mod("dex") if w == "ranged" else mod("str")))


def build(char, level, subclass=None, asi=None):
    """A character file's numbers at level (subclass, asi: try ones not chosen yet)."""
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
    d["hp"] = (
        char["base"]["hp"]
        + (level - 2) * (char["hit_die"] + char["con_mod"])
        + level * d.get("hp_per_level", 0)
    )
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
    if "martial_arts_die" in d:  # monk: unarmed strikes and the sun bolt grow
        for w in ("bonus_attack", "ranged"):
            if w in d and (w == "bonus_attack" or d[w]["name"] == "Radiant Sun Bolt"):
                d[w]["dmg"] = d["martial_arts_die"] + "+" + d[w]["dmg"].split("+")[1]
    tier = 1 + (level >= 5) + (level >= 11) + (level >= 17)
    for w in WEAPONS:  # cantrips add a die at levels 5, 11 and 17
        if w in d and d[w].get("cantrip") and "d" in d[w]["dmg"]:
            dice, _, rest = d[w]["dmg"].partition("+")
            n, size = dice.split("d")
            d[w]["dmg"] = f"{int(n or 1) * tier}d{size}" + ("+" + rest if rest else "")
    # spell slots: slot_levels by level, "slots" = the total the engine spends from
    levels = {"1": d.get("slots", 0)}
    for i, name in ((2, "slots_2nd"), (3, "slots_3rd"), (4, "slots_4th"), (5, "slots_5th")):
        if d.get(name):
            levels[str(i)] = d[name]
    if levels["1"]:
        d["slot_levels"] = levels
        d["slots"] = sum(levels.values())
    if "ki_dc" in d:
        d["ki_dc"] += delta  # 8 + proficiency + Wis
    # pools the engine reads directly
    pools = d.get("pools", {})
    if "ki" in pools:
        d["ki"] = pools["ki"]["size"]
    if "sorcery_points" in pools:
        d["sorcery_points"] = pools["sorcery_points"]["size"]
    if "lay_on_hands" in pools:
        d["lay_on_hands"] = pools["lay_on_hands"]["size"]
    d["proficiency_bonus"] = pb
    d["choices"] = choices
    if "metamagic" in choices:
        d["metamagic"] = {k: v for k, v in choices["metamagic"].items() if v}
    apply_asi(d, char, asi if asi is not None else choices.get("asi"), level)
    # Draconic (red): fire cantrip + Cha (fire resistance:
    if d.get("features", {}).get("elemental_affinity"):
        # 1 point before the fight, Fight.prebuff)
        r = d["ranged"]
        r["dmg"] = r["dmg"].split("+")[0] + f"+{d['spell_mod']}"
    return d


def party(level, plan=None, **subclasses):
    """The party at `level`, built fresh. subclasses by file name try one not chosen yet
    (blaze="vengeance"); plan = {"blaze": {"subclass": ..., "asi": {"4": {"cha": 2}}, "item":
    "weapon" or "armor"}} tries a whole build."""
    out = {}
    plan = plan or {}
    files = {
        f.stem for f in (ROOT / "characters").glob("*.json") if not f.name.endswith(".choices.json")
    }
    unknown = sorted((set(plan) | set(subclasses)) - files)
    # a misspelt or old file name ("gnorma" for g'norma.json) would be skipped without a word
    if unknown:
        raise ValueError(
            f"no character file for: {', '.join(unknown)}; the files are:"
            f" {', '.join(sorted(files))}"
        )
    for f in sorted((ROOT / "characters").glob("*.json")):
        if f.name.endswith(".choices.json"):
            continue
        c = json.loads(f.read_text())
        c["file"] = f.stem
        p = plan.get(f.stem, {})
        d = build(c, level, subclass=p.get("subclass") or subclasses.get(f.stem), asi=p.get("asi"))
        # a fixed spell list (e.g. typical players'), not the loadout
        if p.get("spells") is not None:
            d["spells"] = list(p["spells"]) + [
                s for s in d.get("spells_always", []) if s not in p["spells"]
            ]
            d["fixed_spells"] = True
        if p.get("metamagic") is not None:  # Metamagic options to try (sorcerer)
            d["metamagic"] = dict(p["metamagic"])
        if p.get("item") == "armor":
            d["ac"] += 1
        elif p.get("item") == "weapon":
            bump(d, "melee", 1)
        out[c["name"]] = d
    return out


def main():
    """The command line (see the top of this file)."""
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
        built = {
            "_note": (
                f"Level {level}, built by build_parties.py from characters/. Don't edit by hand."
            )
        }
        for c in chars:
            built[c["name"]] = build(c, level)
        (out / f"party_l{level}.json").write_text(jsonfmt.dumps(built))
    print(f"wrote parties/party_l2.json ... party_l10.json ({len(chars)} characters)")


if __name__ == "__main__":
    main()
