"""A player character in a fight."""

import dataclasses
import typing

import golem.golem_sim.settings
import lib.events
import lib.settings

if typing.TYPE_CHECKING:
    import golem.golem_sim.features.feature


@dataclasses.dataclass(eq=False)
# Accepted until Joseph's refactor (PR #14): a whole character sheet and its state
# pylint: disable-next=too-many-instance-attributes
class PC(lib.events.Publisher, lib.events.Subscriber):
    """A player character in a fight: name, their data sheet, their strategy (what it changes from
    lib/configs/strategies/golem.defaults.json) and their state as the fight goes. It publishes
    "moved" whenever its zone on the golem changes."""
    name: str
    data: lib.settings.JsonObject
    strategy: lib.settings.JsonObject
    # everything below is their state as the fight goes, not a constructor argument
    max_hp: int = dataclasses.field(init=False)
    hp: int = dataclasses.field(init=False)
    temp: int = dataclasses.field(default=0, init=False)
    aid: int = dataclasses.field(default=0, init=False)  # max HP from Aid
    # None = on the ground, else an index into ZONES
    zone: int | None = dataclasses.field(default=None, init=False)
    near: bool = dataclasses.field(init=False)
    # under a ceiling: out of the golem's reach (Q8)
    covered: bool = dataclasses.field(init=False)
    prone: bool = dataclasses.field(default=False, init=False)
    dead: bool = dataclasses.field(default=False, init=False)
    stable: bool = dataclasses.field(default=False, init=False)
    dropped: bool = dataclasses.field(default=False, init=False)
    ds_ok: int = dataclasses.field(default=0, init=False)
    ds_fail: int = dataclasses.field(default=0, init=False)
    slots: int = dataclasses.field(init=False)
    slot_levels: dict[int, int] = dataclasses.field(init=False)
    free_smite: int = dataclasses.field(init=False)
    loh: int = dataclasses.field(init=False)
    ki: int = dataclasses.field(init=False)
    sp: int = dataclasses.field(init=False)  # sorcerer
    # casting this spell with Quickened Spell
    quickening: bool = dataclasses.field(default=False, init=False)
    # turn_id of a leveled bonus-action spell (no other leveled spell)
    bonus_spell: int | None = dataclasses.field(default=None, init=False)
    # set by the fight from rules.potions_each
    potions: int = dataclasses.field(default=0, init=False)
    bi_uses: int = dataclasses.field(init=False)
    ammo: int = dataclasses.field(init=False)
    # a held Bardic Inspiration die, e.g. "1d6"
    inspired: str | None = dataclasses.field(default=None, init=False)
    # spell this PC is concentrating on
    conc: str | None = dataclasses.field(default=None, init=False)
    heroism: bool = dataclasses.field(default=False, init=False)  # under Blaze's Heroism
    # (old swat-jump timing; unused unless set by a mutation)
    to_palm: bool = dataclasses.field(default=False, init=False)
    # rode a swat onto the back of the hand: safe until their next turn
    on_hand: bool = dataclasses.field(default=False, init=False)
    casts: int = dataclasses.field(default=0, init=False)  # spells cast this fight
    # part sheathed by this PC's Booming Blade
    bb_mark: str | None = dataclasses.field(default=None, init=False)
    # seals this climber has found in the blood
    found: set[str] = dataclasses.field(default_factory=set, init=False)
    holding_chain: bool = dataclasses.field(default=False, init=False)
    has_stake: bool = dataclasses.field(default=False, init=False)
    paralyzed: bool = dataclasses.field(default=False, init=False)
    # e.g. its own poppet's touch: disadvantage on attacks and checks
    frightened: bool = dataclasses.field(default=False, init=False)
    # the round this PC last used their reaction
    reaction_round: int = dataclasses.field(default=0, init=False)
    # the held die is a Valor bard's (Combat Inspiration)
    inspired_valor: bool = dataclasses.field(default=False, init=False)
    # feature plugins (golem_sim/features/), set by the fight
    feats: list["golem.golem_sim.features.feature.Feature"] = dataclasses.field(
        default_factory=list, init=False
    )
    # 2014 Inspiration (rules.inspiration)
    inspiration: bool = dataclasses.field(default=False, init=False)
    # rounds of breath left while casting under deep blood
    drowning: int | None = dataclasses.field(default=None, init=False)
    # spells on this character: {spell: caster} (spellcasting.py)
    fx: dict[str, "PC"] = dataclasses.field(default_factory=dict, init=False)
    # held in the golem's closed hand (palm_grabs)
    palm_held: bool = dataclasses.field(default=False, init=False)
    # e.g. the blood's web; restrain_dc is the escape DC
    restrained: bool = dataclasses.field(default=False, init=False)
    restrain_dc: int = dataclasses.field(default=0, init=False)
    # damage to seals/crystal (since golem's last turn / all fight)
    window_dmg: int = dataclasses.field(default=0, init=False)
    total_dmg: int = dataclasses.field(default=0, init=False)
    # damage to its body, the same way
    window_body: int = dataclasses.field(default=0, init=False)
    total_body: int = dataclasses.field(default=0, init=False)
    # damage dealt to anything + healing done (since golem's last turn)
    window_out: int = dataclasses.field(default=0, init=False)
    taken: int = dataclasses.field(default=0, init=False)
    # the wicker cage (wicker_mutation.py): where they stood when caged (near, under the ceiling)
    cage_home: tuple[bool, bool] = dataclasses.field(default=(True, False), init=False)
    # poppets.py: a "..._first" poppet strategy has had its first go
    poppet_fought: bool = dataclasses.field(default=False, init=False)
    # heart_mutation.py: the round of their last covering step from the ground
    step_round: int | None = dataclasses.field(default=None, init=False)

    def __post_init__(self) -> None:
        # (flyers went highest first; Joseph: nearest, like anyone)
        # their strategy as given (the scenario's) on strategies/golem.defaults.json, checked
        self.strategy = golem.golem_sim.settings.strategy(self.name, self.strategy)
        self.max_hp = self.hp = self.data["hp"]
        # a climber (Joseph: area "golem")
        if self.strategy["area"] == "golem" or self.strategy["role"] == "climb":
            self.strategy["role"], self.strategy["area"] = "climb", "golem"
        self.near = self.strategy["area"] in ("golem", "sword")
        self.covered = self.strategy["area"] == "ceiling"
        self.slots = self.data.get("slots", 0)
        self.slot_levels = {
            int(level): count
            for level, count in self.data.get("slot_levels", {"1": self.slots}).items()
        }
        self.free_smite = self.data.get("free_smite", 0)
        self.loh = self.data.get("lay_on_hands", 0)
        self.ki = self.data.get("ki", 0)
        self.sp = self.data.get("sorcery_points", 0)
        self.bi_uses = self.data.get("bardic_inspiration", 0)
        self.ammo = self.data.get("ranged", {}).get("ammo", 99)

    def has(self, feature: str) -> bool:
        return bool(self.data.get("features", {}).get(feature))

    def spend_slot(self, lowest: int = 1) -> int:
        # spend the lowest available spell slot (at least `lowest`) -> its level, or 0 if none
        for lvl in sorted(self.slot_levels):
            if lvl >= lowest and self.slot_levels[lvl] > 0:
                self.slot_levels[lvl] -= 1
                self.slots -= 1
                return lvl
        return 0

    def __setattr__(self, name: str, value: object) -> None:
        """Publishes "moved" (from, to: zones, None for the ground) when zone changes after it was
        first set."""
        first = name not in self.__dict__
        before = self.__dict__.get(name)
        super().__setattr__(name, value)
        if name == "zone" and not first and value != before:
            self.publish("moved", {"from": before, "to": value})

    @property
    def up(self) -> bool:
        return not self.dead and self.hp > 0

    @property
    def airborne(self) -> bool:
        # area "air": a flyer hovering off the floor, out of the sword's reach (Joseph: Nokka flies
        # and shoots)
        return (
            self.strategy["area"] == "air"
            and bool(self.data.get("fly"))
            and self.zone is None
            and not self.covered
            and self.up
        )

    @property
    def zone_name(self) -> str:
        # the zone a climber is in (only for someone on the golem)
        if self.zone is None:
            raise ValueError(f"{self.name} is on the ground, not in a zone")
        return golem.golem_sim.settings.ZONES[self.zone]

    @property
    def where(self) -> str:
        if self.zone is not None:
            return golem.golem_sim.settings.ZONES[self.zone]
        if self.airborne:
            return "in the air"
        return "ground, " + ("near" if self.near else "under cover" if self.covered else "far")
