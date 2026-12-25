"""Write STATS.md: each golem's numbers as the sim uses them, by party level, with win rates.

python3 -m golem.stats_sheet [--fights 1000]
"""

import argparse
import multiprocessing
import pathlib

import golem.compare
import golem.golem_sim.settings
import golem.golem_sim.mutations.mutation_list
import lib.settings

ROOT = pathlib.Path(__file__).parent
FIGHTS = [
    ("first_smash", 2, ["first_smash_thun_duck9", "first_smash_no_climber"]),
    ("barovia", 5, ["barovia_thun_climbs", "barovia_no_thun"]),
    ("barovia", 6, ["barovia_thun_climbs", "barovia_no_thun"]),
    ("tepest", 6, ["tepest_thun_climbs", "tepest_no_thun"]),
    ("tepest", 7, ["tepest_thun_climbs", "tepest_no_thun"]),
    ("mordent", 7, ["mordent_thun_climbs", "mordent_no_thun"]),
    ("mordent", 8, ["mordent_thun_climbs", "mordent_no_thun"]),
    ("heart", 9, ["heart_thun_climbs", "heart_no_thun"]),
]
# One table of a stage's settings with its defaults filled in: its stats, rules or golem table,
# or one mutation's settings
type Settings = lib.settings.JsonObject
NAMES = {
    "first_smash": "First smash",
    "barovia": "Barovia (blood)",
    "tepest": "Tepest (wicker and poppets)",
    "mordent": "Mordent (mist)",
    "heart": "Heart smash",
}


def atk(attack: lib.settings.JsonObject) -> str:
    bonus = f" + {attack['bonus']}" if attack["bonus"] else ""
    return f"+{attack['hit']}, {attack['dice']}{bonus}"


def block(name: str, level: int) -> list[str]:
    """The STATS.md lines (Markdown) for the golem stage name at party level: its seals, crystal,
    DCs, attacks and legendary actions."""
    stage = golem.golem_sim.settings.at_level(golem.golem_sim.settings.load_stage(name), level)
    st, rules, golem_settings = (
        {**golem.golem_sim.settings.DEFAULT_STATS, **stage.get("stats", {})},
        {**golem.golem_sim.settings.DEFAULT_RULES, **stage.get("rules", {})},
        {**golem.golem_sim.settings.DEFAULT_GOLEM, **stage.get("golem", {})},
    )
    ms = {
        mutation: {
            **golem.golem_sim.mutations.mutation_list.MUTATIONS[mutation].DEFAULTS,
            **stage.get("mutation_settings", {}).get(mutation, {}),
        }
        for mutation in stage.get("mutations", [])
    }
    seals = seals_at(rules["seals"], level)
    swat_dc = st["swat_dc"] or st["dc"]
    shake = f", shake-off {st['shake_dc']}" if st["shake_dc"] and st["shake_dc"] != swat_dc else ""
    out = [
        (
            f"- **Seals:** {', '.join(seals)}; {rules['seal_hp']} HP each, AC {st['seal_ac']}."
            f" **Crystal:** {rules['crystal_hp']} HP, AC {st['crystal_ac']}. **Staggered** by"
            f" {rules['stagger_threshold']} damage in a round."
        ),
        (
            f"- **Climb DC** {st['climb_dc']}; **save DC** {st['dc']}; swat and shake-off DC"
            f" {swat_dc}{shake}."
        ),
        (
            f"- **Broadsword** {atk(st['broadsword'])}. **Crystal Bolt** {atk(st['bolt'])}"
            f"{' (only once every seal is broken)' if st['bolt_after_seals'] else ''}."
        ),
        legendary_line(st, rules, golem_settings),
        (
            "- **Stake:**"
            + (
                " needed for seals and crystal; fired from off the golem: one attack a turn, "
                + rules["stake_ground_dice"]
                if rules["stake"]
                else " none (seals can be attacked normally)"
            )
            + "."
        ),
    ]
    if "blood_mutation" in ms:
        out.append(blood_line(ms["blood_mutation"]))
    if "wicker_mutation" in ms:
        out.append(wicker_line(ms["wicker_mutation"]))
    if "poppets" in ms:
        out.append(poppets_line(ms["poppets"]))
    if "mist_mutation" in ms:
        out.append(mist_line(ms["mist_mutation"]))
    if "heart_mutation" in ms:
        heart = ms["heart_mutation"]
        out[0] = coverings_line(seals, heart, st, rules)
        out.append(heart_line(heart, st, rules, golem_settings))
    return out


def seals_at(seals: list[str] | dict[str, list[str]], level: int) -> list[str]:
    """The seals at party level: seals is a list, or lists by the level they start at."""
    if isinstance(seals, dict):
        seals = seals[
            max((from_level for from_level in seals if int(from_level) <= level), key=int)
        ]
    return seals


def legendary_line(st: Settings, rules: Settings, golem_settings: Settings) -> str:
    """The legendary actions line: Swat, Sweep, Bolt at a stake holder, and palm crush."""
    return (
        "- **Legendary (3 a round):** Swat (1)"
        f" {atk(st['swat']) if golem_settings['swat_damage'] else 'no damage'}, knock-off save;"
        f" Sweep (2) {st['sweep_dice']}, {st['sweep_dice_two_handed']} two-handed"
        + ("; Bolt at a prone stake holder (2) when nobody climbs." if rules["stake"] else ".")
        + (
            f" Palm crush {st['palm_crush']}"
            + (
                ", holds and throws " + st["palm_throw"] + f" (DC {st['palm_throw_dc']})"
                if st["palm_grabs"]
                else ""
            )
            + "."
            if st["palm_crush"]
            else ""
        )
    )


def blood_line(blood: Settings) -> str:
    return (
        f"- **Blood:** web DC {blood['web_dc']}, acid {blood['acid']} a"
        f" turn{'' if blood['acid_hits_downed'] else ' (not the downed)'};"
        f" draw ({blood['draw_cost']}) {blood['draw_ground_dice']} to each in the blood,"
        f" {blood['draw_climber_dice']} to the climber, heals the crystal."
    )


def wicker_line(wicker: Settings) -> str:
    return (
        f"- **Wicker:** burns on {wicker['burn_rounds']} rounds:"
        f" climbers {wicker['climber_fire']} a turn, sword +{wicker['sword_fire']} fire;"
        f" from round {wicker['spread_round']} it never goes out and the floor burns"
        f" {wicker['floor_fire']}. Cage ({wicker['cage_cost']}): {wicker['cage_hp']} damage"
        f" or DC {wicker['cage_break_dc']} Str frees the prisoner."
    )


def poppets_line(poppets: Settings) -> str:
    return (
        f"- **Poppets:** {poppets['hp']} HP, AC {poppets['ac']},"
        f" claws {atk(poppets['claws'])}; climb {poppets['climb_zones']} zones a turn;"
        f" grab their double; new ones every {poppets['respawn_every']} rounds."
    )


def mist_line(mist: Settings) -> str:
    """The mist mutation's line: its wind, chains and toss."""
    return (
        "- **Mist:** ghostly (physical damage halved unless belladonna keeps it solid); wind"
        f" on {mist['wind_rounds']} rounds"
        f"{', ' + mist['wind_damage'] if mist['wind_damage'] else ''}"
        f" (Str save or blown out of place), chains; toss ({mist['toss_cost']}): DC"
        f" {mist['toss_hold_dc']} Acrobatics to hold on, {mist['stone_dice']} through stone"
        + (f"; solid gusts {mist['solid_gusts']} at flyers" if mist["solid_gusts"] else "")
        + "."
    )


def coverings_line(seals: list[str], heart: Settings, st: Settings, rules: Settings) -> str:
    """The heart smash's first line: coverings in place of seals, and the crystal."""
    return (
        f"- **Coverings:** {', '.join(seals)}; a climber rips one off and sets a piece (bonus"
        f" action); from the ground {heart['covering_hp']} HP (the crystal soaks"
        f" {int(heart['crystal_absorbs'] * 100)}%), then a piece is sent up, landing at the"
        f" sender's next turn unless they're knocked prone."
        f" **Crystal:** {rules['crystal_hp']} HP, AC {st['crystal_ac']}."
    )


def heart_line(heart: Settings, st: Settings, rules: Settings, golem_settings: Settings) -> str:
    """The heart smash's own line: the climbing save, backlash, zap, and the crystal's flare."""
    return (
        f"- **Heart:** climbing is a {(rules['climb_save'] or 'climb').title()} save,"
        f" +{heart['dc_per_piece']} DC per piece carried"
        f" (climbers carry {heart['climber_pieces']});"
        f" backlash {heart['backlash']} to the setter (DC {heart['backlash_save']} Con half,"
        f" {int(heart['backlash_heals'] * 100)}% heals the crystal); +1 legendary per"
        f" {round(1 / heart['legendary_per_piece'])} pieces;"
        f" zap ({heart['zap_cost']}) DC {heart['zap_dc']}"
        f" Con; Sweeps whenever it catches {golem_settings['sweep_if_catches_more_than'] + 1}+."
        + (
            f" The crystal flares to {rules['crystal_after_seals']} HP"
            " when the last piece goes in."
            if rules["crystal_after_seals"]
            else ""
        )
        + (
            f" Legendary Resistance {st['legendary_resistance']}/day."
            if st["legendary_resistance"]
            else ""
        )
    )


def main() -> None:
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--fights", type=int, default=1000)
    args = ap.parse_args()
    jobs = [
        (sc, {"scenario": sc, "level": lvl, "plan": "tepest_typical", "fights": args.fights})
        for _, lvl, scs in FIGHTS
        for sc in scs
    ]
    with multiprocessing.Pool() as pool:
        res = pool.map(golem.compare.run, jobs)
    lines = [
        "# Golem stats (generated)",
        "",
        (
            "Written by `stats_sheet.py` from the golem files; win / retreat / wipe / timeout from"
            f" {args.fights} fights each, typical builds (plans/tepest_typical.json)."
            " Regenerate after any change."
        ),
        "",
    ]
    index = 0
    for name, lvl, scs in FIGHTS:
        lines += [f"## {NAMES[name]}, level {lvl}", ""] + block(name, lvl)
        for sc in scs:
            lines.append(win_line(sc, res[index]))
            index += 1
        lines.append("")
    (ROOT / "STATS.md").write_text("\n".join(lines))
    print("\n".join(lines))


def win_line(sc: str, result: list[str | float]) -> str:
    """One scenario's line of results: win / retreat / wipe / timeout, deaths and rounds."""
    _, win, ret, wipe, to, dead, rounds, _ = result
    who = "nobody climbs" if "no_" in sc else "Thun climbs"
    return (
        f"- **{who}:** {win:.0f} / {ret:.0f} / {wipe:.0f} / {to:.0f}, someone dies"
        f" {dead:.0f}%, {rounds:.1f} rounds"
    )


if __name__ == "__main__":
    main()
