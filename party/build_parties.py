"""Write parties/party_l2.json ... party_l10.json from characters/.

    python3 -m party.build_parties

Each character has characters/<name>.json (level-2 numbers from the sheet, plus what the class adds
at each level), characters/subclasses/<subclass>.json (what the subclass adds), and
characters/<name>.choices.json (subclass, ability score increases, spells, infusions). Fix a fact
once there and every level picks it up. Max HP follows the house rule (max per Hit Die plus Con).
"""

import copy
import json
import pathlib

import lib.jsonfmt
import lib.settings

ROOT = pathlib.Path(__file__).parent
WEAPONS = ("melee", "ranged", "bonus_attack", "fallback_ranged")


def apply(data: lib.settings.JsonObject, step: lib.settings.JsonObject) -> None:
    """Merges one level's entry (set, add, features, pools, spells_always) into data."""
    for key, value in step.get("set", {}).items():
        data[key] = copy.deepcopy(value)
    for key, value in step.get("add", {}).items():
        data[key] = data.get(key, 0) + value
    data.setdefault("features", {}).update(step.get("features", {}))
    for name, pool in step.get("pools", {}).items():
        mine = data.setdefault("pools", {}).setdefault(name, {})
        costs = {**mine.get("costs", {}), **pool.get("costs", {})}
        mine.update(pool)
        mine["costs"] = costs
    data.setdefault("spells_always", []).extend(step.get("spells_always", []))


def bump(data: lib.settings.JsonObject, path: str, amount: int) -> None:
    """Adds amount to the number at path ("ac", "saves.dex", "pools.flash_of_genius.size"); a weapon
    name ("melee") means its attack and damage bonus."""
    if path in WEAPONS:
        if path in data:
            weapon = data[path]
            weapon["hit"] += amount
            dice, bonus = (weapon["dmg"].split("+") + ["0"])[:2]
            weapon["dmg"] = f"{dice}+{int(bonus) + amount}" if int(bonus) + amount else dice
        return
    keys = path.split(".")
    node = data
    for key in keys[:-1]:
        if key not in node:
            return
        node = node[key]
    if keys[-1] in node and node[keys[-1]] is not None:
        node[keys[-1]] += amount


def apply_asi(
    data: lib.settings.JsonObject,
    char: lib.settings.JsonObject,
    asi: dict[str, dict[str, int]] | None,
    level: int,
) -> None:
    """Applies the ability score increases taken by `level`, e.g. {"4": {"cha": 2}}: the modifiers
    rise and move what they feed."""
    scores: dict[str, int] = dict(char.get("abilities", {}))
    for lvl, inc in sorted((asi or {}).items(), key=lambda entry: int(entry[0])):
        if not inc or int(lvl) > level:
            continue
        for ab, amount in inc.items():
            old = scores[ab]
            scores[ab] = min(20, old + amount)
            delta = (scores[ab] - 10) // 2 - (old - 10) // 2
            for path in char.get("ability_uses", {}).get(ab, []):
                if path == "hp":
                    data["hp"] += delta * level
                else:
                    bump(data, path, delta)
    data["abilities"] = scores

    def mod(ab: str) -> int:
        return (scores.get(ab, 10) - 10) // 2
    # Battle Smith: Int for weapons
    if data.get("features", {}).get("battle_ready") and mod("int") > mod("dex"):
        for weapon in ("ranged", "melee"):
            bump(data, weapon, mod("int") - (mod("dex") if weapon == "ranged" else mod("str")))


def build(
    char: lib.settings.JsonObject,
    level: int,
    subclass: str | None = None,
    asi: dict[str, dict[str, int]] | None = None,
) -> lib.settings.JsonObject:
    """A character file's numbers at level (subclass, asi: try ones not chosen yet)."""
    data: lib.settings.JsonObject = copy.deepcopy(char["base"])
    data.update(copy.deepcopy(char.get("base_extra", {})))
    data["level"], data["class"] = level, char["class"]
    choices = json.loads((ROOT / "characters" / f"{char['file']}.choices.json").read_text())
    sub = subclass or choices.get("subclass") or char.get("subclass")
    for step in level_steps(char, level, sub):
        apply(data, step)
    data["subclass"] = sub
    # numbers that come straight from the level
    data["hp"] = (
        char["base"]["hp"]
        + (level - 2) * (char["hit_die"] + char["con_mod"])
        + level * data.get("hp_per_level", 0)
    )
    pb = 2 + (level - 1) // 4
    add_proficiency(data, char["proficient"], pb)
    if "martial_arts_die" in data:  # monk: unarmed strikes and the sun bolt grow
        grow_martial_arts(data)
    grow_cantrips(data, level)
    set_slot_levels(data)
    if "ki_dc" in data:
        data["ki_dc"] += pb - 2  # 8 + proficiency + Wis
    copy_pools(data)
    data["proficiency_bonus"] = pb
    data["choices"] = choices
    if "metamagic" in choices:
        data["metamagic"] = {key: value for key, value in choices["metamagic"].items() if value}
    apply_asi(data, char, asi if asi is not None else choices.get("asi"), level)
    # Draconic (red): fire cantrip + Cha (fire resistance:
    if data.get("features", {}).get("elemental_affinity"):
        # 1 point before the fight, Fight.prebuff)
        ranged = data["ranged"]
        ranged["dmg"] = ranged["dmg"].split("+")[0] + f"+{data['spell_mod']}"
    return data


def level_steps(
    char: lib.settings.JsonObject, level: int, sub: str | None
) -> list[lib.settings.JsonObject]:
    """What each level up to level adds: the class's entries from level 3, then the subclass's
    (sub, if any) from level 1."""
    steps = [char["by_level"].get(str(lvl), {}) for lvl in range(3, level + 1)]
    if sub:
        sfile = ROOT / "characters" / "subclasses" / f"{sub}.json"
        sdata = json.loads(sfile.read_text())
        steps += [sdata["by_level"].get(str(lvl), {}) for lvl in range(1, level + 1)]
    return steps


def add_proficiency(data: lib.settings.JsonObject, prof: lib.settings.JsonObject, pb: int) -> None:
    """Raises what the character is proficient in (prof: attacks, saves, skills, Jack of All Trades,
    spell DC) from the level-2 proficiency bonus to pb."""
    delta = pb - 2
    if prof.get("attacks"):
        for weapon in WEAPONS:
            if weapon in data:
                data[weapon]["hit"] += delta
    for save in prof.get("saves", []):
        if save in data["saves"]:
            data["saves"][save] += delta
    for sk in prof.get("skills", []):
        data[sk] += delta
    for sk in prof.get("jack_of_all_trades", []):
        data[sk] += pb // 2 - 1
    if prof.get("spell_dc") and "spell_dc" in data:
        data["spell_dc"] += delta


def grow_martial_arts(data: lib.settings.JsonObject) -> None:
    """A monk's unarmed strikes (bonus_attack) and Radiant Sun Bolt use the martial arts die."""
    for weapon in ("bonus_attack", "ranged"):
        if weapon in data and (
            weapon == "bonus_attack" or data[weapon]["name"] == "Radiant Sun Bolt"
        ):
            data[weapon]["dmg"] = (
                data["martial_arts_die"] + "+" + data[weapon]["dmg"].split("+")[1]
            )


def grow_cantrips(data: lib.settings.JsonObject, level: int) -> None:
    tier = 1 + (level >= 5) + (level >= 11) + (level >= 17)
    for weapon in WEAPONS:  # cantrips add a die at levels 5, 11 and 17
        if weapon in data and data[weapon].get("cantrip") and "d" in data[weapon]["dmg"]:
            dice, _, rest = data[weapon]["dmg"].partition("+")
            count, size = dice.split("d")
            data[weapon]["dmg"] = f"{int(count or 1) * tier}d{size}" + ("+" + rest if rest else "")


def set_slot_levels(data: lib.settings.JsonObject) -> None:
    """Spell slots: slot_levels by level, "slots" = the total the engine spends from."""
    levels = {"1": data.get("slots", 0)}
    for slot_level, name in (
        (2, "slots_2nd"),
        (3, "slots_3rd"),
        (4, "slots_4th"),
        (5, "slots_5th"),
    ):
        if data.get(name):
            levels[str(slot_level)] = data[name]
    if levels["1"]:
        data["slot_levels"] = levels
        data["slots"] = sum(levels.values())


def copy_pools(data: lib.settings.JsonObject) -> None:
    """Pools the engine reads directly: ki, sorcery points and Lay on Hands."""
    pools = data.get("pools", {})
    if "ki" in pools:
        data["ki"] = pools["ki"]["size"]
    if "sorcery_points" in pools:
        data["sorcery_points"] = pools["sorcery_points"]["size"]
    if "lay_on_hands" in pools:
        data["lay_on_hands"] = pools["lay_on_hands"]["size"]


def party(
    level: int, plan: dict[str, lib.settings.JsonObject] | None = None, **subclasses: str
) -> dict[str, lib.settings.JsonObject]:
    """The party at `level`, built fresh. subclasses by file name try one not chosen yet
    (blaze="vengeance"); plan = {"blaze": {"subclass": ..., "asi": {"4": {"cha": 2}}, "item":
    "weapon" or "armor"}} tries a whole build."""
    out: dict[str, lib.settings.JsonObject] = {}
    plan = plan or {}
    files = {
        path.stem
        for path in (ROOT / "characters").glob("*.json")
        if not path.name.endswith(".choices.json")
    }
    unknown = sorted((set(plan) | set(subclasses)) - files)
    # a misspelt or old file name ("gnorma" for g'norma.json) would be skipped without a word
    if unknown:
        raise ValueError(
            f"no character file for: {', '.join(unknown)}; the files are:"
            f" {', '.join(sorted(files))}"
        )
    for path in sorted((ROOT / "characters").glob("*.json")):
        if path.name.endswith(".choices.json"):
            continue
        char = json.loads(path.read_text())
        char["file"] = path.stem
        char_plan = plan.get(path.stem, {})
        data = build(
            char,
            level,
            subclass=char_plan.get("subclass") or subclasses.get(path.stem),
            asi=char_plan.get("asi"),
        )
        # a fixed spell list (e.g. typical players'), not the loadout
        if char_plan.get("spells") is not None:
            data["spells"] = list(char_plan["spells"]) + [
                spell for spell in data.get("spells_always", []) if spell not in char_plan["spells"]
            ]
            data["fixed_spells"] = True
        if char_plan.get("metamagic") is not None:  # Metamagic options to try (sorcerer)
            data["metamagic"] = dict(char_plan["metamagic"])
        if char_plan.get("item") == "armor":
            data["ac"] += 1
        elif char_plan.get("item") == "weapon":
            bump(data, "melee", 1)
        out[char["name"]] = data
    return out


def main() -> None:
    """The command line (see the top of this file)."""
    chars = []
    for path in sorted((ROOT / "characters").glob("*.json")):
        if path.name.endswith(".choices.json"):
            continue
        char = json.loads(path.read_text())
        char["file"] = path.stem
        chars.append(char)
    out = ROOT / "parties"
    out.mkdir(exist_ok=True)
    order = ["Thun", "Blaze", "Fauna", "G'Norma", "Nokka"]
    chars.sort(key=lambda char: order.index(char["name"]) if char["name"] in order else 99)
    for level in range(2, 11):
        built: lib.settings.JsonObject = {
            "_note": (
                f"Level {level}, built by build_parties.py from characters/. Don't edit by hand."
            )
        }
        for char in chars:
            built[char["name"]] = build(char, level)
        (out / f"party_l{level}.json").write_text(lib.jsonfmt.dumps(built))
    print(f"wrote parties/party_l2.json ... party_l10.json ({len(chars)} characters)")


if __name__ == "__main__":
    main()
