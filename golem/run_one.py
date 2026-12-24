"""Run one fight with a blow-by-blow log, from the repo's top folder:
    python3 -m golem.run_one golem/scenarios/first_smash_thun_duck9.json [seed]"""

import json
import sys
from pathlib import Path
from golem import shared
from golem.golem_sim.fight import campaign, load_stage

scenario = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
stage = load_stage(scenario.get("stage"))
party = json.loads(
    (
        shared.PARTY / scenario.get("party_file", stage.get("party_file", "parties/party_l2.json"))
    ).read_text()
)
result, log = campaign(party, scenario, seed, verbose=True)
out = Path(__file__).parent / "logs" / f"{scenario['name']}_seed{seed}.txt"
out.parent.mkdir(exist_ok=True)
out.write_text("\n".join(log) + "\n\n" + json.dumps(result, indent=1) + "\n")
print(out.read_text())
