"""A player character in a fight."""

import golem.golem_sim.settings


# Accepted until Joseph's refactor (PR #14): a whole character sheet and its state
# pylint: disable-next=too-many-instance-attributes
class PC:
    """A player character in a fight: name, their data sheet, their strategy (over DEFAULT_STRATEGY)
    and their state as the fight goes."""
    def __init__(self, name, data, strategy):
        self.name, self.data = name, data
        # (flyers went highest first; Joseph: nearest, like anyone)
        self.strategy = {**golem.golem_sim.settings.DEFAULT_STRATEGY, **strategy}
        self.max_hp = self.hp = data["hp"]
        self.temp = 0
        self.aid = 0  # max HP from Aid
        self.zone = None  # None = on the ground, else an index into ZONES
        # a climber (Joseph: area "golem")
        if self.strategy["area"] == "golem" or self.strategy["role"] == "climb":
            self.strategy["role"], self.strategy["area"] = "climb", "golem"
        self.near = self.strategy["area"] in ("golem", "sword")
        # under a ceiling: out of the golem's reach (Q8)
        self.covered = self.strategy["area"] == "ceiling"
        self.prone = self.dead = self.stable = self.dropped = False
        self.ds_ok = self.ds_fail = 0
        self.slots = data.get("slots", 0)
        self.slot_levels = {
            int(level): count for level, count in data.get("slot_levels", {"1": self.slots}).items()
        }
        self.free_smite = data.get("free_smite", 0)
        self.loh = data.get("lay_on_hands", 0)
        self.ki = data.get("ki", 0)
        self.sp = data.get("sorcery_points", 0)  # sorcerer
        self.quickening = False  # casting this spell with Quickened Spell
        # turn_id of a leveled bonus-action spell (no other leveled spell)
        self.bonus_spell = None
        self.potions = 0  # set by the fight from rules.potions_each
        self.bi_uses = data.get("bardic_inspiration", 0)
        self.ammo = data.get("ranged", {}).get("ammo", 99)
        self.inspired = None  # a held Bardic Inspiration die, e.g. "1d6"
        self.conc = None  # spell this PC is concentrating on
        self.heroism = False  # under Blaze's Heroism
        # (old swat-jump timing; unused unless set by a mutation)
        self.to_palm = False
        # rode a swat onto the back of the hand: safe until their next turn
        self.on_hand = False
        self.casts = 0  # spells cast this fight
        self.bb_mark = None  # part sheathed by this PC's Booming Blade
        self.found = set()  # seals this climber has found in the blood
        self.holding_chain = False
        self.has_stake = False
        self.paralyzed = False
        # e.g. its own poppet's touch: disadvantage on attacks and checks
        self.frightened = False
        self.reaction_round = 0  # the round this PC last used their reaction
        self.inspired_valor = False  # the held die is a Valor bard's (Combat Inspiration)
        # feature plugins (golem_sim/features/), set by the fight
        self.feats = []
        self.inspiration = False  # 2014 Inspiration (rules.inspiration)
        self.drowning = None  # rounds of breath left while casting under deep blood
        # spells on this character: {spell: caster} (spellcasting.py)
        self.fx = {}
        self.palm_held = False  # held in the golem's closed hand (palm_grabs)
        self.restrained = False  # e.g. the blood's web; restrain_dc is the escape DC
        self.restrain_dc = 0
        # damage to seals/crystal (since golem's last turn / all fight)
        self.window_dmg = self.total_dmg = 0
        self.window_body = self.total_body = 0  # damage to its body, the same way
        # damage dealt to anything + healing done (since golem's last turn)
        self.window_out = 0
        self.taken = 0

    def has(self, feature):
        return bool(self.data.get("features", {}).get(feature))

    def spend_slot(self, lowest=1):
        # spend the lowest available spell slot (at least `lowest`) -> its level, or 0 if none
        for lvl in sorted(self.slot_levels):
            if lvl >= lowest and self.slot_levels[lvl] > 0:
                self.slot_levels[lvl] -= 1
                self.slots -= 1
                return lvl
        return 0

    @property
    def up(self):
        return not self.dead and self.hp > 0

    @property
    def airborne(self):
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
    def where(self):
        if self.zone is not None:
            return golem.golem_sim.settings.ZONES[self.zone]
        if self.airborne:
            return "in the air"
        return "ground, " + ("near" if self.near else "under cover" if self.covered else "far")
