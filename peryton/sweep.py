"""Run named variants and print a table, from the repo's top folder:
    python3 -m peryton.sweep peryton/scenarios/variants.json [--fights N]"""

import json
import sys
import pathlib

import peryton.peryton

variants = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
fights = int(sys.argv[sys.argv.index("--fights") + 1]) if "--fights" in sys.argv else 2000
cols = [
    "win",
    "killed",
    "fled",
    "loss",
    "win_3_6",
    "target",
    "rounds",
    "foyer_combo",
    "t_kill",
    "t_loss",
    "t_rounds",
    "combo",
    "hp_lost",
    "spent",
    "used_slots",
    "used_ki",
    "used_loh",
    "used_bi",
    "used_free_smite",
    "used_potion",
    "drop",
    "death",
]
print("| variant | " + " | ".join(cols) + " |")
print("|---" * (len(cols) + 1) + "|")
for name, cfg in variants.items():
    counts = peryton.peryton.batch(cfg, fights)
    print(
        f"| {name} | "
        + " | ".join(
            f"{counts[col]:.0f}" if col not in ("rounds", "t_rounds") else f"{counts[col]:.1f}"
            for col in cols
        )
        + " |"
    )
