"""Fingerprints of higher-level fights (subclasses, spell loadouts, the blood options), to pin
refactors.
Write: python3 -m tests.levels_golden   Check: tests/test_regression.py"""

import hashlib
import json

import golem.golem_sim.fight
import golem.tests.helpers
import lib.jsonfmt
import lib.settings
import party.build_parties

GOLDEN = golem.tests.helpers.ROOT / "tests" / "golden_levels.json"
SUBS = {"blaze": "vengeance", "g'norma": "valor", "nokka": "battle_smith"}
BLOOD = "blood_mutation"
# Each case: the party level, the subclasses chosen, the fight, and settings on top of the scenario
CASES: dict[str, tuple[int, dict[str, str], str, lib.settings.JsonObject]] = {
    "barovia_l5": (5, SUBS, "barovia", {}),
    "barovia_l6": (6, SUBS, "barovia", {}),
    "barovia_l9_lore_devotion_artillerist": (
        9,
        {"blaze": "devotion", "g'norma": "lore", "nokka": "artillerist"},
        "barovia",
        {},
    ),
    "barovia_l5_action_find_ff_reveal": (
        5,
        SUBS,
        "barovia",
        {
            "mutation_settings": {BLOOD: {"find_seal_cost": "action", "faerie_fire_reveals": True}},
            "strategies": {"Nokka": {"role": "support"}},
        },
    ),
    "barovia_l5_spotter_drown": (
        5,
        SUBS,
        "barovia",
        {
            "mutation_settings": {
                BLOOD: {"submerged_casting": "drown", "draw_when": "always", "draw_covers": True}
            },
            "strategies": {"Nokka": {"role": "spot"}},
        },
    ),
    "barovia_l5_tactics_heal_ceiling": (
        5,
        SUBS,
        "barovia",
        {
            "strategies": {
                "G'Norma": {"tactics": ["heal", "support", "debuff", "attack"]},
                "Nokka": {"area": "ceiling"},
            },
            "rules": {"inspiration": "death", "keep_heal_slot": True},
        },
    ),
    "mist_l5": (5, SUBS, "first_smash_mist", {}),
    "poppets_l6": (6, SUBS, "first_smash_wicker_poppets", {}),
    "heart_l5": (5, SUBS, "first_smash_heart", {}),
    "blood_l2_old_rules": (
        2,
        {},
        "first_smash_blood",
        {"rules": {"retreat_heals_left": "no_rescue", "inspiration": ""}},
    ),
}


def fingerprints() -> dict[str, str]:
    """A short hash of 40 fights for each case in CASES, set up on top of the barovia_thun_climbs
    scenario."""
    base: lib.settings.JsonObject = json.loads(
        (golem.tests.helpers.ROOT / "scenarios" / "barovia_thun_climbs.json").read_text()
    )
    out = {}
    for name, (lv, subs, fight, extra) in CASES.items():
        party_data = party.build_parties.party(lv, plan=None, **subs)
        # pylint mixes up the case tuples
        # pylint: disable=no-member
        sc = {
            **base,
            "fight": f"golem_{fight}",
            "changes": {
                "rules": {**extra.get("rules", {})},
                "mutation_settings": extra.get("mutation_settings", {}),
            },
            "strategies": {
                pc_name: {
                    **base["strategies"].get(pc_name, {}),
                    **extra.get("strategies", {}).get(pc_name, {}),
                }
                for pc_name in base["party"]
            },
        }
        # pylint: enable=no-member
        hasher = hashlib.sha256()
        for seed in range(40):
            hasher.update(
                json.dumps(
                    golem.golem_sim.fight.campaign(party_data, sc, seed)[0], sort_keys=True
                ).encode()
            )
        out[name] = hasher.hexdigest()[:16]
    return out


if __name__ == "__main__":
    GOLDEN.write_text(lib.jsonfmt.dumps(fingerprints()))
    print("wrote", GOLDEN)
