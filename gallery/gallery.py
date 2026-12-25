"""The first warden and the four gnashing death's heads in the Gallery (Room 4) vs the level-2
party, on the general engine (../lib/engine.py through ../lib/haunts.py). The older
peryton/gallery.py ran this room as part of the peryton chase; this one is the Gallery fight on its
own.
python3 -m gallery.gallery --log --seed 7          one fight, blow by blow
python3 -m gallery.gallery --fights 2000           counts over many fights
python3 -m gallery.gallery '{"heads": 0}'          the warden alone
Stat blocks: ../lib/monsters/first_warden.json, gnashing_deaths_head.json."""

import random
import typing

import lib.command_line
import lib.engine
import lib.grid
import lib.haunts
import lib.house
import lib.settings

# Fauna out, as in the other sims
SCENE: lib.settings.JsonObject = {
    "party": ["Thun", "Blaze", "G'Norma", "Nokka", "Iver"],
    "level": 2,
    "heads": 3,
    "warden": True,  # Joseph, Dec 23: three heads (the docs say four)
    "heads_share_squares": True,
    "warden_ray": True,  # Joseph, Dec 22
    # Joseph, Dec 22: False Object on the heads and the warden, as in the bedroom fight:
    # the party
    "hidden": True,
    # doesn't target one until it acts, and it has advantage on initiative
    # Joseph, Dec 23: palm seal, forehead seal, crystal (None = the stat block's 3, 3, 8)
    "warden_parts_hp": [12, 12, 17],
    # Joseph, Dec 22 and 23: they swing at its body (AC 11) until the first hit lands,
    # which shows them
    "body_first": True,
    # it doesn't hurt it; then they go for the seals. That hit isn't turned aside (Dec 23): it
    # counts toward a stagger
    # Joseph, Dec 23: 10 damage to its body in a round (the stat block's "stagger")
    # staggers it: it
    "stagger": True,
    # loses its next attack, and its seals and crystal take double damage until the end of its next
    # turn Joseph, Dec 22: G'Norma at the tower ward's harp: DC 14 Wis save or she's stuck
    # playing it
    "harp": True,
    # a character beside her may spend an action
    "harp_save_dc": 14,
    "harp_perform_dc": 16,
    "perform_bonus": 7,
    "pull_dc": 12,
    "pull_harper": "if_cut",
    # on a DC 12 Str check to pull her away
    # Joseph, Dec 22: the warden if next to it, else whatever last attacked them, else the
    "party_targets": "threat",
    # nearest; "weakest" = the engine's old rule (fewest hit points)
    # heads: the character in their own square first, a caster first among equals
    "caster_first": False,
    # as in the bedroom fight: the party loses its first turn ("2024": disadvantage on
    # initiative; None)
    "surprise": "2014",
    # the Gallery is a 2 x 2 main room plus a nook at (5,5) (5 squares). The fight starts when the
    # room is full (Joseph, Dec 22): the warden at the tower door (3,4), the party in the other four
    # squares, Iver in the hallway at the door*. They've come to play the harp for the tower ward,
    # so G'Norma and the harp are beside the warden at (3,5) (Joseph, Dec 22)
    # Thun, Blaze, G'Norma, Nokka, Iver
    "party_at": [[4, 4], [4, 5], [3, 5], [5, 5], [5, 6]],
    "warden_at": [3, 4],
    # one in each corner of the main room (Joseph, Dec 22)
    "heads_at": [[3, 4], [4, 4], [3, 5], [4, 5]],
}


def room() -> lib.grid.Grid:
    """The Gallery and the hallway, with the wall between them: the door is the 5 ft around x = 5 on
    the Gallery's south wall (y = 6)*, so from the hallway you see into the room only through it."""
    layout = lib.grid.Grid(lib.house.room("4"))
    layout.cells |= lib.grid.Grid(lib.house.room("hallway")).cells
    layout.furniture["wall west of the door"] = {
        "name": "wall west of the door", "lo": (3, 5.99), "hi": (4.49, 6.01)
    }
    layout.furniture["wall east of the door"] = {
        "name": "wall east of the door", "lo": (5.51, 5.99), "hi": (6, 6.01)
    }
    return layout


def units(cfg: lib.settings.JsonObject) -> tuple[list[lib.engine.Unit], lib.grid.Grid]:
    """The fight's combatants and room, from its settings (cfg): the party, the warden with its
    seals and crystal, and the death's heads."""
    pcs = lib.engine.party_units(cfg["level"], cfg["party"])
    foes: list[lib.engine.Unit] = []
    if cfg["warden"]:
        warden = lib.engine.monster("first_warden", brain=lib.haunts.warden, name="the warden")
        warden.data["parts_left"] = [dict(part) for part in warden.data["parts"]]
        # palm, forehead, crystal
        for part, hp in zip(warden.data["parts_left"], cfg["warden_parts_hp"] or []):
            part["hp"] = hp
        warden.hp = warden.max = sum(part["hp"] for part in warden.data["parts_left"])
        warden.ac = warden.data["parts_left"][0]["ac"]
        warden.data["two_handed"] = warden.data["actions"][1]["damage"]
        warden.data["immune_words"] = ("Vicious Mockery",)  # immune to psychic
        # Joseph, Dec 22: its crystal fires, scaled from the first golem's bolt against its sword
        if cfg["warden_ray"]:
            ray = next(
                action for action in warden.data["actions"] if action["name"] == "Crystal Ray"
            )
            warden.data["ray"] = {
                "name": ray["name"],
                "hit": ray["to_hit"],
                "dmg": ray["damage"],
                "melee": False,
                "magic": True,
                "reach": 5,
            }
        # AC 11 until the first hit shows them it's no use
        if cfg["body_first"]:
            warden.ac = warden.data["ac"]
            warden.data["aiming_body"] = True
        warden.data["hidden"] = cfg["hidden"]
        warden.pos = tuple(cfg["warden_at"])
        foes.append(warden)
    for index in range(cfg["heads"]):
        head = lib.engine.monster(
            "gnashing_deaths_head", brain=lib.haunts.head, name=f"Death's head {index + 1}"
        )
        action = head.data["actions"][0]
        head.data["weapon"] = dict(head.data["weapon"], dmg=f"{action['damage']}+{action['extra']}")
        # Tiny, in a tiny room: fly through and stop in a foe's square
        head.data["shares_squares"] = cfg["heads_share_squares"]
        head.data["hidden"] = cfg["hidden"]
        head.pos = tuple(cfg["heads_at"][index])
        foes.append(head)
    for unit, at in zip(pcs, cfg["party_at"]):
        unit.pos = tuple(at)
    return pcs + foes, room()


class GalleryFight(lib.haunts.HauntFight):
    """The Gallery fight: the harp's pull on G'Norma, False Object initiative for whatever still
    sits still, and the warden's body, which takes no harm but can be staggered."""
    # Accepted until Joseph's refactor (PR #14): the fight takes its fighters, grid and settings one
    # by one
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def __init__(
        self,
        fighters: list[lib.engine.Unit],
        grid: lib.grid.Grid,
        tactics: lib.settings.JsonObject | None = None,
        seed: int = 1,
        log: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        super().__init__(fighters, grid, tactics, seed, log, rng)
        self.harp_checked = False  # the harp's Performance check, once, in round 1
        self.staggers = 0  # how many times the warden was staggered

    # False Object: a head or the warden still sitting still has advantage on initiative
    def run(self) -> typing.Self:
        sur = self.tactics.get("surprise")

        def adv(unit: lib.engine.Unit) -> int:
            return 1 if unit.data.get("hidden") else (-1 if sur == "2024" and unit.pc else 0)
        order = {
            id(unit): -(self.d20(adv(unit)) + unit.init + unit.init / 100) for unit in self.units
        }
        self.units.sort(key=lambda unit: order[id(unit)])
        return self.run_sorted()

    def harp_start(self) -> None:
        """The harp's pull on G'Norma (Joseph, Dec 22): it's magic, so a DC 14 Wis save with
        advantage (Gnome Cunning). On a failure she's stuck playing it for the next minute (10 of
        her turns) and makes a DC 16 Performance check (+7) with advantage. If she fails that too,
        the strings cut her: 1d2 slashing on each of those turns. Playing isn't casting a spell.
        Dropping to 0 HP ends it*."""
        gnorma = next((unit for unit in self.units if unit.name == "G'Norma"), None)
        if not gnorma or not self.tactics.get("harp"):
            return
        adv = 1 if "wis" in gnorma.data.get("save_adv", []) else 0
        if self.save(gnorma, "wis", self.tactics["harp_save_dc"], adv):
            self.log("   the harp tugs at G'Norma; she shakes it off")
            return
        gnorma.data["harping"] = 10
        gnorma.data["cut"] = (
            self.d20(1) + self.tactics["perform_bonus"] < self.tactics["harp_perform_dc"]
        )
        self.log(
            "   G'Norma fails and starts to play the harp: "
            + (
                "she fumbles the song and the strings bite"
                if gnorma.data["cut"]
                else "she has the song"
            )
        )

    def harp_turn(self, unit: lib.engine.Unit) -> bool:
        """True if unit's turn went to the harp: G'Norma playing, or a friend beside her pulling her
        away."""
        gnorma = next(
            (unit for unit in self.units if unit.name == "G'Norma" and unit.data.get("harping")),
            None,
        )
        if not gnorma: return False  # noqa: E701  # pylint: disable=multiple-statements
        if unit is gnorma:
            if not unit.up:
                unit.data["harping"] = 0
                return False  # knocked out, she's no longer playing
            unit.reacted = True
            unit.data["harping"] -= 1
            self.log("   G'Norma plays the harp")
            if unit.data["cut"]:
                self.hurt(unit, self.roll("1d2"), "the harp strings")
            if unit.data["harping"] == 0:
                self.log("   the minute is up: G'Norma lets go of the harp")
            return True
        # True: always; "if_cut": only if the strings are cutting her
        pull = self.tactics.get("pull_harper")
        if not (
            pull
            and (pull is True or gnorma.data["cut"])
            and unit.up
            and gnorma.up
            and self.within(unit, gnorma, 1)
        ):
            return False
        helpers = [
            friend
            for friend in self.friends_of(unit)
            if friend is not gnorma and self.within(friend, gnorma, 1)
        ]
        if unit is not max(helpers, key=lambda friend: friend.data["abilities"]["str"]):
            return False
        mod = (unit.data["abilities"]["str"] - 10) // 2
        if self.d20() + mod >= self.tactics["pull_dc"]:
            gnorma.data["harping"] = 0
            self.log(f"   {unit.name} pulls G'Norma away from the harp")
        else:
            self.log(f"   {unit.name} tries to pull G'Norma away from the harp and fails")
        return True

    def turn(self, actor: lib.engine.Unit) -> None:
        # a smite rides only on the hit that just landed
        for unit in self.units:
            unit.data.pop("body_hit_by", None)
        if self.round == 1 and not self.harp_checked:
            self.harp_checked = True
            self.harp_start()
        # a surprised character can't move, act or react
        if self.tactics.get("surprise") == "2014" and self.round == 1 and actor.pc:
            actor.reacted = True
            self.log(f"   {actor.name} is surprised")
            return None
        if actor.pc and self.harp_turn(actor):
            return None
        if self.round == 2 and actor.pc and self.tactics.get("surprise") == "2014":
            actor.reacted = False
        # Joseph, Dec 22: nobody sees hit points over their heads
        if actor.pc and self.tactics.get("party_targets") == "threat":
            base = self.tactics
            self.tactics = dict(base, focus=self.threat(actor))
            try:
                return super().turn(actor)
            finally:
                self.tactics = base
        # it loses this turn's attack; the double damage ends with it
        if actor.name == "the warden" and actor.up and actor.data.pop("staggered", False):
            actor.data["hidden"] = False
            actor.data["hurt_by"] = {}
            self.log("   the warden is staggered and doesn't attack")
            return None
        if not actor.pc and actor.data.get("hidden") and actor.up:  # False Object ends when it acts
            actor.data["hidden"] = False
            self.log(f"   {actor.name} was no {'statue' if actor.name == 'the warden' else 'bust'}")
        return super().turn(actor)

    def threat(self, unit: lib.engine.Unit) -> str | None:
        """Who unit goes after: the warden if unit stands next to it, else whatever last attacked
        unit, else the nearest foe."""
        foes = self.foes_of(unit)
        if not foes: return None  # noqa: E701  # pylint: disable=multiple-statements
        warden = next(
            (foe for foe in foes if foe.name == "the warden" and self.within(unit, foe, 1)), None
        )
        if warden: return warden.name  # noqa: E701  # pylint: disable=multiple-statements
        last = next((foe for foe in foes if foe.name == unit.data.get("attacked_by")), None)
        if last: return last.name  # noqa: E701  # pylint: disable=multiple-statements
        return min(foes, key=lambda foe: (self.dist(unit, foe), foe.name)).name

    def attack(
        self,
        attacker: lib.engine.Unit,
        target: lib.engine.Unit,
        weapon: lib.engine.Weapon,
        adv: int = 0,
        extra: str | None = None,
    ) -> bool:
        if target.pc and not attacker.pc:
            target.data["attacked_by"] = attacker.name  # what's trying to kill the target
        return super().attack(attacker, target, weapon, adv, extra)

    def hurt(self, target: lib.engine.Unit, amount: int, src: str, magic: bool = False) -> None:
        if (
            target.name == "the warden"
            and target.up
            and not any(word in src for word in target.data.get("immune_words", ()))
        ):
            data = target.data
            acting = getattr(self, "acting", None)
            # part of the hit on the body
            smite = (
                src.endswith("'s smite")
                and acting is not None
                and data.get("body_hit_by") == acting.name
            )
            if data.get("aiming_body") or smite:
                # the first hit: it does nothing to it, so they turn to the seals
                if data.pop("aiming_body", False):
                    target.ac = data["parts_left"][0]["ac"]
                    data["body_hit_by"] = acting.name if acting is not None else None
                    self.log(
                        f"   {src} lands on the warden's body and does nothing: the party turns to"
                        " the seals"
                    )
                return self.body(target, amount, src)
            if data.get("staggered"):
                amount *= 2
                self.log("   (staggered: double damage)")
        super().hurt(target, amount, src, magic)
        # she drops: the song stops (finishing it isn't simulated)
        if target.pc and not target.up and target.data.get("harping"):
            target.data["harping"] = 0
            self.log(f"   {target.name} drops and the harp falls silent")
        return None

    def body(self, target: lib.engine.Unit, amount: int, src: str) -> None:
        """Damage to the warden's body: no harm, but 10 in a round staggers it (The Golem,
        Staggering)."""
        data = target.data
        rnd, done = data.get("body", (self.round, 0))
        done = (done if rnd == self.round else 0) + amount
        data["body"] = (self.round, done)
        self.log(f"   {src} deals {amount} to the warden's body ({done} this round)")
        if self.tactics.get("stagger") and done >= data["stagger"] and not data.get("staggered"):
            data["staggered"] = True
            data["body"] = (self.round, 0)
            self.staggers += 1
            self.log("   the warden reels: staggered until the end of its next turn")

    # False Object: the party takes them for busts and a statue until they move
    def foes_of(self, who: lib.engine.Unit) -> list[lib.engine.Unit]:
        foes = super().foes_of(who)
        return [foe for foe in foes if not foe.data.get("hidden")] if who.pc else foes


def setup(
    over: lib.settings.JsonObject | None = None,
) -> tuple[lib.settings.JsonObject, lib.settings.JsonObject]:
    cfg = {**SCENE, **(over or {})}
    return cfg, {
        **cfg.get("tactics", {}),
        "surprise": cfg["surprise"],
        "caster_first": cfg["caster_first"],
        "party_targets": cfg["party_targets"],
        **{
            key: cfg[key]
            for key in (
                "harp",
                "harp_save_dc",
                "harp_perform_dc",
                "perform_bonus",
                "pull_dc",
                "pull_harper",
                "body_first",
                "stagger",
            )
        },
    }


def batch(
    over: lib.settings.JsonObject | None = None, runs: int = 2000, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    return lib.engine.batch(lambda: units(cfg), tactics, runs, seed, fight=GalleryFight)


def one_fight(
    over: lib.settings.JsonObject | None = None, seed: int = 1
) -> lib.settings.JsonObject:
    cfg, tactics = setup(over)
    fight = GalleryFight(*units(cfg), tactics, seed=seed, log=True).run()
    return {"result": fight.result, "rounds": fight.round, "log": ["In the Gallery"] + fight.lines}


def main() -> None:
    """The command line (see the top of this file)."""
    lib.command_line.run(one_fight, batch)


if __name__ == "__main__":
    main()
