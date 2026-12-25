"""python3 -m pytest lib/test_fight_settings.py   (settings.monster and settings.fight: how a
monster's and a fight's settings are built and checked when they're loaded)

Joseph, Dec 24: no tests of the real settings files. These run on small files made in a temporary
folder, standing in for lib/configs; the real files are checked each time a fight loads them.
"""

import collections.abc
import json
import pathlib

import pytest

import lib.house
import lib.settings

pytestmark = [pytest.mark.settings]

# make(name, data): writes lib/configs/<name>.json in the stand-in folder
type Maker = collections.abc.Callable[[str, lib.settings.JsonObject], None]

WHOLE = {"type": "integer", "minimum": 1}
TEXT = {"type": "string"}


def props(**rules: lib.settings.JsonObject) -> lib.settings.JsonObject:
    return {"type": "object", "properties": rules}


def triple() -> lib.settings.JsonObject:
    return {"type": "array", "items": {"type": "integer"}, "minItems": 3, "maxItems": 3}


# A plain monster, and the shape of a fight that settings.fight reads (its room, and each group's
# monsters with their positions), cut down to what these tests need.
MONSTER_SCHEMA = dict(props(name=TEXT, ac=WHOLE), inherits="")
MONSTER = {"inherits": "", "schema": "monster", "name": "Monster", "ac": 10}
POSITION = {
    "type": "object",
    "properties": {
        "from": {"type": "string", "enum": ["room", "first", "last"]},
        "offset": triple(),
    },
}
ENTRY = props(monster={"type": "object"}, position=POSITION)
FIGHT_SCHEMA = dict(
    props(
        room=TEXT,
        area={
            "type": "array",
            "items": {"type": "integer", "minimum": 0},
            "minItems": 2,
            "maxItems": 2,
        },
        groups={
            "type": "array",
            "items": props(name=TEXT, monsters={"type": "array", "items": ENTRY}),
        },
    ),
    inherits="",
)


def entry(
    monster: lib.settings.JsonObject | None = None,
    where: str = "room",
    offset: tuple[int, int, int] = (1, 1, 0),
) -> lib.settings.JsonObject:
    """One monster in a fight's group: a toy, with changes to it, at a position."""
    return {
        "monster": dict({"inherits": "monsters/toy"}, **(monster or {})),
        "position": {"from": where, "offset": list(offset)},
    }


def groups(*entries: lib.settings.JsonObject) -> list[lib.settings.JsonObject]:
    return [{"name": "front", "monsters": list(entries or [entry()])}]


@pytest.fixture(name="make")
def make_fixture(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Maker:
    """A stand-in for lib/configs with a plain monster, a toy that inherits it (with its own
    setting, squeak), and a test fight in Room 23 with one toy; make() writes more files there."""
    monkeypatch.setattr(lib.settings, "CONFIGS", str(tmp_path))

    def make(name: str, data: lib.settings.JsonObject) -> None:
        path = tmp_path / (name + ".json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    make("monster.schema", MONSTER_SCHEMA)
    make("monster.defaults", MONSTER)
    make("monsters/toy.schema", dict(props(squeak={"type": "boolean"}), inherits="monster"))
    make(
        "monsters/toy.defaults",
        {"inherits": "monster", "schema": "monsters/toy", "name": "Toy", "squeak": True},
    )
    make("fight.schema", FIGHT_SCHEMA)
    make(
        "fight.defaults",
        {"inherits": "", "schema": "fight", "room": "23", "area": [0, 0], "groups": groups()},
    )
    make("fights/test.defaults", {"inherits": "fight"})
    return make


@pytest.mark.usefixtures("make")
class TestMonster:
    """settings.monster and settings.monster_of: a monster built from its files and checked."""

    def test_built_from_its_chain_with_changes_on_top(self) -> None:
        toy = lib.settings.monster("toy", {"ac": 13})
        assert toy.as_dict() == {"name": "Toy", "ac": 13, "squeak": True}

    def test_monster_of_names_the_files_it_inherits_nearest_first(self) -> None:
        names = lib.settings.monster_of({"inherits": "monsters/toy", "name": "Teddy"})[1]
        assert names == ["monsters/toy", "monster"]

    def test_a_bad_change_is_refused(self) -> None:
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.monster("toy", {"squeak": "yes"})
        assert str(raised.value) == "squeak: 'yes' should be true or false"

    # every monster follows monster.schema.json (Joseph, Dec 24)
    def test_its_own_schema_cant_loosen_a_plain_monster_rule(self, make: Maker) -> None:
        """A monster's own schema can't loosen a rule of the plain monster's: an AC of 0 is still
        refused."""
        make("monsters/blob.schema", dict(props(ac={"type": "integer"}), inherits="monster"))
        make("monsters/blob.defaults", {"inherits": "monster", "schema": "monsters/blob", "ac": 0})
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.monster("blob")
        assert str(raised.value) == "ac: 0 is under the minimum of 1"

    # Joseph, Dec 24
    def test_it_need_not_start_from_the_plain_monster(self, make: Maker) -> None:
        """A monster's defaults can be their own root, inheriting nothing, as long as they give
        every value."""
        make("monsters/blob.schema", {"inherits": "monster"})
        make(
            "monsters/blob.defaults",
            {"inherits": "", "schema": "monsters/blob", "name": "Blob", "ac": 12},
        )
        assert lib.settings.monster_of({"inherits": "monsters/blob"})[1] == ["monsters/blob"]
        assert lib.settings.monster("blob").name == "Blob"


@pytest.mark.usefixtures("make")
class TestFight:
    """settings.fight: a fight's settings and every monster in its groups, checked when it's
    loaded."""

    def test_a_good_fight_loads(self) -> None:
        fight = lib.settings.fight("test")
        assert fight.room == "23" and fight.groups == groups()

    # Joseph, Dec 24: a position can be relative to the party
    @pytest.mark.parametrize(
        "where, offset", [("room", (1, 1, 0)), ("first", (2, -2, 0)), ("last", (-3, 0, 1))]
    )
    def test_a_monster_placed_by_the_room_or_the_party(
        self, where: str, offset: tuple[int, int, int]
    ) -> None:
        changed = groups(entry(where=where, offset=offset))
        assert lib.settings.fight("test", {"groups": changed}).groups == changed

    # Joseph, Dec 24: the Foyer, the tower and the Amethyst Cavity span floors
    def test_a_monster_up_in_a_room_that_spans_floors(self) -> None:
        """In a room open to the floor above (the Foyer, 20 ft high) a monster can stand at a
        height (z) of up to 3."""
        assert lib.house.height("2") == 20
        assert lib.settings.fight("test", {"room": "2", "groups": groups(entry(offset=(6, 4, 3)))})

    # Joseph, Dec 25: Iago's grave is outdoors, not placed on the map
    def test_an_outdoor_fight_has_an_area_and_no_ceiling(self) -> None:
        outdoors = {"room": "outdoors", "area": [8, 8], "groups": groups(entry(offset=(3, 5, 9)))}
        assert lib.settings.fight("test", outdoors).area == [8, 8]

    @pytest.mark.parametrize(
        "changes, message",
        [
            ({"room": "99"}, "room: '99' is not a room in lib/rooms or 'outdoors'"),
            ({"room": "outdoors"}, "area: [0, 0] should be at least 1 square each way outdoors"),
            ({"area": [8, 8]}, "area: [8, 8] is only for 'outdoors': [0, 0] in a room"),
            (
                {
                    "room": "outdoors",
                    "area": [8, 8],
                    "groups": groups(entry(offset=(1, 1, -1))),
                },
                "groups[0].monsters[0].position.offset: [1, 1, -1] should have a z of 0 or more:"
                " outdoors has no ceiling",
            ),
            (
                {"groups": groups(entry(offset=(-1, 1, 0)))},
                "groups[0].monsters[0].position.offset: [-1, 1, 0] should be a square in the"
                " room, with no part under 0",
            ),
            (
                {"groups": groups(entry(offset=(1, 1, 2)))},
                "groups[0].monsters[0].position.offset: [1, 1, 2] should have a z from 0 to 1:"
                " Room 23 is 10 ft high",
            ),
            (
                {"groups": groups(entry(where="first", offset=(1, 1, -1)))},
                "groups[0].monsters[0].position.offset: [1, 1, -1] should have a z from 0 to 1:"
                " Room 23 is 10 ft high",
            ),
            (
                {"room": "2", "groups": groups(entry(offset=(6, 4, 4)))},
                "groups[0].monsters[0].position.offset: [6, 4, 4] should have a z from 0 to 3:"
                " Room 2 is 20 ft high",
            ),
            (
                {"groups": groups(entry(), entry({"ac": 0}))},
                "groups[0].monsters[1].monster.ac: 0 is under the minimum of 1",
            ),
            (
                {"groups": groups(entry({"inherits": "monsters/nothing"}))},
                "groups[0].monsters[0].monster: {'inherits': 'monsters/nothing'} can't be built:"
                " groups[0].monsters[0].monster: inherits 'monsters/nothing', but there is no ",
            ),
            (
                {"groups": groups(entry({"inherits": ""}))},
                "groups[0].monsters[0].monster: {'inherits': ''} can't be built:"
                " groups[0].monsters[0].monster: nothing it inherits names a schema",
            ),
        ],
    )
    def test_a_bad_fight_names_where_and_why(
        self, changes: lib.settings.JsonObject, message: str
    ) -> None:
        """A bad room, position or monster raises SettingError naming where in the fight it is."""
        with pytest.raises(lib.settings.SettingError) as raised:
            lib.settings.fight("test", changes)
        assert str(raised.value).startswith(message), str(raised.value)
