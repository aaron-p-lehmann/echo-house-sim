"""A player character in a fight."""
from .settings import DEFAULT_STRATEGY, ZONES


class PC:
    def __init__(self, name, data, strategy):
        self.name, self.d = name, data
        self.s = {**DEFAULT_STRATEGY, **({"seal_order": "highest_first"} if data["fly"] else {}), **strategy}
        self.max_hp = self.hp = data["hp"]
        self.temp = 0
        self.zone = None                      # None = on the ground, else an index into ZONES
        if self.s["area"] == "golem" or self.s["role"] == "climb":   # a climber (Joseph: area "golem")
            self.s["role"], self.s["area"] = "climb", "golem"
        self.near = self.s["area"] in ("golem", "sword")
        self.covered = self.s["area"] == "ceiling"       # under a ceiling: out of the golem's reach (Q8)
        self.prone = self.dead = self.stable = self.dropped = False
        self.ds_ok = self.ds_fail = 0
        self.slots = data.get("slots", 0)
        self.slot_levels = {int(k): v for k, v in data.get("slot_levels", {"1": self.slots}).items()}
        self.free_smite = data.get("free_smite", 0)
        self.loh = data.get("lay_on_hands", 0)
        self.ki = data.get("ki", 0)
        self.potions = 0                      # set by the fight from rules.potions_each
        self.bi_uses = data.get("bardic_inspiration", 0)
        self.ammo = data.get("ranged", {}).get("ammo", 99)
        self.inspired = None                  # a held Bardic Inspiration die, e.g. "1d6"
        self.conc = None                      # spell this PC is concentrating on
        self.heroism = False                  # under Blaze's Heroism
        self.to_palm = False                  # (old swat-jump timing; unused unless set by a mutation)
        self.on_hand = False                  # rode a swat onto the back of the hand: safe until their next turn
        self.adv_next = False                 # advantage on the next climb check (stagger)
        self.power_next = False               # next smash rolls double dice (stagger)
        self.casts = 0                        # spells cast this fight
        self.bb_mark = None                   # part sheathed by this PC's Booming Blade
        self.found = set()                    # seals this climber has found in the blood
        self.hover = 0                        # a spotter's height beside the golem, in feet
        self.holding_chain = False
        self.has_stake = False
        self.paralyzed = False
        self.frightened = False               # e.g. its own poppet's touch: disadvantage on attacks and checks
        self.reaction_round = 0               # the round this PC last used their reaction
        self.flash_uses = data.get("pools", {}).get("flash_of_genius", {}).get("size", 0) \
            if data.get("features", {}).get("flash_of_genius") else 0
        self.inspired_valor = False           # the held die is a Valor bard's (Combat Inspiration)
        self.vow = self.sacred = False        # Vow of Enmity, Sacred Weapon (paladin oaths)
        self.cannon = None                    # artillerist's Eldritch Cannon, once built
        self.defender_hp = 2 + data.get("spell_mod", 0) + 5 * data.get("level", 2) \
            if data.get("features", {}).get("steel_defender") else 0
        self.defender_round = 0               # the round the steel defender last used its reaction
        self.jolts = data.get("spell_mod", 0) if data.get("features", {}).get("arcane_jolt") else 0
        self.restrained = False               # e.g. the blood's web; restrain_dc is the escape DC
        self.restrain_dc = 0
        self.window_dmg = self.total_dmg = 0  # damage to seals/crystal (since golem's last turn / all fight)
        self.window_body = self.total_body = 0  # damage to its body, the same way
        self.taken = 0

    def has(self, feature):
        return bool(self.d.get("features", {}).get(feature))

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
    def where(self):
        if self.zone is not None:
            return ZONES[self.zone]
        return "ground, " + ("near" if self.near else "under cover" if self.covered else "far")

