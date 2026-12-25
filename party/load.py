"""Load a built party for any sim: load_party(2) -> {"Thun": {...}, ...} from parties/party_l2.json.
Rebuild those files with build_parties.py after editing characters/."""

import json
import pathlib

import lib.settings

ROOT = pathlib.Path(__file__).parent


def parties() -> dict[str, list[str]]:
    """{party name: [its members' names, in marching order]}, from parties.json (Joseph, Dec 24).
    Each member has a character file named for them: character_file("G'Norma") ->
    characters/g'norma.json."""
    every: dict[str, list[str]] = json.loads((ROOT / "parties.json").read_text(encoding="utf-8"))
    return every


def character_file(name: str) -> pathlib.Path:
    """The file of the character called name: characters/<name in lower case>.json."""
    return ROOT / "characters" / f"{name.lower()}.json"


def members(party: str) -> list[str]:
    """The members of the party called party in parties.json, in marching order. Raises ValueError,
    naming what's wrong, for a party that isn't there or a member with no character file."""
    every = parties()
    if party not in every:
        raise ValueError(
            f"no party called {party!r} in parties.json; the parties are: {', '.join(every)}"
        )
    missing = [name for name in every[party] if not character_file(name).exists()]
    if missing:
        raise ValueError(
            f"{party!r} in parties.json has no character file for: "
            + ", ".join(f"{name} ({character_file(name).name})" for name in missing)
        )
    return list(every[party])


# The runners' default party (lineup.py, a sim's command line): the first in parties.json, Joseph's
# party, "Echo House" (Fauna out). A fight's settings never name a party (Joseph, Dec 23: the party
# and its level are given when it's run).
PARTY = members(next(iter(parties())))


def load_party(level: int) -> dict[str, lib.settings.JsonObject]:
    path = ROOT / "parties" / f"party_l{level}.json"
    data: dict[str, lib.settings.JsonObject] = json.loads(path.read_text())
    return {name: character for name, character in data.items() if not name.startswith("_")}


def hit_dice() -> dict[str, tuple[int, int]]:
    """{"Thun": (8, 2), ...}: each character's Hit Die size and Con modifier, from
    characters/*.json."""
    out: dict[str, tuple[int, int]] = {}
    for path in sorted((ROOT / "characters").glob("*.json")):
        if path.name.endswith(".choices.json"):
            continue
        char = json.loads(path.read_text())
        out[char["name"]] = (char["hit_die"], char["con_mod"])
    return out
