"""python3 -m pytest party/test_load.py   (parties.json and the character files: party/load.py)"""

import json
import pathlib

import pytest
import party.load
import party.build_parties

pytestmark = [pytest.mark.party]

CHARACTERS = sorted(
    path
    for path in (party.load.ROOT / "characters").glob("*.json")
    if not path.name.endswith(".choices.json")
)


@pytest.mark.parametrize("party_name", list(party.load.parties()))
# Joseph, Dec 24: G'Norma is g'norma.json
def test_every_member_has_a_character_file_named_for_them(party_name: str) -> None:
    for name in party.load.members(party_name):
        assert (
            json.loads(party.load.character_file(name).read_text(encoding="utf-8"))["name"] == name
        )


@pytest.mark.parametrize("path", CHARACTERS, ids=lambda path: path.name)
def test_every_character_file_is_named_for_its_character(path: pathlib.Path) -> None:
    name = json.loads(path.read_text(encoding="utf-8"))["name"]
    assert (
        party.load.character_file(name) == path
        and (path.parent / f"{path.stem}.choices.json").exists()
    )


def test_the_default_party_is_the_first_in_parties_json() -> None:
    first = next(iter(party.load.parties()))
    assert first == "Echo House" and party.load.PARTY == party.load.members(first) == [
        "Thun",
        "Blaze",
        "G'Norma",
        "Nokka",
        "Iver",
    ]


def test_every_party_is_a_list_of_names() -> None:
    for party_name, names in party.load.parties().items():
        assert (
            isinstance(party_name, str)
            and names
            and all(isinstance(name, str) for name in names)
            and len(set(names)) == len(names)
        ), party_name


@pytest.fixture(name="folder")
def folder_fixture(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    """A fresh party folder with one character (Thun), in place of party/."""
    (tmp_path / "characters").mkdir()
    (tmp_path / "characters" / "thun.json").write_text(json.dumps({"name": "Thun"}))
    monkeypatch.setattr(party.load, "ROOT", tmp_path)
    return tmp_path


def test_a_party_that_isnt_there(folder: pathlib.Path) -> None:
    (folder / "parties.json").write_text(json.dumps({"Echo House": ["Thun"]}))
    with pytest.raises(ValueError) as error:
        party.load.members("Bedroom Five")
    assert (
        str(error.value)
        == "no party called 'Bedroom Five' in parties.json; the parties are: Echo House"
    )


def test_a_member_with_no_character_file(folder: pathlib.Path) -> None:
    (folder / "parties.json").write_text(json.dumps({"Echo House": ["Thun", "G'Norma"]}))
    with pytest.raises(ValueError) as error:
        party.load.members("Echo House")
    assert (
        str(error.value)
        == "'Echo House' in parties.json has no character file for: G'Norma (g'norma.json)"
    )


# "gnorma" is g'norma.json now; it used to be skipped silently
def test_a_build_for_a_character_file_that_isnt_there() -> None:
    with pytest.raises(ValueError) as error:
        party.build_parties.party(2, gnorma="lore")
    assert str(error.value).startswith(
        "no character file for: gnorma; the files are: blaze, fauna, g'norma, "
    )
    built = party.build_parties.party(2, None, **{"g'norma": "lore"})
    assert built["G'Norma"]["subclass"] == "lore"
