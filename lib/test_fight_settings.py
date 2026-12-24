"""python3 -m pytest lib/test_fight_settings.py   (each fight's settings: lib/configs/fights/, checked by settings.fight)"""
import os
import pytest
import settings

pytestmark = [pytest.mark.settings]

# every fight with a settings file, with its labels written out
FIGHTS = [
    pytest.param("spirits", marks=[pytest.mark.carrionette, pytest.mark.scarecrow, pytest.mark.room_23, pytest.mark.present]),
]


def test_every_fight_with_a_settings_file_is_listed_once():
    files = sorted(f[:-len(".schema.json")] for f in os.listdir(os.path.join(settings.CONFIGS, "fights")) if f.endswith(".schema.json"))
    assert sorted(p.values[0] for p in FIGHTS) == files


@pytest.mark.parametrize("key", FIGHTS)
class TestEachFight:
    def test_the_defaults_pass(self, key):
        assert settings.fight(key).monsters
    def test_its_monsters_with_its_changes_pass_their_own_schemas(self, key):
        for m in settings.fight(key).monsters: settings.monster(m["monster"], m["changes"])
    def test_its_room_is_a_room_file(self, key):
        assert os.path.exists(os.path.join(os.path.dirname(settings.CONFIGS), "rooms", settings.fight(key).room + ".json"))
    def test_it_names_no_party(self, key):   # Joseph, Dec 23: the party and its level are given when the fight is run
        assert not {"party", "level"} & set(settings.fight(key).as_dict())


# a monster kind with no settings file: the first of no_monster_1, no_monster_2... that isn't one, so a new monster
# file (a teddy_bear, say) can't make the test below pass a kind that now exists
NOT_A_MONSTER = next(name for name in (f"no_monster_{i}" for i in range(1, 1000)) if not os.path.exists(settings.monster_files(name)[0]))


def one(**placement):
    return [dict(dict(monster="scarecrow", name="Scarecrow", team="", at=[1, 1], near="", offset=[0, 0], goes_for="", wakes=1, changes={}), **placement)]


@pytest.mark.parametrize("monsters, message", [
    (one(monster=NOT_A_MONSTER), f"monsters[0].monster: {NOT_A_MONSTER!r} is not a monster with settings (lib/configs/monsters)"),
    (one(changes={"ac": 0}), "monsters[0].changes.ac: 0 is under the minimum of 1"),
    (one(changes={"glare": "sometimes"}), "monsters[0].changes.glare: 'sometimes' should be one of: 'first turn and out of reach', 'first turn only', 'out of reach only', 'every turn', 'never'"),
    (one(changes={"acc": 13}), "monsters[0].changes.acc: 13 is not a setting here; the settings are: "),
    (one(wakes=0), "monsters[0].wakes: 0 is under the minimum of 1"),
    (one(at=[1]), "monsters[0].at: [1] should be a square, [x, y], or [] for none"),
    (one(at=[1, 2, 3]), "monsters[0].at: [1, 2, 3] has more than 2 items"),
    ([], "monsters: [] has fewer than 1 items"),
    (one(near="first"), "monsters[0]: needs either at (a square) or near (and its offset), not both"),
    (one(at=[]), "monsters[0]: needs either at (a square) or near (and its offset), not both"),
    (one(at=[], near="middle", offset=[1, 1]), "monsters[0].near: 'middle' should be one of: 'first', 'last', ''"),
    (one(goes_for="front"), "monsters[0].goes_for: 'front' should be one of: 'first', 'last', ''"),
    (one(goes_for=None), "monsters[0].goes_for: None should be text"),
    (one(team=None), "monsters[0].team: None should be text"),
    ([{k: v for k, v in one()[0].items() if k != "team"}], "monsters[0].team: is missing (the defaults file gives every setting a value)"),
])
def test_a_bad_monster_placement(monsters, message):
    with pytest.raises(settings.SettingError) as e: settings.fight("spirits", {"monsters": monsters})
    assert str(e.value).startswith(message)


def test_a_fight_setting_that_isnt_one():
    with pytest.raises(settings.SettingError) as e: settings.fight("spirits", {"glare_first": True})
    assert str(e.value).startswith("glare_first: True is not a setting here")
