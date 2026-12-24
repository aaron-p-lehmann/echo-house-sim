"""Load a built party for any sim: load_party(2) -> {"Thun": {...}, ...} from parties/party_l2.json.
Rebuild those files with build_parties.py after editing characters/."""
import json
from pathlib import Path

ROOT = Path(__file__).parent

# Joseph's party, in marching order (Fauna out, as in the sims). The default for the runners (lineup.py, a sim's command
# line); a fight's settings never name a party (Joseph, Dec 23: the party and its level are given when a fight is run).
PARTY = ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"]


def load_party(level):
    data = json.loads((ROOT / "parties" / f"party_l{level}.json").read_text())
    return {name: d for name, d in data.items() if not name.startswith("_")}


def hit_dice():
    """{"Thun": (8, 2), ...}: each character's Hit Die size and Con modifier, from characters/*.json."""
    out = {}
    for f in sorted((ROOT / "characters").glob("*.json")):
        if f.name.endswith(".choices.json"):
            continue
        d = json.loads(f.read_text())
        out[d["name"]] = (d["hit_die"], d["con_mod"])
    return out
