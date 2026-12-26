"""Brass peryton vs the level-2 party in the Foyer. Plain Python 3, stdlib only.
python3 -m peryton.peryton scenario.json --fights 2000      batch summary
python3 -m peryton.peryton scenario.json --seed 7 --log     one fight, blow by blow
python3 -m peryton.peryton --fight peryton_tower --log      a fight from its settings
                                                            (lib/configs/fights/peryton_*)
Settings: the Foyer fight's settings with the tower after it (the old chase), or the fight named
with --fight; a scenario JSON overrides any of them ("peryton", "party", "tactics")."""

# Accepted until Joseph's refactor (PR #14): the whole peryton fight in one file
# pylint: disable=too-many-lines

import collections.abc
import contextvars
import dataclasses
import json
import random
import sys
import statistics as st
import pathlib
import typing

import lib.dice
import lib.events
import lib.hits
import lib.statblock
import lib.house
import lib.settings
import party.load

# an object read from JSON (a scenario, a stat block, a character sheet) or built from one
JsonObject = dict[str, typing.Any]
# a weapon in this sim's shape: (attack bonus like "+5", damage dice, magical, damage type)
Weapon = tuple[str, str, bool, str]


# shared sheet weapon -> (bonus, damage, magical, damage type)
def _weapon(weapon: JsonObject) -> Weapon:
    return (
        f"+{weapon['hit']}",
        weapon["dmg"],
        bool(weapon.get("magic") or weapon.get("magic_weapon") or "+1" in weapon.get("name", "")),
        weapon["type"],
    )


def from_sheet(sheet: JsonObject) -> JsonObject:
    """A character from party/parties/party_lN.json in this sim's shape."""
    char: JsonObject = {
        "hp": sheet["hp"],
        "ac": sheet["ac"],
        "init": sheet["init"],
        "melee": _weapon(sheet["melee"]),
        "ranged": _weapon(sheet["ranged"]),
        "dex_save": sheet["saves"]["dex"],
        "con": sheet["saves"]["con"],
        "ath": sheet["athletics"],
    }
    if "bonus_attack" in sheet:
        char["bonus"] = _weapon(sheet["bonus_attack"])
    if "ammo" in sheet["ranged"]:
        char["javelins"] = sheet["ranged"]["ammo"]
    for mine, theirs in (
        ("ki", "ki"),
        ("slots", "slots"),
        ("free_smite", "free_smite"),
        ("loh", "lay_on_hands"),
        ("bi", "bardic_inspiration"),
        ("sp", "sorcery_points"),
    ):
        if theirs in sheet:
            char[mine] = sheet[theirs]
    if "bane" in sheet.get("spells", []):
        char["bane_dc"] = sheet["spell_dc"]
    if "faerie_fire" in sheet.get("spells", []):
        char["ff_dc"] = sheet["spell_dc"]
    if "cure_wounds" in sheet.get("spells", []):
        char["heal_mod"] = sheet["spell_mod"]
    if "control_flames" in sheet.get("cantrips", []):
        char["control_flames"] = True
    return char


# This fight's departures from the shared sheets (Joseph, 2026-12-13: the sheets are correct
# otherwise).
PARTY_OVERRIDES: dict[str, JsonObject] = {
    "Nokka": {"slots": 0},  # both slots spent on Detect Magic before the fight
}
PARTY: dict[str, JsonObject] = {
    name: {**from_sheet(sheet), **PARTY_OVERRIDES.get(name, {})}
    for name, sheet in party.load.load_party(2).items()
    if name != "Fauna"
}

# How the party fights the peryton. These name its characters, so they stay here, not in the
# fight's settings, until the peryton moves onto lib/engine.py (issue #29).
PARTY_TACTICS: JsonObject = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "ready_reach": 0.5,
    "grappler": None,
    "potions_each": 1,
    "heal_at": 0.4,
    "bane": True,
    "faerie_fire": True,
    "upstairs_reach": True,
    "retreat_at": 0.25,
    "tower_ready_reach": 0.3,
    # how the players actually fight (Joseph, 2026-12-13); off = the original tactics
    "booming_blade": False,
    "blaze_javelins": False,
    "gnorma_table": False,
    # Joseph, 2026-12-13: Iver's control flame snuffs the Searing Plumage (his action)
    "iver_snuff": False,
}

# Where each phase happens (lib/rooms, built from Joseph's map). The room decides how the fight
# goes: 20 ft or more of open air lets the peryton hover out of melee reach and dive; a warded room
# next door is a refuge.
PHASE_ROOM: dict[str, str] = {"air": "2", "fallen": "2", "tower": "5a"}


# its settings: ../lib/configs/fights/peryton_foyer.* and peryton_tower.* (the fight's facts) and
# ../lib/configs/monsters/brass_peryton.* (the peryton's stat block and the numbers of its traits).
# lineup.py runs a fight by its settings' name; on its own, peryton.py runs the old chase: the Foyer
# fight with the tower after it (CHASE).
FOYER = "peryton_foyer"
KIND = "monsters/brass_peryton"
CHASE: JsonObject = {"tower": True}
# the fight's own settings that the sim keeps with the peryton's numbers; the others go with the
# tactics
PERYTON_SETTINGS = ("flee_at", "flee_with_legendary", "fall", "breath_cone_max", "target")
TACTIC_SETTINGS = (
    "start",
    "tower",
    "flee_to",
    "barrier_tries",
    "tower_shove",
    "tower_dc",
    "tower_fall",
    "max_rounds",
)


def settings_of(
    fight: str, changes: JsonObject | None = None
) -> tuple[JsonObject, JsonObject]:
    """The peryton's numbers and the fight's own tactics, from a fight's settings ("peryton_foyer"
    or "peryton_tower") with changes (a plain dict) on top, in the shape Fight plays by. Raises
    SettingError when the fight isn't one brass peryton in the room its start names."""
    cfg = lib.settings.fight(fight, changes).as_dict()
    entries = [entry for group in cfg["groups"] for entry in group["monsters"]]
    if len(entries) != 1:
        raise lib.settings.SettingError(
            "groups", len(entries), "monsters: a peryton fight has one, the brass peryton"
        )
    block_settings, kinds = lib.settings.monster_of(entries[0]["monster"])
    if KIND not in kinds:
        raise lib.settings.SettingError(
            "groups[0].monsters[0].monster", kinds[0], f"is no {KIND}: the peryton sim has no other"
        )
    room = PHASE_ROOM["air" if cfg["start"] == "foyer" else "tower"]
    if cfg["room"] != room:
        raise lib.settings.SettingError(
            "room", cfg["room"], f"should be {room!r}: a fight that starts in the {cfg['start']}"
        )
    block = block_settings.as_dict()
    gore = lib.statblock.attack(block, "Gore")
    talons = lib.statblock.attack(block, "Talons")
    peryton_numbers: JsonObject = {
        "hp": block["hp"],
        "ac": block["ac"],
        "dex": lib.statblock.mod(block["abilities"]["dex"]),
        "atk": gore["to_hit"],
        "gore": gore["damage"],
        "gore_type": gore["type"],
        "talons": talons["damage"],
        "talons_type": talons["type"],
        "dive": block["dive"],
        "dive_ok": bool(block["dive"]),
        "resist_nonmagical": "nonmagical" in block["resist"].lower(),
        "heat_metal": block["heat_metal"],
        "plumage": block["plumage"],
        "plumage_rounds": block["plumage_rounds"],
        "plumage_recharge": block["plumage_recharge"],
        "legendary": block["legendary_dashes"],
        "str_check": lib.statblock.mod(block["abilities"]["str"]),
        "wis": lib.statblock.mod(block["abilities"]["wis"]),
        "init": lib.statblock.mod(block["abilities"]["dex"]),
        "breath": block["breath"],
        "breath_dc": block["breath_dc"],
        "breath_recharge": block["breath_recharge"],
        **{key: cfg[key] for key in PERYTON_SETTINGS},
    }
    return peryton_numbers, {key: cfg[key] for key in TACTIC_SETTINGS}


# the defaults a scenario changes when no fight is named: the Foyer fight with the tower after it
PERYTON, _FOYER_TACTICS = settings_of(FOYER)
TACTICS: JsonObject = {**PARTY_TACTICS, **_FOYER_TACTICS, **CHASE}


class Scene(typing.TypedDict):
    """Where a phase of the fight happens: the room, its name, its height in feet, whether that
    gives the peryton room to fly, and the warded room next door, if any."""
    room: str
    name: str
    height: int
    airborne: bool
    refuge: str | None


def scene(rid: str) -> Scene:
    height = lib.house.height(rid)
    return {
        "room": rid,
        "name": lib.house.room(rid)["name"],
        "height": height,
        "airborne": height >= 20,
        "refuge": next(
            (
                lib.house.room(exit_room)["name"]
                for exit_room in sorted(lib.house.exits(rid, indoor=True))
                if lib.house.warded(exit_room)
            ),
            None,
        ),
    }


# each run sets its own Random, so runs can share a process. Until one does, the random module
# stands in for a Random (so random.seed in the tests reaches it); mypy can't see that it fits.
RNG: contextvars.ContextVar[random.Random] = contextvars.ContextVar(
    "rng", default=random  # type: ignore[arg-type]
)


def roll(expr: str, crit: bool = False) -> int:
    """Roll a dice expression like "2d6+3" with this run's random numbers; a crit doubles the
    dice."""
    return lib.dice.roll(RNG.get(), expr, crit)


def d20(adv: int = 0) -> int:
    return lib.dice.d20(RNG.get(), adv)


# Accepted until Joseph's refactor (PR #14): a record of one character
@dataclasses.dataclass(eq=False)
# pylint: disable-next=too-many-instance-attributes
class PC(lib.events.Publisher, lib.events.Subscriber):
    """A party member in the peryton fight: their sheet, hit points, AC, resources (slots, ki,
    potions and the like) and death saves. It publishes "moved" whenever its floor in the tower
    changes."""
    name: str
    data: JsonObject
    potions: dataclasses.InitVar[int]
    hp: int = dataclasses.field(init=False)
    max: int = dataclasses.field(init=False)
    ac: int = dataclasses.field(init=False)
    res: dict[str, int] = dataclasses.field(init=False)
    start: dict[str, int] = dataclasses.field(init=False)
    saves: list[int] = dataclasses.field(init=False, default_factory=lambda: [0, 0])
    dead: bool = dataclasses.field(init=False, default=False)
    away: bool = dataclasses.field(init=False, default=False)
    conc: str | None = dataclasses.field(init=False, default=None)
    has_bi: bool = dataclasses.field(init=False, default=False)
    ready: bool = dataclasses.field(init=False, default=False)
    # in the tower: the floor they're on, and whether they've made the check on the 3rd floor
    floor: int = dataclasses.field(init=False, default=1)
    checked: bool = dataclasses.field(init=False, default=False)

    def __post_init__(self, potions: int) -> None:
        self.hp = self.max = self.data["hp"]
        self.ac = self.data["ac"]
        self.res = {
            key: self.data.get(key, 0)
            for key in ("slots", "ki", "loh", "bi", "free_smite", "javelins", "sp")
        }
        self.res["potion"] = potions
        self.start = dict(self.res)

    def __setattr__(self, name: str, value: object) -> None:
        """Publishes "moved" (from, to: floors) when floor changes."""
        if name != "floor":
            super().__setattr__(name, value)
            return
        before = self.floor
        super().__setattr__(name, value)
        if value != before:
            self.publish("moved", {"from": before, "to": value})

    @property
    def up(self) -> bool:
        return self.hp > 0


class Peryton(lib.events.Publisher, lib.events.Subscriber):
    """The peryton itself, as something that publishes events. Its numbers stay in Fight.peryton
    and its state on the Fight; it publishes "moved" whenever the fight's phase (where it is)
    changes."""


# the initiative order: (initiative, character), with None standing for the peryton
Order = list[tuple[int, PC | None]]


# Accepted until Joseph's refactor (PR #14): the peryton fight's whole state and every action in it
# pylint: disable-next=too-many-instance-attributes,too-many-public-methods
class Fight(lib.events.Subscriber):
    """One fight against the brass peryton: a fight's settings by name ("peryton_foyer"), or the
    old chase (PERYTON and TACTICS) when fight is None; cfg overrides the peryton, party and tactics
    settings, and log keeps a blow-by-blow record."""
    def __init__(self, cfg: JsonObject, log: bool = False, fight: str | None = None) -> None:
        peryton_numbers, tactics = (PERYTON, TACTICS) if fight is None else settings_of(fight)
        self.peryton: JsonObject = {**peryton_numbers, **cfg.get("peryton", {})}
        self.tactics: JsonObject = {**PARTY_TACTICS, **tactics, **cfg.get("tactics", {})}
        # how the foyer part went, when it flees up the tower
        self.foyer_rounds: int | None = None
        self.foyer_res: tuple[float, float] | None = None
        self.foyer_result: str | None = None
        pd = {
            name: {**PARTY[name], **cfg.get("party", {}).get(name, {})}
            for name in self.tactics["party"]
        }
        self.pcs = [PC(name, sheet, self.tactics["potions_each"]) for name, sheet in pd.items()]
        self.hp: int = self.peryton["hp"]
        self.monster = Peryton()
        self.phase = "air"
        self.grappled_by: PC | None = None
        self.bane = self.ff = False
        self.melee_turns = self.climb_turns = self.shoves = self.shoved = 0
        self.plumage_ready = True
        self.plumage_left = 0
        self.breath_ready = bool(self.peryton["breath"])
        self.legendary: int = self.peryton["legendary"]
        self.logon = log
        self.lines: list[str] = []
        self.round = 0
        self.result: str | None = None
        self.dmg_by: dict[str, int] = {}
        self.melee_on_it: set[str] = set()
        self.p_turns = 0
        self.bb_mark = self.laugh = self.mocked = False
        self.barrier_left: int = self.tactics["barrier_tries"]
        self.monster.subscribe(lib.events.Subscription(self, {"hit": resist_nonmagical}))
        for pc in self.pcs:
            pc.subscribe(lib.events.Subscription(self, {"damage": damaged_while_down}))

    def __setattr__(self, name: str, value: object) -> None:
        """Publishes "moved" (from, to: phases) on the peryton when phase changes after it was
        first set."""
        if name != "phase":
            super().__setattr__(name, value)
            return
        # phase has no default: until __init__ sets it, there's none to read
        before = getattr(self, "phase", None)
        super().__setattr__(name, value)
        if before is not None and value != before:
            self.monster.publish("moved", {"from": before, "to": value})

    def log(self, *parts: object) -> None:
        if self.logon:
            self.lines.append(" ".join(str(part) for part in parts))

    def up(self) -> list[PC]:
        return [pc for pc in self.pcs if pc.up and not pc.away]

    def here(self) -> Scene:
        return scene(self.tactics["flee_to"] if self.phase == "room" else PHASE_ROOM[self.phase])

    def perch(self) -> int:
        return self.here()["height"] // 10  # the tower's top floor

    # ---------- damage ----------
    def hurt_peryton(
        self, who: str, damage: int, magical: bool, damage_type: str = "untyped"
    ) -> None:
        """who deals damage of damage_type to the peryton, through deal_peryton()."""
        self.deal_peryton(who, [(damage_type, damage)], magical)

    # Accepted until Joseph's refactor (PR #14): a hit's facts, each its own keyword
    # pylint: disable-next=too-many-arguments
    def deal_peryton(
        self,
        who: str,
        parts: list[tuple[str, int]],
        magical: bool,
        *,
        attacker: PC | None = None,
        weapon: object = None,
        crit: bool = False,
    ) -> int:
        """A hit from who on the peryton (parts: damage by type, one part per type), part by part
        (lib.hits.deal: "hit", where resist_nonmagical halves it, "damage", then take_peryton()).
        After the parts: at 0 HP the party wins; laughing, it saves to snap out of it.
        -> the damage taken."""
        taken = lib.hits.deal(
            self.monster,
            parts,
            who,
            lambda damage: self.take_peryton(who, damage),
            fight=self,
            magic=magical,
            attacker=attacker,
            weapon=weapon,
            crit=crit,
        )
        if self.hp <= 0 and not self.result:
            self.result = "win"
        self.laughter(taken)
        return taken

    def take_peryton(self, who: str, damage: int) -> int:
        """damage from who comes off the peryton's HP -> what it took."""
        self.hp -= damage
        self.dmg_by[who] = self.dmg_by.get(who, 0) + damage
        self.log(f"   {who} deals {damage} -> peryton {max(self.hp, 0)}/{self.peryton['hp']}")
        return damage

    def laughter(self, damage: int) -> None:
        """The laughing peryton took damage: a Wis save to snap out of it."""
        if self.laugh and damage > 0 and d20(1) + self.peryton["wis"] >= self.gnorma_dc():
            self.end_laugh("the pain snaps it out of the laughter")

    def hurt_pc(self, pc: PC, damage: int, src: str, damage_type: str = "untyped") -> None:
        """src deals damage of damage_type to character pc, through deal_pc()."""
        self.deal_pc(pc, [(damage_type, damage)], src)

    # Accepted until Joseph's refactor (PR #14): a hit's facts, each its own keyword
    # pylint: disable-next=too-many-arguments
    def deal_pc(
        self,
        pc: PC,
        parts: list[tuple[str, int]],
        src: str,
        *,
        weapon: object = None,
        crit: bool = False,
    ) -> int:
        """A hit from src on character pc (parts: damage by type, one part per type), part by part
        (lib.hits.deal: "hit", "damage", where damaged_while_down makes it a failed death save for a
        downed character, then take_pc(), unless they're down). After the parts: massive damage,
        dropping (published as "dropped"), or a concentration save. -> the damage taken."""
        was_down = not pc.up
        hp_before = pc.hp
        taken = lib.hits.deal(
            pc,
            parts,
            src,
            lambda damage: damage if was_down else self.take_pc(pc, damage, src),
            fight=self,
            was_down=was_down,
            attacker=self.monster,
            weapon=weapon,
            crit=crit,
        )
        if was_down:
            if taken >= pc.max and not pc.dead:
                pc.dead = True
                self.log(f"   {pc.name} DIES (massive damage)")
        elif pc.hp <= 0:
            self.dropped(pc, taken - hp_before >= pc.max)
        else:
            self.concentration_save(pc, taken)
        return taken

    def take_pc(self, pc: PC, damage: int, src: str) -> int:
        """damage from src comes off character pc's HP -> what they took."""
        pc.hp -= damage
        self.log(f"   {pc.name} takes {damage} from {src} -> {max(pc.hp, 0)}/{pc.max}")
        return damage

    def dropped(self, pc: PC, massive: bool) -> None:
        """Character pc drops to 0 HP (or dies of massive damage): their concentration and grapple
        end, and dropping is published as "dropped"."""
        if massive:
            pc.dead = True
            self.log(f"   {pc.name} DIES (massive damage)")
        pc.hp = 0
        self.drop_conc(pc)
        if self.grappled_by is pc:
            self.grappled_by = None
        self.log(f"   {pc.name} drops")
        pc.publish("dropped", {"fight": self})

    def concentration_save(self, pc: PC, damage: int) -> None:
        """Character pc took damage while concentrating: a Con save (DC 10 or half the damage) or
        the spell ends."""
        if pc.conc and d20() + pc.data["con"] < max(10, damage // 2):
            self.drop_conc(pc)

    def drop_conc(self, pc: PC) -> None:
        if pc.conc == "bane": self.bane = False  # noqa: E701  # pylint: disable=multiple-statements
        if pc.conc == "ff": self.ff = False  # noqa: E701  # pylint: disable=multiple-statements
        if pc.conc == "laugh":
            self.laugh = False
        if pc.conc:
            self.log(f"   {pc.name} loses {pc.conc}")
        pc.conc = None

    def check_dead(self, pc: PC) -> None:
        if pc.saves[1] >= 3:
            pc.dead = True
            self.log(f"   {pc.name} DIES")

    def heal(self, pc: PC, amount: int, src: str) -> None:
        if pc.dead: return  # noqa: E701  # pylint: disable=multiple-statements
        if pc.hp == 0: pc.saves = [0, 0]  # noqa: E701  # pylint: disable=multiple-statements
        pc.hp = min(pc.max, pc.hp + amount)
        self.log(f"   {src} heals {pc.name} {amount} -> {pc.hp}/{pc.max}")

    # ---------- the peryton ----------
    def p_attack(self, pc: PC, bonus_dice: str | None = None) -> None:
        """The peryton's gore and talons against character pc. bonus_dice (its dive, of the attack's
        type) add to the first hit, and red-hot plumage or Heat Metal add fire. Each part of a hit's
        damage, by its type, is published as "hit" on pc; the parts' total is dealt as one hit."""
        adv = 0
        hit_any = False
        for name, dmg in (("gore", self.peryton["gore"]), ("talons", self.peryton["talons"])):
            if not pc.up: break  # noqa: E701  # pylint: disable=multiple-statements
            natural = d20(-1 if self.mocked else adv)
            crit = natural == 20
            self.mocked = False
            tot = natural + self.peryton["atk"] - (roll("1d4") if self.bane else 0)
            if crit or tot >= pc.ac:
                damage_type = self.peryton[f"{name}_type"]
                dice = [(damage_type, dmg)]
                if self.peryton["plumage"] and self.plumage_left:
                    dice.append(("fire", self.peryton["plumage"]))
                if bonus_dice and not hit_any:
                    dice.append((damage_type, bonus_dice))
                hit_any = True
                self.deal_pc(pc, rolled_parts(dice, crit), name, weapon=name, crit=crit)
                if name == "talons" and self.peryton["heat_metal"] and pc.up:
                    self.hurt_pc(pc, roll(self.peryton["heat_metal"]), "heat metal", "fire")
            else:
                self.log(f"   {name} misses {pc.name}")

    def pick_target(self) -> PC:
        """Pick the character the peryton attacks, by the tactics' target setting: screen, random,
        lowest AC, or else lowest hit points."""
        up = self.up()
        # Joseph: Nokka on its first turn, then the melee characters attacking it
        if self.peryton["target"] == "screen":
            nokka = [pc for pc in up if pc.name == "Nokka"]
            screen = [pc for pc in up if pc.name in self.melee_on_it]
            # *Nokka is also the fallback
            if nokka and (self.p_turns == 1 or not screen):
                return nokka[0]
            return min(screen or up, key=lambda pc: (pc.ac, pc.hp))
        if self.peryton["target"] == "random":
            return RNG.get().choice(up)
        if self.peryton["target"] == "lowest_ac":
            return min(up, key=lambda pc: (pc.ac, pc.hp))
        return min(up, key=lambda pc: (pc.hp, pc.ac))

    def peryton_turn(self) -> None:
        """The peryton's whole turn: recharge and light its plumage, then either lie laughing and
        try to save or act (p_turn), and take Booming Blade thunder if it moved."""
        self.legendary = self.peryton["legendary"]
        if self.peryton["plumage"]:
            if (
                not self.plumage_ready
                and not self.plumage_left
                and RNG.get().randint(1, 6) >= self.peryton["plumage_recharge"]
            ):
                self.plumage_ready = True
            if self.plumage_ready and not self.plumage_left:
                self.plumage_ready = False
                self.plumage_left = self.peryton["plumage_rounds"]
                self.log("  peryton's plumage glows red-hot (bonus action)")
        self.p_turns += 1
        # Tasha's Hideous Laughter: prone and incapacitated; saves at the end of its turn
        if self.laugh:
            self.log("  peryton lies on the floor, cackling")
            self.legendary = 0
            if d20() + self.peryton["wis"] >= self.gnorma_dc():
                self.end_laugh("it stops laughing")
        else:
            self.p_turn()
            # it moved willingly: Booming Blade thunder
            if self.bb_mark and not self.result and self.here()["airborne"]:
                self.bb_mark = False
                self.hurt_peryton("Thun (Booming Blade)", roll("1d8"), True, "thunder")
        self.melee_on_it = set()
        if self.plumage_left:
            self.plumage_left -= 1

    # someone still standing who can heal with Lay on Hands or a spell slot
    def magic_healer(self) -> bool:
        return any(
            (pc.name == "Blaze" and pc.res["loh"])
            or (pc.name in ("G'Norma", "Nokka") and pc.res["slots"])
            for pc in self.up()
        )

    def gnorma_dc(self) -> int:
        return next((pc.data.get("spell_dc", 13) for pc in self.pcs if pc.name == "G'Norma"), 13)

    def end_laugh(self, why: str) -> None:
        self.laugh = False
        self.log(f"   {why}")
        for pc in self.pcs:
            if pc.conc == "laugh":
                pc.conc = None

    def p_turn(self) -> None:
        """What the peryton does on its turn: struggle against a grapple, flee when hurt enough,
        breathe fire, shove someone off the tower stairs, or dive at a target."""
        self._recharge_breath()
        if self.phase == "fallen":
            self._fallen_turn()
            return
        if self._try_flee():
            return
        if self.breath_ready and len(self.up()) >= 2:
            self._breathe_fire()
            return
        if self.phase == "tower" and self.tactics["tower_shove"] and self.shove():
            return
        self._dive()

    def _recharge_breath(self) -> None:
        if (
            self.peryton["breath"]
            and not self.breath_ready
            and RNG.get().randint(1, 6) >= self.peryton["breath_recharge"]
        ):
            self.breath_ready = True

    def _fallen_turn(self) -> None:
        """The peryton's turn while it lies fallen: struggle against a grapple, or try the barrier
        again, or give up and fly off where it was fleeing."""
        grappler = self.grappled_by
        if grappler and grappler.up:
            self._struggle_against_grapple(grappler)
        elif self.tactics["flee_to"] != "tower":
            if self.barrier_left:
                self.flee()
            else:
                self.log(
                    "  peryton gives up on getting out and flies up into the"
                    f" {scene(self.tactics['flee_to'])['name']}"
                )
                self.result = "escaped"
        else:
            self.log("  peryton takes off and flees toward the tower")
            self.result = "escaped"

    def _struggle_against_grapple(self, grappler: PC) -> None:
        """The grappled peryton burns its grappler if its brass is hot, then tries to break free
        (its Strength check against their Athletics) and flee."""
        theirs = d20() + max(grappler.data["ath"], 0)
        mine = d20() + self.peryton["str_check"]
        burn = self.peryton["heat_metal"] or (
            self.peryton["plumage"] if self.plumage_left else None
        )
        if burn:
            self.hurt_pc(grappler, roll(burn), "red-hot brass (grappling)", "fire")
        if mine > theirs and self.result is None:
            self.log("  peryton breaks the grapple and flees toward the tower")
            self.result = "escaped"
        else:
            self.log("  peryton strains against the grapple and fails")

    def _try_flee(self) -> bool:
        """When hurt enough, the peryton flees: from the air toward the tower or the barrier, or
        out of a room it isn't cornered in -> True if it used its turn fleeing."""
        if self.hp <= self.peryton["hp"] * self.peryton["flee_at"] and self.phase == "air":
            if self.tactics["flee_to"] == "tower" or self.barrier_left:
                self.flee()
                return True
            self.log(
                "  peryton flees up through the second-floor hall into the"
                f" {scene(self.tactics['flee_to'])['name']}"
            )
            self.result = "escaped"
            return True
        if (
            self.hp <= self.peryton["hp"] * self.peryton["flee_at"]
            and self.phase == "room"
            and not self.cornered()
        ):
            self.log("  peryton slips past the party and flees deeper into the house")
            self.result = "escaped"
            return True
        return False

    def _breathe_fire(self) -> None:
        """The peryton breathes fire on a random few characters (two at most in the tower); a
        failed Dexterity save may be saved by Bardic Inspiration, a made one halves the damage."""
        self.breath_ready = False
        count = min(
            len(self.up()),
            RNG.get().randint(
                2, 2 if self.phase == "tower" else self.peryton["breath_cone_max"]
            ),
        )
        self.log(f"  peryton breathes fire on {count}")
        for target in RNG.get().sample(self.up(), count):
            save = d20() + target.data["dex_save"] - 0
            if (
                save < self.peryton["breath_dc"]
                and target.has_bi
                and save + roll("1d6") >= self.peryton["breath_dc"]
            ):
                target.has_bi = False
                save = 99
            damage = roll(self.peryton["breath"])
            self.hurt_pc(
                target,
                damage if save < self.peryton["breath_dc"] else damage // 2,
                "fire breath",
                "fire",
            )

    def _dive(self) -> None:
        """The peryton dives at its target, taking readied attacks on the way in, then attacks
        (with its dive damage while airborne) and flies back up out of reach."""
        target = self.pick_target()
        self.log(f"  peryton dives at {target.name}")
        if self._take_readied_attacks(target):
            return
        if not self.here()["airborne"]:
            self.log(f"  peryton attacks {target.name}")
            self.p_attack(target)
            return
        self.p_attack(target, self.peryton["dive"] if self.peryton["dive_ok"] else None)
        self.log("  peryton flies back up out of reach")

    def _take_readied_attacks(self, target: PC) -> bool:
        """Readied melee attacks as it dives into reach -> True if one of them ended the fight."""
        for attacker in self.pcs:
            reach = (
                self.tactics["tower_ready_reach"]
                if self.phase == "tower"
                else self.tactics["ready_reach"]
            )
            if (
                attacker.up
                and attacker.ready
                and (attacker is target or RNG.get().random() < reach)
            ):
                attacker.ready = False
                self.log(f"   {attacker.name}'s readied attack:")
                self.pc_attack(attacker, attacker.data["melee"], smite=True)
                if self.result:
                    return True
        return False

    def cornered(self) -> bool:
        """It can't leave the house (Joseph, 2026-12-13), so outdoor doors are no way out; the
        indoor ones are blocked while Thun or Blaze stands in the room."""
        ways = lib.house.exits(self.tactics["flee_to"], indoor=True)
        return not ways or any(pc.name in ("Thun", "Blaze") for pc in self.up())

    def shove(self) -> bool:
        """Variant: a melee character who has reached its perch (4th floor) gets shoved into the
        open shaft (contested: its Athletics vs their Athletics or Acrobatics; a 30-ft fall, 3d6,
        unless Iver casts Feather Fall).
        """
        top = [pc for pc in self.up() if pc.name in ("Thun", "Blaze") and pc.floor == self.perch()]
        if not top: return False  # noqa: E701  # pylint: disable=multiple-statements
        pc = min(top, key=lambda pc: max(pc.data["ath"], pc.data["dex_save"]))
        self.log(f"  peryton tries to shove {pc.name} off the stairs")
        self.shoves += 1
        if d20() + self.peryton["str_check"] <= d20() + max(pc.data["ath"], pc.data["dex_save"]):
            self.log("   it holds on")
            return True
        pc.publish("fall", {"why": "shoved off the stairs"})
        pc.floor = 1
        pc.ready = False
        self.shoved += 1
        if not self.feather_fall():
            self.hurt_pc(pc, roll(f"{self.perch() - 1}d6"), "the fall", "bludgeoning")
        return True

    def feather_fall(self) -> bool:
        """Iver casts Feather Fall if standing with a slot or 2 sorcery points to spend -> True,
        else False."""
        it = next(
            (
                pc
                for pc in self.up()
                if pc.name == "Iver" and (pc.res["slots"] or pc.res["sp"] >= 2)
            ),
            None,
        )
        if not it: return False  # noqa: E701  # pylint: disable=multiple-statements
        if it.res["slots"]:
            it.res["slots"] -= 1
        else:
            it.res["sp"] -= 2
        self.log("   Iver casts Feather Fall")
        return True

    def flee(self) -> None:
        """The peryton flees: the house barrier knocks it prone to the floor, or, when fleeing to
        the tower, it slams into the Parlor ward and falls prone."""
        self.monster.publish(
            "fall",
            {"why": "the Parlor ward" if self.tactics["flee_to"] == "tower" else "the barrier"},
        )
        self.phase = "fallen"
        # it can't leave the house: the barrier ends its turn and drops it prone, unhurt (Joseph)
        if self.tactics["flee_to"] != "tower":
            self.barrier_left -= 1
            self.log(
                "  peryton tries to leave the house; the barrier rings like a bell and knocks it to"
                " the floor, prone"
            )
            return
        damage = roll(self.peryton["fall"]) if self.peryton["fall"] else 0
        self.log(
            "  peryton flees south and slams into the Parlor ward; it falls prone in the doorway"
        )
        if damage:
            self.hurt_peryton("fall", damage, False, "bludgeoning")

    def end_of_turn(self, who: PC) -> None:  # legendary Dash
        if self.result or self.phase != "air" or self.legendary <= 0:
            return
        if (
            self.peryton["flee_with_legendary"]
            and self.hp <= self.peryton["hp"] * self.peryton["flee_at"]
        ):
            self.legendary -= 1
            self.log(f"  (legendary Dash after {who.name}'s turn)")
            self.flee()

    # ---------- the party ----------
    def pc_attack(
        self, pc: PC, weapon: Weapon, smite: bool = False, adv: int = 0
    ) -> bool:
        """Character pc attacks the peryton with weapon (bonus, damage, magical), adding Bardic
        Inspiration to a near miss and Blaze's smite on a hit -> True if it hit."""
        bonus, dmg, magical, damage_type = weapon
        if weapon in (pc.data["melee"], pc.data.get("bonus")):
            self.melee_on_it.add(pc.name)
        melee = weapon in (pc.data["melee"], pc.data.get("bonus"))
        if self.laugh:
            adv = 1 if melee else -1  # prone
        if self.ff:
            adv = max(adv, 0) + 1 if adv >= 0 else 0
        ac = self.peryton["ac"] - (self.peryton["dex"] if self.phase == "fallen" else 0)
        natural = d20(adv)
        crit = natural == 20
        tot = natural + int(bonus)
        if not crit and tot < ac and pc.has_bi and tot + 6 >= ac:
            pc.has_bi = False
            tot += roll("1d6")
        if not (crit or tot >= ac):
            self.log(f"   {pc.name} misses")
            return False
        self.deal_peryton(
            pc.name,
            [(damage_type, roll(dmg, crit))],
            magical,
            attacker=pc,
            weapon=weapon,
            crit=crit,
        )
        if pc.name == "Thun" and weapon is pc.data["melee"] and self.tactics["booming_blade"]:
            self.bb_mark = True
        if smite and pc.name == "Blaze" and not self.result:
            if pc.res["free_smite"]:
                pc.res["free_smite"] -= 1
                self.hurt_peryton("Blaze (smite)", roll("2d8", crit), True, "radiant")
            elif pc.res["slots"]:
                pc.res["slots"] -= 1
                self.hurt_peryton("Blaze (smite)", roll("2d8", crit), True, "radiant")
        return True

    def shoot(self, pc: PC) -> bool | None:
        """Character pc's ranged turn: G'Norma may use Vicious Mockery, Iver casts Magic Missile
        while a slot or sorcery points remain, and anyone else uses their ranged weapon."""
        if (
            pc.name == "G'Norma"
            and self.tactics["gnorma_table"]
            and (self.laugh or RNG.get().random() < 0.5)
        ):
            self.log("   G'Norma: Vicious Mockery")
            if d20() + self.peryton["wis"] < pc.data["bane_dc"]:
                self.mocked = True
                self.hurt_peryton("G'Norma", roll("1d4"), True, "psychic")
            return None
        if pc.name == "Iver" and (pc.res["slots"] or pc.res["sp"] >= 2):
            if pc.res["slots"]:
                pc.res["slots"] -= 1
            else:
                pc.res["sp"] -= 2  # Flexible Casting: 2 sorcery points -> a 1st-level slot
            self.log("   Iver: Magic Missile")
            self.hurt_peryton("Iver", roll("3d4+3"), True, "force")
            return True
        return self.pc_attack(pc, pc.data["ranged"])

    def pc_turn(self, pc: PC) -> None:
        """Character pc's turn: death saves if down, else heal someone (magic before potions),
        drink a potion, retreat, cast a buff, or attack."""
        if pc.dead or pc.away: return  # noqa: E701  # pylint: disable=multiple-statements
        if not pc.up:
            self.death_save(pc)
            return
        pc.ready = False
        # Booming Blade lasts until the start of his next turn
        if pc.name == "Thun":
            self.bb_mark = False
        if self._try_heal(pc) or self._try_retreat(pc) or self._try_buff(pc):
            return
        self._attack_turn(pc)

    def death_save(self, pc: PC) -> None:
        """Downed character pc rolls a death save: a 20 gets them up, a 1 counts as two failures,
        and three successes leave them stable."""
        natural = d20()
        if natural == 20:
            pc.hp = 1
            pc.saves = [0, 0]
            self.log(f"  {pc.name} rolls a 20 and gets up")
            return
        if natural == 1:
            pc.saves[1] += 2
        elif natural < 10:
            pc.saves[1] += 1
        else:
            pc.saves[0] += 1
        self.check_dead(pc)
        if pc.saves[0] >= 3:
            pc.saves = [0, 0]
            pc.dead = False

    def _try_heal(self, pc: PC) -> bool:
        """Character pc heals the worst-off ally (Lay on Hands or Cure Wounds), gives a downed ally
        a potion, or drinks one -> True if that took their turn."""
        down = [ally for ally in self.pcs if not ally.up and not ally.dead and not ally.away]
        # healing: magic before potions, since slots and Lay on Hands come back after a long rest
        # (Joseph, 2026-12-13)
        hurt = (
            down
            or sorted(
                (ally for ally in self.up() if ally.hp <= ally.max * self.tactics["heal_at"]),
                key=lambda ally: ally.hp / ally.max,
            )
        )[:1]
        if hurt and pc.name == "Blaze" and pc.res["loh"]:  # Lay on Hands takes his action
            tgt = hurt[0]
            amount = min(pc.res["loh"], tgt.max - tgt.hp if tgt.up else 5)
            pc.res["loh"] -= amount
            self.heal(tgt, amount, "Lay on Hands")
            return True
        if hurt and pc.name in ("G'Norma", "Nokka") and pc.res["slots"]:
            pc.res["slots"] -= 1
            self.heal(hurt[0], roll("1d8") + pc.data["heal_mod"], f"{pc.name} (Cure Wounds)")
            return True
        if down and pc.res["potion"] and not self.magic_healer():
            pc.res["potion"] -= 1
            self.heal(down[0], roll("2d4+2"), f"{pc.name}'s potion")
            return True
        if (
            pc.hp <= pc.max * self.tactics["heal_at"]
            and pc.res["potion"]
            and self.phase in ("air", "tower", "room")
            and not self.magic_healer()
        ):
            pc.res["potion"] -= 1
            self.heal(pc, roll("2d4+2"), "potion")
            return True
        return False

    def _try_retreat(self, pc: PC) -> bool:
        """Badly hurt character pc with no potion left retreats into the foyer's refuge (and
        rejoins for the tower) -> True if they retreated."""
        if (
            self.phase == "air"
            and self.tactics["retreat_at"]
            and pc.hp <= pc.max * self.tactics["retreat_at"]
            and not pc.res["potion"]
            and self.here()["refuge"]
        ):
            # rejoins for the tower
            pc.away = True
            self.drop_conc(pc)
            self.log(f"  {pc.name} retreats into the {self.here()['refuge']}")
            return True
        return False

    # buffs
    def _try_buff(self, pc: PC) -> bool:
        """Character pc casts or hands out a buff: G'Norma's Laughter, Bane or Bardic Inspiration,
        Nokka's Faerie Fire, or Iver snuffing the plumage -> True if that took their turn."""
        if pc.name == "G'Norma" and self._gnorma_buff(pc):
            return True
        if (
            pc.name == "Nokka"
            and self.tactics["faerie_fire"]
            and not self.ff
            and pc.res["slots"] >= 2
            and self.phase in ("air", "tower", "room")
        ):
            self._cast_faerie_fire(pc)
            return True
        if (
            pc.name == "Iver"
            and self.tactics["iver_snuff"]
            and pc.data.get("control_flames")
            and self.plumage_left
        ):
            self.plumage_left = 0
            self.log("  Iver: control flame snuffs the searing plumage")
            return True
        return False

    def _gnorma_buff(self, pc: PC) -> bool:
        """G'Norma casts Tasha's Hideous Laughter or Bane -> True, or else hands out Bardic
        Inspiration, which leaves her action free -> False."""
        if (
            self.tactics["gnorma_table"]
            and not self.laugh
            and not pc.conc
            and pc.res["slots"] >= 2
            and self.phase in ("air", "tower", "room")
        ):
            self._cast_laughter(pc)
            return True
        if (
            self.tactics["bane"]
            and not self.tactics["gnorma_table"]
            and not self.bane
            and pc.res["slots"] >= 2
            and self.phase in ("air", "tower", "room")
        ):
            self._cast_bane(pc)
            return True
        if pc.res["bi"]:
            tgt = next((ally for ally in self.up() if ally is not pc and not ally.has_bi), None)
            if tgt:
                pc.res["bi"] -= 1
                tgt.has_bi = True
        return False

    def _cast_laughter(self, pc: PC) -> None:
        pc.res["slots"] -= 1
        if d20() + self.peryton["wis"] < pc.data["bane_dc"]:
            self.laugh = True
            pc.conc = "laugh"
            self.log("  G'Norma: Tasha's Hideous Laughter, it collapses laughing")
            # no fall damage: it hovers within reach of the stair, under 10 ft up (Joseph,
            # Dec 12)
        else:
            self.log("  G'Norma: Tasha's Hideous Laughter fails")

    def _cast_bane(self, pc: PC) -> None:
        pc.res["slots"] -= 1
        if d20() + 0 < pc.data["bane_dc"]:
            self.bane = True
            pc.conc = "bane"
            self.log("  G'Norma: Bane takes hold")
        else:
            self.log("  G'Norma: Bane fails")

    def _cast_faerie_fire(self, pc: PC) -> None:
        pc.res["slots"] -= 1
        if d20() + self.peryton["dex"] < pc.data["ff_dc"]:
            self.ff = True
            pc.conc = "ff"
            self.log("  Nokka: Faerie Fire outlines it")
        else:
            self.log("  Nokka: Faerie Fire misses")

    def _attack_turn(self, pc: PC) -> None:
        """Character pc attacks the peryton the way where it is allows: in the tower, in the room
        it fled to, lying fallen, or up in the air at the second story."""
        if self.phase == "tower":
            self.tower_pc(pc)
        elif self.phase == "room":
            self._room_attack(pc)
        elif self.phase == "fallen":
            self._fallen_attack(pc)
        else:
            self._air_attack(pc)

    def _javelin_ready(self, pc: PC) -> bool:
        return bool(
            pc.name == "Blaze"
            and self.tactics["blaze_javelins"]
            and pc.res["javelins"]
            and not self.laugh
        )

    def _throw_javelin(self, pc: PC) -> None:
        pc.res["javelins"] -= 1
        self.log("  Blaze throws a javelin")
        self.pc_attack(pc, pc.data["ranged"])

    def _room_attack(self, pc: PC) -> None:  # cornered in a 10-ft room: everyone can reach it
        if self._javelin_ready(pc):
            self._throw_javelin(pc)
        elif pc.name in ("Thun", "Blaze"):
            self.log(f"  {pc.name} attacks it")
            self.strike(pc)
        else:
            self.log(f"  {pc.name} shoots")
            self.shoot(pc)

    def _fallen_attack(self, pc: PC) -> None:
        """Character pc's turn against the fallen peryton: the chosen grappler tries to grapple
        it (and then holds on), everyone else attacks it."""
        grappler = self.tactics["grappler"]
        if pc.name == grappler and self.grappled_by is None:
            theirs = d20() + self.peryton["str_check"]
            if d20() + pc.data["ath"] >= theirs:
                self.grappled_by = pc
                self.log(f"  {pc.name} grapples the fallen peryton")
            else:
                self.log(f"  {pc.name} fails to grapple it")
            return
        if self.grappled_by is pc:
            return  # holding on
        melee = pc.name in ("Thun", "Blaze")
        self.log(f"  {pc.name} attacks the fallen peryton")
        if melee:
            self.strike(pc, adv=1)
        else:
            self.shoot(pc)  # they step adjacent: prone adv and point-blank disadv cancel

    def _air_attack(self, pc: PC) -> None:
        """Character pc's attack while the peryton is in the air, up at the second story: Blaze
        throws a javelin, melee characters run up the stair (or ready an attack), others shoot."""
        if self._javelin_ready(pc):
            self._throw_javelin(pc)
            return
        if pc.name in ("Thun", "Blaze"):
            if not self.tactics["upstairs_reach"]:
                pc.ready = True
                self.log(f"  {pc.name} readies an attack")
                return
            # Joseph: reachable on the second story
            self.log(f"  {pc.name} runs up the curved stair and attacks it")
            self.strike(pc)
            return
        self.log(f"  {pc.name} shoots")
        self.shoot(pc)

    def tower_pc(self, pc: PC) -> None:
        """The tower: a 4x4 open shaft four stories high. The peryton perches at the top between
        dives. Melee characters climb the stairs (one floor per move, two with a Dash); ranged ones
        shoot from below.
        """

        def step() -> bool:
            pc.floor += 1
            if pc.floor == 3 and not pc.checked:
                pc.checked = True
                if d20() + pc.data["ath"] < self.tactics["tower_dc"]:
                    self.log(f"  {pc.name} is pushed off the stairs")
                    pc.publish("fall", {"why": "pushed off the stairs"})
                    pc.floor = 1
                    if self.feather_fall():
                        return False
                    self.hurt_pc(pc, roll(self.tactics["tower_fall"]), "the fall", "bludgeoning")
                    return False
            return True

        if (
            pc.name == "Blaze"
            and self.tactics["blaze_javelins"]
            and pc.res["javelins"]
            and pc.floor < 4
        ):
            pc.res["javelins"] -= 1
            self.log("  Blaze throws a javelin up the shaft")
            self.pc_attack(pc, pc.data["ranged"])
            return
        if pc.name not in ("Thun", "Blaze"):
            self.log(f"  {pc.name} shoots up the shaft")
            self.shoot(pc)
            return
        self.melee_turns += 1
        top = self.perch()
        if pc.floor < top:
            self.climb_turns += 1
            if not step(): return  # noqa: E701  # pylint: disable=multiple-statements
            if pc.floor < top:
                step()
                self.log(f"  {pc.name} dashes up the stairs to floor {pc.floor}")
                if pc.floor < top:
                    pc.ready = True
                return
        self.log(f"  {pc.name} attacks it on its perch")
        self.strike(pc)

    # a melee turn: Blaze smites on a hit; Thun adds his Martial Arts strike and Flurry
    def strike(self, pc: PC, adv: int = 0) -> None:
        self.pc_attack(pc, pc.data["melee"], smite=True, adv=adv)
        if pc.name == "Thun" and not self.result:
            if pc.res["ki"]:
                pc.res["ki"] -= 1
                self.pc_attack(pc, pc.data["bonus"], adv=adv)
            if not self.result:
                self.pc_attack(pc, pc.data["bonus"], adv=adv)

    # everyone still standing starts at the bottom of the shaft; downed characters stay behind
    def tower_start(self) -> None:
        for pc in self.pcs:
            pc.away = not pc.up
            pc.floor = 1
            pc.checked = False
            pc.ready = False

    def tower_run(self, order: Order) -> None:
        self.foyer_rounds, self.foyer_res = self.round, self.resources()
        self.tower_start()
        self.melee_turns = self.climb_turns = self.shoves = self.shoved = 0
        self.phase, self.result, self.round = "tower", None, 0
        self.log("== The tower (downed characters stay behind in the Foyer)")
        self.loop(order)

    # it fled into a room off the hall and the party follows it in
    def room_run(self, order: Order) -> None:
        self.foyer_rounds, self.foyer_res = self.round, self.resources()
        for pc in self.pcs:
            pc.away = not pc.up
            pc.ready = False
        self.phase, self.result, self.round = "room", None, 0
        self.log(f"== The {self.here()['name']} (downed characters stay behind in the Foyer)")
        self.loop(order)

    def run(self) -> typing.Self:
        """Roll initiative and run the fight (the foyer, then the room or tower it flees to, or the
        tower alone) -> this Fight."""
        order: Order = [(d20() + pc.data["init"], pc) for pc in self.pcs] + [
            (d20() + self.peryton["init"], None)
        ]
        order.sort(key=lambda entry: -entry[0])
        self.foyer_rounds = None
        # the tower fight on its own: it perches at the top from the start
        if self.tactics["start"] == "tower":
            self.tower_start()
            self.phase = "tower"
            self.log("== The tower")
            self.loop(order)
            self.foyer_result = self.result
            return self
        self.loop(order)
        self.foyer_result = self.result
        if self.result == "escaped" and self.tactics["flee_to"] != "tower":
            self.room_run(order)
        elif self.result == "escaped" and self.tactics["tower"]:
            self.tower_run(order)
        return self

    def loop(self, order: Order) -> None:
        """Run rounds in initiative order until the fight has a result: a loss when no one is
        standing, a timeout past max_rounds."""
        while self.result is None and lib.dice.next_round(self):
            for _, actor in order:
                if self.result: break  # noqa: E701  # pylint: disable=multiple-statements
                if actor is None:
                    self.log(" Peryton")
                    self.peryton_turn()
                    self.monster.publish("turn_end", {})
                else:
                    self.log(f" {actor.name}")
                    self.pc_turn(actor)
                    actor.publish("turn_end", {})
                    self.end_of_turn(actor)
                if not self.up() and self.result is None:
                    self.result = "loss"

    def resources(self) -> tuple[float, float]:
        """How much the fight cost the party -> (share of hit points lost, weighted share of
        resources spent: slots, ki, Bardic Inspiration, free smites and potions count 1 each, a
        sorcery point 0.5 and a point of Lay on Hands 0.2)."""
        lost = sum(pc.max - pc.hp for pc in self.pcs) / sum(pc.max for pc in self.pcs)
        weights = {
            "slots": 1,
            "ki": 1,
            "loh": 0.2,
            "bi": 1,
            "free_smite": 1,
            "potion": 1,
            "sp": 0.5,
        }
        tot = sum(pc.start[key] * weight for pc in self.pcs for key, weight in weights.items())
        spent = sum(
            (pc.start[key] - pc.res[key]) * weight
            for pc in self.pcs
            for key, weight in weights.items()
        )
        return lost, spent / tot if tot else 0


class BatchRow(typing.TypedDict):
    """How one fight of a batch went: the foyer's result and rounds, the tower's (or the room's),
    the shares of hit points lost (hp) and resources spent (ex), each resource used of what the
    party had (cat), and how many dropped or died."""
    result: str | None
    rounds: int
    tower: str | None
    t_rounds: int
    foyer_combo: float
    hp: float
    ex: float
    combo: float
    cat: dict[str, tuple[int, int]]
    drops: int
    dead: int


def rolled_parts(dice: list[tuple[str, str]], crit: bool) -> list[tuple[str, int]]:
    """Each (type, dice) rolled in turn, then added up by type: one part per type, in the order
    the types first came."""
    totals: dict[str, int] = {}
    for damage_type, expr in dice:
        totals[damage_type] = totals.get(damage_type, 0) + roll(expr, crit)
    return list(totals.items())


def resist_nonmagical(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    _publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """The fight's rule on a hit on the peryton: it takes half from a nonmagical source when it
    resists nonmagical damage."""
    assert isinstance(subscriber, Fight)
    if subscriber.peryton["resist_nonmagical"] and not data["magic"]:
        data["damage"] //= 2
    return True, {}


def damaged_while_down(
    _subscription: lib.events.Subscription,
    subscriber: lib.events.Subscriber,
    publisher: lib.events.Publisher,
    _resubscribed: list[lib.events.Subscription],
    data: lib.events.Data,
) -> tuple[bool, lib.events.Data]:
    """The fight's rule on a character: damage while they're down is a failed death save, and three
    failures kill them."""
    assert isinstance(subscriber, Fight) and isinstance(publisher, PC)
    if data["was_down"] and not publisher.dead:
        publisher.saves[1] += 1
        subscriber.log(f"   {publisher.name} (down) hit by {data['source']}: failed death save")
        subscriber.check_dead(publisher)
    return True, {}


def batch(
    cfg: JsonObject, count: int, seed: int = 1, fight_name: str | None = None
) -> dict[str, float]:
    """Run count fights from cfg (on fight_name's settings, or the old chase) with a fixed seed ->
    a summary of win, loss and flee rates, rounds, hit points lost and resources spent."""
    RNG.set(random.Random(seed))
    out: list[BatchRow] = []
    for _ in range(count):
        fight = Fight(cfg, fight=fight_name).run()
        hp, ex = fight.resources()
        cat = {
            key: (
                sum(pc.start[key] - pc.res[key] for pc in fight.pcs),
                sum(pc.start[key] for pc in fight.pcs),
            )
            for key in ("slots", "ki", "loh", "bi", "free_smite", "potion", "sp")
        }
        tw = fight.foyer_rounds is not None
        out.append(
            {
                "result": fight.foyer_result,
                "rounds": fight.foyer_rounds if fight.foyer_rounds is not None else fight.round,
                "tower": fight.result if tw else None,
                "t_rounds": fight.round if tw else 0,
                # foyer_res is set with foyer_rounds, when it flees to the tower or a room
                "foyer_combo": (
                    sum(fight.foyer_res) / 2 if fight.foyer_res is not None else (hp + ex) / 2
                ),
                "hp": hp,
                "ex": ex,
                "combo": (hp + ex) / 2,
                "cat": cat,
                "drops": sum(1 for pc in fight.pcs if pc.hp == 0 or pc.dead),
                "dead": sum(pc.dead for pc in fight.pcs),
            }
        )
    # fleeing counts as a party win
    wins = [row for row in out if row["result"] in ("win", "escaped")]

    def pct(xs: list[BatchRow]) -> float:
        return 100 * len(xs) / count

    def mean_pct(key: typing.Literal["combo", "hp", "ex", "foyer_combo"]) -> float:
        return 100 * statistics_mean([row[key] for row in out])
    catpct = {
        key: 100
        * sum(row["cat"][key][0] for row in out)
        / max(1, sum(row["cat"][key][1] for row in out))
        for key in out[0]["cat"]
    }
    return {
        "n": count,
        "win": pct(wins),
        "killed": pct([row for row in out if row["result"] == "win"]),
        "fled": pct([row for row in out if row["result"] == "escaped"]),
        "loss": pct([row for row in out if row["result"] in ("loss", "timeout")]),
        "win_3_6": pct([row for row in wins if 3 <= row["rounds"] <= 6]),
        "win_half": pct([row for row in wins if row["combo"] >= 0.5]),
        "target": pct([row for row in wins if 3 <= row["rounds"] <= 6 and row["combo"] >= 0.5]),
        "rounds": statistics_mean([row["rounds"] for row in wins]),
        "combo": mean_pct("combo"),
        "hp_lost": mean_pct("hp"),
        "spent": mean_pct("ex"),
        **{"used_" + key: value for key, value in catpct.items()},
        "foyer_combo": mean_pct("foyer_combo"),
        "t_kill": pct([row for row in out if row["tower"] == "win"]),
        "t_loss": pct([row for row in out if row["tower"] in ("loss", "timeout")]),
        "t_rounds": statistics_mean([row["t_rounds"] for row in out if row["tower"]]),
        "drop": pct([row for row in out if row["drops"]]),
        "death": pct([row for row in out if row["dead"]]),
    }


class OneFight(typing.TypedDict):
    """One fight, blow by blow: its result, the round it ended in, the shares of hit points lost and
    resources spent, and the log."""
    result: str | None
    round: int
    hp_lost: float
    spent: float
    log: list[str]


def one_fight(cfg: JsonObject, seed: int = 1, fight_name: str | None = None) -> OneFight:
    # one fight, blow by blow -> {"result", "round", "hp_lost", "spent", "log"}
    RNG.set(random.Random(seed))
    fight = Fight(cfg, log=True, fight=fight_name).run()
    hp, ex = fight.resources()
    return {
        "result": fight.result,
        "round": fight.round,
        "hp_lost": hp,
        "spent": ex,
        "log": fight.lines,
    }


def statistics_mean(xs: collections.abc.Sequence[float]) -> float:
    return st.mean(xs) if xs else 0


def main() -> None:
    """The command line (see the top of this file)."""
    args = sys.argv[1:]
    cfg = (
        json.loads(pathlib.Path(args[0]).read_text(encoding="utf-8"))
        if args and args[0].endswith(".json")
        else {}
    )
    fight_name = args[args.index("--fight") + 1] if "--fight" in args else None
    if "--log" in args:
        seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 1
        result = one_fight(cfg, seed, fight_name)
        print("\n".join(result["log"]))
        print(
            "Result:"
            f" {'fled (party win)' if result['result'] == 'escaped' else result['result']} in"
            f" round {result['round']}; party HP lost {result['hp_lost']:.0%}, expendables spent"
            f" {result['spent']:.0%}"
        )
    else:
        count = int(args[args.index("--fights") + 1]) if "--fights" in args else 2000
        print(json.dumps(batch(cfg, count, fight_name=fight_name), indent=1))


if __name__ == "__main__":
    main()
