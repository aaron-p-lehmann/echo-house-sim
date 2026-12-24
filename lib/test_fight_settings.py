"""python3 -m pytest lib/test_fight_settings.py   (each fight's settings: lib/configs/fights/,
checked by settings.fight)"""

import os
import pytest
import lib.settings
import lib.house

pytestmark = [pytest.mark.settings]

# every fight with a settings file, with its labels written out
FIGHTS = [
    pytest.param(
        "spirits",
        marks=[
            pytest.mark.carrionette,
            pytest.mark.scarecrow,
            pytest.mark.room_23,
            pytest.mark.present,
        ],
    ),
]


def test_every_fight_with_a_settings_file_is_listed_once() -> None:
    files = sorted(
        file_name[: -len(".schema.json")]
        for file_name in os.listdir(os.path.join(lib.settings.CONFIGS, "fights"))
        if file_name.endswith(".schema.json")
    )
    assert sorted(str(param.values[0]) for param in FIGHTS) == files


@pytest.mark.parametrize("key", FIGHTS)
class TestEachFight:
    """The checks every fight's settings file gets."""
    def test_the_defaults_pass(self, key: str) -> None:
        assert all(group["monsters"] for group in lib.settings.fight(key).groups)

    def test_its_monsters_pass_their_own_schemas(self, key: str) -> None:
        for group in lib.settings.fight(key).groups:
            for entry in group["monsters"]:
                lib.settings.monster_of(entry["monster"])

    def test_it_inherits_the_plain_fight(self, key: str) -> None:  # so it gets every fight setting
        assert lib.settings.lineage({"inherits": f"fights/{key}"})[1] == [f"fights/{key}", "fight"]

    def test_its_room_is_a_room_file(self, key: str) -> None:
        assert os.path.exists(
            os.path.join(
                os.path.dirname(lib.settings.CONFIGS),
                "rooms",
                lib.settings.fight(key).room + ".json",
            )
        )

    # Joseph, Dec 23: the party and its level are given when the fight is run
    def test_it_names_no_party(self, key: str) -> None:
        assert not {"party", "level"} & set(lib.settings.fight(key).as_dict())


# a monster kind with no settings file: the first of no_monster_1, no_monster_2... that isn't one,
# so a new monster file (a teddy_bear, say) can't make the test below pass a kind that now exists
NOT_A_MONSTER = next(
    name
    for name in (f"no_monster_{number}" for number in range(1, 1000))
    if not os.path.exists(lib.settings.monster_files(name)[0])
)


def one(
    monster: lib.settings.JsonObject | None = None, **entry: lib.settings.JsonValue
) -> list[lib.settings.JsonObject]:
    """One group with one scarecrow, with changes to its monster or to the rest of its entry."""
    block = dict({"inherits": "monsters/scarecrow", "name": "Scarecrow"}, **(monster or {}))
    return [{
        "name": "front",
        "monsters": [
            dict(
                {
                    "monster": block, "position": {
                        "from": "room",
                        "offset": [1, 1, 0],
                    }, "goes_for": "", "wakes": 1
                },
                **entry,
            )
        ],
    }]


AT = "groups[0].monsters[0]"


@pytest.mark.parametrize(
    "groups, message",
    [
        (
            one({"inherits": f"monsters/{NOT_A_MONSTER}"}),
            (
                f"{AT}.monster: {{'inherits': 'monsters/{NOT_A_MONSTER}', 'name': 'Scarecrow'}}"
                f" can't be built: {AT}.monster: inherits 'monsters/{NOT_A_MONSTER}', but there"
                " is no "
            ),
        ),
        (
            one({"inherits": ""}),
            (
                f"{AT}.monster: {{'inherits': '', 'name': 'Scarecrow'}} can't be built:"
                f" {AT}.monster: nothing it inherits names a schema"
            ),
        ),
        (one({"ac": 0}), f"{AT}.monster.ac: 0 is under the minimum of 1"),
        (
            one({"glare": "sometimes"}),
            (
                f"{AT}.monster.glare: 'sometimes' should be one of: 'first turn and out of reach',"
                " 'first turn only', 'out of reach only', 'every turn', 'never'"
            ),
        ),
        (one({"acc": 13}), f"{AT}.monster.acc: 13 is not a setting here; the settings are: "),
        (one(wakes=0), f"{AT}.wakes: 0 is under the minimum of 1"),
        (
            one(position={"from": "room", "offset": [1, 1]}),
            f"{AT}.position.offset: [1, 1] has fewer than 3 items",
        ),
        (
            one(position={"from": "room", "offset": [1, 1, 2]}),
            f"{AT}.position.offset: [1, 1, 2] should have a z from 0 to 1: Room 23 is 10 ft high",
        ),
        (
            one(position={"from": "first", "offset": [1, 1, -1]}),
            f"{AT}.position.offset: [1, 1, -1] should have a z from 0 to 1: Room 23 is 10 ft high",
        ),
        (
            one(position={"from": "room", "offset": [-1, 1, 0]}),
            (
                f"{AT}.position.offset: [-1, 1, 0] should be a square in the room, with no part"
                " under 0"
            ),
        ),
        (
            one(position={"from": "middle", "offset": [1, 1, 0]}),
            f"{AT}.position.from: 'middle' should be one of: 'room', 'first', 'last'",
        ),
        (
            one(position={"offset": [1, 1, 0]}),
            f"{AT}.position.from: is missing (the defaults file gives every setting a value)",
        ),
        (one(goes_for="front"), f"{AT}.goes_for: 'front' should be one of: 'first', 'last', ''"),
        (one(goes_for=None), f"{AT}.goes_for: None should be text"),
        ([], "groups: [] has fewer than 1 items"),
        ([{"name": "front", "monsters": []}], "groups[0].monsters: [] has fewer than 1 items"),
        (
            [{"monsters": one()[0]["monsters"]}],
            "groups[0].name: is missing (the defaults file gives every setting a value)",
        ),
    ],
)
def test_a_bad_group(groups: lib.settings.JsonValue, message: str) -> None:
    """A groups setting that breaks a rule is refused with the given message."""
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.fight("spirits", {"groups": groups})
    assert str(raised.value).startswith(message), str(raised.value)


def test_a_room_that_isnt_one() -> None:
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.fight("spirits", {"room": "99"})
    assert str(raised.value) == "room: '99' is not a room in lib/rooms"


# Joseph, Dec 24: the Foyer, the tower and the Amethyst Cavity
def test_a_monster_up_in_a_room_that_spans_floors() -> None:
    """In a room open to the floor above (the Foyer, 20 ft high) a monster can stand at a height (z)
    of up to 3, but not 4."""
    assert lib.house.height("2") == 20  # the Foyer, open to the floor above
    assert (
        lib.settings.fight(
            "spirits", {"room": "2", "groups": one(position={"from": "room", "offset": [6, 4, 3]})}
        ).room
        == "2"
    )
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.fight(
            "spirits", {"room": "2", "groups": one(position={"from": "room", "offset": [6, 4, 4]})}
        )
    assert str(raised.value).endswith("should have a z from 0 to 3: Room 2 is 20 ft high")


# Joseph, Dec 24: a position can be relative to the party
def test_a_monster_from_the_party_or_the_room() -> None:
    for pos in (
        {"from": "room", "offset": [1, 1, 0]},
        {"from": "first", "offset": [2, -2, 0]},
        {"from": "last", "offset": [-3, 0, 0]},
    ):
        assert (
            lib.settings.fight("spirits", {"groups": one(position=pos)}).groups[0]["monsters"][0][
                "position"
            ]
            == pos
        )


def test_a_fight_setting_that_isnt_one() -> None:
    with pytest.raises(lib.settings.SettingError) as raised:
        lib.settings.fight("spirits", {"glare_first": True})
    assert str(raised.value).startswith("glare_first: True is not a setting here")
