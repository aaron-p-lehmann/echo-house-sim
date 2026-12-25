"""Run many fights of one or more scenarios, saved in resumable batches.

    python3 -m golem.run golem/scenarios/first_smash_thun_duck9.json --fights 2000
    python3 -m golem.run golem/scenarios/*.json --fights 1000

Results: results/<scenario>/<version>/batch_NNNN.jsonl, one fight per line.
<version> is a hash of the scenario, its fight's settings, its party file and the engine code, so
changing any of them starts a fresh folder and never overwrites old results. Rerunning the same
command skips batches that already exist.
"""

import argparse
import hashlib
import json
import zlib
import pathlib
import golem.shared
import golem.golem_sim.fight
import golem.golem_sim.settings
import lib.settings

BATCH = 100
ROOT = pathlib.Path(__file__).parent


def version(
    scenario_text: str, fight_settings: lib.settings.JsonObject, party_file: pathlib.Path
) -> str:
    """The scenario, its fight's settings, the party and the engine's source -> a short hash naming
    the results folder."""
    hasher = hashlib.sha256(scenario_text.encode())
    hasher.update(json.dumps(fight_settings, sort_keys=True).encode())
    hasher.update(party_file.read_bytes())
    for relative in sorted(
        str(path.relative_to(ROOT)) for path in (ROOT / "golem_sim").rglob("*.py")
    ):
        hasher.update((ROOT / relative).read_bytes())
    return hasher.hexdigest()[:10]


def batch_seed(name: str, batch: int) -> int:
    # scenario name + batch number -> fixed seed for that batch
    return zlib.crc32(f"{name}:{batch}".encode())


def run(path: str, fights: int) -> None:
    """Runs `fights` fights of the scenario file at path, in batches saved under results/, skipping
    any batch already saved."""
    text = pathlib.Path(path).read_text(encoding="utf-8")
    scenario = json.loads(text)
    fight_settings = golem.golem_sim.settings.fight(
        scenario["fight"], scenario["changes"], scenario["level"]
    )
    party_file = golem.shared.party_file(scenario["level"])
    party = json.loads(party_file.read_text())
    out = ROOT / "results" / scenario["name"] / version(text, fight_settings, party_file)
    out.mkdir(parents=True, exist_ok=True)
    (out / "scenario.json").write_text(text)
    done = 0
    for batch in range((fights + BATCH - 1) // BATCH):
        batch_file = out / f"batch_{batch:04d}.jsonl"
        if batch_file.exists():
            continue
        run_batch(party, scenario, batch, batch_file)
        done += 1
    print(f"{scenario['name']}: {done} new batches, results in {out.relative_to(ROOT)}")


def run_batch(
    party: lib.settings.JsonObject,
    scenario: lib.settings.JsonObject,
    batch: int,
    batch_file: pathlib.Path,
) -> None:
    """Runs one batch of fights of the scenario, each with its own seed, and saves it as
    batch_file (one fight per line)."""
    seed = batch_seed(scenario["name"], batch)
    lines = []
    for index in range(BATCH):
        result, _ = golem.golem_sim.fight.campaign(party, scenario, seed * 1000 + index)
        result["seed"] = seed * 1000 + index
        lines.append(json.dumps(result))
    tmp = batch_file.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    tmp.rename(batch_file)  # a batch file exists only once it's complete


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scenarios", nargs="+")
    ap.add_argument("--fights", type=int, default=1000)
    args = ap.parse_args()
    for s in args.scenarios:
        run(s, args.fights)
