"""A player character in a fight."""
from .settings import DEFAULT_STRATEGY, ZONES


class PC:
    def __init__(self, name, data, strategy):
        self.name, self.d = name, data
        self.s = {**DEFAULT_STRATEGY, **({"seal_order": "highest_first"} if data["fly"] else {}), **strategy}
        self.max_hp = self.hp = data["hp"]
        self.temp = 0
        self.zone = None                      # None = on the ground, else an index into ZONES
        self.near = self.s["position"] == "near" or self.s["role"] == "climb"
        self.covered = self.s["position"] == "covered"   # under a ceiling: out of the golem's reach (Q8)
        self.prone = self.dead = self.stable = self.dropped = False
        self.ds_ok = self.ds_fail = 0
        self.slots = data.get("slots", 0)
        self.free_smite = data.get("free_smite", 0)
        self.loh = data.get("lay_on_hands", 0)
        self.ki = data.get("ki", 0)
        self.potions = 0                      # set by the fight from rules.potions_each
        self.bi_uses = data.get("bardic_inspiration", 0)
        self.ammo = data.get("ranged", {}).get("ammo", 99)
        self.inspired = False                 # holding a Bardic Inspiration d6
        self.conc = None                      # spell this PC is concentrating on
        self.heroism = False                  # under Blaze's Heroism
        self.to_palm = False                  # (old swat-jump timing; unused unless set by a mutation)
        self.on_hand = False                  # rode a swat onto the back of the hand: safe until their next turn
        self.adv_next = False                 # advantage on the next climb check (stagger)
        self.power_next = False               # next smash rolls double dice (stagger)
        self.casts = 0                        # spells cast this fight
        self.bb_mark = None                   # part sheathed by this PC's Booming Blade
        self.found = set()                    # seals this climber has found in the blood
        self.holding_chain = False
        self.has_stake = False
        self.paralyzed = False
        self.frightened = False               # e.g. its own poppet's touch: disadvantage on attacks and checks            # holding one of the mist's chains (Mordent)
        self.restrained = False               # e.g. the blood's web; restrain_dc is the escape DC
        self.restrain_dc = 0
        self.window_dmg = self.total_dmg = 0  # damage to seals/crystal (since golem's last turn / all fight)
        self.window_body = self.total_body = 0  # damage to its body, the same way
        self.taken = 0

    @property
    def up(self):
        return not self.dead and self.hp > 0

    @property
    def where(self):
        if self.zone is not None:
            return ZONES[self.zone]
        return "ground, " + ("near" if self.near else "under cover" if self.covered else "far")

