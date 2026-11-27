"""Run one fight with a blow-by-blow log: python3 run_one.py scenarios/thun_climbs.json [seed]"""
import json, sys
from pathlib import Path
from golem_sim.fight import Fight

scenario = json.loads(Path(sys.argv[1]).read_text())
seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
party = json.loads(Path("party.json").read_text())
fight = Fight(party, scenario, seed, verbose=True)
result = fight.run()
out = Path("logs") / f"{scenario['name']}_seed{seed}.txt"
out.write_text("\n".join(fight.log_lines) + "\n\n" + json.dumps(result, indent=1) + "\n")
print(out.read_text())
