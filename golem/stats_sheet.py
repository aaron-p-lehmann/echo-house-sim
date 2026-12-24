"""Write STATS.md: each golem's numbers as the sim uses them, by party level, with win rates.

../.venv/bin/python stats_sheet.py [--fights 1000]
"""

import argparse
from multiprocessing import Pool
from pathlib import Path

from compare import run
from golem_sim.fight import load_stage, at_level
from golem_sim.mutations import MUTATIONS
from golem_sim.settings import DEFAULT_RULES, DEFAULT_STATS, DEFAULT_GOLEM

ROOT = Path(__file__).parent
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
NAMES = {
    "first_smash": "First smash",
    "barovia": "Barovia (blood)",
    "tepest": "Tepest (wicker and poppets)",
    "mordent": "Mordent (mist)",
    "heart": "Heart smash",
}


def atk(w):
    bonus = f" + {w['bonus']}" if w["bonus"] else ""
    return f"+{w['hit']}, {w['dice']}{bonus}"


def block(name, level):
    """The STATS.md lines (Markdown) for the golem stage name at party level: its seals, crystal,
    DCs, attacks and legendary actions."""
    s = at_level(load_stage(name), level)
    st, r, g = (
        {**DEFAULT_STATS, **s.get("stats", {})},
        {**DEFAULT_RULES, **s.get("rules", {})},
        {**DEFAULT_GOLEM, **s.get("golem", {})},
    )
    ms = {
        m: {**MUTATIONS[m].DEFAULTS, **s.get("mutation_settings", {}).get(m, {})}
        for m in s.get("mutations", [])
    }
    seals = r["seals"]
    if isinstance(seals, dict):
        seals = seals[max((k for k in seals if int(k) <= level), key=int)]
    swat_dc = st["swat_dc"] or st["dc"]
    shake = f", shake-off {st['shake_dc']}" if st["shake_dc"] and st["shake_dc"] != swat_dc else ""
    out = [
        (
            f"- **Seals:** {', '.join(seals)}; {r['seal_hp']} HP each, AC {st['seal_ac']}."
            f" **Crystal:** {r['crystal_hp']} HP, AC {st['crystal_ac']}. **Staggered** by"
            f" {r['stagger_threshold']} damage in a round."
        ),
        (
            f"- **Climb DC** {st['climb_dc']}; **save DC** {st['dc']}; swat and shake-off DC"
            f" {swat_dc}{shake}."
        ),
        (
            f"- **Broadsword** {atk(st['broadsword'])}. **Crystal Bolt** {atk(st['bolt'])}"
            f"{' (only once every seal is broken)' if st['bolt_after_seals'] else ''}."
        ),
        "- **Legendary (3 a round):** Swat (1)"
        f" {atk(st['swat']) if g['swat_damage'] else 'no damage'}, knock-off save; Sweep (2)"
        f" {st['sweep_dice']}, {st['sweep_dice_two_handed']} two-handed"
        + ("; Bolt at a prone stake holder (2) when nobody climbs." if r["stake"] else ".")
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
        ),
        (
            "- **Stake:**"
            + (
                " needed for seals and crystal; fired from off the golem: one attack a turn, "
                + r["stake_ground_dice"]
                if r["stake"]
                else " none (seals can be attacked normally)"
            )
            + "."
        ),
    ]
    if "blood_mutation" in ms:
        b = ms["blood_mutation"]
        out.append(
            f"- **Blood:** web DC {b['web_dc']}, acid {b['acid']} a"
            f" turn{'' if b['acid_hits_downed'] else ' (not the downed)'}; draw ({b['draw_cost']})"
            f" {b['draw_ground_dice']} to each in the blood, {b['draw_climber_dice']} to the"
            " climber, heals the crystal."
        )
    if "wicker_mutation" in ms:
        w = ms["wicker_mutation"]
        out.append(
            f"- **Wicker:** burns on {w['burn_rounds']} rounds: climbers {w['climber_fire']} a"
            f" turn, sword +{w['sword_fire']} fire; from round {w['spread_round']} it never goes"
            f" out and the floor burns {w['floor_fire']}. Cage ({w['cage_cost']}): {w['cage_hp']}"
            f" damage or DC {w['cage_break_dc']} Str frees the prisoner."
        )
    if "poppets" in ms:
        p = ms["poppets"]
        out.append(
            f"- **Poppets:** {p['hp']} HP, AC {p['ac']}, claws {atk(p['claws'])}; climb"
            f" {p['climb_zones']} zones a turn; grab their double; new ones every"
            f" {p['respawn_every']} rounds."
        )
    if "mist_mutation" in ms:
        m = ms["mist_mutation"]
        out.append(
            "- **Mist:** ghostly (physical damage halved unless belladonna keeps it solid); wind"
            f" on {m['wind_rounds']} rounds{', ' + m['wind_damage'] if m['wind_damage'] else ''}"
            f" (Str save or blown out of place), chains; toss ({m['toss_cost']}): DC"
            f" {m['toss_hold_dc']} Acrobatics to hold on, {m['stone_dice']} through stone"
            + (f"; solid gusts {m['solid_gusts']} at flyers" if m["solid_gusts"] else "")
            + "."
        )
    if "heart_mutation" in ms:
        h = ms["heart_mutation"]
        out[0] = (
            f"- **Coverings:** {', '.join(seals)}; a climber rips one off and sets a piece (bonus"
            f" action); from the ground {h['covering_hp']} HP (the crystal soaks"
            f" {int(h['crystal_absorbs'] * 100)}%), then a piece is sent up, landing at the"
            f" sender's next turn unless they're knocked prone. **Crystal:** {r['crystal_hp']} HP,"
            f" AC {st['crystal_ac']}."
        )
        out.append(
            f"- **Heart:** climbing is a {(r['climb_save'] or 'climb').title()} save,"
            f" +{h['dc_per_piece']} DC per piece carried (climbers carry {h['climber_pieces']});"
            f" backlash {h['backlash']} to the setter (DC {h['backlash_save']} Con half,"
            f" {int(h['backlash_heals'] * 100)}% heals the crystal); +1 legendary per"
            f" {round(1 / h['legendary_per_piece'])} pieces; zap ({h['zap_cost']}) DC {h['zap_dc']}"
            f" Con; Sweeps whenever it catches {g['sweep_if_catches_more_than'] + 1}+."
            + (
                f" The crystal flares to {r['crystal_after_seals']} HP when the last piece goes in."
                if r["crystal_after_seals"]
                else ""
            )
            + (
                f" Legendary Resistance {st['legendary_resistance']}/day."
                if st["legendary_resistance"]
                else ""
            )
        )
    return out


def main():
    """The command line (see the top of this file)."""
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--fights", type=int, default=1000)
    a = ap.parse_args()
    jobs = [
        (sc, {"scenario": sc, "level": lvl, "plan": "tepest_typical", "fights": a.fights})
        for _, lvl, scs in FIGHTS
        for sc in scs
    ]
    with Pool() as pool:
        res = pool.map(run, jobs)
    lines = [
        "# Golem stats (generated)",
        "",
        (
            "Written by `stats_sheet.py` from the golem files; win / retreat / wipe / timeout from"
            f" {a.fights} fights each, typical builds (plans/tepest_typical.json). Regenerate after"
            " any change."
        ),
        "",
    ]
    i = 0
    for name, lvl, scs in FIGHTS:
        lines += [f"## {NAMES[name]}, level {lvl}", ""] + block(name, lvl)
        for sc in scs:
            _, win, ret, wipe, to, dead, rounds, _ = res[i]
            i += 1
            who = "nobody climbs" if "no_" in sc else "Thun climbs"
            lines.append(
                f"- **{who}:** {win:.0f} / {ret:.0f} / {wipe:.0f} / {to:.0f}, someone dies"
                f" {dead:.0f}%, {rounds:.1f} rounds"
            )
        lines.append("")
    (ROOT / "STATS.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
